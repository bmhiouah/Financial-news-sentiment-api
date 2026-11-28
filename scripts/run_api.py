#!/usr/bin/env python3
"""Start the Financial Sentiment Pipeline FastAPI app.

Usage:
    python scripts/run_api.py            # default: 127.0.0.1:8000
    python scripts/run_api.py --port 9000
    python scripts/run_api.py --reload   # dev mode with auto-reload

Or: ``financial-sentiment serve``
"""
import argparse

from _bootstrap import add_root_to_path

add_root_to_path()

from financial_sentiment.commands.serve import main  # noqa: E402


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true")
    raise SystemExit(main(parser.parse_args()))
