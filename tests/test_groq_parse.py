"""Groq detailed scores must keep the model probability triple."""
from __future__ import annotations

from financial_sentiment.sentiment.groq import GroqSentimentScorer


def test_parse_keeps_distribution(monkeypatch):
    scorer = GroqSentimentScorer.__new__(GroqSentimentScorer)
    scorer.pos_threshold = 0.2
    scorer.neg_threshold = -0.2

    result, probs = scorer._parse({
        "positive": 0.5,
        "negative": 0.3,
        "neutral": 0.2,
        "label": "positive",
    })
    assert abs(probs["positive"] - 0.5) < 1e-9
    assert abs(probs["negative"] - 0.3) < 1e-9
    assert abs(probs["neutral"] - 0.2) < 1e-9
    assert abs(result.score - 0.2) < 1e-9
