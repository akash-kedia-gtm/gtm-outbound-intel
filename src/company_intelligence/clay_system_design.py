"""Build a campaign-level Clay system before any company or Clay result exists."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Union

from .plan_portfolio import require_selected_plan, validate_selected_plan_export
from .human_reporting import render_operator_guide
from .schemas import CampaignVersion, ClaySystemDesign, now_utc
from .storage import CompanyIntelligenceStore
from .strategy_design import merge_complete_design, validate_pre_execution_strategy


def build_clay_system(
    database_path: Union[Path, str], campaign_path: Union[Path, str],
    selected_plan_path: Union[Path, str], semantic_review_path: Union[Path, str],
    output_directory: Union[Path, str],
) -> Dict[str, Path]:
    """Freeze and render the already-reviewed selected design; never call Clay."""
    store = CompanyIntelligenceStore(database_path)
    campaign_export = json.loads(Path(campaign_path).read_text())
    selected_export = json.loads(Path(selected_plan_path).read_text())
    campaign = store.get(CampaignVersion, campaign_export.get("campaign_id", ""))
    if campaign is None or campaign.to_dict() != campaign_export:
        raise ValueError("Campaign export differs from the stored selected campaign")
    selected = require_selected_plan(store, campaign.campaign_id, selected_export.get("plan_selection_id", ""))
    validate_selected_plan_export(selected, selected_export)
    if store.list_by(ClaySystemDesign, "campaign_id", campaign.campaign_id):
        raise ValueError("A Clay system design already exists for this campaign version")
    plan = selected_export["selected_plan"]
    validate_pre_execution_strategy(selected_export["campaign_steps"], selected_export["campaign_brief"],
                                    plan, plan.get("system_design"), lifecycle="frozen")
    design = merge_complete_design(campaign.campaign_id, plan["plan_id"],
                                   selected_export["campaign_steps"], plan["system_design"])
    semantic_review = json.loads(Path(semantic_review_path).read_text())
    _validate_semantic_approval(semantic_review, campaign, selected_export, design)

    output_directory = Path(output_directory)
    json_path = output_directory / "clay_system_design.json"
    markdown_path = output_directory / "clay_execution_brief.md"
    if json_path.exists() or markdown_path.exists():
        raise ValueError("Clay system output already exists; use a new directory for a new campaign version")

    digest = hashlib.sha256(json.dumps(design, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    stored = store.save(ClaySystemDesign(
        campaign_id=campaign.campaign_id, campaign_version=campaign.version,
        plan_selection_id=selected.plan_selection_id, content_sha256=digest, design=design,
    ))
    output_directory.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps({
        "design_id": stored.design_id,
        "status": "design_only",
        "workflow_status": {
            "stage": "clay_system_design_validated",
            "validated": ["campaign_steps_0_5", "full_catalogue_audit", "all_strategy_designs", "owner_route_selection", "selected_design_freeze"],
            "not_yet_complete": ["live_clay_execution", "evidence_assessment", "reasonable_assurance_decision"],
        },
        **design,
    }, indent=2) + "\n")
    markdown_path.write_text(render_operator_guide(
        campaign, selected_export, design, stored.design_id,
        "Validated and frozen; Clay has not run and no company-level assurance exists.",
    ))
    return {"design": json_path, "operator_brief": markdown_path}


def preview_clay_system(
    database_path: Union[Path, str], campaign_path: Union[Path, str],
    selected_plan_path: Union[Path, str], output_directory: Union[Path, str],
) -> Dict[str, Path]:
    """Render a non-persistent semantic preview before the immutable freeze."""
    store = CompanyIntelligenceStore(database_path)
    campaign_export = json.loads(Path(campaign_path).read_text())
    selected_export = json.loads(Path(selected_plan_path).read_text())
    campaign = store.get(CampaignVersion, campaign_export.get("campaign_id", ""))
    if campaign is None or campaign.to_dict() != campaign_export:
        raise ValueError("Campaign export differs from the stored selected campaign")
    selected = require_selected_plan(store, campaign.campaign_id, selected_export.get("plan_selection_id", ""))
    validate_selected_plan_export(selected, selected_export)
    plan = selected_export["selected_plan"]
    validate_pre_execution_strategy(
        selected_export["campaign_steps"], selected_export["campaign_brief"],
        plan, plan.get("system_design"), lifecycle="selected",
    )
    design = merge_complete_design(
        campaign.campaign_id, plan["plan_id"], selected_export["campaign_steps"], plan["system_design"],
    )
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    machine_path = output_directory / "clay_system_preview.json"
    guide_path = output_directory / "clay_execution_preview.md"
    review_path = output_directory / "semantic_review.json"
    if any(path.exists() for path in (machine_path, guide_path, review_path)):
        raise ValueError("Semantic preview output already exists; do not overwrite audit history")
    selected_sha256 = _json_sha256(selected_export)
    design_sha256 = _json_sha256(design)
    review = {
        "campaign_id": campaign.campaign_id,
        "campaign_identity_sha256": selected_export["campaign_identity_sha256"],
        "plan_selection_id": selected.plan_selection_id,
        "selected_plan_sha256": selected_sha256,
        "design_sha256": design_sha256,
        "status": "automated_checks_passed_pending_owner_confirmation",
        "automated_checks": [
            "campaign_identity", "operational_specificity", "lifecycle_assumptions",
            "human_machine_equivalence", "cost_and_action_math", "step_11_policy",
        ],
        "approved_by": None,
    }
    machine_path.write_text(json.dumps({"status": "preview_not_frozen", **design}, indent=2) + "\n")
    guide_path.write_text(render_operator_guide(
        campaign, selected_export, design, "PREVIEW-NOT-FROZEN",
        "Semantic preview passed automated checks; owner confirmation is required before freezing.",
    ))
    review_path.write_text(json.dumps(review, indent=2, sort_keys=True) + "\n")
    return {"preview_design": machine_path, "operator_preview": guide_path, "semantic_review": review_path}


def approve_system_preview(review_path: Union[Path, str], approved_by: str,
                           output_path: Union[Path, str]) -> Path:
    """Record the human pre-freeze review without mutating the preview."""
    if not approved_by.strip():
        raise ValueError("Semantic preview approval requires approved_by")
    review = json.loads(Path(review_path).read_text())
    if review.get("status") != "automated_checks_passed_pending_owner_confirmation":
        raise ValueError("Only a pending semantic preview can be approved")
    target = Path(output_path)
    if target.exists():
        raise ValueError("Semantic approval output already exists; do not overwrite audit history")
    approved = {
        **review, "status": "approved_for_freeze", "approved_by": approved_by.strip(),
        "approved_at": now_utc(),
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x") as handle:
        handle.write(json.dumps(approved, indent=2, sort_keys=True) + "\n")
    return target


def _json_sha256(value: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _validate_semantic_approval(review: Dict[str, Any], campaign: CampaignVersion,
                                selected: Dict[str, Any], design: Dict[str, Any]) -> None:
    if review.get("status") != "approved_for_freeze" or not str(review.get("approved_by", "")).strip():
        raise ValueError("system-build requires an owner-approved semantic preview")
    expected = {
        "campaign_id": campaign.campaign_id,
        "campaign_identity_sha256": selected["campaign_identity_sha256"],
        "plan_selection_id": selected["plan_selection_id"],
        "selected_plan_sha256": _json_sha256(selected),
        "design_sha256": _json_sha256(design),
    }
    for field, value in expected.items():
        if review.get(field) != value:
            raise ValueError("Semantic preview approval does not match the selected design: {}".format(field))


def _render(campaign: CampaignVersion, selected: Dict[str, Any], design: Dict[str, Any], design_id: str) -> str:
    """Backward-compatible private entry point; human rendering is canonical."""
    return render_operator_guide(
        campaign, selected, design, design_id,
        "Validated pre-execution design; Clay has not run and no assurance decision exists.",
    )
