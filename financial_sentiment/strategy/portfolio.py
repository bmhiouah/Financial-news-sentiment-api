"""Portfolio: capital + open trades + close logic."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

import pandas as pd

from .stops import (
    ATR_PERIOD,
    StopLossSpec,
    StopLossType,
    StopWinSpec,
    StopWinType,
    atr_at,
    parse_stop_loss,
    parse_stop_win,
)
from .trade import Side, Trade


@dataclass
class Portfolio:
    """Tracks capital, opens new trades, and closes trades when stops trigger.

    Backward compatible: pass ``stop_loss`` / ``stop_win`` floats (fixed %),
    or explicit ``stop_loss_spec`` / ``stop_win_spec``.
    """

    initial_capital: float = 100.0
    trade_size: float = 20.0
    stop_loss: float = -0.05
    stop_win: float = 0.10
    stop_loss_spec: Optional[StopLossSpec] = None
    stop_win_spec: Optional[StopWinSpec] = None
    atr_period: int = ATR_PERIOD
    capital: float = field(init=False)
    open_trades: List[Trade] = field(default_factory=list)
    closed_trades: List[Trade] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.capital = float(self.initial_capital)
        if self.stop_loss_spec is None:
            self.stop_loss_spec = parse_stop_loss("fixed", self.stop_loss)
        if self.stop_win_spec is None:
            self.stop_win_spec = parse_stop_win("fixed", self.stop_win)

    # ---- open / close ----

    def can_open(self) -> bool:
        return self.capital >= self.trade_size

    def open_trade(self, side: Side, price: float, date: str,
                   df: Optional[pd.DataFrame] = None,
                   bar_index: Optional[int] = None) -> Optional[Trade]:
        if not self.can_open():
            return None
        sl_level, sw_level = self._resolve_levels(price, df, bar_index)
        trade = Trade(
            side=side,
            entry_price=price,
            size=self.trade_size,
            entry_date=date,
            stop_loss_level=sl_level,
            stop_win_level=sw_level,
        )
        self.open_trades.append(trade)
        self.capital -= self.trade_size
        return trade

    def mark_to_market(self, price: float) -> None:
        for t in self.open_trades:
            t.update(price)

    def close_trade(self, trade: Trade, price: float, date: str, reason: str) -> None:
        if not trade.is_open:
            return
        trade.close(price, date, reason)
        self.capital += self.trade_size * (1.0 + trade.cumulative_return)
        self.open_trades.remove(trade)
        self.closed_trades.append(trade)

    def close_stops(self, price: float, date: str) -> List[Trade]:
        """Close trades that hit their resolved stop-loss / stop-win rules."""
        closed: List[Trade] = []
        for trade in list(self.open_trades):
            reason = self._stop_reason(trade)
            if reason is None:
                continue
            self.close_trade(trade, price, date, reason)
            closed.append(trade)
        return closed

    # ---- stop resolution ----

    def _resolve_levels(self, entry_price: float,
                        df: Optional[pd.DataFrame],
                        bar_index: Optional[int]) -> tuple[Optional[float], Optional[float]]:
        sl = self.stop_loss_spec
        sw = self.stop_win_spec
        assert sl is not None and sw is not None

        # Effective stop-loss as a (negative) return fraction.
        if sl.type is StopLossType.FIXED:
            sl_level = sl.value if sl.value <= 0 else -sl.value
        elif sl.type is StopLossType.ATR:
            atr = None
            if df is not None and bar_index is not None:
                atr = atr_at(df, bar_index, self.atr_period)
            if atr is None or entry_price <= 0:
                # Fall back to a mild fixed stop if ATR is unavailable.
                sl_level = -0.05 * sl.value
            else:
                sl_level = -(atr * sl.value) / entry_price
        else:  # TRAILING — level is the trail distance; checked via peak
            sl_level = None

        # Effective stop-win.
        if sw.type is StopWinType.FIXED:
            sw_level = abs(sw.value)
        elif sw.type is StopWinType.RISK_REWARD:
            risk = abs(sl_level) if sl_level is not None else abs(self.stop_loss)
            sw_level = risk * abs(sw.value)
        else:  # TRAILING
            sw_level = None

        return sl_level, sw_level

    def _stop_reason(self, trade: Trade) -> Optional[str]:
        sl = self.stop_loss_spec
        sw = self.stop_win_spec
        assert sl is not None and sw is not None
        r = trade.cumulative_return
        peak = trade.peak_return

        # --- stop loss ---
        if sl.type is StopLossType.TRAILING:
            # Exit if we gave back ``value`` from the peak (also covers never-profit case
            # once price has moved against by ``value`` from entry, since peak starts at 0).
            if peak - r >= abs(sl.value) and r < peak:
                return "stop_loss_trailing"
        elif trade.stop_loss_level is not None and r <= trade.stop_loss_level:
            return "stop_loss"

        # --- stop win ---
        if sw.type is StopWinType.TRAILING:
            if peak >= abs(sw.value) and peak - r >= abs(sw.value):
                return "stop_win_trailing"
        elif trade.stop_win_level is not None and r >= trade.stop_win_level:
            return "stop_win"

        return None

    # ---- convenience ----

    @property
    def n_open_long(self) -> int:
        return sum(1 for t in self.open_trades if t.side is Side.LONG)

    @property
    def n_open_short(self) -> int:
        return sum(1 for t in self.open_trades if t.side is Side.SHORT)

    @property
    def virtual_capital(self) -> float:
        return self.capital + sum(
            t.size * (1.0 + t.cumulative_return) for t in self.open_trades
        )
