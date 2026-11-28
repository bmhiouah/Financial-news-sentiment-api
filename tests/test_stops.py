"""Stop variants: fixed, ATR, trailing, risk-reward."""
from __future__ import annotations

import pandas as pd

from financial_sentiment.strategy.portfolio import Portfolio
from financial_sentiment.strategy.stops import (
    DEFAULT_STOP_LOSS_SPECS,
    DEFAULT_STOP_WIN_SPECS,
    StopLossSpec,
    StopLossType,
    StopWinSpec,
    StopWinType,
)
from financial_sentiment.strategy.trade import Side


def test_default_grid_is_modest():
    # 7 × 7 stop pairs — expanded vs the old 3 × 3, not combinatorial explosion.
    assert len(DEFAULT_STOP_LOSS_SPECS) == 7
    assert len(DEFAULT_STOP_WIN_SPECS) == 7
    assert {s.type for s in DEFAULT_STOP_LOSS_SPECS} == {
        StopLossType.FIXED, StopLossType.ATR, StopLossType.TRAILING,
    }
    assert {s.type for s in DEFAULT_STOP_WIN_SPECS} == {
        StopWinType.FIXED, StopWinType.RISK_REWARD, StopWinType.TRAILING,
    }


def test_fixed_stop_win_still_works():
    p = Portfolio(initial_capital=100, trade_size=20, stop_loss=-0.05, stop_win=0.10)
    p.open_trade(Side.LONG, price=100.0, date="2024-01-01")
    p.mark_to_market(110.0)
    closed = p.close_stops(110.0, "2024-01-02")
    assert len(closed) == 1
    assert closed[0].exit_reason == "stop_win"


def test_risk_reward_stop_win():
    p = Portfolio(
        initial_capital=100, trade_size=20,
        stop_loss_spec=StopLossSpec(StopLossType.FIXED, -0.05),
        stop_win_spec=StopWinSpec(StopWinType.RISK_REWARD, 2.0),
    )
    trade = p.open_trade(Side.LONG, price=100.0, date="2024-01-01")
    assert trade is not None
    assert abs(trade.stop_loss_level + 0.05) < 1e-9
    assert abs(trade.stop_win_level - 0.10) < 1e-9  # 2 × 0.05
    p.mark_to_market(110.0)
    closed = p.close_stops(110.0, "2024-01-02")
    assert len(closed) == 1
    assert closed[0].exit_reason == "stop_win"


def test_trailing_stop_loss():
    p = Portfolio(
        initial_capital=100, trade_size=20,
        stop_loss_spec=StopLossSpec(StopLossType.TRAILING, 0.05),
        stop_win_spec=StopWinSpec(StopWinType.FIXED, 1.0),  # effectively off
    )
    p.open_trade(Side.LONG, price=100.0, date="2024-01-01")
    p.mark_to_market(110.0)  # peak +10%
    assert p.close_stops(110.0, "2024-01-02") == []
    p.mark_to_market(104.0)  # gave back 6% from peak → trail 5% fires
    closed = p.close_stops(104.0, "2024-01-03")
    assert len(closed) == 1
    assert closed[0].exit_reason == "stop_loss_trailing"


def test_atr_stop_uses_bars():
    df = pd.DataFrame({
        "high": [102, 103, 104, 105, 106],
        "low": [98, 99, 100, 101, 102],
        "close": [100, 101, 102, 103, 104],
    })
    p = Portfolio(
        initial_capital=100, trade_size=20,
        stop_loss_spec=StopLossSpec(StopLossType.ATR, 2.0),
        stop_win_spec=StopWinSpec(StopWinType.FIXED, 0.50),
    )
    trade = p.open_trade(Side.LONG, price=104.0, date="2024-01-05", df=df, bar_index=4)
    assert trade is not None
    assert trade.stop_loss_level is not None
    assert trade.stop_loss_level < 0
