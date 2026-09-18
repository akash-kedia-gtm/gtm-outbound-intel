"""Holistic campaign briefs and human-selected execution-plan portfolios.

This module compares preliminary campaign-level routes. It does not replace
the named-company reasoning or authorize Step 10 evidence execution.
"""

from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Union

from .catalogue.loader import load_bundled_canonical_catalogue
from .catalogue.ai_models import load_bundled_clay_use_ai_costs
from .schemas import CampaignBrief, CampaignPlanSelection, CampaignSelection, CampaignVersion
from .storage import CompanyIntelligenceStore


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
    "qa_steps", "stop_rules",
}


def create_execution_plan_portfolio(
    selected_campaign_path: Union[Path, str],
    portfolio_input_path: Union[Path, str],
    output_directory: Union[Path, str],
) -> Dict[str, Path]:
    """Create a complete brief and at least two comparable execution plans."""
    campaign = CampaignVersion.from_dict(json.loads(Path(selected_campaign_path).read_text()))
    payload = json.loads(Path(portfolio_input_path).read_text())
    brief = payload.get("campaign_brief", {})
    plans = payload.get("execution_plans", [])
    _validate_brief(brief)
    if len(plans) < 2:
        raise ValueError("An execution-plan portfolio requires at least two complete plans")

    capabilities = {item.x_id: item for item in load_bundled_canonical_catalogue()}
    ai_models = load_bundled_clay_use_ai_costs()
    normalized_plans = [_normalize_plan(item, capabilities, ai_models) for item in plans]
    budget_cap = float(brief["volume_and_budget"]["maximum_credits_per_row"])
    over_budget = [
        item["plan_id"] for item in normalized_plans
        if item["cost_model"]["worst_case_credits_per_row"] > budget_cap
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
    portfolio = {
        "campaign_id": campaign.campaign_id,
        "campaign_name": campaign.name,
        "campaign_brief": normalized_brief,
        "execution_plans": normalized_plans,
        "scope": "preliminary_campaign_level_options_only",
        "selection": {"status": "pending_human_selection", "selected_plan_id": None},
    }

    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    brief_json = output_directory / "holistic_campaign_brief.json"
    brief_md = output_directory / "holistic_campaign_brief.md"
    portfolio_json = output_directory / "execution_plan_portfolio.json"
    portfolio_md = output_directory / "execution_plan_portfolio.md"
    brief_json.write_text(json.dumps(normalized_brief, indent=2, sort_keys=True) + "\n")
    brief_md.write_text(_render_brief(normalized_brief))
    portfolio_json.write_text(json.dumps(portfolio, indent=2, sort_keys=True) + "\n")
    portfolio_md.write_text(_render_portfolio(portfolio))
    return {
        "brief_json": brief_json, "brief": brief_md,
        "portfolio_json": portfolio_json, "portfolio": portfolio_md,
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
    if (campaign_selection is None or campaign_selection.status != "selected"
            or campaign_selection.selected_campaign_name != campaign.name
            or campaign_selection.client_id != campaign.client_id):
        raise ValueError("Plan selection requires the exact human-selected campaign")
    if portfolio.get("campaign_name") != campaign.name:
        raise ValueError("Plan portfolio belongs to a different campaign")
    brief = portfolio.get("campaign_brief", {})
    _validate_brief(brief)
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
    capabilities = {item.x_id: item for item in load_bundled_canonical_catalogue()}
    ai_models = load_bundled_clay_use_ai_costs()
    normalized = [_normalize_plan(item, capabilities, ai_models) for item in plans]
    if normalized != plans:
        raise ValueError("Plan portfolio costs or capabilities changed after review")
    if len({item["plan_id"] for item in plans}) != len(plans):
        raise ValueError("Execution plan IDs must be unique")
    cap = float(brief["volume_and_budget"]["maximum_credits_per_row"])
    if any(item["cost_model"]["worst_case_credits_per_row"] > cap for item in plans):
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
        "campaign_brief": portfolio["campaign_brief"],
        "selected_plan": selected,
        "plan_selection": {"status": "selected", "selected_plan_id": plan_id},
        "scope": "preliminary_route_not_per_company_step_10_or_credit_approval",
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
    if "minimum_days_since_posted" not in freshness:
        raise ValueError("Freshness rules require minimum days since posted")
    minimum = freshness["minimum_days_since_posted"]
    maximum = freshness.get("maximum_days_since_posted")
    if not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 0:
        raise ValueError("Minimum days since posted cannot be negative")
    if maximum is not None and (not isinstance(maximum, int) or isinstance(maximum, bool)):
        raise ValueError("Maximum days since posted must be an integer or omitted")
    if maximum is not None and maximum < minimum:
        raise ValueError("Maximum days since posted cannot be below the minimum")
    budget = brief["volume_and_budget"]
    if not {"pilot_rows", "maximum_credits_per_row"}.issubset(budget):
        raise ValueError("Volume and budget require pilot_rows and maximum_credits_per_row")


def _normalize_plan(plan: Dict[str, Any], capabilities: Dict[str, Any], ai_models: Any) -> Dict[str, Any]:
    missing = PLAN_REQUIRED - set(plan)
    if missing:
        raise ValueError("Execution plan is missing: {}".format(", ".join(sorted(missing))))
    if not plan["evidence_steps"] or not plan["decision_steps"]:
        raise ValueError("Every execution plan requires evidence and decision steps")

    evidence_cost = 0.0
    normalized_evidence = []
    for step in plan["evidence_steps"]:
        capability = capabilities.get(step.get("x_id"))
        if capability is None:
            raise ValueError("Unknown canonical X_ID: {}".format(step.get("x_id")))
        if capability.applies_to.casefold() not in {"company", "both"}:
            raise ValueError("{} does not apply to Company records".format(capability.x_id))
        if capability.estimated_cost is None or capability.cost_unit != "credits_per_row":
            raise ValueError("{} lacks a fixed credits-per-row cost".format(capability.x_id))
        evidence_cost += capability.estimated_cost
        normalized_evidence.append({
            **step,
            "canonical_name": capability.canonical_name,
            "provider": capability.provider,
            "credits_per_row": capability.estimated_cost,
        })

    decision_cost = 0.0
    for step in plan["decision_steps"]:
        mode = step.get("mode")
        if mode not in {"formula", "ai", "web_research"}:
            raise ValueError("Decision step mode must be formula, ai, or web_research")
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

    worst_case = evidence_cost + decision_cost
    pilot_rows = int(plan.get("pilot_rows", 10))
    normalized = dict(plan)
    normalized["evidence_steps"] = normalized_evidence
    normalized["cost_model"] = {
        "evidence_credits_per_row": evidence_cost,
        "decision_credits_per_eligible_row": decision_cost,
        "worst_case_credits_per_row": worst_case,
        "pilot_rows": pilot_rows,
        "worst_case_pilot_credits": worst_case * pilot_rows,
        "scenario_credits": {str(rows): worst_case * rows for rows in (10, 100, 1000)},
        "formula_steps_are_credit_free": True,
    }
    return normalized


def _render_brief(brief: Dict[str, Any]) -> str:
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
    maximum = freshness.get("maximum_days_since_posted")
    window = ("{}+ days since posted (no upper limit)".format(freshness["minimum_days_since_posted"])
              if maximum is None else "{}–{} days since posted".format(
                  freshness["minimum_days_since_posted"], maximum))
    lines.extend(["", "## Evidence and freshness", "", "- Job-posting window: " + window])
    lines.extend("- {}".format(item.get("requirement", item)) for item in brief["evidence_requirements"])
    for title, key in [
        ("Advance rules", "qualification_rules"), ("Reject rules", "rejection_rules"),
        ("Human-review rules", "review_rules"), ("Downstream intent", "downstream_intent"),
        ("Quality assurance", "quality_assurance"),
    ]:
        lines.extend(["", "## {}".format(title), ""])
        lines.extend("- {}".format(item) for item in brief[key])
    lines.extend(["", "## Scope boundary", "",
                  "This brief may name eventual buyer designations, but this Company Intelligence slice does not find or enrich people.", ""])
    return "\n".join(lines)


def _render_portfolio(portfolio: Dict[str, Any]) -> str:
    lines = [
        "# Execution Plan Portfolio", "",
        "Campaign: **{}**".format(portfolio["campaign_name"]), "",
        "Status: **Preliminary campaign-level options awaiting human selection**.",
        "These cost comparisons are not a named-company Step 10 bundle. Do not run enrichments yet.", "",
    ]
    for index, plan in enumerate(portfolio["execution_plans"], start=1):
        cost = plan["cost_model"]
        lines.extend([
            "## {}. {} (`{}`)".format(index, plan["name"], plan["plan_id"]), "",
            plan["summary"], "", "- Approach: {}".format(plan["approach"]),
            "- Expected coverage: {}".format(plan["expected_coverage"]),
            "- Worst case: {:.2f} credits/company".format(cost["worst_case_credits_per_row"]),
            "- 10 / 100 / 1,000 rows: {:.2f} / {:.2f} / {:.2f} credits".format(
                cost["scenario_credits"]["10"], cost["scenario_credits"]["100"],
                cost["scenario_credits"]["1000"],
            ), "", "### Evidence", "",
        ])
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
        for label, key in [("Strengths", "strengths"), ("Limitations", "limitations"),
                           ("Risks", "risks"), ("QA", "qa_steps"), ("Stop rules", "stop_rules")]:
            lines.extend(["", "### {}".format(label), ""])
            lines.extend("- {}".format(item) for item in plan[key])
        lines.append("")
    lines.extend([
        "## Human checkpoint", "",
        "Choose one preliminary route by its exact `plan_id`. Complete and validate Company Intelligence Steps 0–9 for each named company before adapting it into a Step 10 bundle. The plan choice alone does not authorize Clay credits.", "",
    ])
    return "\n".join(lines)
