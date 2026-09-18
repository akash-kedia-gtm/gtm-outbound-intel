"""Keep reusable architecture separate from approved campaign reasoning.

Steps 0–5 are approved once for one selected campaign version, then copied
unchanged into each named-company case. Steps 6–11 remain company-specific.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Union
from urllib.parse import urlparse

from .framework_workflow import review_case
from .schemas import CampaignBrief, CampaignFramework, CampaignSelection, CampaignVersion, Company, Run
from .storage import CompanyIntelligenceStore


CAMPAIGN_STEP_KEYS = {str(number) for number in range(6)}


def framework_digest(campaign_id: str, version: str, steps: Dict[str, Any]) -> str:
    encoded = json.dumps(
        {"campaign_id": campaign_id, "campaign_version": version, "steps": steps},
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def review_campaign_frame(store: CompanyIntelligenceStore, campaign_id: str,
                          steps: Dict[str, Any]) -> Dict[str, Any]:
    """Validate a draft campaign frame without approving or saving it."""
    campaign = _selected_campaign(store, campaign_id)
    if not isinstance(steps, dict) or not set(steps).issubset(CAMPAIGN_STEP_KEYS):
        raise ValueError("Campaign frame may contain only canonical Steps 0–5")
    brief = _single_brief(store, campaign_id)
    first = steps.get("1")
    if first is not None:
        if not isinstance(first, dict):
            raise ValueError("Campaign Step 1 must be an object")
        mapping = (
            ("offer", "product_offer"), ("target_context", "target_company_context"),
            ("objective", "objective"), ("company_decision", "company_decision"),
            ("prediction", "prediction_target"),
        )
        for frame_field, brief_field in mapping:
            if first.get(frame_field) != getattr(brief, brief_field):
                raise ValueError("Campaign Step 1 {} differs from the selected campaign brief".format(frame_field))
    audit = review_case({"case_id": "campaign-frame-review", "steps": steps}, campaign.to_dict())
    return {
        "campaign_id": campaign_id, "campaign_version": campaign.version,
        "complete_through": min(audit["complete_through"], 5),
        "ready_for_approval": audit["complete_through"] >= 5,
        "ledger": audit["ledger"][:6],
        "content_sha256": framework_digest(campaign_id, campaign.version, steps),
    }


def approve_campaign_frame(store: CompanyIntelligenceStore, campaign_id: str,
                           steps: Dict[str, Any], approved_by: str) -> CampaignFramework:
    """Freeze one human-reviewed campaign frame; revisions need a new campaign version."""
    if not approved_by or not approved_by.strip():
        raise ValueError("Human approver is required")
    audit = review_campaign_frame(store, campaign_id, steps)
    if not audit["ready_for_approval"]:
        first_incomplete = next(item for item in audit["ledger"] if item["status"] != "complete")
        raise ValueError("Campaign frame is incomplete at Step {}: {}".format(
            first_incomplete["step"], first_incomplete["note"]
        ))
    if store.list_by(CampaignFramework, "campaign_id", campaign_id):
        raise ValueError("This campaign version already has an approved frame; create a new campaign version")
    return store.save(CampaignFramework(
        campaign_id=campaign_id, campaign_version=audit["campaign_version"],
        steps=json.loads(json.dumps(steps)), content_sha256=audit["content_sha256"],
        approved_by=approved_by.strip(),
    ))


def require_approved_frame(store: CompanyIntelligenceStore, campaign_id: str,
                           framework_id: str) -> CampaignFramework:
    campaign = _selected_campaign(store, campaign_id)
    frame = store.get(CampaignFramework, framework_id)
    if frame is None or frame.campaign_id != campaign_id or frame.campaign_version != campaign.version:
        raise ValueError("Run requires an approved framework for this exact campaign version")
    if frame.content_sha256 != framework_digest(campaign_id, campaign.version, frame.steps):
        raise ValueError("Stored campaign framework has changed since approval")
    if not review_campaign_frame(store, campaign_id, frame.steps)["ready_for_approval"]:
        raise ValueError("Approved campaign framework no longer validates")
    return frame


def validate_bound_case(store: CompanyIntelligenceStore, case: Dict[str, Any],
                        campaign_export: Dict[str, Any]) -> CampaignFramework:
    """Check a case against its stored run and approved campaign snapshot."""
    run = store.get(Run, case.get("run_id", ""))
    if run is None:
        raise ValueError("Company case has no stored run")
    campaign = _selected_campaign(store, run.campaign_id)
    for field in ("campaign_id", "version", "selection_id", "name", "hypothesis"):
        if campaign_export.get(field) != getattr(campaign, field):
            raise ValueError("Campaign export differs from the run's selected campaign: {}".format(field))
    if case.get("campaign_framework_id") != run.campaign_framework_id:
        raise ValueError("Company case references a different campaign framework than its run")
    from .plan_portfolio import require_selected_plan
    if case.get("plan_selection_id") != run.plan_selection_id:
        raise ValueError("Company case references a different selected plan than its run")
    require_selected_plan(store, run.campaign_id, run.plan_selection_id or "")
    frame = require_approved_frame(store, run.campaign_id, run.campaign_framework_id or "")
    if case.get("campaign_framework_sha256") != frame.content_sha256:
        raise ValueError("Company case has the wrong approved campaign frame revision")
    case_steps = case.get("steps", {})
    if not isinstance(case_steps, dict) or any(case_steps.get(key) != frame.steps[key] for key in CAMPAIGN_STEP_KEYS):
        raise ValueError("Company case changed approved campaign Steps 0–5")
    company = store.get(Company, run.company_id)
    if company is None or case.get("company_name") != company.name or case.get("company_url") != company.website_url:
        raise ValueError("Company case identity differs from its stored run")
    identity = case_steps.get("8")
    if isinstance(identity, dict) and identity.get("domain"):
        expected = urlparse(company.website_url).hostname or ""
        if identity["domain"].lower().removeprefix("www.") != expected.lower().removeprefix("www."):
            raise ValueError("Step 8 domain differs from the stored company URL")
    return frame


def review_campaign_frame_file(database_path: Union[Path, str], campaign_id: str,
                               input_path: Union[Path, str]) -> Dict[str, Any]:
    payload = json.loads(Path(input_path).read_text())
    return review_campaign_frame(CompanyIntelligenceStore(database_path), campaign_id, payload["steps"])


def start_company_case_file(database_path: Union[Path, str], campaign_id: str,
                            framework_id: str, plan_selection_id: str,
                            company_name: str, company_url: str,
                            budget: float, output_path: Union[Path, str]) -> Path:
    """Start one named-company case under the approved, immutable campaign frame."""
    target = Path(output_path)
    if target.exists():
        raise ValueError("Company case output already exists; existing cases are not overwritten")
    from .runtime import CompanyInput, start_prospect_run

    store = CompanyIntelligenceStore(database_path)
    run = start_prospect_run(store, campaign_id, CompanyInput(company_name, company_url, budget),
                             framework_id, plan_selection_id)
    frame = require_approved_frame(store, campaign_id, framework_id)
    company = store.get(Company, run.company_id)
    case = {
        "case_id": run.run_id, "run_id": run.run_id,
        "company_name": company.name, "company_url": company.website_url,
        "campaign_framework_id": frame.framework_id,
        "campaign_framework_sha256": frame.content_sha256,
        "plan_selection_id": run.plan_selection_id,
        "steps": json.loads(json.dumps(frame.steps)),
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x") as handle:
        handle.write(json.dumps(case, indent=2, sort_keys=True) + "\n")
    return target


def approve_campaign_frame_file(database_path: Union[Path, str], campaign_id: str,
                                input_path: Union[Path, str], approved_by: str) -> CampaignFramework:
    payload = json.loads(Path(input_path).read_text())
    return approve_campaign_frame(CompanyIntelligenceStore(database_path), campaign_id,
                                  payload["steps"], approved_by)


def _selected_campaign(store: CompanyIntelligenceStore, campaign_id: str) -> CampaignVersion:
    campaign = store.get(CampaignVersion, campaign_id)
    if campaign is None or not campaign.selection_id:
        raise ValueError("A human-selected campaign version is required")
    selection = store.get(CampaignSelection, campaign.selection_id)
    if (selection is None or selection.status != "selected"
            or selection.selected_campaign_name != campaign.name
            or selection.client_id != campaign.client_id):
        raise ValueError("Campaign selection is missing or does not match")
    return campaign


def _single_brief(store: CompanyIntelligenceStore, campaign_id: str) -> CampaignBrief:
    briefs = store.list_by(CampaignBrief, "campaign_id", campaign_id)
    if len(briefs) != 1:
        raise ValueError("Selected campaign must have exactly one stored brief")
    return briefs[0]
