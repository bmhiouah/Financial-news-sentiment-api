# Backtesting

Backtesting is a separate import so the package root stays light. The strategy
package lives in `financial_sentiment/strategy/` and powers the `/backtest/*`
endpoints described in [API & web UI](api.md).

```python
from financial_sentiment.strategy import (
    Backtester, Portfolio, SentimentThresholdStrategy, StrategyComparator,
)

portfolio = Portfolio(initial_capital=100, trade_size=20,
                      stop_loss=-0.05, stop_win=0.10)
strategy = SentimentThresholdStrategy(buy_threshold=0.2, sell_threshold=-0.2)
df = Backtester(portfolio, strategy).run(symbol="AAPL")
# df = date, open, high, low, close, volume, sentiment_score
#      + capital, virtual_capital, open_long, open_short
```

- `capital` is available cash; `virtual_capital` adds the liquidation value of
  open positions. All positions are closed on the final bar, so the two agree.
- A strategy must produce **>= 5 signals**; otherwise `run()` raises
  `InsufficientSignalsError` before trading.
- `StrategyComparator` loads the series once and passes the same DataFrame to
  both the sentiment strategy and a buy & hold benchmark, so the comparison
  cannot diverge on data or assumptions.
- `StrategyOptimizer` searches a fixed-% stop-loss × stop-win × buy × sell
  threshold cross product on total P&L, then optionally refines around the
  top-K seeds. Stops are capped at 10% abs, with finer spacing at smaller
  magnitudes (1 pp from 10%→2%, then 1.5%, then 1% — floor at 1%). Buy/sell
  thresholds target *daily mean* FinBERT scores (≈0.02–0.12), not raw
  headline scores. Default coarse grid: 11 SL × 11 SW × 5 buy × 5 sell =
  **3 025** trials. The UI heatmap shows P&L over (SL, SW) only for the
  winning buy/sell pair; the table lists the top 10 trials. The series is
  loaded once and sliced to `[start, end]` before any trial runs.

## Strategy modules

| Module | Role |
|---|---|
| `data.py` | loads the (price, sentiment) series for one symbol |
| `trade.py` | `Trade`, `Side` |
| `portfolio.py` | capital, stop-loss / stop-win |
| `strategy.py` | threshold and buy-and-hold strategies |
| `backtester.py` | the tick loop |
| `metrics.py` | total return, CAGR, max drawdown, Sharpe |
| `comparison.py` | sentiment strategy vs benchmark |
| `optimizer.py` | coarse-then-refine parameter search |

Endpoints: `POST /backtest/run`, `POST /backtest/compare` and
`POST /backtest/optimize`.
