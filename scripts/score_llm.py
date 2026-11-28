#!/usr/bin/env python3
"""Backfill LLM-based sentiment. Prefer: ``financial-sentiment score-llm``."""
from __future__ import annotations

import argparse

from _bootstrap import add_root_to_path

add_root_to_path()

from financial_sentiment.commands.score_llm import main  # noqa: E402


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="openai/gpt-oss-20b")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--delay", type=float, default=0.0)
    parser.add_argument("--batch-size", type=int, default=50)
    raise SystemExit(main(parser.parse_args()))
