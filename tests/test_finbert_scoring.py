"""FinBERT must use the full three-class distribution, not the top label alone."""
from __future__ import annotations

from financial_sentiment.sentiment.finbert import FinBERTScorer


class _FakePipe:
    def __call__(self, texts, top_k=None, batch_size=None):
        assert top_k is None, "FinBERT must request the full distribution"
        single = [
            {"label": "positive", "score": 0.70},
            {"label": "negative", "score": 0.20},
            {"label": "neutral", "score": 0.10},
        ]
        if isinstance(texts, str):
            return single
        return [single for _ in texts]


def test_score_uses_pos_minus_neg():
    scorer = FinBERTScorer(pos_threshold=0.2, neg_threshold=-0.2)
    scorer._pipeline = _FakePipe()
    result = scorer.score("Earnings beat expectations")
    assert abs(result.score - 0.50) < 1e-9  # 0.70 - 0.20
    assert result.label == "positive"
    assert abs(result.confidence - 0.50) < 1e-9


def test_score_many_preserves_order_and_batches():
    scorer = FinBERTScorer(pos_threshold=0.2, neg_threshold=-0.2, batch_size=2)
    scorer._pipeline = _FakePipe()
    results = scorer.score_many(["a", "", "c"])
    assert len(results) == 3
    assert abs(results[0].score - 0.5) < 1e-9
    assert results[1].score == 0.0 and results[1].label == "neutral"
    assert abs(results[2].score - 0.5) < 1e-9
