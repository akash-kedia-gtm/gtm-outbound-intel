"""Validate one complete pre-execution Steps 6–11 Clay strategy."""

from __future__ import annotations

from typing import Any, Dict, Iterable

from .governance import validate_operational_specificity

def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _exceeds_cap(value: float, cap: Any) -> bool:
    return cap != "no_limit" and value > cap


def _items(value: Any, label: str) -> list:
    if not isinstance(value, list) or not value:
        raise ValueError("{} must be a non-empty list".format(label))
    return value


def _fields(item: Dict[str, Any], names: Iterable[str], label: str) -> None:
    for name in names:
        if not _nonempty(item.get(name)):
            raise ValueError("{} requires {}".format(label, name))


def validate_pre_execution_strategy(campaign_steps: Dict[str, Any], brief: Dict[str, Any],
                                    plan: Dict[str, Any], design: Dict[str, Any],
                                    lifecycle: str = "planned") -> None:
    """Require a buildable Steps 6–10 design and an assumed Step 11 policy."""
    if not isinstance(design, dict):
        raise ValueError("Every route needs a complete pre-execution system_design")
    steps = design.get("steps")
    if not isinstance(steps, dict) or set(steps) != {str(i) for i in range(6, 11)}:
        raise ValueError("Every route system_design requires exactly conditional Steps 6–10")
    assumptions = _items(design.get("pre_execution_assumptions"), "Step 11 pre-execution assumptions")
    if any(not _nonempty(item) or len(item.split()) < 4 for item in assumptions):
        raise ValueError("Step 11 pre-execution assumptions must be substantive")
    requirements = {item["id"] for item in campaign_steps["5"]["requirements"]}
    budget = brief["volume_and_budget"]
    cost = plan["cost_model"]
    if _exceeds_cap(cost["worst_case_pilot_credits"], budget["maximum_data_credits"]):
        raise ValueError("Route system design exceeds maximum Data Credits")
    if _exceeds_cap(cost["worst_case_pilot_actions"], budget["maximum_clay_actions"]):
        raise ValueError("Route system design exceeds maximum Clay Actions")

    find = steps["6"].get("find_companies", {})
    if find.get("max_rows") != plan.get("pilot_rows", 10):
        raise ValueError("Step 6 row limit must match the route's pilot rows")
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
            raise ValueError("Step 10 decision column order or mode differs from the route")
        if item["mode"] == "formula":
            _fields(item, ("clay_formula",), "Step 10 formula column")
        elif item["mode"] == "ai":
            _fields(item, ("model", "prompt", "output_schema", "human_review_rule"), "Step 10 AI column")
            if item["model"] != expected["model"]:
                raise ValueError("Step 10 AI model differs from the route")
        else:
            raise ValueError("Step 10 decision work must use a Clay formula or AI column")
    qa_cases = _items(step10.get("qa_cases"), "Step 10 QA cases")
    for item in qa_cases:
        _fields(item, ("case_type", "scenario", "expected_behavior"), "QA case")
    if {item["case_type"] for item in qa_cases} != {"positive", "negative", "missing", "boundary"}:
        raise ValueError("Step 10 QA must specify positive, negative, missing, and boundary cases")
    _items(step10.get("stop_rules"), "Step 10 stop rules")

    assurance = design.get("assurance_loop", {})
    for key in ("reasonable_assurance", "more_x", "revise_pathway", "add_c", "add_y",
                "stop_unresolved", "stop_negative"):
        if not _nonempty(assurance.get(key)):
            raise ValueError("Step 11 assurance policy requires {}".format(key))
    if assurance.get("mode") != "pre_execution_policy_without_evidence":
        raise ValueError("Step 11 must be an assumed pre-execution policy until Clay E exists")
    validate_operational_specificity(design, lifecycle=lifecycle)


def merge_complete_design(campaign_id: str, plan_id: str, campaign_steps: Dict[str, Any],
                          system_design: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "campaign_id": campaign_id,
        "selected_plan_id": plan_id,
        "steps": {**campaign_steps, **system_design["steps"]},
        "pre_execution_assumptions": system_design["pre_execution_assumptions"],
        "assurance_loop": system_design["assurance_loop"],
    }
