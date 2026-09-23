"""Build a campaign-level Clay system before any company or Clay result exists."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Union

from .plan_portfolio import require_selected_plan, validate_selected_plan_export
from .schemas import CampaignVersion, ClaySystemDesign
from .storage import CompanyIntelligenceStore
from .strategy_design import merge_complete_design, validate_pre_execution_strategy


def build_clay_system(
    database_path: Union[Path, str], campaign_path: Union[Path, str],
    selected_plan_path: Union[Path, str], output_directory: Union[Path, str],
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
                                    plan, plan.get("system_design"))
    design = merge_complete_design(campaign.campaign_id, plan["plan_id"],
                                   selected_export["campaign_steps"], plan["system_design"])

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
    markdown_path.write_text(_render(campaign, selected_export, design, stored.design_id))
    return {"design": json_path, "operator_brief": markdown_path}


def _render(campaign: CampaignVersion, selected: Dict[str, Any], design: Dict[str, Any], design_id: str) -> str:
    steps = design["steps"]
    brief = selected["campaign_brief"]
    plan = selected["selected_plan"]
    cost = plan["cost_model"]
    lines = [
        "# Clay Execution Brief", "", "Design ID: `{}`".format(design_id),
        "Campaign: **{}** (`{}`)".format(campaign.name, campaign.campaign_id),
        "Selected route: **{}** (`{}`)".format(plan["name"], plan["plan_id"]),
        "Status: **Steps 0–10 design and the Step 11 policy are validated; no Clay rows, results, or assurance decision exist**.", "",
        "## Business reasoning — Steps 0–5", "",
    ]
    for number, title in ((0, "Campaign"), (1, "Brief"), (2, "Customer outcome"),
                          (3, "Necessary conditions"), (4, "Observable definitions"), (5, "Evidence requirements")):
        lines.extend(["### Step {} — {}".format(number, title), "", "```json",
                      json.dumps(steps[str(number)], indent=2, ensure_ascii=False), "```", ""])
    lines.extend(["## Clay build — Steps 6–10", "", "### Step 6 — Find Companies and baseline facts", "",
                  steps["6"]["source_setup"], "", "Filters:", ""])
    for item in steps["6"]["find_companies"]["filters"]:
        lines.append("- **{}** {} **{}** — {}".format(item["field"], item["operator"], item["value"], item["reason"]))
    lines.extend(["", "Maximum rows: **{}**".format(steps["6"]["find_companies"]["max_rows"]), "", "Baseline columns:", ""])
    for item in steps["6"]["find_companies"]["baseline_columns"]:
        lines.append("- **{}** ← {}: {}".format(item["name"], item["clay_source"], item["purpose"]))
    lines.extend(["", "Source limitation: {}".format(steps["6"]["source_limitations"]), "",
                  "### Step 7 — Subtract known facts", ""])
    for item in steps["7"]["requirement_rules"]:
        lines.extend(["- Requirement `{}`; inputs: {}; unknown when: {}".format(
            item["requirement_id"], item["source_columns"], item["unknown_when"]),
            "  - Clay formula: `{}`".format(item["clay_formula"])])
    lines.extend(["", "### Step 8 — Validate identity and data quality", ""])
    for item in steps["8"]["checks"]:
        lines.append("- **{}**: `{}`; on failure: {}".format(item["name"], item["clay_rule"], item["on_failure"]))
    lines.extend(["", "### Step 9 — Material questions and pathways", ""])
    for question in steps["9"]["questions"]:
        lines.append("- **{}** (`{}`): {}".format(question["question"], question["id"], question["why_it_matters"]))
        for pathway in question["pathways"]:
            lines.append("  - Pathway **{}**: {}".format(pathway["name"], pathway["reason"]))
            for criterion in pathway["criteria"]:
                lines.append("    - {} `{}`: {}".format(criterion["role"], criterion["requirement_id"], criterion["criterion"]))
    step10 = steps["10"]
    lines.extend(["", "### Step 10 — Build the evidence and decision columns", "",
                  "Clay table: **{}**".format(step10["table_name"]),
                  "Run order: {}".format(step10["run_order"]), "", "Evidence columns:", ""])
    for item in step10["evidence_columns"]:
        lines.extend(["- **{}** — action `{}` using X `{}` for {}; input {}; run when `{}`; output `{}`".format(
            item["column_name"], item["action_id"], item["x_id"], ", ".join(item["requirement_ids"]), item["input_columns"], item["run_condition"], item["output_field"]),
            "  - Setup: {}".format(item["setup"])])
    lines.extend(["", "Decision columns:", ""])
    for item in step10["decision_columns"]:
        lines.append("- **{}** ({}) — input {}; run when `{}`".format(
            item["column_name"], item["mode"], item["input_columns"], item["run_condition"]))
        if item["mode"] == "formula":
            lines.append("  - Formula: `{}`".format(item["clay_formula"]))
        else:
            lines.extend(["  - Model: {}".format(item["model"]), "  - Prompt:", "```text", item["prompt"], "```",
                          "  - Output schema: `{}`".format(item["output_schema"]),
                          "  - Human review: {}".format(item["human_review_rule"])])
    lines.extend(["", "QA cases:", ""])
    for item in step10["qa_cases"]:
        lines.append("- **{}**: {} → {}".format(item["case_type"], item["scenario"], item["expected_behavior"]))
    lines.extend(["", "Stop rules:", ""])
    lines.extend("- {}".format(rule) for rule in step10["stop_rules"])
    lines.extend(["", "## Cost ceiling and manual execution", "",
                  "- Maximum Data Credits: **{}**".format(brief["volume_and_budget"]["maximum_data_credits"]),
                  "- Maximum Clay Actions: **{}**".format(brief["volume_and_budget"]["maximum_clay_actions"]),
                  "- Selected route worst case: **{} Data Credits** and **{} Clay Actions** for **{} rows**.".format(
                      cost["worst_case_pilot_credits"], cost["worst_case_pilot_actions"], cost["pilot_rows"]),
                  "- Reconfirm the live Clay prices and action count before running. The catalogue is a dated planning reference.",
                  "- Codex has designed this setup; the campaign owner operates Clay.", "",
                  "Return results: {}".format(step10["return_instructions"]), "",
                  "## Step 11 — Assurance loop after Clay results", "",
                  "Mode: **assumed pre-execution policy without E**. No screenshots are required to design this policy.", "",
                  "Pre-execution assumptions:", ""])
    lines.extend("- {}".format(value) for value in design["pre_execution_assumptions"])
    lines.extend(["", "Record future E as facts with source, time, scope, cost, and limitations. Assess E against every affected C, pathway, and Y. Keep facts separate from interpretation. Then:", ""])
    for key, title in (("reasonable_assurance", "Reasonable assurance"), ("more_x", "More X"),
                       ("revise_pathway", "Revise pathway"), ("add_c", "Add C"), ("add_y", "Add Y"),
                       ("stop_unresolved", "Stop unresolved"), ("stop_negative", "Stop negative")):
        lines.append("- **{}:** {}".format(title, design["assurance_loop"][key]))
    lines.extend(["", "Each continuation records what changed, which E caused it, residual uncertainty, the next Clay action, incremental Data Credits and Clay Actions, and whether the ceiling still permits it. No new Clay action runs automatically.", ""])
    return "\n".join(lines)
