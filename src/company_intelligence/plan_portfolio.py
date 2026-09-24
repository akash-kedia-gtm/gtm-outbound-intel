"""Atomic pre-execution strategy portfolios for one selected campaign.

Every route is designed through conditional Steps 6–10 and an assumed Step 11
policy before human selection. Nothing here authorizes Clay execution.
"""

from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Union

from .catalogue.loader import load_bundled_canonical_catalogue
from .catalogue.audit import validate_catalogue_audit
from .catalogue.ai_models import load_bundled_clay_use_ai_costs
from .framework_workflow import review_case
from .schemas import CampaignBrief, CampaignPlanSelection, CampaignSelection, CampaignVersion
from .storage import CompanyIntelligenceStore
from .strategy_design import validate_pre_execution_strategy
from .human_reporting import render_composite_decision_memo
from .governance import (
    campaign_identity_sha256, validate_composition_review, validate_pathway_candidates,
)


BRIEF_REQUIRED = {
    "product_offer", "target_company_context", "objective", "company_decision",
    "prediction_target", "target_company_filters", "target_designations",
    "evidence_requirements", "freshness_rules", "qualification_rules",
    "rejection_rules", "review_rules", "downstream_intent", "volume_and_budget",
    "quality_assurance",
}

PLAN_REQUIRED = {
    "plan_id", "name", "summary", "approach", "evidence_steps",
    "decision_steps", "expected_coverage", "strengths", "limitations", "risks",
    "qa_steps", "stop_rules", "clay_actions_per_row", "action_estimate_basis", "source_cost",
    "system_design",
}


def exceeds_cap(value: float, cap: Any) -> bool:
    """Explicit no_limit removes a hard ceiling, never the cost estimate."""
    return cap != "no_limit" and value > cap


def create_execution_plan_portfolio(
    selected_campaign_path: Union[Path, str],
    portfolio_input_path: Union[Path, str],
    output_directory: Union[Path, str],
) -> Dict[str, Path]:
    """Create a complete brief and at least two comparable execution plans."""
    campaign = CampaignVersion.from_dict(json.loads(Path(selected_campaign_path).read_text()))
    payload = json.loads(Path(portfolio_input_path).read_text())
    brief = payload.get("campaign_brief", {})
    campaign_steps = payload.get("campaign_steps")
    causal_review = payload.get("causal_review")
    route_space_review = payload.get("route_space_review")
    plans = payload.get("execution_plans", [])
    _validate_brief(brief)
    _validate_campaign_steps(campaign_steps, campaign, brief)
    _validate_causal_review(causal_review, campaign_steps)
    if len(plans) < 2:
        raise ValueError("An execution-plan portfolio requires at least two complete plans")
    _validate_route_space_review(route_space_review, plans, campaign_steps)

    catalogue = load_bundled_canonical_catalogue()
    validate_catalogue_audit(route_space_review.get("catalogue_audit"), catalogue,
                             {item["id"] for item in campaign_steps["5"]["requirements"]}, plans)
    capabilities = {item.x_id: item for item in catalogue}
    ai_models = load_bundled_clay_use_ai_costs()
    requirement_ids = {item["id"] for item in campaign_steps["5"]["requirements"]}
    normalized_plans = [_normalize_plan(item, capabilities, ai_models, requirement_ids) for item in plans]
    for item in normalized_plans:
        validate_pre_execution_strategy(campaign_steps, brief, item, item["system_design"])
    validate_composition_review(route_space_review, normalized_plans)
    budget = brief["volume_and_budget"]
    over_budget = [
        item["plan_id"] for item in normalized_plans
        if (exceeds_cap(item["cost_model"]["worst_case_credits_per_row"], budget["maximum_credits_per_row"])
            or exceeds_cap(item["cost_model"]["worst_case_pilot_credits"], budget["maximum_data_credits"])
            or exceeds_cap(item["cost_model"]["worst_case_pilot_actions"], budget["maximum_clay_actions"])
            or item["cost_model"]["pilot_rows"] > budget["pilot_rows"])
    ]
    if over_budget:
        raise ValueError("Execution plans exceed the campaign credit cap: {}".format(", ".join(over_budget)))
    ids = [item["plan_id"] for item in normalized_plans]
    if len(ids) != len(set(ids)):
        raise ValueError("Execution plan IDs must be unique")

    normalized_brief = dict(brief)
    normalized_brief.update({
        "campaign_id": campaign.campaign_id,
        "campaign_name": campaign.name,
        "campaign_hypothesis": campaign.hypothesis,
        "status": "preliminary_for_plan_comparison",
    })
    identity_sha256 = campaign_identity_sha256(campaign, normalized_brief)
    normalized_brief["campaign_identity_sha256"] = identity_sha256
    portfolio = {
        "campaign_id": campaign.campaign_id,
        "campaign_name": campaign.name,
        "campaign_identity_sha256": identity_sha256,
        "campaign_brief": normalized_brief,
        "campaign_steps": campaign_steps,
        "causal_review": causal_review,
        "route_space_review": route_space_review,
        "execution_plans": normalized_plans,
        "scope": "complete_pre_execution_strategy_options",
        "selection": {"status": "pending_human_selection", "selected_plan_id": None},
        "workflow_status": {
            "stage": "route_selection_pending",
            "validated": ["campaign_steps_0_5", "catalogue_audit", "minimum_15_pathways", "route_composition", "route_comparison", "operational_specificity", "all_candidate_steps_6_10", "all_candidate_step_11_policies"],
            "not_yet_complete": ["owner_route_selection", "selected_design_freeze", "live_clay_execution", "evidence_assessment"],
        },
    }

    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    brief_json = output_directory / "holistic_campaign_brief.json"
    brief_md = output_directory / "holistic_campaign_brief.md"
    portfolio_json = output_directory / "execution_plan_portfolio.json"
    portfolio_md = output_directory / "execution_plan_portfolio.md"
    composition_md = output_directory / "composite_route_decision_memo.md"
    brief_json.write_text(json.dumps(normalized_brief, indent=2, sort_keys=True) + "\n")
    brief_md.write_text(_render_brief(normalized_brief, campaign_steps, causal_review))
    portfolio_json.write_text(json.dumps(portfolio, indent=2, sort_keys=True) + "\n")
    portfolio_md.write_text(_render_portfolio(portfolio))
    composition_md.write_text(render_composite_decision_memo(portfolio))
    return {
        "brief_json": brief_json, "brief": brief_md,
        "portfolio_json": portfolio_json, "portfolio": portfolio_md,
        "composition_memo": composition_md,
    }


