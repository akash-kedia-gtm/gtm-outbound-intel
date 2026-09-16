"""Persist factual evidence and separately validate human/LLM assessment proposals."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List

from ..schemas import (
    Assessment, AssessmentResult, Criterion, EvidenceRecord, ExecutionStatus,
    XCandidate, YQuestion,
)
from ..storage import CompanyIntelligenceStore
from .mock_provider import MockEvidenceProvider


class EvidenceExecutionService:
    """Turns an executable X candidate into a stored E record and charges actual cost."""

    def __init__(self, store: CompanyIntelligenceStore, provider: MockEvidenceProvider) -> None:
        self.store = store
        self.provider = provider

    def execute(self, run_id: str, candidate: XCandidate) -> EvidenceRecord:
        response = self.provider.execute(candidate)
        actual_cost = candidate.estimated_cost if response.actual_cost is None else response.actual_cost
        evidence = EvidenceRecord(
            run_id=run_id, x_id=candidate.x_id, execution_status=response.execution_status,
            raw_result=response.raw_result, normalized_result=response.normalized_result,
            source="mock:{}".format(candidate.provider), cost=actual_cost,
            limitations=response.limitations,
        )
        self.store.save(evidence)
        self.store.charge_run(run_id, actual_cost)
        return evidence


@dataclass
class AssessmentProposal:
    """Semantic interpretation that is kept distinct from the factual E records."""

    result: AssessmentResult
    reason: str
    materiality: str = "material"


class EvidenceAssessmentService:
    """Stores one collective E-to-C interpretation without vote counting evidence."""

    def __init__(self, store: CompanyIntelligenceStore) -> None:
        self.store = store

    def assess(
        self,
        criterion: Criterion,
        question: YQuestion,
        evidence_records: Iterable[EvidenceRecord],
        proposal: AssessmentProposal,
    ) -> Assessment:
        evidence = list(evidence_records)
        if not evidence:
            raise ValueError("An assessment requires at least one E record")
        if any(record.run_id != question.run_id for record in evidence):
            raise ValueError("Assessment evidence must belong to the question's run")
        usable_statuses = {ExecutionStatus.SUCCESS, ExecutionStatus.PARTIAL}
        if all(record.execution_status not in usable_statuses for record in evidence):
            if proposal.result is not AssessmentResult.UNRESOLVED:
                raise ValueError("No-data or error results cannot be interpreted as positive or negative evidence")
        if not proposal.reason.strip():
            raise ValueError("An assessment must explain its interpretation")
        assessment = Assessment(
            run_id=question.run_id, c_id=criterion.c_id, y_id=question.y_id,
            e_ids=[record.e_id for record in evidence], result=proposal.result,
            reason=proposal.reason, materiality=proposal.materiality,
        )
        self.store.save(assessment)
        return assessment
