# CLI

After `pip install -e .` (or inside the container) the CLI is installed as
`financial-sentiment` with subcommands. From a plain source checkout the
`scripts/` launchers call the same command modules via `scripts/_bootstrap.py`.

```bash
# pipeline run
financial-sentiment run --symbols AAPL GOOGL --start-date 2026-07-01 --end-date 2026-08-28 --analyze
financial-sentiment run --symbols AAPL --start-date 2026-07-01 --end-date 2026-08-28 --analyze --source openbb
financial-sentiment run --symbols AAPL --start-date 2026-07-01 --end-date 2026-08-28 --analyze \
    --source finnhub --finnhub-sources CNBC Reuters

# legacy flat flags (still accepted)
financial-sentiment --symbols AAPL --start-date 2026-07-01 --end-date 2026-08-28 --analyze
python scripts/main.py --symbols AAPL --start-date 2026-07-01 --end-date 2026-08-28 --analyze

# other ops
financial-sentiment serve
financial-sentiment pg start
financial-sentiment score-llm --limit 500
financial-sentiment recompute-returns AAPL MSFT
financial-sentiment backfill-equities --exchanges XNAS
```

| Subcommand | Meaning |
|---|---|
| `run` | fetch news/prices; `--analyze` runs FinBERT |
| `serve` | start the FastAPI UI/API |
| `pg` | manage the bundled local PostgreSQL |
| `score-llm` | Groq LLM sentiment backfill |
| `recompute-returns` | rebuild forward returns from stored closes |
| `backfill-equities` | populate the equities universe |

### `run` flags

| Flag | Meaning |
|---|---|
| `--symbols` | tickers to fetch |
| `--start-date` / `--end-date` | `YYYY-MM-DD` window |
| `--analyze` | run FinBERT on the fetched headlines |
| `--source` | `openbb`, `finnhub` or `both` (default) |
| `--finnhub-sources` | restrict Finnhub to these publishers (default: all) |
| `--force-refresh` | re-fetch prices even when the window is already covered |

## Coverage guards

Before every API call the pipeline checks what is already stored:

- **prices** are skipped when the stored range covers the requested window
  (`--force-refresh` overrides this).
- **news** is always re-fetched (no provider guarantees it returned everything)
  but de-duplicated by URL (or date\|headline when URL is empty) *before*
  scoring, so a repeat run costs API calls and no FinBERT work.

Finnhub also paginates backwards automatically: its free tier caps a response at
~250 items, so the provider walks the end date backwards until a short page
shows the window is drained.

## Programmatic use

```python
from datetime import datetime
from financial_sentiment import Pipeline

results = Pipeline.default().run(
    symbols=["AAPL", "MSFT"],
    start=datetime(2026, 7, 1),
    end=datetime(2026, 8, 28),
    analyze=True,
)
```
