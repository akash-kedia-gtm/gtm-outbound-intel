"""Connect catalogue retrieval, bundle validation, and persisted X candidates.

Semantic selection still arrives as a ``BundleProposal``. This service owns
only the deterministic work around it: hard filtering, budget validation,
explicit capability gaps, and preserving the canonical X identity on each
executable candidate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, List, Optional

from ..catalogue.retrieval import CatalogueRetriever, HardFilters
from ..schemas import CatalogueCapability, EvidenceRequirement, Run, XBundle, XCandidate
from ..storage import CompanyIntelligenceStore
from .x_planning import BundlePlanningOutcome, BundleProposal, XBundlePlanner


@dataclass
class EvidenceRoutingOutcome:
    """Auditable result of turning one evidence need into an executable route."""

    eligible_capabilities: List[CatalogueCapability] = field(default_factory=list)
    bundle: Optional[XBundle] = None
    execution_candidates: List[XCandidate] = field(default_factory=list)
    capability_gap_id: Optional[str] = None


class EvidenceRoutingService:
    """Creates only Company-scoped, prerequisite-satisfied, affordable X routes."""

    def __init__(self, store: CompanyIntelligenceStore, catalogue: Iterable[CatalogueCapability]) -> None:
        self.store = store
        self.catalogue = list(catalogue)
        self.retriever = CatalogueRetriever(self.catalogue)
        self.bundle_planner = XBundlePlanner(self.catalogue)

    def route(
        self, run: Run, requirement: EvidenceRequirement, query: str,
        proposal: Optional[BundleProposal], available_inputs: Iterable[str] = (),
        capability_types: Iterable[str] = (), max_estimated_cost: Optional[float] = None,
        limit: int = 20,
    ) -> EvidenceRoutingOutcome:
        """Find, validate, persist, and materialize a proposed route for one requirement."""
        capabilities = self.retriever.retrieve(
            query,
            HardFilters(entity_type="company", capability_types=tuple(capability_types),
                        max_estimated_cost=max_estimated_cost, available_inputs=tuple(available_inputs)),
            limit=limit,
        )
        planned = self.bundle_planner.plan(
            run, requirement, "company", [item.x_id for item in capabilities], proposal, available_inputs,
        )
        return self._persist_outcome(capabilities, planned)

    def _persist_outcome(self, capabilities: List[CatalogueCapability], planned: BundlePlanningOutcome) -> EvidenceRoutingOutcome:
        if planned.capability_gap is not None:
            gap = self.store.save(planned.capability_gap)
            return EvidenceRoutingOutcome(capabilities, capability_gap_id=gap.gap_id)
        bundle = self.store.save(planned.bundle)
        selected = {capability.x_id: capability for capability in capabilities}
        candidates = [self._materialize(selected[x_id]) for x_id in bundle.execution_order]
        return EvidenceRoutingOutcome(capabilities, bundle, candidates)

    def _materialize(self, capability: CatalogueCapability) -> XCandidate:
        return self.store.save(XCandidate(
            provider=capability.provider, capability_name=capability.canonical_name,
            capability_summary=capability.capability_summary, entity_type=capability.applies_to.lower(),
            estimated_cost=capability.estimated_cost if capability.estimated_cost is not None else 0.0,
            catalogue_x_id=capability.x_id, cost_unit=capability.cost_unit or "credit",
            input_requirements=capability.input_requirements, limitations=capability.limitations,
        ))
