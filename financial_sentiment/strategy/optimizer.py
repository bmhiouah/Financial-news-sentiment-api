"""Strategy parameter optimizer.

Brute-force cross product of fixed-% stop-loss × stop-win × buy × sell
thresholds, then an optional local refine around the top-K seeds.

Objective: total P&L (final_capital − initial_capital) on the training window.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from itertools import product
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

from .backtester import Backtester, InsufficientSignalsError, MIN_SIGNALS
from .data import DataLoader
from .portfolio import Portfolio
from .strategy import SentimentThresholdStrategy

logger = logging.getLogger(__name__)

PARAM_NAMES = ("stop_loss", "stop_win", "buy_threshold", "sell_threshold")

# Fixed-% stops only (no ATR / trailing / risk-reward in the search).
# Hard cap: |stop_loss| and stop_win never exceed 10%.
# Spacing rule (not a true log scale): wider gaps at larger magnitudes,
# finer gaps as the stop gets smaller (1 pp from 10→2, then sub-2% finer).
#
# Thresholds are on *daily mean* FinBERT scores (many headlines average toward
# 0), not raw single-headline scores in [-1, 1]. Typical |mean| is ~0.02–0.12;
# cuts like 0.25+ almost never fire on a 30-day train window.
DEFAULT_COARSE_GRID: Dict[str, List[float]] = {
    "stop_loss": [
        -0.10, -0.09, -0.08, -0.07, -0.06, -0.05, -0.04, -0.03, -0.02,
        -0.015, -0.01,
    ],
    "stop_win": [
         0.10,  0.09,  0.08,  0.07,  0.06,  0.05,  0.04,  0.03,  0.02,
         0.015,  0.01,
    ],
    "buy_threshold":  [ 0.02,  0.04,  0.06,  0.08,  0.12],
    "sell_threshold": [-0.02, -0.04, -0.06, -0.08, -0.12],
}
# Coarse trial count: 11 × 11 × 5 × 5 = 3_025


@dataclass
class TrialResult:
    """Outcome of one (params -> backtest) evaluation."""

    stop_loss: float
    stop_win: float
    buy_threshold: float
    sell_threshold: float
    pnl: float
    final_capital: float
    n_signals: int
    n_trades: int
    # Kept for API / UI compatibility (optimizer is fixed-% only).
    stop_loss_type: str = "fixed"
    stop_win_type: str = "fixed"
    stop_loss_label: str = ""
    stop_win_label: str = ""

    def __post_init__(self) -> None:
        if not self.stop_loss_label:
            self.stop_loss_label = f"{self.stop_loss:g}"
        if not self.stop_win_label:
            self.stop_win_label = f"{self.stop_win:g}"

    @property
    def params(self) -> Dict[str, float]:
        return {name: getattr(self, name) for name in PARAM_NAMES}


@dataclass
class OptimizationResult:
    symbol: str
    start: str
    end: str
    best: TrialResult
    all_trials: List[TrialResult]


class StrategyOptimizer:
    """Fixed-% stop × threshold grid search with optional refine."""

    def __init__(
        self,
        coarse_grid: Optional[Dict[str, List[float]]] = None,
        refine_factor: float = 0.5,
        refine_step_count: int = 2,
        top_k: int = 3,
        min_signals: int = MIN_SIGNALS,
        initial_capital: float = 100.0,
        trade_size: float = 20.0,
        loader: Optional[DataLoader] = None,
    ) -> None:
        self.coarse_grid = {
            name: list(values)
            for name, values in (coarse_grid or DEFAULT_COARSE_GRID).items()
        }
        for name in PARAM_NAMES:
            if name not in self.coarse_grid:
                raise ValueError(f"coarse_grid missing required key: {name!r}")
        if not 0 < refine_factor < 1:
            raise ValueError("refine_factor must be in (0, 1)")
        self.refine_factor = refine_factor
        self.refine_step_count = refine_step_count
        self.top_k = top_k
        self.min_signals = min_signals
        self.initial_capital = initial_capital
        self.trade_size = trade_size
        self.loader = loader or DataLoader()

    def optimize(self, symbol: str, start: datetime, end: datetime) -> OptimizationResult:
        df = self._windowed_frame(symbol, start, end)
        # Precompute signal counts per (buy, sell) — independent of stops.
        signal_counts = self._signal_counts(df)

        coarse_trials = self._grid_search(symbol, df, self.coarse_grid, signal_counts)
        if not coarse_trials:
            max_signals = max(signal_counts.values()) if signal_counts else 0
            score_min = float(df["sentiment_score"].min()) if len(df) else float("nan")
            score_max = float(df["sentiment_score"].max()) if len(df) else float("nan")
            raise RuntimeError(
                f"No valid trial found on the coarse grid for {symbol!r} "
                f"in [{start.date()} -> {end.date()}] "
                f"({len(df)} bars, daily sentiment in [{score_min:.3f}, {score_max:.3f}], "
                f"best threshold pair fires {max_signals} day(s), "
                f"need ≥ {self.min_signals}). "
                "Loosen min_signals or use buy/sell thresholds closer to 0."
            )

        coarse_trials.sort(key=lambda t: t.pnl, reverse=True)
        all_trials = list(coarse_trials)
        for seed in coarse_trials[: self.top_k]:
            refined = self._refined_grid(seed, self.coarse_grid)
            signal_counts.update(self._signal_counts(df, refined))
            all_trials.extend(
                self._grid_search(symbol, df, refined, signal_counts)
            )

        all_trials.sort(key=lambda t: t.pnl, reverse=True)
        seen: set[Tuple[float, float, float, float]] = set()
        unique: List[TrialResult] = []
        for trial in all_trials:
            key = (
                trial.stop_loss, trial.stop_win,
                trial.buy_threshold, trial.sell_threshold,
            )
            if key in seen:
                continue
            seen.add(key)
            unique.append(trial)

        return OptimizationResult(
            symbol=symbol,
            start=start.strftime("%Y-%m-%d"),
            end=end.strftime("%Y-%m-%d"),
            best=unique[0],
            all_trials=unique,
        )

    # ---- internals ----

    def _windowed_frame(self, symbol: str, start: datetime, end: datetime) -> pd.DataFrame:
        df = self.loader.load(symbol)
        start_ts = pd.Timestamp(start.date())
        end_ts = pd.Timestamp(end.date())
        dates = pd.to_datetime(df["date"])
        windowed = df.loc[(dates >= start_ts) & (dates <= end_ts)].reset_index(drop=True)
        if windowed.empty:
            raise RuntimeError(
                f"No price/sentiment rows for {symbol!r} in "
                f"[{start.date()} -> {end.date()}]."
            )
        return windowed

    def _signal_counts(
        self,
        df: pd.DataFrame,
        grid: Optional[Dict[str, List[float]]] = None,
    ) -> Dict[Tuple[float, float], int]:
        grid = grid or self.coarse_grid
        scores = df["sentiment_score"]
        out: Dict[Tuple[float, float], int] = {}
        for buy, sell in product(grid["buy_threshold"], grid["sell_threshold"]):
            key = (buy, sell)
            if key in out:
                continue
            n = int(((scores >= buy) | (scores <= sell)).sum())
            out[key] = n
        return out

    def _grid_search(
        self,
        symbol: str,
        df: pd.DataFrame,
        grid: Dict[str, List[float]],
        signal_counts: Dict[Tuple[float, float], int],
    ) -> List[TrialResult]:
        trials: List[TrialResult] = []
        for combo in product(*(grid[name] for name in PARAM_NAMES)):
            params = dict(zip(PARAM_NAMES, combo))
            n_signals = signal_counts.get(
                (params["buy_threshold"], params["sell_threshold"])
            )
            if n_signals is None:
                n_signals = int(
                    (
                        (df["sentiment_score"] >= params["buy_threshold"])
                        | (df["sentiment_score"] <= params["sell_threshold"])
                    ).sum()
                )
            if n_signals < self.min_signals:
                continue
            trial = self._evaluate(symbol, df, params, n_signals)
            if trial is not None:
                trials.append(trial)
        return trials

    def _evaluate(
        self,
        symbol: str,
        df: pd.DataFrame,
        params: Dict[str, float],
        n_signals: int,
    ) -> Optional[TrialResult]:
        portfolio = Portfolio(
            initial_capital=self.initial_capital,
            trade_size=self.trade_size,
            stop_loss=params["stop_loss"],
            stop_win=params["stop_win"],
        )
        strategy = SentimentThresholdStrategy(
            buy_threshold=params["buy_threshold"],
            sell_threshold=params["sell_threshold"],
        )
        # Skip validate()'s second signal count — we already filtered.
        backtester = Backtester(
            portfolio, strategy, loader=self.loader, min_signals=0,
        )
        try:
            # Do not copy ``df``: Backtester.run only reads rows and writes a
            # fresh frame at the end.
            backtester.run(symbol, df=df)
        except InsufficientSignalsError:
            return None
        except Exception:
            logger.exception(
                "Optimizer trial failed for %s params=%s", symbol, params
            )
            raise
        return TrialResult(
            pnl=portfolio.capital - self.initial_capital,
            final_capital=portfolio.capital,
            n_signals=n_signals,
            n_trades=len(portfolio.closed_trades),
            **params,
        )

    def _refined_grid(
        self, seed: TrialResult, coarse: Dict[str, List[float]]
    ) -> Dict[str, List[float]]:
        refined: Dict[str, List[float]] = {}
        steps = {
            "stop_loss": 0.015,
            "stop_win": 0.02,
            "buy_threshold": 0.05,
            "sell_threshold": 0.05,
        }
        for name in PARAM_NAMES:
            values = coarse[name]
            fine_step = (
                abs(values[1] - values[0]) * self.refine_factor
                if len(values) >= 2
                else steps[name]
            )
            fine_step = fine_step or steps[name]
            center = getattr(seed, name)
            offsets = [
                i * fine_step
                for i in range(-self.refine_step_count, self.refine_step_count + 1)
            ]
            pts = {round(center + o, 6) for o in offsets}
            if name in ("stop_loss", "sell_threshold"):
                pts = {-abs(v) for v in pts if abs(v) > 0}
            elif name in ("stop_win", "buy_threshold"):
                pts = {abs(v) for v in pts if abs(v) > 0}
            # Hard caps: stops ≤ 10% abs; buy/sell inside score range.
            if name == "stop_loss":
                pts = {v for v in pts if -0.10 <= v < 0}
            elif name == "stop_win":
                pts = {v for v in pts if 0 < v <= 0.10}
            elif name == "buy_threshold":
                pts = {v for v in pts if 0 < v <= 1.0}
            elif name == "sell_threshold":
                pts = {v for v in pts if -1.0 <= v < 0}
            refined[name] = sorted(pts)
        return refined
