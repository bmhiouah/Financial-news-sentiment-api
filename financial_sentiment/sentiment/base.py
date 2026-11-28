"""Abstract base class for sentiment scorers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Sequence

from ..domain import SentimentResult


class SentimentScorer(ABC):
    """Returns a `SentimentResult` for a piece of text.

    Implementations may override `score_many` for batched inference. The default
    falls back to calling `score` once per item.
    """

    name: str = "abstract"

    @abstractmethod
    def score(self, text: str) -> SentimentResult:
        ...

    def score_many(self, texts: Sequence[str]) -> List[SentimentResult]:
        """Score a batch; default loops `score` so every scorer is batch-safe."""
        return [self.score(text) for text in texts]
