"""``financial-sentiment pg`` — manage the bundled local PostgreSQL."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

DEFAULT_PGDATA = Path.home() / ".financial_sentiment" / "pgdata"
DB_NAME = "financial_sentiment"


def build_parser(subparsers: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "pg",
        help="Manage the bundled local PostgreSQL (pgserver)",
    )
    parser.add_argument(
        "--pgdata", default=str(DEFAULT_PGDATA),
        help="PostgreSQL data directory (default: ~/.financial_sentiment/pgdata)",
    )
    sub = parser.add_subparsers(dest="pg_command", required=True)
    for name in ("start", "stop", "status", "uri"):
        sub.add_parser(name)
    p = sub.add_parser("psql")
    p.add_argument("sql", help="SQL to run")
    parser.set_defaults(func=main)
    return parser


def _server(pgdata: Path):
    import pgserver
    return pgserver.get_server(str(pgdata), cleanup_mode=None)


def _app_uri(pgdata: Path) -> str:
    return f"postgresql://postgres:@/{DB_NAME}?host={pgdata}"


def _remove_stale_pid(pgdata: Path) -> None:
    pid = pgdata / "postmaster.pid"
    if not pid.exists():
        return
    try:
        lines = pid.read_text().splitlines()
        if not lines:
            pid.unlink(missing_ok=True)
            return
        pid_num = int(lines[0])
        os.kill(pid_num, 0)
    except (ProcessLookupError, ValueError, PermissionError, OSError):
        pid.unlink(missing_ok=True)


def main(args: argparse.Namespace) -> int:
    import psycopg

    pgdata = Path(args.pgdata)
    command = args.pg_command

    if command == "start":
        _remove_stale_pid(pgdata)
        s = _server(pgdata)
        s.ensure_pgdata_inited()
        s.ensure_postgres_running()
        admin_uri = s.get_uri()
        with psycopg.connect(admin_uri) as conn:
            conn.autocommit = True
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
            if not cur.fetchone():
                cur.execute(f'CREATE DATABASE "{DB_NAME}"')
        print("PostgreSQL is running.")
        print(f"DATABASE_URL={_app_uri(pgdata)}")
        return 0

    if command == "stop":
        _server(pgdata).cleanup()
        print("PostgreSQL stopped.")
        return 0

    if command == "status":
        uri = _app_uri(pgdata)
        try:
            with psycopg.connect(uri) as conn:
                conn.execute("SELECT 1")
            up = True
        except Exception:
            up = False
        print("status:", "running" if up else "stopped")
        print(f"DATABASE_URL={uri}")
        return 0 if up else 1

    if command == "uri":
        print(_app_uri(pgdata))
        return 0

    if command == "psql":
        s = _server(pgdata)
        s.ensure_postgres_running()
        print(s.psql(args.sql))
        return 0

    return 1