def select_execution_plan(
    portfolio_path: Union[Path, str], plan_id: str, output_path: Union[Path, str],
    database_path: Union[Path, str], selected_by: str,
) -> Path:
    """Persist one human-selected route for an exact campaign version."""
    if not selected_by or not selected_by.strip():
        raise ValueError("A human plan selector is required")
    target = Path(output_path)
    if target.exists():
        raise ValueError("Selected plan output already exists; do not overwrite a prior choice")
    portfolio = json.loads(Path(portfolio_path).read_text())
    if portfolio.get("selection", {}).get("status") != "pending_human_selection":
        raise ValueError("This execution-plan portfolio has already been selected")
    store = CompanyIntelligenceStore(database_path)
    campaign = store.get(CampaignVersion, portfolio.get("campaign_id", ""))
    if campaign is None or not campaign.selection_id:
        raise ValueError("Plan selection requires a stored human-selected campaign")
    campaign_selection = store.get(CampaignSelection, campaign.selection_id)
    selected_names = [] if campaign_selection is None else list(campaign_selection.selected_campaign_names)
    if campaign_selection is not None and not selected_names and campaign_selection.selected_campaign_name:
        selected_names.append(campaign_selection.selected_campaign_name)
    if (campaign_selection is None or campaign_selection.status != "selected"
            or campaign.name not in selected_names
            or campaign_selection.client_id != campaign.client_id):
        raise ValueError("Plan selection requires the exact human-selected campaign")
    if portfolio.get("campaign_name") != campaign.name:
        raise ValueError("Plan portfolio belongs to a different campaign")
    brief = portfolio.get("campaign_brief", {})
    _validate_brief(brief)
    _validate_campaign_steps(portfolio.get("campaign_steps"), campaign, brief)
    _validate_causal_review(portfolio.get("causal_review"), portfolio["campaign_steps"])
    stored_briefs = store.list_by(CampaignBrief, "campaign_id", campaign.campaign_id)
    if len(stored_briefs) != 1:
        raise ValueError("Plan selection requires one stored campaign brief")
    stored_brief = stored_briefs[0]
    for key in ("product_offer", "target_company_context", "objective",
                "company_decision", "prediction_target"):
        if brief.get(key) != getattr(stored_brief, key):
            raise ValueError("Holistic plan brief differs from selected campaign: {}".format(key))
    if (brief.get("campaign_id") != campaign.campaign_id
            or brief.get("campaign_name") != campaign.name
            or brief.get("campaign_hypothesis") != campaign.hypothesis):
        raise ValueError("Holistic plan brief belongs to a different campaign version")
    plans = portfolio.get("execution_plans", [])
    if len(plans) < 2:
        raise ValueError("Plan selection requires at least two reviewed alternatives")
    _validate_route_space_review(portfolio.get("route_space_review"), plans, portfolio["campaign_steps"])
    catalogue = load_bundled_canonical_catalogue()
    validate_catalogue_audit(portfolio["route_space_review"].get("catalogue_audit"), catalogue,
                             {item["id"] for item in portfolio["campaign_steps"]["5"]["requirements"]}, plans)
    capabilities = {item.x_id: item for item in catalogue}
    ai_models = load_bundled_clay_use_ai_costs()
    requirement_ids = {item["id"] for item in portfolio["campaign_steps"]["5"]["requirements"]}
    normalized = [_normalize_plan(item, capabilities, ai_models, requirement_ids) for item in plans]
    for item in normalized:
        validate_pre_execution_strategy(
            portfolio["campaign_steps"], brief, item, item["system_design"], lifecycle="selected",
        )
    validate_composition_review(portfolio["route_space_review"], normalized)
    if normalized != plans:
        raise ValueError("Plan portfolio costs or capabilities changed after review")
    if len({item["plan_id"] for item in plans}) != len(plans):
        raise ValueError("Execution plan IDs must be unique")
    expected_identity = campaign_identity_sha256(campaign, brief)
    if portfolio.get("campaign_identity_sha256") != expected_identity:
        raise ValueError("Plan portfolio campaign identity hash differs from the selected campaign")
    budget = brief["volume_and_budget"]
    if any((exceeds_cap(item["cost_model"]["worst_case_credits_per_row"], budget["maximum_credits_per_row"])
            or exceeds_cap(item["cost_model"]["worst_case_pilot_credits"], budget["maximum_data_credits"])
            or exceeds_cap(item["cost_model"]["worst_case_pilot_actions"], budget["maximum_clay_actions"])
            or item["cost_model"]["pilot_rows"] > budget["pilot_rows"])
           for item in plans):
        raise ValueError("Plan portfolio exceeds the campaign credit cap")
    if store.list_by(CampaignPlanSelection, "campaign_id", campaign.campaign_id):
        raise ValueError("This campaign version already has a selected plan; use a new campaign version")
    selected = next(
        (item for item in plans if item["plan_id"] == plan_id), None
    )
    if selected is None:
        raise ValueError("Selected plan must be one of the reviewed execution plans")
    result = {
        "campaign_id": portfolio["campaign_id"],
        "campaign_name": portfolio["campaign_name"],
        "campaign_identity_sha256": expected_identity,
        "campaign_brief": portfolio["campaign_brief"],
        "campaign_steps": portfolio["campaign_steps"],
        "route_space_review": portfolio["route_space_review"],
        "selected_plan": selected,
        "plan_selection": {"status": "selected", "selected_plan_id": plan_id},
        "workflow_status": {
            "stage": "selected_design_ready_to_freeze",
            "validated": ["campaign_identity", "campaign_steps_0_5", "catalogue_audit", "minimum_15_pathways", "route_composition", "route_comparison", "operational_specificity", "all_candidate_steps_6_10", "all_candidate_step_11_policies", "owner_route_selection"],
            "not_yet_complete": ["selected_design_freeze", "live_clay_execution", "evidence_assessment"],
        },
        "scope": "selected_complete_pre_execution_strategy_not_credit_approval",
    }
    digest = _selection_digest(result)
    selection = store.save(CampaignPlanSelection(
        campaign_id=campaign.campaign_id, campaign_version=campaign.version,
        selected_plan_id=plan_id, selected_export=result, content_sha256=digest,
        selected_by=selected_by.strip(),
    ))
    result = {**result, "plan_selection_id": selection.plan_selection_id}
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x") as handle:
        handle.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return target


