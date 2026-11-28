"""Portfolio long/short PnL and stops."""
from __future__ import annotations

from financial_sentiment.strategy.portfolio import Portfolio
from financial_sentiment.strategy.trade import Side


def test_long_profit_and_stop_win():
    p = Portfolio(initial_capital=100, trade_size=20, stop_loss=-0.05, stop_win=0.10)
    trade = p.open_trade(Side.LONG, price=100.0, date="2024-01-01")
    assert trade is not None
    assert p.capital == 80.0
    p.mark_to_market(110.0)  # +10%
    closed = p.close_stops(110.0, "2024-01-02")
    assert len(closed) == 1
    assert closed[0].exit_reason == "stop_win"
    assert abs(p.capital - 102.0) < 1e-9  # 80 + 20 * 1.10


def test_short_profit():
    p = Portfolio(initial_capital=100, trade_size=20, stop_loss=-0.5, stop_win=0.5)
    p.open_trade(Side.SHORT, price=100.0, date="2024-01-01")
    p.mark_to_market(90.0)  # +10% for short
    assert abs(p.open_trades[0].cumulative_return - 0.10) < 1e-9
