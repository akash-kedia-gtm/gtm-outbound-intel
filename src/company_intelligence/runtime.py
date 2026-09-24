"""Deterministic entry points for validated Company Intelligence runs."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable, List, Optional
from urllib.parse import urlparse, urlunparse

from .reasoning.contracts import CampaignIntent, CampaignProposal, ClientCampaignContext, ReasoningProvider
from .reasoning.planning import DecisionSetBuilder
from .campaign_framework import require_approved_frame
from .schemas import (
    CampaignBrief, CampaignSelection, CampaignVersion, ClientProfile, Company, EvidenceRequirement, KnownFact,
    KnownFactCoverage, Run, RunStatus, TransitionEvent,
)
from .storage import CompanyIntelligenceStore
from .governance import validate_campaign_options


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
    approved_proof_points: Optional[List[str]] = None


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
    """Retired shortcut: it invented a campaign at run time with no approval."""
    raise ValueError(
        "create_guided_run is retired. Select a campaign, approve its Steps 0–5, "
        "then call start_prospect_run with that framework ID."
    )


class CampaignSelectionService:
    """Creates options first; the operator must explicitly choose before a run exists."""

    def __init__(self, store: CompanyIntelligenceStore, provider: Optional[ReasoningProvider]) -> None:
        self.store = store
        self.builder = DecisionSetBuilder(provider) if provider is not None else None

    def propose(self, client_input: ClientInput, intent: CampaignIntent) -> CampaignSelection:
        if self.builder is None:
            raise ValueError("A reasoning provider is required to propose campaigns")
        client = validate_client_input(client_input)
        seller = self.store.save(ClientProfile(
            client.client_name, client.client_url, client.offer_summary,
            approved_proof_points=client.approved_proof_points or [],
        ))
        options = self.builder.propose_campaigns(ClientCampaignContext(
            seller.name, seller.website_url, seller.offer_summary, seller.approved_proof_points,
        ), intent)
        validate_campaign_options(options)
        return self.store.save(CampaignSelection(
            seller.client_id, [asdict(option) for option in options],
        ))

    def choose(self, selection_id: str, campaign_name: str) -> CampaignVersion:
        selection = self.store.get(CampaignSelection, selection_id)
        if selection is None:
            raise ValueError("Unknown campaign selection")
        if selection.status not in {"proposed", "selected"}:
            raise ValueError("Campaign selection is not open")
        option = next((item for item in selection.campaign_options if item["name"].casefold() == campaign_name.casefold()), None)
        if option is None:
            raise ValueError("Selected campaign must be one of the proposed options")
        selected_names = list(selection.selected_campaign_names)
        if not selected_names and selection.selected_campaign_name:
            selected_names.append(selection.selected_campaign_name)
        if any(value.casefold() == campaign_name.casefold() for value in selected_names):
            raise ValueError("This campaign has already been selected from the option set")
        proposal = CampaignProposal(**option)
        campaign = self.store.save(CampaignVersion(
            proposal.name, proposal.hypothesis, "v1", client_id=selection.client_id,
            selection_id=selection.selection_id,
        ))
        self.store.save(CampaignBrief(
            campaign_id=campaign.campaign_id, product_offer=proposal.product_offer,
            target_company_context=proposal.target_company_context, objective=proposal.objective,
            company_decision=proposal.company_decision, prediction_target=proposal.prediction_target,
            exclusions=proposal.exclusions,
        ))
        selection.selected_campaign_name = proposal.name
        selected_names.append(proposal.name)
        selection.selected_campaign_names = selected_names
        selection.status = "selected"
        selection.selected_at = campaign.created_at
        self.store.update(selection)
        return campaign


def start_prospect_run(store: CompanyIntelligenceStore, campaign_id: str,
                       company_input: CompanyInput, framework_id: str,
                       plan_selection_id: str) -> Run:
    """Begin a case only under approved campaign reasoning and a chosen plan."""
    frame = require_approved_frame(store, campaign_id, framework_id)
    from .plan_portfolio import require_selected_plan
    plan = require_selected_plan(store, campaign_id, plan_selection_id)
    validated = validate_company_input(company_input)
    company = store.save(Company(validated.company_name, validated.company_url))
    run = store.save(Run(company.company_id, campaign_id, validated.budget,
                         campaign_framework_id=frame.framework_id,
                         plan_selection_id=plan.plan_selection_id))
    store.record_transition(TransitionEvent(
        run_id=run.run_id, from_state=RunStatus.DRAFT.value, to_state=RunStatus.ACTIVE.value,
        reason="Approved campaign frame and selected preliminary plan attached; identity still requires Step 8.",
        affected_object_ids=[frame.framework_id, plan.plan_selection_id, company.company_id], decision_author="system",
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
