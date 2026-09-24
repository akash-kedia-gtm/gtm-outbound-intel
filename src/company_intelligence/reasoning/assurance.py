"""Apply semantic re-evaluation and assurance proposals to durable run state."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

from ..schemas import (
    AssuranceAction, AssuranceDecision, Assessment, Criterion, CriterionStatus,
    EvidenceRecord, QuestionStatus, Run, RunStatus, TransitionEvent, YQuestion,
)
from ..storage import CompanyIntelligenceStore


@dataclass
class ReevaluationProposal:
    """Semantic judgment about the current Y/C pathway after collective evidence review."""

    question_status: QuestionStatus
    criterion_statuses: Dict[str, CriterionStatus]
    reason: str


class StateReevaluationService:
    """Validates complete re-evaluation coverage and updates only current run state."""

    def __init__(self, store: CompanyIntelligenceStore) -> None:
        self.store = store

    def apply(self, question: YQuestion, criteria: Iterable[Criterion], proposal: ReevaluationProposal) -> YQuestion:
        criterion_records = list(criteria)
        expected_ids = {criterion.c_id for criterion in criterion_records}
        if set(proposal.criterion_statuses) != expected_ids:
            raise ValueError("Re-evaluation must cover every criterion in the selected Y")
        if not proposal.reason.strip():
            raise ValueError("Re-evaluation must explain its pathway judgment")
        for criterion in criterion_records:
            criterion.status = proposal.criterion_statuses[criterion.c_id]
            self.store.update(criterion)
        question.status = proposal.question_status
        self.store.update(question)
        return question


class PathwayActivationService:
    """Makes a Y/C pathway change explicit, durable, and auditable."""

    def __init__(self, store: CompanyIntelligenceStore) -> None:
        self.store = store

    def activate(self, run: Run, question: YQuestion, criteria: Iterable[Criterion],
                 pathway_id: str, reason: str) -> Run:
        criterion_records = list(criteria)
        if question.run_id != run.run_id:
            raise ValueError("The Y question must belong to the run")
        if pathway_id not in question.pathway_ids:
            raise ValueError("The selected pathway must belong to the Y question")
        if not any(item.y_id == question.y_id and item.pathway_id == pathway_id for item in criterion_records):
            raise ValueError("The selected pathway must contain at least one criterion")
        if not reason.strip():
            raise ValueError("A pathway switch requires a reason")
        if run.active_y_id == question.y_id and run.active_pathway_id == pathway_id:
            raise ValueError("The selected pathway is already active")
        previous_pathway = run.active_pathway_id or "none"
        run.active_y_id = question.y_id
        run.active_pathway_id = pathway_id
        self.store.update(run)
        self.store.record_transition(TransitionEvent(
            run_id=run.run_id, from_state="pathway:{}".format(previous_pathway),
            to_state="pathway:{}".format(pathway_id), reason=reason,
            affected_object_ids=[question.y_id, *[item.c_id for item in criterion_records if item.pathway_id == pathway_id]],
            decision_author="pathway_activation",
        ), next_status=RunStatus.ACTIVE)
        return self.store.get(Run, run.run_id)


@dataclass
class AssuranceProposal:
    """A qualitative decision proposal. It intentionally contains no fake confidence score."""

    action: AssuranceAction
    current_conclusion: str
    evidence_basis: List[str]
    reason: str
    material_contradictions: List[str] = field(default_factory=list)
    residual_uncertainty: List[str] = field(default_factory=list)
    decision_risk: Optional[str] = None
    next_best_evidence: Optional[str] = None
    expected_impact_of_more_evidence: Optional[str] = None
    additional_cost: float = 0.0


class AssuranceEngine:
    """Enforces decision-record completeness; semantic sufficiency remains provider judgment."""

    def __init__(self, store: CompanyIntelligenceStore) -> None:
        self.store = store

    def decide(self, run: Run, proposal: AssuranceProposal) -> AssuranceDecision:
        self._validate_evidence(run, proposal.evidence_basis)
        self._validate_action(run, proposal)
        decision = AssuranceDecision(
            run_id=run.run_id, action=proposal.action, current_conclusion=proposal.current_conclusion,
            evidence_basis=proposal.evidence_basis, reason=proposal.reason,
            material_contradictions=proposal.material_contradictions,
            residual_uncertainty=proposal.residual_uncertainty, decision_risk=proposal.decision_risk,
            next_best_evidence=proposal.next_best_evidence,
            expected_impact_of_more_evidence=proposal.expected_impact_of_more_evidence,
            additional_cost=proposal.additional_cost,
        )
        return self.store.apply_assurance_decision(decision)

    def _validate_evidence(self, run: Run, evidence_ids: List[str]) -> None:
        if not evidence_ids:
            raise ValueError("An assurance decision requires an evidence basis")
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("Evidence basis cannot contain duplicate E IDs")
        for evidence_id in evidence_ids:
            evidence = self.store.get(EvidenceRecord, evidence_id)
            if evidence is None or evidence.run_id != run.run_id:
                raise ValueError("Evidence basis must contain E records from this run")

    @staticmethod
    def _validate_action(run: Run, proposal: AssuranceProposal) -> None:
        if not proposal.current_conclusion.strip() or not proposal.reason.strip():
            raise ValueError("An assurance decision needs a conclusion and reason")
        if proposal.additional_cost < 0:
            raise ValueError("Additional evidence cost cannot be negative")
        if proposal.action.value.startswith("continue"):
            if not proposal.residual_uncertainty:
                raise ValueError("Continue requires a material residual uncertainty")
            if not proposal.next_best_evidence or proposal.additional_cost <= 0:
                raise ValueError("Continue requires an affordable next evidence action and cost")
            if proposal.additional_cost > run.budget - run.budget_used:
                raise ValueError("Continue would exceed the remaining run budget")
        elif proposal.action is AssuranceAction.STOP_REASONABLE_ASSURANCE:
            if not proposal.evidence_basis:
                raise ValueError("Reasonable assurance requires an evidence basis")
        elif proposal.action is AssuranceAction.STOP_UNRESOLVED:
            if not proposal.residual_uncertainty:
                raise ValueError("Stop unresolved requires the remaining uncertainty")
        elif proposal.action is AssuranceAction.STOP_NEGATIVE_ASSURANCE:
            if not proposal.material_contradictions:
                raise ValueError("Negative assurance requires a material contradiction")
