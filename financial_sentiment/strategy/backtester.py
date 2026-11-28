"""Backtester: orchestrates the tick loop over market data.

The output of `Backtester.run()` is the price DataFrame loaded by `DataLoader`,
enriched with `capital`, `virtual_capital`, `open_long` and `open_short`. On the
final trading day all open trades are liquidated back into capital, so the final
`capital` value is the complete portfolio value.
"""
from __future__ import annotations

from typing import List, Optional, Protocol, runtime_checkable

import pandas as pd

from .data import DataLoader
from .portfolio import Portfolio
from .trade import Side


MIN_SIGNALS = 5


class InsufficientSignalsError(ValueError):
    """Raised when the strategy would generate fewer than `MIN_SIGNALS` trades."""


@runtime_checkable
class SignalStrategy(Protocol):
    """Anything the backtester can drive: threshold, buy-and-hold, …"""

    def signal(self, sentiment_score: float) -> Optional[Side]:
        ...

    def signal_series(self, scores: pd.Series) -> pd.Series:
        ...


class Backtester:
    """Runs a signal strategy against historical (price, sentiment)."""

    def __init__(
        self,
        portfolio: Portfolio,
        strategy: SignalStrategy,
        loader: Optional[DataLoader] = None,
        min_signals: int = MIN_SIGNALS,
    ) -> None:
        self.portfolio = portfolio
        self.strategy = strategy
        self.loader = loader or DataLoader()
        self.min_signals = min_signals

    def count_signals(self, symbol: str, df: Optional[pd.DataFrame] = None) -> int:
        df = df if df is not None else self.loader.load(symbol)
        return int(self.strategy.signal_series(df["sentiment_score"]).notna().sum())

    def validate(self, symbol: str, df: Optional[pd.DataFrame] = None) -> int:
        n = self.count_signals(symbol, df=df)
        if n < self.min_signals:
            raise InsufficientSignalsError(
                f"Strategy on {symbol!r} produces only {n} signal(s); "
                f"need at least {self.min_signals}. "
                "Try lowering buy_threshold / sell_threshold magnitude or use a different equity."
            )
        return n

    def run(self, symbol: str, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        df = df if df is not None else self.loader.load(symbol)
        if self.min_signals > 0:
            self.validate(symbol, df=df)

        capital: List[float] = []
        virtual: List[float] = []
        n_long: List[int] = []
        n_short: List[int] = []

        # itertuples is much faster than iterrows in the optimizer hot path.
        # Named tuples use column names as attributes (invalid chars → _).
        for bar_index, row in enumerate(df.itertuples(index=False, name="Bar")):
            price = float(row.close)
            date = row.date
            date_str = date.strftime("%Y-%m-%d") if hasattr(date, "strftime") else str(date)
            sentiment = float(row.sentiment_score)

            self.portfolio.mark_to_market(price)
            self.portfolio.close_stops(price, date_str)

            side = self.strategy.signal(sentiment)
            if side is not None:
                self.portfolio.open_trade(
                    side, price, date_str, df=df, bar_index=bar_index
                )

            capital.append(self.portfolio.capital)
            virtual.append(self.portfolio.virtual_capital)
            n_long.append(self.portfolio.n_open_long)
            n_short.append(self.portfolio.n_open_short)

        last_row = df.iloc[-1]
        last_price = float(last_row["close"])
        last_date = last_row["date"]
        last_date_str = (
            last_date.strftime("%Y-%m-%d")
            if hasattr(last_date, "strftime")
            else str(last_date)
        )
        self.portfolio.mark_to_market(last_price)
        for trade in list(self.portfolio.open_trades):
            self.portfolio.close_trade(
                trade, last_price, last_date_str, "end_of_backtest"
            )
        capital[-1] = self.portfolio.capital
        virtual[-1] = self.portfolio.virtual_capital
        n_long[-1] = self.portfolio.n_open_long
        n_short[-1] = self.portfolio.n_open_short

        out = df.copy()
        out["capital"] = capital
        out["virtual_capital"] = virtual
        out["open_long"] = n_long
        out["open_short"] = n_short
        return out
