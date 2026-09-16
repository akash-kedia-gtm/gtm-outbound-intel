"""Validate proposed X bundles and preserve capability gaps explicitly."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

from ..schemas import CapabilityGap, CatalogueCapability, EvidenceRequirement, Run, XBundle


@dataclass
class BundleProposal:
    """A semantic recommendation that code must validate before execution."""

    x_ids: List[str]
    why_this_bundle: str
    execution_order: List[str]


@dataclass
class BundlePlanningOutcome:
    """Exactly one result: an executable plan or a recorded capability gap."""

    bundle: Optional[XBundle] = None
    capability_gap: Optional[CapabilityGap] = None


class XBundlePlanner:
    """Owns exact ID, scope, duplicate, cost, and budget checks for an X bundle."""

    def __init__(self, catalogue: Iterable[CatalogueCapability]) -> None:
        self.catalogue_by_id: Dict[str, CatalogueCapability] = {
            capability.x_id: capability for capability in catalogue
        }

    def plan(
        self,
        run: Run,
        requirement: EvidenceRequirement,
        entity_type: str,
        candidate_x_ids: Iterable[str],
        proposal: Optional[BundleProposal],
        available_inputs: Iterable[str] = (),
    ) -> BundlePlanningOutcome:
        candidates = list(candidate_x_ids)
        if not candidates:
            return BundlePlanningOutcome(capability_gap=CapabilityGap(
                run_id=run.run_id,
                evidence_requirement_id=requirement.evidence_requirement_id,
                reason="No known X capability can currently produce: {}".format(requirement.requirement_text),
            ))
        if proposal is None:
            raise ValueError("A bundle proposal is required when candidates exist")
        if not proposal.x_ids:
            raise ValueError("A bundle proposal must select at least one X ID")
        if len(proposal.x_ids) != len(set(proposal.x_ids)):
            raise ValueError("An X bundle cannot contain duplicate X IDs")
        if proposal.execution_order != proposal.x_ids:
            raise ValueError("Execution order must include each selected X ID exactly once")
        if not proposal.why_this_bundle.strip():
            raise ValueError("A bundle proposal must explain why the bundle was chosen")
        unknown = set(proposal.x_ids) - set(candidates)
        if unknown:
            raise ValueError("Bundle selected X IDs outside the candidate set: {}".format(", ".join(sorted(unknown))))

        selected = [self._valid_capability(x_id, entity_type, available_inputs) for x_id in proposal.x_ids]
        if any(item.estimated_cost is None for item in selected):
            raise ValueError("Every selected X must have a known estimated cost")
        estimated_cost = sum(item.estimated_cost for item in selected if item.estimated_cost is not None)
        remaining_budget = run.budget - run.budget_used
        if estimated_cost > remaining_budget:
            raise ValueError(
                "Selected bundle costs {} but only {} remains in the run budget".format(estimated_cost, remaining_budget)
            )
        return BundlePlanningOutcome(bundle=XBundle(
            run_id=run.run_id, x_ids=proposal.x_ids, why_this_bundle=proposal.why_this_bundle,
            estimated_cost=estimated_cost, execution_order=proposal.execution_order,
        ))

    def _valid_capability(self, x_id: str, entity_type: str, available_inputs: Iterable[str]) -> CatalogueCapability:
        capability = self.catalogue_by_id.get(x_id)
        if capability is None:
            raise ValueError("Unknown X ID: {}".format(x_id))
        if capability.applies_to.casefold() != entity_type.casefold():
            raise ValueError("X ID {} applies to {}, not {}".format(x_id, capability.applies_to, entity_type))
        available = {value.casefold() for value in available_inputs}
        required = {value.casefold() for value in capability.input_requirements}
        if available and not required.issubset(available):
            raise ValueError("X ID {} has unmet input requirements".format(x_id))
        return capability
