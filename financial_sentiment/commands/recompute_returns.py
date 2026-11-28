"""``financial-sentiment recompute-returns`` — rebuild forward returns."""
from __future__ import annotations

import argparse
from collections import defaultdict

from ..domain import RETURN_HORIZONS, add_forward_returns
from ..repository import Repository


def build_parser(subparsers: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "recompute-returns",
        help="Recompute forward returns from stored closes",
    )
    parser.add_argument("symbols", nargs="*",
                        help="Restrict to these symbols (default: all)")
    parser.set_defaults(func=main)
    return parser


def main(args: argparse.Namespace) -> int:
    wanted = {s.upper() for s in args.symbols}
    repo = Repository()
    repo.init()

    by_symbol: dict = defaultdict(list)
    for bar in repo.fetch_prices(symbols=sorted(wanted) if wanted else None):
        if not wanted or bar.symbol in wanted:
            by_symbol[bar.symbol].append(bar)

    if not by_symbol:
        print("No price rows to recompute.")
        return 0

    print(f"Recomputing forward returns for {len(by_symbol)} symbol(s) "
          f"({sum(len(v) for v in by_symbol.values())} rows)")
    print("horizons:", ", ".join(f"{k}={v}d" for k, v in RETURN_HORIZONS.items()))

    for symbol in sorted(by_symbol):
        bars = add_forward_returns(by_symbol[symbol])
        repo.update_returns(bars)
        known = {f: sum(1 for b in bars if getattr(b, f) is not None)
                 for f in RETURN_HORIZONS}
        unknown = len(bars) - known["daily_return"]
        print(f"  {symbol:<6} {len(bars):>4} rows | daily {known['daily_return']:>4} | "
              f"weekly {known['weekly_return']:>4} | monthly {known['monthly_return']:>4} "
              f"| {unknown} too recent to have a future")

    print("\nDone. Returns are now forward-looking: "
          "return[t] = (close[t + h] - close[t]) / close[t].")
    return 0
