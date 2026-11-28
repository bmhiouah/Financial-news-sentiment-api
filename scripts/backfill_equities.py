#!/usr/bin/env python3
"""Populate equities table. Prefer: ``financial-sentiment backfill-equities``."""
from __future__ import annotations

import argparse

from _bootstrap import add_root_to_path

add_root_to_path()

from financial_sentiment.commands.backfill_equities import (  # noqa: E402
    EXCHANGES,
    main,
)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exchanges", nargs="+", default=EXCHANGES)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--clear", action="store_true")
    raise SystemExit(main(parser.parse_args()))
