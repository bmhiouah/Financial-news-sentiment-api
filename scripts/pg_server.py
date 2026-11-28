#!/usr/bin/env python3
"""Manage the bundled local PostgreSQL instance used for development.

Or: ``financial-sentiment pg start|stop|status|uri|psql``
"""
import argparse

from _bootstrap import add_root_to_path

add_root_to_path()

from financial_sentiment.commands.pg import DEFAULT_PGDATA, main  # noqa: E402


def _parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pgdata", default=str(DEFAULT_PGDATA),
        help="PostgreSQL data directory (default: ~/.financial_sentiment/pgdata)",
    )
    sub = parser.add_subparsers(dest="pg_command", required=True)
    for name in ("start", "stop", "status", "uri"):
        sub.add_parser(name)
    p = sub.add_parser("psql")
    p.add_argument("sql", help="SQL to run")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main(_parse()))
