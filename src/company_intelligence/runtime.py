"""Deterministic entry points for validated Company Intelligence runs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List
from urllib.parse import urlparse, urlunparse

from .reasoning.contracts import CampaignProposal
from .schemas import (
    CampaignBrief, CampaignVersion, ClientProfile, Company, EvidenceRequirement, KnownFact,
    KnownFactCoverage, Run, RunStatus, TransitionEvent,
)
from .storage import CompanyIntelligenceStore


@dataclass
class CompanyInput:
    company_name: str
    company_url: str
    budget: float
    entity_type: str = "company"
    trigger_type: str = "manual"


@dataclass
class ClientInput:
    """Seller context that must be distinct from the prospective buyer company."""

    client_name: str
    client_url: str
    offer_summary: str
    approved_proof_points: List[str] = None


@dataclass
class ValidatedCompanyInput:
    company_name: str
    company_url: str
    budget: float
    entity_type: str
    trigger_type: str


def validate_company_input(value: CompanyInput) -> ValidatedCompanyInput:
    """Validate input shape and canonicalize the URL; this is not live domain verification."""
    if not value.company_name.strip():
        raise ValueError("company_name is required")
    if value.entity_type != "company":
        raise ValueError("Company Intelligence v1 only accepts entity_type=company")
    if value.trigger_type != "manual":
        raise ValueError("Company Intelligence v1 only accepts trigger_type=manual")
    if value.budget < 0:
        raise ValueError("budget cannot be negative")
    parsed = urlparse(value.company_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("company_url must be an absolute http(s) URL")
    normalized_url = urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), "", "", ""))
    return ValidatedCompanyInput(value.company_name.strip(), normalized_url, value.budget, value.entity_type, value.trigger_type)


def validate_client_input(value: ClientInput) -> ClientInput:
    if not value.client_name.strip():
        raise ValueError("client_name is required")
    if not value.offer_summary.strip():
        raise ValueError("offer_summary is required")
    parsed = urlparse(value.client_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("client_url must be an absolute http(s) URL")
    return ClientInput(
        value.client_name.strip(),
        urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), "", "", "")),
        value.offer_summary.strip(), list(value.approved_proof_points or []),
    )


def create_guided_run(
    store: CompanyIntelligenceStore, client_input: ClientInput, company_input: CompanyInput,
    selected_campaign: CampaignProposal,
) -> Run:
    """Persist a client-owned campaign against one prospective buyer company."""
    client = validate_client_input(client_input)
    validated = validate_company_input(company_input)
    seller = store.save(ClientProfile(
        client.client_name, client.client_url, client.offer_summary,
        approved_proof_points=client.approved_proof_points or [],
    ))
    company = store.save(Company(validated.company_name, validated.company_url))
    campaign = store.save(CampaignVersion(
        selected_campaign.name, selected_campaign.hypothesis, "v1", client_id=seller.client_id,
    ))
    store.save(CampaignBrief(
        campaign_id=campaign.campaign_id, product_offer=selected_campaign.product_offer,
        target_company_context=selected_campaign.target_company_context, objective=selected_campaign.objective,
        company_decision=selected_campaign.company_decision, prediction_target=selected_campaign.prediction_target,
        exclusions=selected_campaign.exclusions,
    ))
    run = store.save(Run(company.company_id, campaign.campaign_id, validated.budget))
    store.record_transition(TransitionEvent(
        run_id=run.run_id, from_state=RunStatus.DRAFT.value, to_state=RunStatus.ACTIVE.value,
        reason="Validated prospect input and human-selected client campaign recorded.", decision_author="human",
    ), next_status=RunStatus.ACTIVE)
    return store.get(Run, run.run_id)


class KnownFactSubtractionService:
    """Records semantic fact-coverage decisions while code verifies the linked records."""

    def __init__(self, store: CompanyIntelligenceStore) -> None:
        self.store = store

    def apply(
        self, requirement: EvidenceRequirement, facts: Iterable[KnownFact], reason: str
    ) -> KnownFactCoverage:
        selected_facts = list(facts)
        if not selected_facts:
            raise ValueError("Known-fact subtraction requires at least one fact")
        if not reason.strip():
            raise ValueError("Known-fact subtraction must explain why the fact covers the requirement")
        run_ids = {fact.run_id for fact in selected_facts}
        if len(run_ids) != 1:
            raise ValueError("Known facts must all belong to the same run")
        for fact in selected_facts:
            if self.store.get(KnownFact, fact.fact_id) is None:
                raise ValueError("Known facts must be persisted before subtraction")
        requirement.status = "satisfied_by_known_fact"
        self.store.update(requirement)
        coverage = KnownFactCoverage(
            run_id=selected_facts[0].run_id, evidence_requirement_id=requirement.evidence_requirement_id,
            fact_ids=[fact.fact_id for fact in selected_facts], reason=reason,
        )
        return self.store.save(coverage)
