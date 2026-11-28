"""Daily mean sentiment keeps legitimate zero scores."""
from __future__ import annotations

from financial_sentiment.analysis import daily_mean_sentiment
from financial_sentiment.domain import NewsItem


def test_zero_score_is_kept():
    items = [
        NewsItem(symbol="AAPL", date="2024-01-01", headline="h1", finbert_score=0.0),
        NewsItem(symbol="AAPL", date="2024-01-01", headline="h2", finbert_score=0.4),
        NewsItem(symbol="AAPL", date="2024-01-02", headline="h3", finbert_score=None),
    ]
    means = daily_mean_sentiment(items)
    assert abs(means[("AAPL", "2024-01-01")] - 0.2) < 1e-9
    assert ("AAPL", "2024-01-02") not in means
