"""Contracts that keep semantic reasoning separate from deterministic assembly."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Protocol

from ..schemas import CriterionRole


@dataclass
class CampaignIntent:
    """Optional CEO guidance for open or guided campaign exploration."""

    product_offer: str = ""
    objective: str = ""
    exclusions: List[str] = field(default_factory=list)


@dataclass
class ClientCampaignContext:
    """The seller's approved context used before any prospect is evaluated."""

    client_name: str
    client_url: str
    offer_summary: str
    approved_proof_points: List[str] = field(default_factory=list)


@dataclass
class CampaignProposal:
    """A candidate campaign; the human must select one before a run proceeds."""

    name: str
    hypothesis: str
    product_offer: str
    target_company_context: str
    objective: str
    company_decision: str
    prediction_target: str
    exclusions: List[str] = field(default_factory=list)
    evaluation: Dict[str, str] = field(default_factory=dict)


@dataclass
class YQuestionDraft:
    question: str
    why_it_matters: str
    priority_reason: str = ""
    pathway_ids: List[str] = field(default_factory=list)


@dataclass
class CriterionDraft:
    criterion: str
    why_it_matters: str
    role: CriterionRole
    pathway_id: str = ""


@dataclass
class EvidenceRequirementDraft:
    requirement_text: str
    freshness_requirement: str = ""
    scope: str = ""
    decision_impact: str = ""


class ReasoningProvider(Protocol):
    """LLM adapters implement judgment; this protocol prevents them from storing data."""

    def propose_campaigns(self, context: ClientCampaignContext, intent: CampaignIntent) -> List[CampaignProposal]:
        ...

    def generate_y_questions(self, campaign: CampaignProposal) -> List[YQuestionDraft]:
        ...

    def generate_criteria(self, campaign: CampaignProposal, question: YQuestionDraft) -> List[CriterionDraft]:
        ...

    def generate_evidence_requirements(self, campaign: CampaignProposal, criterion: CriterionDraft) -> List[EvidenceRequirementDraft]:
        ...


@dataclass
class DecisionSet:
    """The connected, persisted-ready output of one selected campaign's framing step."""

    y_questions: list
    criteria: list
    evidence_requirements: list
