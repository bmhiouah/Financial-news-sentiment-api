"""Stop-loss / stop-win variants used by the portfolio and optimizer.

Stop loss types
  * ``fixed``     — exit when return ≤ −value  (value stored negative or as magnitude)
  * ``atr``       — exit when return ≤ −(atr_mult × ATR / entry)
  * ``trailing``  — exit when return falls ``value`` below its peak since entry

Stop win types
  * ``fixed``       — exit when return ≥ value
  * ``risk_reward`` — take-profit at ``value × |effective stop-loss|``
  * ``trailing``    — same peak-trail logic as stop-loss trailing (locks gains)
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Sequence

import pandas as pd


class StopLossType(str, Enum):
    FIXED = "fixed"
    ATR = "atr"
    TRAILING = "trailing"


class StopWinType(str, Enum):
    FIXED = "fixed"
    RISK_REWARD = "risk_reward"
    TRAILING = "trailing"


@dataclass(frozen=True)
class StopLossSpec:
    type: StopLossType
    value: float

    def label(self) -> str:
        if self.type is StopLossType.FIXED:
            return f"fixed:{self.value:g}"
        if self.type is StopLossType.ATR:
            return f"atr×{self.value:g}"
        return f"trail:{self.value:g}"


@dataclass(frozen=True)
class StopWinSpec:
    type: StopWinType
    value: float

    def label(self) -> str:
        if self.type is StopWinType.FIXED:
            return f"fixed:{self.value:g}"
        if self.type is StopWinType.RISK_REWARD:
            return f"rr:{self.value:g}"
        return f"trail:{self.value:g}"


# Modest expansion over the old 3×3 fixed grid: a few more fixed levels plus
# one/two settings for each alternative type. 7 × 7 stop pairs × 3 × 3
# thresholds = 441 coarse trials (was 81).
DEFAULT_STOP_LOSS_SPECS: tuple[StopLossSpec, ...] = (
    StopLossSpec(StopLossType.FIXED, -0.12),
    StopLossSpec(StopLossType.FIXED, -0.08),
    StopLossSpec(StopLossType.FIXED, -0.05),
    StopLossSpec(StopLossType.FIXED, -0.03),
    StopLossSpec(StopLossType.ATR, 2.0),
    StopLossSpec(StopLossType.ATR, 3.0),
    StopLossSpec(StopLossType.TRAILING, 0.05),
)

DEFAULT_STOP_WIN_SPECS: tuple[StopWinSpec, ...] = (
    StopWinSpec(StopWinType.FIXED, 0.08),
    StopWinSpec(StopWinType.FIXED, 0.12),
    StopWinSpec(StopWinType.FIXED, 0.20),
    StopWinSpec(StopWinType.RISK_REWARD, 1.5),
    StopWinSpec(StopWinType.RISK_REWARD, 2.0),
    StopWinSpec(StopWinType.RISK_REWARD, 3.0),
    StopWinSpec(StopWinType.TRAILING, 0.08),
)

ATR_PERIOD = 14


def true_range(high: float, low: float, prev_close: float) -> float:
    return max(high - low, abs(high - prev_close), abs(low - prev_close))


def atr_at(df: pd.DataFrame, index: int, period: int = ATR_PERIOD) -> Optional[float]:
    """Average true range ending at ``index`` (inclusive). None if not enough bars."""
    if index < 1:
        return None
    start = max(1, index - period + 1)
    total = 0.0
    count = 0
    for i in range(start, index + 1):
        high = float(df.iloc[i]["high"] if pd.notna(df.iloc[i]["high"]) else df.iloc[i]["close"])
        low = float(df.iloc[i]["low"] if pd.notna(df.iloc[i]["low"]) else df.iloc[i]["close"])
        prev_close = float(df.iloc[i - 1]["close"])
        total += true_range(high, low, prev_close)
        count += 1
    if count == 0:
        return None
    return total / count


def parse_stop_loss(type_name: Optional[str], value: float) -> StopLossSpec:
    kind = StopLossType((type_name or "fixed").lower())
    if kind is StopLossType.FIXED and value > 0:
        value = -value
    return StopLossSpec(kind, float(value))


def parse_stop_win(type_name: Optional[str], value: float) -> StopWinSpec:
    return StopWinSpec(StopWinType((type_name or "fixed").lower()), float(value))


def specs_from_legacy_grid(grid: dict) -> tuple[list[StopLossSpec], list[StopWinSpec]]:
    """Accept the old ``{stop_loss: [...], stop_win: [...]}`` override shape."""
    sl = [parse_stop_loss("fixed", v) for v in grid.get("stop_loss", [])]
    sw = [parse_stop_win("fixed", v) for v in grid.get("stop_win", [])]
    return sl, sw
