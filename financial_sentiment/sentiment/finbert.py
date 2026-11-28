"""FinBERT sentiment scorer (ProsusAI/finbert)."""
from __future__ import annotations

import logging
from typing import List, Optional, Sequence

from ..config import SETTINGS
from ..domain import NEUTRAL, POSITIVE, NEGATIVE, SentimentResult
from .base import SentimentScorer

logger = logging.getLogger(__name__)

# Batch size for a single forward pass. Keeps GPU/CPU utilisation high without
# blowing up peak memory on long backfills.
DEFAULT_BATCH_SIZE = 32


class FinBERTScorer(SentimentScorer):
    """Lazy-loaded FinBERT pipeline, returns score in [-1, +1].

    The continuous score is ``P(positive) - P(negative)`` over FinBERT's full
    three-class softmax. Calling the transformers pipeline without ``top_k=None``
    only returns the argmax label, which makes that difference collapse to the
    top-class probability (or zero) — so we always request every class.
    """

    name = "finbert"

    def __init__(self, model_name: Optional[str] = None,
                 pos_threshold: Optional[float] = None,
                 neg_threshold: Optional[float] = None,
                 batch_size: int = DEFAULT_BATCH_SIZE) -> None:
        self.model_name = model_name or SETTINGS.finbert_model
        self.pos_threshold = (
            pos_threshold if pos_threshold is not None else SETTINGS.positive_threshold
        )
        self.neg_threshold = (
            neg_threshold if neg_threshold is not None else SETTINGS.negative_threshold
        )
        self.batch_size = max(1, batch_size)
        self._pipeline = None

    def _load(self):
        if self._pipeline is None:
            from transformers import pipeline  # local import keeps startup fast
            self._pipeline = pipeline(
                "sentiment-analysis",
                model=self.model_name,
                truncation=True,
                max_length=512,
            )
        return self._pipeline

    def score(self, text: str) -> SentimentResult:
        """Score one headline. Empty input is neutral; failures raise."""
        if not text:
            return SentimentResult(0.0, NEUTRAL, 0.0)
        return self.score_many([text])[0]

    def score_many(self, texts: Sequence[str]) -> List[SentimentResult]:
        """Score a batch of headlines, preserving input order.

        Empty strings become neutral without hitting the model. Any inference
        failure is logged and re-raised so callers can leave ``finbert_score``
        NULL instead of silently writing a fake neutral 0.0.
        """
        if not texts:
            return []

        results: List[Optional[SentimentResult]] = [None] * len(texts)
        pending_idx: List[int] = []
        pending_text: List[str] = []
        for i, text in enumerate(texts):
            if not text:
                results[i] = SentimentResult(0.0, NEUTRAL, 0.0)
            else:
                pending_idx.append(i)
                pending_text.append(text[:512])

        if pending_text:
            pipe = self._load()
            try:
                for start in range(0, len(pending_text), self.batch_size):
                    chunk = pending_text[start:start + self.batch_size]
                    # top_k=None -> full {positive, negative, neutral} distribution.
                    raw_batch = pipe(chunk, top_k=None, batch_size=len(chunk))
                    for offset, raw in enumerate(raw_batch):
                        results[pending_idx[start + offset]] = self._from_distribution(raw)
            except Exception:
                logger.exception("FinBERT inference failed on a batch of %d headline(s)",
                                 len(pending_text))
                raise

        return [r if r is not None else SentimentResult(0.0, NEUTRAL, 0.0)
                for r in results]

    def _from_distribution(self, raw) -> SentimentResult:
        """Map a list of {label, score} dicts to a SentimentResult."""
        # Call-site top_k=None returns a flat list of class dicts for one input.
        # Defensive unwrap if a nested list ever shows up.
        if raw and isinstance(raw, list) and isinstance(raw[0], list):
            raw = raw[0]
        probs = {}
        for entry in raw or []:
            label = str(entry.get("label", "")).lower()
            probs[label] = float(entry.get("score", 0.0))
        pos = probs.get(POSITIVE, 0.0)
        neg = probs.get(NEGATIVE, 0.0)
        continuous = pos - neg
        label = (
            POSITIVE if continuous > self.pos_threshold
            else NEGATIVE if continuous < self.neg_threshold
            else NEUTRAL
        )
        return SentimentResult(continuous, label, abs(continuous))
