"""FastAPI dependency injection."""
from __future__ import annotations

from functools import lru_cache

from ..pipeline import Pipeline
from ..repository import Repository
from ..sentiment import FinBERTScorer


@lru_cache(maxsize=1)
def get_repository() -> Repository:
    """Process-wide Repository, with the schema ensured on first use."""
    repo = Repository()
    repo.init()
    return repo


@lru_cache(maxsize=1)
def get_scorer() -> FinBERTScorer:
    """Process-wide FinBERT scorer so the model is loaded once per process."""
    return FinBERTScorer()


def get_pipeline() -> Pipeline:
    """Pipeline built on the shared repository and FinBERT scorer."""
    return Pipeline.default(repository=get_repository(), scorer=get_scorer())
