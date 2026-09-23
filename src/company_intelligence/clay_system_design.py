"""Build a campaign-level Clay system before any company or Clay result exists."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Iterable, Union

from .campaign_framework import review_campaign_frame
from .plan_portfolio import exceeds_cap, require_selected_plan, validate_selected_plan_export
from .schemas import CampaignVersion, ClaySystemDesign
from .storage import CompanyIntelligenceStore


def build_clay_system(
    database_path: Union[Path, str], campaign_path: Union[Path, str],
    selected_plan_path: Union[Path, str], input_path: Union[Path, str],
    output_directory: Union[Path, str],
) -> Dict[str, Path]:
    """Validate, persist, and render one complete design; never call Clay."""
    store = CompanyIntelligenceStore(database_path)
    campaign_export = json.loads(Path(campaign_path).read_text())
    selected_export = json.loads(Path(selected_plan_path).read_text())
    design = json.loads(Path(input_path).read_text())
    campaign = store.get(CampaignVersion, campaign_export.get("campaign_id", ""))
    if campaign is None or campaign.to_dict() != campaign_export:
        raise ValueError("Campaign export differs from the stored selected campaign")
    selected = require_selected_plan(store, campaign.campaign_id, selected_export.get("plan_selection_id", ""))
    validate_selected_plan_export(selected, selected_export)
    if store.list_by(ClaySystemDesign, "campaign_id", campaign.campaign_id):
        raise ValueError("A Clay system design already exists for this campaign version")
    _validate_design(store, campaign, selected_export, design)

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
            "validated": ["campaign_steps_0_5", "owner_route_selection", "conditional_steps_6_10", "step_11_assurance_policy"],
            "not_yet_complete": ["live_clay_execution", "evidence_assessment", "reasonable_assurance_decision"],
        },
        **design,
    }, indent=2) + "\n")
    markdown_path.write_text(_render(campaign, selected_export, design, stored.design_id))
    return {"design": json_path, "operator_brief": markdown_path}


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _items(value: Any, label: str) -> list:
    if not isinstance(value, list) or not value:
        raise ValueError("{} must be a non-empty list".format(label))
    return value


def _fields(item: Dict[str, Any], names: Iterable[str], label: str) -> None:
    for name in names:
        if not _nonempty(item.get(name)):
            raise ValueError("{} requires {}".format(label, name))


def _validate_design(store: CompanyIntelligenceStore, campaign: CampaignVersion,
                     selected: Dict[str, Any], design: Dict[str, Any]) -> None:
    if design.get("campaign_id") != campaign.campaign_id or design.get("selected_plan_id") != selected["selected_plan"]["plan_id"]:
        raise ValueError("Clay system design must match the selected campaign and plan")
    steps = design.get("steps")
    if not isinstance(steps, dict) or set(steps) != {str(i) for i in range(11)}:
        raise ValueError("Clay system design requires exactly Steps 0–10; Step 11 awaits Clay evidence")
    if {str(i): steps[str(i)] for i in range(6)} != selected.get("campaign_steps"):
        raise ValueError("Clay system design changed campaign Steps 0–5 after route comparison")
    frame_review = review_campaign_frame(store, campaign.campaign_id, {str(i): steps[str(i)] for i in range(6)})
    if not frame_review["ready_for_approval"]:
        incomplete = next(x for x in frame_review["ledger"] if x["status"] != "complete")
        raise ValueError("Campaign reasoning is incomplete at Step {}: {}".format(incomplete["step"], incomplete["note"]))
    requirements = {item["id"] for item in steps["5"]["requirements"]}
    brief = selected["campaign_brief"]
    plan = selected["selected_plan"]
    budget = brief["volume_and_budget"]
    for name in ("maximum_credits_per_row", "maximum_data_credits", "maximum_clay_actions"):
        value = budget.get(name)
        if value != "no_limit" and (not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0):
            raise ValueError("{} must be a non-negative number or no_limit".format(name))
    if int(budget["pilot_rows"]) != budget["pilot_rows"] or budget["pilot_rows"] < 1:
        raise ValueError("Pilot rows must be a positive integer")
    if plan.get("pilot_rows", 10) > budget["pilot_rows"]:
        raise ValueError("Selected plan exceeds the brief's pilot row limit")
    cost = plan["cost_model"]
    if "clay_actions_per_row" not in cost:
        raise ValueError("Selected plan needs an explicit Clay Actions estimate per row")
    if exceeds_cap(cost["worst_case_pilot_credits"], budget["maximum_data_credits"]):
        raise ValueError("Selected plan exceeds maximum Data Credits")
    if exceeds_cap(cost["worst_case_pilot_actions"], budget["maximum_clay_actions"]):
        raise ValueError("Selected plan exceeds maximum Clay Actions")

    find = steps["6"].get("find_companies", {})
    if find.get("max_rows") != plan.get("pilot_rows", 10):
        raise ValueError("Step 6 row limit must match the selected plan's pilot rows")
    for item in _items(find.get("filters"), "Step 6 Find Companies filters"):
        _fields(item, ("field", "operator", "value", "reason"), "Find Companies filter")
    for item in _items(find.get("baseline_columns"), "Step 6 baseline columns"):
        _fields(item, ("name", "clay_source", "purpose"), "baseline column")
    _fields(steps["6"], ("source_setup", "source_limitations"), "Step 6")

    rules = _items(steps["7"].get("requirement_rules"), "Step 7 requirement rules")
    if len(rules) != len(requirements) or {item.get("requirement_id") for item in rules} != requirements:
        raise ValueError("Step 7 must cover every Step 5 evidence requirement exactly once")
    for item in rules:
        _fields(item, ("requirement_id", "clay_formula", "source_columns", "unknown_when"), "Step 7 rule")
    for item in _items(steps["8"].get("checks"), "Step 8 identity and quality checks"):
        _fields(item, ("name", "clay_rule", "on_failure"), "Step 8 check")

    questions = _items(steps["9"].get("questions"), "Step 9 Y questions")
    covered = set()
    question_ids = set()
    for question in questions:
        _fields(question, ("id", "question", "why_it_matters"), "Step 9 Y")
        if question["id"] in question_ids:
            raise ValueError("Step 9 Y IDs must be unique")
        question_ids.add(question["id"])
        for pathway in _items(question.get("pathways"), "Step 9 pathways"):
            _fields(pathway, ("id", "name", "reason"), "Step 9 pathway")
            for criterion in _items(pathway.get("criteria"), "Step 9 C criteria"):
                _fields(criterion, ("requirement_id", "criterion", "role"), "Step 9 C")
                if criterion["role"] not in {"required", "supporting", "alternative", "disqualifying"}:
                    raise ValueError("Step 9 C role is invalid")
                covered.add(criterion["requirement_id"])
    if covered != requirements:
        raise ValueError("Step 9 must frame every possible remaining requirement and no unrelated requirement")

    step10 = steps["10"]
    _fields(step10, ("table_name", "run_order", "return_instructions"), "Step 10")
    evidence_columns = _items(step10.get("evidence_columns"), "Step 10 evidence columns")
    planned_actions = {item["action_id"]: item for item in plan["evidence_steps"]}
    if len(evidence_columns) != len(planned_actions) or {item.get("action_id") for item in evidence_columns} != set(planned_actions):
        raise ValueError("Step 10 must configure every selected Clay action instance exactly once")
    for item in evidence_columns:
        _fields(item, ("action_id", "x_id", "column_name", "input_columns", "run_condition", "setup", "output_field"), "Step 10 X column")
        expected = planned_actions[item["action_id"]]
        if item["x_id"] != expected["x_id"]:
            raise ValueError("Step 10 action instance changed its selected canonical X")
        linked = item.get("requirement_ids")
        if (not isinstance(linked, list) or set(linked) != set(expected["requirement_ids"])
                or len(linked) != len(set(linked)) or not set(linked).issubset(requirements)):
            raise ValueError("Step 10 action instance must preserve its exact selected requirement mapping")
    decision_columns = _items(step10.get("decision_columns"), "Step 10 decision columns")
    if len(decision_columns) != len(plan["decision_steps"]):
        raise ValueError("Step 10 must configure every selected decision step")
    for expected, item in zip(plan["decision_steps"], decision_columns):
        _fields(item, ("column_name", "mode", "run_condition", "input_columns"), "Step 10 decision column")
        if item["mode"] != expected["mode"]:
            raise ValueError("Step 10 decision column order or mode differs from the selected plan")
        if item["mode"] == "formula":
            _fields(item, ("clay_formula",), "Step 10 formula column")
        elif item["mode"] == "ai":
            _fields(item, ("model", "prompt", "output_schema", "human_review_rule"), "Step 10 AI column")
            if item["model"] != expected["model"]:
                raise ValueError("Step 10 AI model differs from the selected plan")
        else:
            raise ValueError("Step 10 decision work must be configured inside Clay as a formula or AI column")
    qa_cases = _items(step10.get("qa_cases"), "Step 10 QA cases")
    for item in qa_cases:
        _fields(item, ("case_type", "scenario", "expected_behavior"), "QA case")
    if {item["case_type"] for item in qa_cases} != {"positive", "negative", "missing", "boundary"}:
        raise ValueError("Step 10 QA must specify positive, negative, missing, and boundary cases")
    _items(step10.get("stop_rules"), "Step 10 stop rules")

    assurance = design.get("assurance_loop", {})
    for key in ("reasonable_assurance", "more_x", "revise_c", "add_y", "stop_unresolved", "stop_negative"):
        if not _nonempty(assurance.get(key)):
            raise ValueError("Step 11 assurance policy requires {}".format(key))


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
                  "Record E as facts with source, time, scope, cost, and limitations. Assess E against every affected C, pathway, and Y. Keep facts separate from interpretation. Then:", ""])
    for key, title in (("reasonable_assurance", "Reasonable assurance"), ("more_x", "More X"),
                       ("revise_c", "Revise C or pathway"), ("add_y", "Add Y"),
                       ("stop_unresolved", "Stop unresolved"), ("stop_negative", "Stop negative")):
        lines.append("- **{}:** {}".format(title, design["assurance_loop"][key]))
    lines.extend(["", "Each continuation records what changed, which E caused it, residual uncertainty, the next Clay action, incremental Data Credits and Clay Actions, and whether the ceiling still permits it. No new Clay action runs automatically.", ""])
    return "\n".join(lines)
