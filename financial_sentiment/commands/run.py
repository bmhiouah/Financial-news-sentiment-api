"""``financial-sentiment run`` — fetch news/prices and optionally score them."""
from __future__ import annotations

import argparse
from datetime import datetime
from typing import List, Sequence

from ..pipeline import Pipeline


def build_parser(subparsers: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "run",
        help="Fetch financial news, score sentiment, and load prices",
    )
    _add_run_arguments(parser)
    parser.set_defaults(func=main)
    return parser


def _add_run_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--symbols", nargs="+", required=True,
                        help="Stock symbols to fetch")
    parser.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--end-date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--analyze", action="store_true",
                        help="Run FinBERT sentiment on fetched headlines")
    parser.add_argument("--source", choices=("openbb", "finnhub", "both"),
                        default="both", help="News source (default: both)")
    parser.add_argument("--finnhub-sources", nargs="+", default=None,
                        help="Restrict Finnhub to these publishers, e.g. CNBC Reuters "
                             "(default: keep every source)")
    parser.add_argument("--force-refresh", action="store_true",
                        help="Re-fetch even when DB already covers the window")


def _resolve_sources(choice: str) -> List[str]:
    if choice == "both":
        return ["openbb", "finnhub"]
    return [choice]


def main(args: argparse.Namespace) -> int:
    start = datetime.strptime(args.start_date, "%Y-%m-%d")
    end = datetime.strptime(args.end_date, "%Y-%m-%d")
    Pipeline.default().run(
        symbols=args.symbols,
        start=start,
        end=end,
        sources=_resolve_sources(args.source),
        finnhub_sources=args.finnhub_sources,
        force_refresh=args.force_refresh,
        analyze=args.analyze,
    )
    return 0


def main_from_argv(argv: Sequence[str] | None = None) -> int:
    """Backward-compatible entry used by ``scripts/main.py`` (no subcommand)."""
    parser = argparse.ArgumentParser(
        description="Fetch financial news, score sentiment, and load prices."
    )
    _add_run_arguments(parser)
    return main(parser.parse_args(argv))
