"""Command-line entry point for the financial sentiment pipeline.

Subcommands::

    financial-sentiment run --symbols AAPL --start-date … --end-date … --analyze
    financial-sentiment serve
    financial-sentiment pg start|stop|status|uri|psql
    financial-sentiment score-llm
    financial-sentiment recompute-returns [SYMBOL …]
    financial-sentiment backfill-equities

For a plain source checkout without an editable install, ``scripts/main.py``
still accepts the legacy flat flags (no ``run`` subcommand) via
``commands.run.main_from_argv``.
"""
from __future__ import annotations

import argparse
import sys
from typing import Sequence

from .commands import (
    backfill_equities,
    pg,
    recompute_returns,
    run,
    score_llm,
    serve,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="financial-sentiment",
        description="Financial news sentiment pipeline.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    run.build_parser(sub)
    serve.build_parser(sub)
    pg.build_parser(sub)
    score_llm.build_parser(sub)
    recompute_returns.build_parser(sub)
    backfill_equities.build_parser(sub)
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Dispatch to a subcommand.

    When ``argv`` looks like the legacy flat CLI (``--symbols …`` without a
    subcommand), fall through to ``run`` so older scripts keep working.
    """
    args_list = list(sys.argv[1:] if argv is None else argv)
    if args_list and args_list[0].startswith("-"):
        # Legacy: `financial-sentiment --symbols AAPL …`
        raise SystemExit(run.main_from_argv(args_list))

    parser = _build_parser()
    args = parser.parse_args(args_list)
    raise SystemExit(args.func(args))


if __name__ == "__main__":
    main()
