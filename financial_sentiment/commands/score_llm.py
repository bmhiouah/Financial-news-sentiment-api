"""``financial-sentiment score-llm`` — backfill Groq LLM sentiment."""
from __future__ import annotations

import argparse
import time


def build_parser(subparsers: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "score-llm",
        help="Backfill Groq LLM sentiment on rows with llm_score IS NULL",
    )
    parser.add_argument("--model", default="openai/gpt-oss-20b",
                        help="Groq model name")
    parser.add_argument("--limit", type=int, default=None,
                        help="Maximum number of rows to score (default: all)")
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--delay", type=float, default=0.0,
                        help="Seconds to sleep between calls (rate-limit guard)")
    parser.add_argument("--batch-size", type=int, default=50,
                        help="Write scored rows to the DB every N rows (default: 50)")
    parser.set_defaults(func=main)
    return parser


LLM_FIELDS = ("llm_label", "llm_positive", "llm_negative", "llm_neutral", "llm_score")


def main(args: argparse.Namespace) -> int:
    from ..repository import Repository
    from ..sentiment import GroqSentimentScorer

    repo = Repository()
    repo.init()
    scorer = GroqSentimentScorer(model=args.model, retries=args.retries)

    pending = repo.fetch_pending_llm()
    if args.limit is not None:
        pending = pending[: args.limit]
    print(f"Rows pending LLM scoring: {len(pending)}")
    if not pending:
        print("Nothing to do.")
        return 0

    scored = failures = 0
    batch: list = []
    started = time.time()
    for position, item in enumerate(pending, start=1):
        try:
            detailed = scorer.score_detailed(item.headline)
        except Exception as e:
            failures += 1
            print(f"[{position}/{len(pending)}] ERROR for {item.url[:60]!r}: {e}")
            continue
        for field, value in zip(LLM_FIELDS,
                                (detailed["label"], detailed["positive"],
                                 detailed["negative"], detailed["neutral"],
                                 detailed["compound_score"])):
            setattr(item, field, value)
        batch.append(item)

        if len(batch) >= args.batch_size:
            scored += repo.update_llm_scores(batch)
            batch.clear()

        if position % 25 == 0 or position == len(pending):
            elapsed = time.time() - started
            rate = position / elapsed if elapsed > 0 else 0
            eta = (len(pending) - position) / rate if rate > 0 else 0
            print(f"  {position}/{len(pending)}  ({rate:.1f}/s, ETA {eta:.0f}s)")

        if args.delay:
            time.sleep(args.delay)

    if batch:
        scored += repo.update_llm_scores(batch)

    print(f"Scored {scored} rows in {time.time() - started:.1f}s "
          f"(failures: {failures})")
    return 0
