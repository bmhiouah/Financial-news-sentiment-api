"""Optimizer must evaluate trials only on the requested date window."""
from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock

import pandas as pd

from financial_sentiment.strategy.optimizer import StrategyOptimizer
from financial_sentiment.strategy.portfolio import Portfolio
from financial_sentiment.strategy.trade import Side, Trade


def _frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=20, freq="D")
    # Strong positive sentiment early, neutral later — so a window slice matters.
    scores = [0.5] * 10 + [0.0] * 10
    return pd.DataFrame({
        "date": dates,
        "open": 100.0,
        "high": 100.0,
        "low": 100.0,
        "close": [100.0 + i for i in range(20)],
        "volume": 1_000,
        "sentiment_score": scores,
    })


def test_windowed_frame_slices_dates():
    loader = MagicMock()
    loader.load.return_value = _frame()
    opt = StrategyOptimizer(
        loader=loader,
        coarse_grid={
            "stop_loss": [-0.05],
            "stop_win": [0.10],
            "buy_threshold": [0.2],
            "sell_threshold": [-0.2],
        },
        top_k=1,
        min_signals=1,
    )
    window = opt._windowed_frame(
        "AAPL",
        datetime(2024, 1, 1),
        datetime(2024, 1, 5),
    )
    assert len(window) == 5
    assert window["date"].min() >= pd.Timestamp("2024-01-01")
    assert window["date"].max() <= pd.Timestamp("2024-01-05")


def test_optimize_passes_sliced_frame_to_trials():
    loader = MagicMock()
    loader.load.return_value = _frame()
    opt = StrategyOptimizer(
        loader=loader,
        coarse_grid={
            "stop_loss": [-1.0],
            "stop_win": [1.0],
            "buy_threshold": [0.2],
            "sell_threshold": [-0.2],
        },
        top_k=1,
        min_signals=1,
        initial_capital=100.0,
        trade_size=20.0,
    )
    result = opt.optimize("AAPL", datetime(2024, 1, 1), datetime(2024, 1, 10))
    assert result.start == "2024-01-01"
    assert result.end == "2024-01-10"
    assert result.best.n_signals >= 1
    # Early window has positive sentiment every day → signals fire; capital moves.
    assert result.best.final_capital != 100.0 or result.best.n_trades >= 1
