#!/usr/bin/env python3
"""Recompute forward returns. Prefer: ``financial-sentiment recompute-returns``."""
from __future__ import annotations

import argparse

from _bootstrap import add_root_to_path

add_root_to_path()

from financial_sentiment.commands.recompute_returns import main  # noqa: E402


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbols", nargs="*")
    raise SystemExit(main(parser.parse_args()))
