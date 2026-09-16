"""Record factual results supplied by an operator after manual Clay execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from ..schemas import EvidenceRecord, ExecutionStatus, Run, XBundle, XCandidate
from ..storage import CompanyIntelligenceStore


@dataclass
class ManualEvidenceSubmission:
    """A factual Clay result; it contains no assessment or campaign judgment."""

    execution_status: ExecutionStatus
    raw_result: Dict[str, Any]
    normalized_result: Dict[str, Any]
    actual_cost: float
    limitations: List[str] = field(default_factory=list)


class ManualClayEvidenceService:
    """Accept only results from the approved bundle and preserve their manual origin."""

    def __init__(self, store: CompanyIntelligenceStore) -> None:
        self.store = store

    def record(self, run: Run, bundle: XBundle, candidate: XCandidate,
               submission: ManualEvidenceSubmission) -> EvidenceRecord:
        if bundle.run_id != run.run_id:
            raise ValueError("The bundle must belong to the run")
        if candidate.catalogue_x_id not in bundle.x_ids:
            raise ValueError("Manual result must belong to the approved X bundle")
        if submission.execution_status is ExecutionStatus.PLANNED:
            raise ValueError("A manual result must have an execution outcome")
        if submission.actual_cost < 0:
            raise ValueError("Manual execution cost cannot be negative")
        if any(item.x_id == candidate.x_id for item in self.store.list_for_run(EvidenceRecord, run.run_id)):
            raise ValueError("This X candidate already has a recorded result for this run")
        evidence = self.store.save(EvidenceRecord(
            run_id=run.run_id, x_id=candidate.x_id, execution_status=submission.execution_status,
            raw_result=submission.raw_result, normalized_result=submission.normalized_result,
            source="manual:clay:{}".format(candidate.provider), cost=submission.actual_cost,
            limitations=submission.limitations,
        ))
        self.store.charge_run(run.run_id, submission.actual_cost)
        return evidence