def _selection_digest(value: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def require_selected_plan(store: CompanyIntelligenceStore, campaign_id: str,
                          plan_selection_id: str) -> CampaignPlanSelection:
    campaign = store.get(CampaignVersion, campaign_id)
    selection = store.get(CampaignPlanSelection, plan_selection_id)
    if (campaign is None or selection is None or selection.campaign_id != campaign_id
            or selection.campaign_version != campaign.version):
        raise ValueError("Company case requires a selected plan for this exact campaign version")
    if selection.content_sha256 != _selection_digest(selection.selected_export):
        raise ValueError("Stored selected plan has changed since human selection")
    if (selection.selected_export.get("plan_selection", {}).get("selected_plan_id")
            != selection.selected_plan_id):
        raise ValueError("Stored selected plan ID no longer matches its approval")
    return selection


def validate_selected_plan_export(selection: CampaignPlanSelection, export: Dict[str, Any]) -> None:
    supplied = dict(export)
    if supplied.pop("plan_selection_id", None) != selection.plan_selection_id:
        raise ValueError("Selected plan export has the wrong plan selection ID")
    if supplied != selection.selected_export:
        raise ValueError("Selected plan export differs from the stored human choice")


def _validate_brief(brief: Dict[str, Any]) -> None:
    missing = BRIEF_REQUIRED - set(brief)
    if missing:
        raise ValueError("Holistic campaign brief is missing: {}".format(", ".join(sorted(missing))))
    list_fields = [
        "target_company_filters", "target_designations", "evidence_requirements",
        "qualification_rules", "rejection_rules", "review_rules", "downstream_intent",
        "quality_assurance",
    ]
    for name in list_fields:
        if not brief.get(name):
            raise ValueError("Holistic campaign brief requires a non-empty {}".format(name))
    freshness = brief["freshness_rules"]
    if not isinstance(freshness, dict) or not freshness:
        raise ValueError("Freshness rules must describe the campaign's relevant evidence window")
    if "minimum_days_since_posted" in freshness:
        minimum = freshness["minimum_days_since_posted"]
        maximum = freshness.get("maximum_days_since_posted")
        if not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 0:
            raise ValueError("Minimum days since posted cannot be negative")
        if maximum is not None and (not isinstance(maximum, int) or isinstance(maximum, bool)):
            raise ValueError("Maximum days since posted must be an integer or omitted")
        if maximum is not None and maximum < minimum:
            raise ValueError("Maximum days since posted cannot be below the minimum")
    budget = brief["volume_and_budget"]
    required_budget = {"pilot_rows", "maximum_credits_per_row", "maximum_data_credits", "maximum_clay_actions"}
    if not required_budget.issubset(budget):
        raise ValueError("Budget fields must be explicit; use no_limit when the owner sets no ceiling")
    if not isinstance(budget["pilot_rows"], int) or isinstance(budget["pilot_rows"], bool) or budget["pilot_rows"] < 1:
        raise ValueError("Pilot rows must be a positive integer")
    for key in ("maximum_credits_per_row", "maximum_data_credits", "maximum_clay_actions"):
        value = budget[key]
        if value != "no_limit" and (not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0):
            raise ValueError("{} must be a non-negative number or no_limit".format(key))


def _validate_campaign_steps(steps: Any, campaign: CampaignVersion, brief: Dict[str, Any]) -> None:
    if not isinstance(steps, dict) or set(steps) != {str(i) for i in range(6)}:
        raise ValueError("Plan comparison requires complete campaign Steps 0–5")
    step1 = steps["1"]
    for step_field, brief_field in (("offer", "product_offer"), ("target_context", "target_company_context"),
                                    ("objective", "objective"), ("company_decision", "company_decision"),
                                    ("prediction", "prediction_target")):
        if step1.get(step_field) != brief[brief_field]:
            raise ValueError("Campaign Step 1 differs from holistic brief: {}".format(step_field))
    audit = review_case({"case_id": "campaign-plan-design", "steps": steps}, campaign.to_dict())
    if audit["complete_through"] < 5:
        incomplete = next(item for item in audit["ledger"] if item["status"] != "complete")
        raise ValueError("Plan comparison is missing campaign Step {}: {}".format(incomplete["step"], incomplete["note"]))
    requirements = steps["5"]["requirements"]
    if (any(not isinstance(item, dict) for item in brief["evidence_requirements"])
            or {item.get("id") for item in brief["evidence_requirements"]} != {item["id"] for item in requirements}):
        raise ValueError("Holistic brief must include each exact Step 5 requirement ID")
    for requirement in requirements:
        for field in ("source_type", "decision_impact"):
            if not isinstance(requirement.get(field), str) or not requirement[field].strip():
                raise ValueError("Step 5 requirement {} needs {}".format(requirement["id"], field))
        fact = requirement["fact_needed"].strip()
        if len(fact.split()) < 5 or fact.casefold() in {
            "source-backed proof of the relevant workflow",
            "precise factual proof for each pathway",
            "proof of relevant workflow",
        }:
            raise ValueError("Step 5 requirement {} must name a specific fact, not a placeholder".format(requirement["id"]))


def _validate_causal_review(review: Any, steps: Dict[str, Any]) -> None:
    """Require an explicit counterfactual audit, without pretending code judges truth."""
    if not isinstance(review, list) or len(review) != len(steps["3"]["conditions"]):
        raise ValueError("Causal review must examine every Step 3 condition")
    ids = {item["id"] for item in steps["3"]["conditions"]}
    if any(not isinstance(item, dict) for item in review) or {item.get("condition_id") for item in review} != ids:
        raise ValueError("Causal review must match the exact Step 3 condition IDs")
    for item in review:
        for field in ("counterfactual", "outcome_dependency", "proxy_risk"):
            if not isinstance(item.get(field), str) or len(item[field].split()) < 4:
                raise ValueError("Causal review {} needs a substantive {}".format(item["condition_id"], field))
        if item.get("verdict") != "necessary":
            raise ValueError("A supporting proxy cannot be recorded as a necessary condition")


def _validate_route_space_review(review: Any, plans: List[Dict[str, Any]],
                                 steps: Dict[str, Any]) -> None:
    """Make the route search auditable; code cannot prove every route was imagined."""
    if not isinstance(review, dict):
        raise ValueError("Route-space review is required before plan selection")
    for field in ("generation_basis", "closure_reason"):
        if not isinstance(review.get(field), str) or len(review[field].split()) < 5:
            raise ValueError("Route-space review needs a substantive {}".format(field))
    dimensions = review.get("comparison_dimensions")
    required_dimensions = {"evidence_coverage", "source_quality", "cost", "manual_effort", "failure_modes"}
    if (not isinstance(dimensions, list) or any(not isinstance(x, str) for x in dimensions)
            or set(dimensions) != required_dimensions or len(dimensions) != len(required_dimensions)):
        raise ValueError("Route-space review must compare coverage, source quality, cost, manual effort, and failure modes")
    if review.get("unassessed_candidates") != []:
        raise ValueError("Resolve all known candidate routes before asking the owner to choose")
    candidates = review.get("candidates")
    if not isinstance(candidates, list) or len(candidates) < 2:
        raise ValueError("Route-space review needs the considered candidate routes")
    plan_ids = {item["plan_id"] for item in plans}
    requirement_ids = {item["id"] for item in steps["5"]["requirements"]}
    validate_pathway_candidates(review, requirement_ids)
    seen = set()
    included = set()
    for item in candidates:
        if not isinstance(item, dict) or not isinstance(item.get("route_id"), str) or not item["route_id"].strip():
            raise ValueError("Every considered route needs a route_id")
        route_id = item["route_id"]
        if route_id in seen:
            raise ValueError("Considered route IDs must be unique")
        seen.add(route_id)
        linked = item.get("requirement_ids")
        if (not isinstance(linked, list) or not linked or any(not isinstance(x, str) for x in linked)
                or not set(linked).issubset(requirement_ids)):
            raise ValueError("Every considered route must cite exact Step 5 requirement IDs")
        for field in ("distinctive_axis", "assessment_reason"):
            if not isinstance(item.get(field), str) or len(item[field].split()) < 4:
                raise ValueError("Considered route {} needs a substantive {}".format(route_id, field))
        assessments = item.get("dimension_assessment")
        if (not isinstance(assessments, dict) or not required_dimensions.issubset(assessments)
                or any(not isinstance(assessments[key], str) or len(assessments[key].split()) < 3
                       for key in required_dimensions)):
            raise ValueError("Considered route {} must assess every comparison dimension".format(route_id))
        disposition = item.get("disposition")
        if disposition == "included":
            included.add(route_id)
        elif disposition not in {"infeasible", "redundant", "outside_scope"}:
            raise ValueError("A feasible distinct route must be included as a full costed plan")
    if included != plan_ids:
        raise ValueError("Every included viable route needs one full costed plan, with no unreviewed plan")


def _normalize_plan(plan: Dict[str, Any], capabilities: Dict[str, Any], ai_models: Any,
                    requirement_ids: set[str]) -> Dict[str, Any]:
    missing = PLAN_REQUIRED - set(plan)
    if missing:
        raise ValueError("Execution plan is missing: {}".format(", ".join(sorted(missing))))
    if not plan["evidence_steps"] or not plan["decision_steps"]:
        raise ValueError("Every execution plan requires evidence and decision steps")
    if not isinstance(plan["action_estimate_basis"], str) or not plan["action_estimate_basis"].strip():
        raise ValueError("Clay Action estimate needs an explicit basis")

    evidence_cost = 0.0
    evidence_fixed_cost = 0.0
    normalized_evidence = []
    action_ids = set()
    for step in plan["evidence_steps"]:
        action_id = step.get("action_id")
        if not isinstance(action_id, str) or not action_id.strip() or action_id in action_ids:
            raise ValueError("Every configured Clay X use needs a unique action_id")
        action_ids.add(action_id)
        linked = step.get("requirement_ids")
        if (not isinstance(linked, list) or not linked or any(not isinstance(x, str) for x in linked)
                or not set(linked).issubset(requirement_ids)
                or len(linked) != len(set(linked)) or not step.get("why_this_x_answers_requirement")):
            raise ValueError("Every Clay X must name exact Step 5 requirement IDs and explain its evidence fit")
        capability = capabilities.get(step.get("x_id"))
        if capability is None:
            raise ValueError("Unknown canonical X_ID: {}".format(step.get("x_id")))
        if capability.applies_to.casefold() not in {"company", "both"}:
            raise ValueError("{} does not apply to Company records".format(capability.x_id))
        assumption = step.get("cost_assumption")
        if capability.estimated_cost is not None and capability.cost_unit == "credits_per_row":
            if assumption not in (None, {}):
                if (assumption.get("pricing_status") != "catalogue_fixed"
                        or assumption.get("data_credits_per_row") != capability.estimated_cost
                        or assumption.get("fixed_data_credits", 0) != 0):
                    raise ValueError("{} fixed catalogue cost cannot be overridden".format(capability.x_id))
            assumption = {
                "pricing_status": "catalogue_fixed",
                "data_credits_per_row": capability.estimated_cost,
                "fixed_data_credits": 0,
                "basis": "Canonical catalogue fixed credits-per-row value",
            }
        else:
            if not isinstance(assumption, dict) or assumption.get("pricing_status") != "verified_normalized_cost":
                raise ValueError("{} needs a verified normalized cost for its {} pricing".format(
                    capability.x_id, capability.cost_unit or "unpriced"))
            for field in ("basis", "verification_source", "verified_at"):
                if not isinstance(assumption.get(field), str) or not assumption[field].strip():
                    raise ValueError("{} verified cost needs {}".format(capability.x_id, field))
            per_row = assumption.get("data_credits_per_row")
            fixed = assumption.get("fixed_data_credits", 0)
            if any(not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0
                   for value in (per_row, fixed)):
                raise ValueError("{} verified normalized cost must be non-negative".format(capability.x_id))
        evidence_cost += assumption["data_credits_per_row"]
        evidence_fixed_cost += assumption.get("fixed_data_credits", 0)
        normalized_evidence.append({
            **step,
            "canonical_name": capability.canonical_name,
            "provider": capability.provider,
            "credits_per_row": assumption["data_credits_per_row"],
            "fixed_credits": assumption.get("fixed_data_credits", 0),
            "cost_assumption": assumption,
        })

    decision_cost = 0.0
    for step in plan["decision_steps"]:
        mode = step.get("mode")
        if mode not in {"formula", "ai"}:
            raise ValueError("Clay decision steps must use a formula or Clay AI column")
        if not step.get("purpose") or not step.get("run_condition"):
            raise ValueError("Every decision step needs a purpose and run condition")
        cost = float(step.get("credits_per_processed_row", 0))
        if mode == "formula":
            if cost != 0 or not step.get("deterministic_rule"):
                raise ValueError("Formula steps must be free and state their deterministic rule")
        else:
            if cost < 0 or not step.get("why_formula_is_insufficient"):
                raise ValueError("Paid semantic steps must explain why a formula is insufficient")
            if mode == "ai":
                if not step.get("model"):
                    raise ValueError("AI decision steps require an exact stored Clay model name")
                expected = ai_models.require_model(step["model"]).credits_per_row
                if cost != expected:
                    raise ValueError(
                        "AI cost for {} must match the stored snapshot: {}".format(step["model"], expected)
                    )
            decision_cost += cost

    source_cost = plan["source_cost"]
    if not isinstance(source_cost, dict) or source_cost.get("verification_status") != "verified":
        raise ValueError("Find Companies/source pricing must be verified before a route is called fully costed")
    for field in ("basis", "verification_source"):
        if not isinstance(source_cost.get(field), str) or len(source_cost[field].split()) < 3:
            raise ValueError("Verified source cost needs a substantive {}".format(field))
    if not isinstance(source_cost.get("verified_at"), str) or not source_cost["verified_at"].strip():
        raise ValueError("Verified source cost needs verified_at")
    source_per_row = source_cost.get("data_credits_per_row")
    source_fixed = source_cost.get("fixed_data_credits", 0)
    if any(not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0
           for value in (source_per_row, source_fixed)):
        raise ValueError("Verified source cost needs non-negative per-row and fixed Data Credits")
    source_actions = source_cost.get("clay_actions_per_row")
    if not isinstance(source_actions, int) or isinstance(source_actions, bool) or source_actions < 0:
        raise ValueError("Verified source cost needs a non-negative Clay Actions estimate")
    worst_case = source_per_row + evidence_cost + decision_cost
    pilot_rows = int(plan.get("pilot_rows", 10))
    normalized = dict(plan)
    normalized["evidence_steps"] = normalized_evidence
    normalized["cost_model"] = {
        "evidence_credits_per_row": evidence_cost,
        "evidence_fixed_credits": evidence_fixed_cost,
        "source_credits_per_row": source_per_row,
        "source_fixed_credits": source_fixed,
        "source_clay_actions_per_row": source_actions,
        "decision_credits_per_eligible_row": decision_cost,
        "worst_case_credits_per_row": worst_case,
        "pilot_rows": pilot_rows,
        "worst_case_pilot_credits": worst_case * pilot_rows + source_fixed + evidence_fixed_cost,
        "scenario_credits": {str(rows): worst_case * rows + source_fixed + evidence_fixed_cost for rows in (10, 100, 1000)},
        "formula_steps_are_credit_free": True,
    }
    actions = plan.get("clay_actions_per_row")
    if not isinstance(actions, int) or isinstance(actions, bool) or actions < 1:
        raise ValueError("Each Clay plan needs a positive Clay Actions estimate per row")
    if actions < source_actions:
        raise ValueError("Total Clay Actions per row cannot exclude the verified source actions")
    normalized["cost_model"]["clay_actions_per_row"] = actions
    normalized["cost_model"]["worst_case_pilot_actions"] = actions * pilot_rows
    return normalized


def _render_brief(brief: Dict[str, Any], campaign_steps: Dict[str, Any],
                  causal_review: List[Dict[str, Any]]) -> str:
    lines = [
        "# Holistic Campaign Brief", "", "## Campaign", "",
        "- Name: {}".format(brief["campaign_name"]),
        "- Hypothesis: {}".format(brief["campaign_hypothesis"]),
        "- Offer: {}".format(brief["product_offer"]),
        "- Objective: {}".format(brief["objective"]),
        "- Company decision: {}".format(brief["company_decision"]),
        "- Prediction target: {}".format(brief["prediction_target"]),
        "", "## Target companies", "", brief["target_company_context"], "",
    ]
    for item in brief["target_company_filters"]:
        lines.append("- **{}** {} **{}** — {}".format(
            item["field"], item["operator"], item["value"], item["reason"]
        ))
    lines.extend(["", "## Eventual target designations", ""])
    lines.extend("- {}".format(item) for item in brief["target_designations"])
    freshness = brief["freshness_rules"]
    lines.extend(["", "## Evidence and freshness", ""])
    if "minimum_days_since_posted" in freshness:
        maximum = freshness.get("maximum_days_since_posted")
        window = ("{}+ days since posted (no upper limit)".format(freshness["minimum_days_since_posted"])
                  if maximum is None else "{}–{} days since posted".format(
                      freshness["minimum_days_since_posted"], maximum))
        lines.append("- Job-posting window: " + window)
    for key, value in freshness.items():
        if key not in {"minimum_days_since_posted", "maximum_days_since_posted"}:
            lines.append("- {}: {}".format(key.replace("_", " ").title(), value))
    lines.extend("- {}".format(item.get("requirement", item)) for item in brief["evidence_requirements"])
    for title, key in [
        ("Advance rules", "qualification_rules"), ("Reject rules", "rejection_rules"),
        ("Human-review rules", "review_rules"), ("Downstream intent", "downstream_intent"),
        ("Quality assurance", "quality_assurance"),
    ]:
        lines.extend(["", "## {}".format(title), ""])
        lines.extend("- {}".format(item) for item in brief[key])
    lines.extend(["", "## Causal review of necessary conditions", ""])
    for item in causal_review:
        lines.extend(["### {} — {}".format(item["condition_id"], item["verdict"]), "",
                      "- Counterfactual: {}".format(item["counterfactual"]),
                      "- Outcome dependency: {}".format(item["outcome_dependency"]),
                      "- Proxy risk: {}".format(item["proxy_risk"]), ""])
    lines.extend(["", "## Planning budget", "",
                  "- Per-row ceiling: {}".format(brief["volume_and_budget"]["maximum_credits_per_row"]),
                  "- Data Credit ceiling: {}".format(brief["volume_and_budget"]["maximum_data_credits"]),
                  "- Clay Action ceiling: {}".format(brief["volume_and_budget"]["maximum_clay_actions"]),
                  "- Pilot rows (planning scenario): {}".format(brief["volume_and_budget"]["pilot_rows"]),
                  "- An uncapped plan is not permission to spend.",
                  "", "## Canonical campaign reasoning", ""])
    _append_campaign_steps_plain(lines, campaign_steps)
    lines.extend(["", "## Scope boundary", "",
                  "This brief may name eventual buyer designations, but this Company Intelligence slice does not find or enrich people.", "",
                  "## Stage status", "", "| Category | Items |", "| --- | --- |",
                  "| Achieved | Steps 0–5 causal design and budget context |",
                  "| Not achieved | Route selection, selected-design freeze, Clay execution, and evidence assessment |",
                  "| Blocked | None |",
                  "| Awaiting owner authority | Exact route selection after the full portfolio review |", ""])
    return "\n".join(lines)


def _render_portfolio(portfolio: Dict[str, Any]) -> str:
    audit_rows = portfolio["route_space_review"]["catalogue_audit"]["assessments"]
    audit_counts = {status: sum(row["disposition"] == status for row in audit_rows)
                    for status in ("candidate", "feasibility_gap", "not_relevant")}
    lines = [
        "# Execution Plan Portfolio", "",
        "Campaign: **{}**".format(portfolio["campaign_name"]), "",
        "Status: **Complete pre-execution Steps 0–11 strategy options awaiting human selection**.",
        "Validated: **shared Steps 0–5, full catalogue audit, at least 15 pathways, route composition, operational specificity, and every route's conditional Steps 6–10 plus Step 11 policy**.",
        "Not complete: **owner route selection, semantic preview approval, selected-design freeze, live Clay execution, and evidence assessment**.",
        "Step 11 is an assumed policy, not a reasonable-assurance conclusion. Do not run enrichments yet.", "",
        "## Shared causal design — Steps 0–5", "",
        "These steps apply unchanged to every strategy below.", "",
    ]
    _append_campaign_steps_plain(lines, portfolio["campaign_steps"])
    lines.extend([
        "## Route-space review", "",
        "- Generation basis: {}".format(portfolio["route_space_review"]["generation_basis"]),
        "- Catalogue audit: {} Company/Both capabilities accounted for; SHA-256 {}".format(
            len(audit_rows),
            portfolio["route_space_review"]["catalogue_audit"]["inventory_sha256"]),
        "- Catalogue dispositions: {} cost-resolved candidates, {} feasibility gaps, {} not relevant.".format(
            audit_counts["candidate"], audit_counts["feasibility_gap"], audit_counts["not_relevant"]),
        "- This verifies inventory coverage and recorded assessments, not the correctness of semantic judgments or every possible route.",
        "- Comparison dimensions: {}".format(", ".join(portfolio["route_space_review"]["comparison_dimensions"])),
        "- Closure rationale: {}".format(portfolio["route_space_review"]["closure_reason"]), "",
        "- Evidence pathways assessed before composition: {}".format(
            len(portfolio["route_space_review"]["pathway_candidates"])
        ),
        "- Recommended composite: {}".format(
            portfolio["route_space_review"]["composition_review"]["recommended_plan_id"]
        ), "",
    ])
    for candidate in portfolio["route_space_review"]["candidates"]:
        lines.append("- **{}** (`{}`; Step 5: {}): {} — {}".format(
            candidate["route_id"], candidate["disposition"], ", ".join(candidate["requirement_ids"]),
            candidate["distinctive_axis"], candidate["assessment_reason"]
        ))
        for dimension in portfolio["route_space_review"]["comparison_dimensions"]:
            lines.append("  - {}: {}".format(dimension.replace("_", " ").title(),
                                            candidate["dimension_assessment"][dimension]))
    lines.append("")
    for index, plan in enumerate(portfolio["execution_plans"], start=1):
        cost = plan["cost_model"]
        lines.extend([
            "## {}. {} (`{}`)".format(index, plan["name"], plan["plan_id"]), "",
            plan["summary"], "", "- Approach: {}".format(plan["approach"]),
            "- Expected coverage: {}".format(plan["expected_coverage"]),
            "- Worst case: {:.2f} credits/company".format(cost["worst_case_credits_per_row"]),
            "- Find Companies/source component: {:.2f} credits/company + {:.2f} fixed credits; {} Clay Actions/company (verified {} from {}).".format(
                cost["source_credits_per_row"], cost["source_fixed_credits"],
                cost["source_clay_actions_per_row"], plan["source_cost"]["verified_at"],
                plan["source_cost"]["verification_source"]),
            "- 10 / 100 / 1,000 rows: {:.2f} / {:.2f} / {:.2f} credits".format(
                cost["scenario_credits"]["10"], cost["scenario_credits"]["100"],
                cost["scenario_credits"]["1000"],
            ), "", "### Evidence", "",
        ])
        if "clay_actions_per_row" in cost:
            lines.append("- Clay Actions: {} per row; {} for the {}-row pilot".format(
                cost["clay_actions_per_row"], cost["worst_case_pilot_actions"], cost["pilot_rows"]
            ))
            lines.append("- Action estimate basis: {}".format(plan["action_estimate_basis"]))
        for step in plan["evidence_steps"]:
            lines.append("- {} (`{}`): {} credits/row; {}".format(
                step["canonical_name"], step["x_id"], step["credits_per_row"], step["purpose"]
            ))
        lines.extend(["", "### Decision route", ""])
        for step in plan["decision_steps"]:
            model = " ({})".format(step["model"]) if step.get("model") else ""
            lines.append("- **{}{}**: {} — run when {}".format(
                step["mode"].replace("_", " ").title(), model, step["purpose"], step["run_condition"]
            ))
        lines.extend(["", "### Complete conditional Steps 6–10", ""])
        _append_system_design_plain(lines, plan["system_design"])
        lines.extend(["### Step 11 — assumed assurance policy", "", "Pre-execution assumptions:", ""])
        lines.extend("- {}".format(value) for value in plan["system_design"]["pre_execution_assumptions"])
        lines.extend(["", "Continue or stop branches:", ""])
        for key, value in plan["system_design"]["assurance_loop"].items():
            if key != "mode":
                lines.append("- {}: {}".format(key.replace("_", " ").title(), value))
        for label, key in [("Strengths", "strengths"), ("Limitations", "limitations"),
                           ("Risks", "risks"), ("QA", "qa_steps"), ("Stop rules", "stop_rules")]:
            lines.extend(["", "### {}".format(label), ""])
            lines.extend("- {}".format(item) for item in plan[key])
        lines.append("")
    lines.extend([
        "## Human checkpoint", "",
        "Choose one complete strategy by its exact plan ID. Selection does not authorize Clay credits.", "",
        "## Stage status", "", "| Category | Items |", "| --- | --- |",
        "| Achieved | Steps 0–5, catalogue audit, minimum pathway breadth, route composition, and complete Steps 6–11 alternatives |",
        "| Not achieved | Owner route selection, semantic preview approval, freeze, live Clay execution, and evidence assessment |",
        "| Blocked | None |",
        "| Awaiting owner authority | Select one exact plan ID |", "",
    ])
    return "\n".join(lines)


def _append_campaign_steps_plain(lines: List[str], steps: Dict[str, Any]) -> None:
    lines.extend(["### Step 0 — Campaign", "",
                  "- Campaign ID: {}".format(steps["0"]["campaign_id"]),
                  "- Selection reason: {}".format(steps["0"]["selection_reason"]), "",
                  "### Step 1 — Campaign brief", ""])
    for key, value in steps["1"].items():
        lines.append("- {}: {}".format(key.replace("_", " ").title(), value))
    lines.extend(["", "### Step 2 — Customer outcome", "",
                  "- Outcome: {}".format(steps["2"]["customer_outcome"]),
                  "- Why the offer creates it: {}".format(steps["2"]["why_the_offer_creates_it"]), "",
                  "### Step 3 — Necessary conditions", ""])
    for item in steps["3"]["conditions"]:
        lines.append("- {}: {} — {}".format(item["id"], item["condition"], item["why_value_depends_on_it"]))
    lines.extend(["", "### Step 4 — Observable definitions", ""])
    for item in steps["4"]["observables"]:
        lines.append("- {} tests {}: {}. Limitation: {}".format(
            item["id"], item["condition_id"], item["measure"], item["limitations"]
        ))
    lines.extend(["", "### Step 5 — Evidence requirements", ""])
    for item in steps["5"]["requirements"]:
        lines.append("- {}: {} | source: {} | freshness: {} | decision impact: {}".format(
            item["id"], item["fact_needed"], item["source_type"], item["freshness"], item["decision_impact"]
        ))
    lines.append("")


def _append_system_design_plain(lines: List[str], design: Dict[str, Any]) -> None:
    steps = design["steps"]
    find = steps["6"]["find_companies"]
    lines.extend(["#### Step 6 — Find Companies", "", "- {}".format(steps["6"]["source_setup"]),
                  "- Maximum rows: {}".format(find["max_rows"]), "- Filters:"])
    for item in find["filters"]:
        lines.append("  - {} {} {} — {}".format(item["field"], item["operator"], item["value"], item["reason"]))
    lines.extend(["", "#### Step 7 — Baseline requirement rules", ""])
    for item in steps["7"]["requirement_rules"]:
        lines.append("- {} uses {}; unknown when {}".format(
            item["requirement_id"], item["source_columns"], item["unknown_when"]
        ))
    lines.extend(["", "#### Step 8 — Identity and quality", ""])
    for item in steps["8"]["checks"]:
        lines.append("- {}: {}; on failure {}".format(item["name"], item["clay_rule"], item["on_failure"]))
    lines.extend(["", "#### Step 9 — Y/C pathways", ""])
    for question in steps["9"]["questions"]:
        lines.append("- {}: {} — {}".format(question["id"], question["question"], question["why_it_matters"]))
        for pathway in question["pathways"]:
            lines.append("  - {}: {}".format(pathway["name"], pathway["reason"]))
    lines.extend(["", "#### Step 10 — Evidence and decision actions", ""])
    for item in steps["10"]["evidence_columns"]:
        lines.append("- {} uses {} for {}; run when {}; output {}".format(
            item["action_id"], item["x_id"], ", ".join(item["requirement_ids"]),
            item["run_condition"], item["output_field"],
        ))
    for item in steps["10"]["decision_columns"]:
        lines.append("- Decision column {} uses {}; run when {}".format(
            item["column_name"], item["mode"], item["run_condition"]
        ))
    lines.append("")
