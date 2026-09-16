"""Assemble structured Y/C/evidence plans from a semantic reasoning provider."""

from __future__ import annotations

from typing import Dict, Iterable, List

from ..schemas import Criterion, EvidenceRequirement, YQuestion
from .contracts import (
    CampaignIntent, CampaignProposal, CriterionDraft, DecisionSet,
    EvidenceRequirementDraft, ReasoningProvider, YQuestionDraft,
)


class DecisionSetBuilder:
    """Validates and connects provider drafts without making business judgments itself."""

    def __init__(self, provider: ReasoningProvider) -> None:
        self.provider = provider

    def propose_campaigns(self, company_name: str, company_url: str, intent: CampaignIntent) -> List[CampaignProposal]:
        proposals = self.provider.propose_campaigns(company_name, company_url, intent)
        if not proposals:
            raise ValueError("Reasoning provider returned no campaign proposals")
        names = [proposal.name.casefold() for proposal in proposals]
        if len(names) != len(set(names)):
            raise ValueError("Campaign proposals must have unique names")
        return proposals

    def frame_selected_campaign(self, run_id: str, campaign: CampaignProposal) -> DecisionSet:
        questions = self.provider.generate_y_questions(campaign)
        if not questions:
            raise ValueError("Selected campaign has no material Y questions")

        y_records, c_records, requirement_records = [], [], []
        for question in questions:
            _require_text(question.question, "Y question")
            _require_text(question.why_it_matters, "Y rationale")
            y_record = YQuestion(
                run_id=run_id, question=question.question, why_it_matters=question.why_it_matters,
                priority_reason=question.priority_reason or None, pathway_ids=question.pathway_ids,
            )
            y_records.append(y_record)
            criteria = self.provider.generate_criteria(campaign, question)
            if not criteria:
                raise ValueError("Y question has no observable criteria: {}".format(question.question))
            for criterion in criteria:
                _require_text(criterion.criterion, "criterion")
                _require_text(criterion.why_it_matters, "criterion rationale")
                c_record = Criterion(
                    y_id=y_record.y_id, criterion=criterion.criterion,
                    why_it_matters=criterion.why_it_matters, role=criterion.role,
                    pathway_id=criterion.pathway_id or None,
                )
                c_records.append(c_record)
                requirements = self.provider.generate_evidence_requirements(campaign, criterion)
                if not requirements:
                    raise ValueError("Criterion has no evidence requirement: {}".format(criterion.criterion))
                for requirement in requirements:
                    _require_text(requirement.requirement_text, "evidence requirement")
                    requirement_records.append(EvidenceRequirement(
                        c_id=c_record.c_id, requirement_text=requirement.requirement_text,
                        freshness_requirement=requirement.freshness_requirement or None,
                        scope=requirement.scope or None,
                        decision_impact=requirement.decision_impact or None,
                    ))
        return DecisionSet(y_records, c_records, requirement_records)


class StaticReasoningProvider:
    """Controlled provider for tests and demos; it never claims to infer facts."""

    def __init__(self, campaigns: Iterable[CampaignProposal], questions: Iterable[YQuestionDraft],
                 criteria_by_question: Dict[str, List[CriterionDraft]],
                 requirements_by_criterion: Dict[str, List[EvidenceRequirementDraft]]) -> None:
        self.campaigns = list(campaigns)
        self.questions = list(questions)
        self.criteria_by_question = criteria_by_question
        self.requirements_by_criterion = requirements_by_criterion

    def propose_campaigns(self, company_name: str, company_url: str, intent: CampaignIntent) -> List[CampaignProposal]:
        return self.campaigns

    def generate_y_questions(self, campaign: CampaignProposal) -> List[YQuestionDraft]:
        return self.questions

    def generate_criteria(self, campaign: CampaignProposal, question: YQuestionDraft) -> List[CriterionDraft]:
        return self.criteria_by_question.get(question.question, [])

    def generate_evidence_requirements(self, campaign: CampaignProposal, criterion: CriterionDraft) -> List[EvidenceRequirementDraft]:
        return self.requirements_by_criterion.get(criterion.criterion, [])


def _require_text(value: str, field_name: str) -> None:
    if not value or not value.strip():
        raise ValueError("Missing {}".format(field_name))
