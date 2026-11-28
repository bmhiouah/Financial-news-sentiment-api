"""``financial-sentiment backfill-equities`` — populate the equities universe."""
from __future__ import annotations

import argparse
import time

from ..domain import Equity
from ..repository import Repository

EXCHANGES = ["XNAS", "XNYS", "XASE"]


def build_parser(subparsers: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "backfill-equities",
        help="Populate the equities reference table from OpenBB",
    )
    parser.add_argument("--exchanges", nargs="+", default=EXCHANGES,
                        help="Exchange MIC codes (default: major US)")
    parser.add_argument("--limit", type=int, default=None,
                        help="Max tickers per exchange")
    parser.add_argument("--delay", type=float, default=1.0,
                        help="Seconds between exchange calls")
    parser.add_argument("--clear", action="store_true",
                        help="Delete all existing equities before backfilling")
    parser.set_defaults(func=main)
    return parser


def fetch_exchange_tickers(exchange: str, limit: int | None, delay: float) -> list[Equity]:
    from openbb import obb

    try:
        result = obb.equity.search(query="", exchange=exchange)
    except Exception as e:
        print(f"  {exchange}: search failed: {e}")
        return []

    df = result.to_df()
    if df.empty:
        print(f"  {exchange}: no results")
        return []
    if limit is not None:
        df = df.head(limit)

    equities = []
    for _, row in df.iterrows():
        raw = row.to_dict()
        equities.append(Equity(
            symbol=(raw.get("symbol") or str(row.name)).upper(),
            name=raw.get("name") or raw.get("company_name") or "",
            exchange=raw.get("exchange") or raw.get("exchange_name") or "",
            sector=raw.get("sector") or "",
            industry=raw.get("industry") or "",
            market_cap=raw.get("market_cap"),
        ))

    if delay:
        time.sleep(delay)
    return equities


def main(args: argparse.Namespace) -> int:
    repo = Repository()
    repo.init()

    if args.clear:
        repo.clear_equities()
        print("Cleared equities table.")

    before = repo.equity_count()
    print(f"Starting equities table: {before} rows")

    for exchange in args.exchanges:
        print(f"\nFetching exchange: {exchange}")
        items = fetch_exchange_tickers(exchange, args.limit, args.delay)
        if not items:
            continue
        written = repo.save_equities(items)
        print(f"  {exchange}: {len(items)} fetched, {written} new, "
              f"total in DB: {repo.equity_count()}")

    after = repo.equity_count()
    print(f"\nDone. {before} -> {after} equities ({after - before} new).")
    return 0
