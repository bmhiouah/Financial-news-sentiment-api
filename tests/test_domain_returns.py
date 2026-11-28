"""Forward-return helpers must not invent look-ahead values."""
from __future__ import annotations

from financial_sentiment.domain import PriceBar, add_forward_returns


def test_add_forward_returns_uses_future_closes():
    bars = [
        PriceBar(symbol="AAPL", date="2024-01-01", close=100.0),
        PriceBar(symbol="AAPL", date="2024-01-02", close=110.0),
        PriceBar(symbol="AAPL", date="2024-01-08", close=120.0),
        PriceBar(symbol="AAPL", date="2024-02-01", close=130.0),
    ]
    out = add_forward_returns(bars)
    assert abs(out[0].daily_return - 0.10) < 1e-9   # 01-02
    assert abs(out[0].weekly_return - 0.20) < 1e-9  # 01-08
    assert abs(out[0].monthly_return - 0.30) < 1e-9  # 02-01
    # Tail has no future → NULL
    assert out[-1].daily_return is None
    assert out[-1].weekly_return is None
    assert out[-1].monthly_return is None
