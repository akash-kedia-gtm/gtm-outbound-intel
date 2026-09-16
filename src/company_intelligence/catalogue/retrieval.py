"""Deterministic filtering and swappable ranking for candidate X capabilities."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Protocol, Sequence, Set

from ..schemas import CatalogueCapability


@dataclass
class HardFilters:
    """Non-negotiable constraints applied before relevance ranking."""

    entity_type: str
    capability_types: Sequence[str] = field(default_factory=tuple)
    max_estimated_cost: Optional[float] = None
    available_inputs: Sequence[str] = field(default_factory=tuple)


class SimilarityScorer(Protocol):
    def score(self, query: str, capability: CatalogueCapability) -> float:
        """Return a relative relevance score for already-valid candidates."""


class TokenOverlapScorer:
    """Dependency-free fallback; replace with embeddings without changing retrieval rules."""

    def score(self, query: str, capability: CatalogueCapability) -> float:
        query_terms = _terms(query)
        searchable_text = " ".join([
            capability.canonical_name, capability.provider, capability.capability_type,
            capability.capability_summary, capability.explanation or "",
            " ".join(capability.evidence_capabilities),
        ])
        candidate_terms = _terms(searchable_text)
        return len(query_terms & candidate_terms) / max(len(query_terms), 1)


class CatalogueRetriever:
    """Return a small candidate set; this class never claims final business relevance."""

    def __init__(self, capabilities: Iterable[CatalogueCapability], scorer: Optional[SimilarityScorer] = None) -> None:
        self.capabilities = list(capabilities)
        self.scorer = scorer or TokenOverlapScorer()

    def retrieve(self, query: str, filters: HardFilters, limit: int = 20) -> List[CatalogueCapability]:
        if limit <= 0:
            raise ValueError("limit must be positive")
        candidates = [item for item in self.capabilities if self._matches_hard_filters(item, filters)]
        ranked = sorted(candidates, key=lambda item: (-self.scorer.score(query, item), item.x_id))
        return ranked[:limit]

    @staticmethod
    def _matches_hard_filters(capability: CatalogueCapability, filters: HardFilters) -> bool:
        if capability.applies_to.lower() != filters.entity_type.lower():
            return False
        if filters.capability_types and capability.capability_type not in filters.capability_types:
            return False
        if filters.available_inputs:
            available = {value.casefold() for value in filters.available_inputs}
            required = {value.casefold() for value in capability.input_requirements}
            if not required.issubset(available):
                return False
        return not (filters.max_estimated_cost is not None and
                    capability.estimated_cost is not None and
                    capability.estimated_cost > filters.max_estimated_cost)


def _terms(text: str) -> Set[str]:
    return {term for term in re.findall(r"[a-z0-9]+", text.lower()) if len(term) > 1}
