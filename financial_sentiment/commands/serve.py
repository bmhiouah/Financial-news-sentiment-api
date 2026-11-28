"""``financial-sentiment serve`` — start the FastAPI app."""
from __future__ import annotations

import argparse
from pathlib import Path


def build_parser(subparsers: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = subparsers.add_parser("serve", help="Start the FastAPI web UI / API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true",
                        help="Enable auto-reload (dev mode)")
    parser.set_defaults(func=main)
    return parser


def _check_database() -> None:
    try:
        from ..repository import Repository
        Repository().init()
    except Exception as exc:  # noqa: BLE001
        print("ERROR: could not connect to PostgreSQL.")
        print(f"  {exc}")
        print("Set DATABASE_URL in .env (see docs/database.md),")
        print("or start a local instance with: financial-sentiment pg start")
        raise SystemExit(1) from None


def main(args: argparse.Namespace) -> int:
    _check_database()
    import uvicorn
    root = Path(__file__).resolve().parents[2]
    uvicorn.run(
        "financial_sentiment.api.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        app_dir=str(root),
    )
    return 0
