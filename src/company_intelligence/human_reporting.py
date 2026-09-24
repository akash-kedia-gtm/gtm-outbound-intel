"""Plain-language reports synchronized with machine-readable contracts."""

from __future__ import annotations

from typing import Any, Dict, Iterable


def _plain(value: Any) -> str:
    if value is None:
        return "Not applicable"
    if isinstance(value, list):
        return ", ".join(_plain(item) for item in value)
    return str(value).replace("{", "[").replace("}", "]").strip()


def _numbered(lines: list[str], values: Iterable[Any]) -> None:
    for index, value in enumerate(values, 1):
        lines.extend(["{}. {}".format(index, _plain(value)), ""])


def _numbered_mapping(lines: list[str], title: str, values: Dict[str, Any]) -> None:
    lines.extend(["### {}".format(title), ""])
    for index, (key, value) in enumerate(values.items(), 1):
        lines.extend(["{}. {}: {}".format(index, key.replace("_", " ").title(), _plain(value)), ""])


def render_composite_decision_memo(portfolio: Dict[str, Any]) -> str:
    review = portfolio["route_space_review"]
    composition = review["composition_review"]
    plan_by_id = {item["plan_id"]: item for item in portfolio["execution_plans"]}
    lines = [
        "# Composite Route Decision Memo", "",
        "Campaign: {}".format(portfolio["campaign_name"]), "",
        "The exploration considered {} distinct evidence pathways before combining overlapping work.".format(
            len(review["pathway_candidates"])
        ), "",
        "## Composition rule", "",
        "1. Use AND across material Y questions that must all be resolved.", "",
        "2. Use OR across valid alternative pathways that can answer the same requirement.", "",
        "3. Share base actions across pathways and run a fallback only while its requirement remains unresolved.", "",
        "4. Reject dominated variants and preserve the reason.", "",
        "## Composite alternatives", "",
        "| Plan | Pathways combined | Worst-case credits per row | Independent baseline | Credit saving | Actions per row | Independent actions | Action saving |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in composition["composites"]:
        lines.append(
            "| {} | {} | {} | {} | {}% | {} | {} | {}% |".format(
                item["plan_id"], len(item["pathway_ids"]), item["composite_worst_case_credits_per_row"],
                item["independent_worst_case_credits_per_row"], item["credit_savings_percent"],
                item["composite_actions_per_row"], item["independent_actions_per_row"],
                item["action_savings_percent"],
            )
        )
    lines.extend(["", "## Recommendation", ""])
    recommended = composition["recommended_plan_id"]
    lines.extend([
        "Recommended plan: {} — {}".format(recommended, plan_by_id[recommended]["name"]), "",
        "Shared-action policy: {}".format(composition["shared_action_policy"]), "",
        "Fallback policy: {}".format(composition["fallback_policy"]), "",
        "Dominance policy: {}".format(composition["dominance_policy"]), "",
        "## Stage status", "", "| Category | Items |", "| --- | --- |",
        "| Achieved | Campaign reasoning, catalogue audit, pathway breadth, route composition, and complete alternatives |",
        "| Not achieved | Owner plan selection, selected-design freeze, live Clay execution, and evidence assessment |",
        "| Blocked | None |",
        "| Awaiting owner authority | Select one exact plan ID |", "",
    ])
    return "\n".join(lines)


def render_operator_guide(campaign: Any, selected: Dict[str, Any], design: Dict[str, Any],
                          design_id: str, status: str) -> str:
    """Render the human contract without JSON objects or formula syntax blocks."""
    steps = design["steps"]
    brief = selected["campaign_brief"]
    plan = selected["selected_plan"]
    cost = plan["cost_model"]
    action_details = {item["action_id"]: item for item in plan["evidence_steps"]}
    lines = [
        "# Clay Execution Guide", "",
        "This is the plain-language operator guide. The accompanying JSON is the exact machine contract.", "",
        "## 1. Campaign at a glance", "",
    ]
    _numbered(lines, [
        "Campaign: {}".format(campaign.name),
        "Campaign version: {}".format(campaign.version),
        "Campaign identity: {}".format(selected["campaign_identity_sha256"]),
        "Selected route: {} ({})".format(plan["name"], plan["plan_id"]),
        "Purpose: {}".format(brief["objective"]),
        "Offer: {}".format(brief["product_offer"]),
        "Target companies: {}".format(brief["target_company_context"]),
        "Company decision: {}".format(brief["company_decision"]),
        "Prediction boundary: {}".format(brief["prediction_target"]),
        "Current status: {}".format(status),
        "Design identifier: {}".format(design_id),
    ])

    lines.extend(["## 2. Customer outcome", ""])
    _numbered(lines, [steps["2"]["customer_outcome"], steps["2"]["why_the_offer_creates_it"]])

    lines.extend(["## 3. Necessary conditions", ""])
    for index, item in enumerate(steps["3"]["conditions"], 1):
        lines.extend(["### Condition {} — {}".format(index, _plain(item["condition"])), ""])
        _numbered(lines, ["Why it matters: {}".format(item["why_value_depends_on_it"])])

    lines.extend(["## 4. Evidence requirements", ""])
    for item in steps["5"]["requirements"]:
        lines.extend(["### {} — {}".format(item["id"], _plain(item["fact_needed"])), ""])
        _numbered(lines, [
            "Scope: {}".format(item["scope"]), "Source type: {}".format(item["source_type"]),
            "Freshness: {}".format(item["freshness"]), "Supports: {}".format(item["supports"]),
            "Challenges: {}".format(item["challenges"]), "Rules out: {}".format(item["rules_out"]),
            "Decision impact: {}".format(item["decision_impact"]),
        ])

    lines.extend(["## 5. Material Y questions and pathways", ""])
    for question in steps["9"]["questions"]:
        lines.extend(["### {} — {}".format(question["id"], _plain(question["question"])), "",
                      "Why it matters: {}".format(_plain(question["why_it_matters"])), ""])
        for index, pathway in enumerate(question["pathways"], 1):
            lines.extend(["{}. {}: {}".format(index, _plain(pathway["name"]), _plain(pathway["reason"])), ""])
            for criterion in pathway["criteria"]:
                lines.extend(["   - {} {}: {}".format(
                    criterion["role"].capitalize(), criterion["requirement_id"], _plain(criterion["criterion"])
                ), ""])

    find = steps["6"]["find_companies"]
    lines.extend(["## 6. Find Companies setup", ""])
    _numbered(lines, [steps["6"]["source_setup"], "Maximum rows: {}".format(find["max_rows"])])
    lines.extend(["### Filters", ""])
    for index, item in enumerate(find["filters"], 1):
        lines.extend(["{}. {} {} {}".format(index, item["field"], item["operator"], _plain(item["value"])), "",
                      "   Why: {}".format(_plain(item["reason"])), ""])
    lines.extend(["### Baseline columns", ""])
    for index, item in enumerate(find["baseline_columns"], 1):
        lines.extend(["{}. {} from {} — {}".format(
            index, item["name"], _plain(item["clay_source"]), _plain(item["purpose"])
        ), ""])
    lines.extend(["Source limitation: {}".format(_plain(steps["6"]["source_limitations"])), ""])

    lines.extend(["## 7. Pre-paid-action checks", ""])
    for index, item in enumerate(steps["8"]["checks"], 1):
        lines.extend(["{}. {}".format(index, item["name"]), "",
                      "   Rule: {}".format(_plain(item["clay_rule"])), "",
                      "   On failure: {}".format(_plain(item["on_failure"])), ""])

    step10 = steps["10"]
    lines.extend(["## 8. Table and run order", ""])
    _numbered(lines, ["Table: {}".format(step10["table_name"]), "Run order: {}".format(step10["run_order"])])

    lines.extend(["## 9. Evidence actions", ""])
    for index, item in enumerate(step10["evidence_columns"], 1):
        detail = action_details[item["action_id"]]
        spec = item["operational_spec"]
        lines.extend(["### Action {} — {}".format(index, detail["canonical_name"]), ""])
        _numbered(lines, [
            "Action ID: {}".format(item["action_id"]), "Clay capability ID: {}".format(item["x_id"]),
            "Provider: {}".format(detail["provider"]),
            "Requirements: {}".format(", ".join(item["requirement_ids"])),
            "Purpose: {}".format(detail["purpose"]), "Inputs: {}".format(item["input_columns"]),
            "Setup: {}".format(item["setup"]), "Run only when: {}".format(item["run_condition"]),
            "Operation type: {}".format(spec["operation_type"]),
            "Freshness: {}".format(spec["freshness_rule"]), "Maximum returned results: {}".format(spec["result_limit"]),
            "Save: {}".format(", ".join(spec["output_fields"])),
            "Estimated Data Credits when run: {}".format(detail["credits_per_row"]),
        ])
        _numbered_mapping(lines, "Input mapping", spec["input_mapping"])
        _numbered_mapping(lines, "Provider parameters", spec["provider_parameters"])
        if spec["operation_type"] == "search":
            lines.extend(["### Search instructions", ""])
            _numbered(lines, [
                "Search terms: {}".format(_plain(spec["search_terms"])),
                "Title filters: {}".format(_plain(spec["title_filters"]) or "None"),
                "Description filters: {}".format(_plain(spec["description_filters"]) or "None"),
            ])

    lines.extend(["## 10. Decision logic", "",
                  "The exact Clay formula syntax remains in the technical JSON. Apply these readable rules:", ""])
    for index, item in enumerate(steps["7"]["requirement_rules"], 1):
        lines.extend(["{}. {} uses {}. Keep it unknown when {}.".format(
            index, item["requirement_id"], _plain(item["source_columns"]), _plain(item["unknown_when"])
        ), ""])
    for index, item in enumerate(step10["decision_columns"], 1):
        lines.extend(["{}. {} uses {} and runs when {}.".format(
            index, item["column_name"], item["mode"], _plain(item["run_condition"])
        ), ""])
        if item["mode"] == "ai":
            lines.extend(["   Model: {}".format(item["model"]), "",
                          "   Human review: {}".format(_plain(item["human_review_rule"])), ""])

    lines.extend(["## 11. QA cases", ""])
    for index, item in enumerate(step10["qa_cases"], 1):
        lines.extend(["{}. {} — {}. Expected: {}".format(
            index, item["case_type"].capitalize(), _plain(item["scenario"]), _plain(item["expected_behavior"])
        ), ""])

    lines.extend(["## 12. Costs", ""])
    _numbered(lines, [
        "Pilot rows: {}".format(cost["pilot_rows"]),
        "Campaign Data Credit ceiling: {}".format(brief["volume_and_budget"]["maximum_data_credits"]),
        "Campaign Clay Action ceiling: {}".format(brief["volume_and_budget"]["maximum_clay_actions"]),
        "Worst-case Data Credits per company: {}".format(cost["worst_case_credits_per_row"]),
        "Worst-case pilot Data Credits: {}".format(cost["worst_case_pilot_credits"]),
        "Worst-case Clay Actions per company: {}".format(cost["clay_actions_per_row"]),
        "Worst-case pilot Clay Actions: {}".format(cost["worst_case_pilot_actions"]),
        "Reconfirm live prices and action behaviour before spending.",
    ])

    lines.extend(["## 13. Stop rules", ""])
    _numbered(lines, step10["stop_rules"])

    lines.extend(["## 14. Step 11 assurance loop", "",
                  "No live evidence is implied. After E returns, keep the fact separate from interpretation and reassess every affected C and Y.", "",
                  "### Pre-execution assumptions", ""])
    _numbered(lines, design["pre_execution_assumptions"])
    assurance = design["assurance_loop"]
    _numbered(lines, [
        "Reasonable assurance: {}".format(assurance["reasonable_assurance"]),
        "Another X: {}".format(assurance["more_x"]),
        "Revised pathway: {}".format(assurance["revise_pathway"]),
        "Added C: {}".format(assurance["add_c"]), "Added Y: {}".format(assurance["add_y"]),
        "Stop unresolved: {}".format(assurance["stop_unresolved"]),
        "Stop negative: {}".format(assurance["stop_negative"]),
    ])

    lines.extend(["## 15. Return contract", "", _plain(step10["return_instructions"]), ""])
    lines.extend(["## 16. Achieved versus not achieved", "",
                  "| Category | Items |", "| --- | --- |",
                  "| Achieved | Campaign design, catalogue audit, route composition, selected plan, and synchronized human and machine design |",
                  "| Not achieved | Live Clay execution, returned E, assurance decision, People Intelligence, or outreach |",
                  "| Blocked | None in the pre-execution design |",
                  "| Awaiting owner authority | Credit spend and live Clay execution |", ""])
    rendered = "\n".join(lines).rstrip() + "\n"
    validate_human_guide(rendered, selected, design)
    return rendered


def validate_human_guide(rendered: str, selected: Dict[str, Any], design: Dict[str, Any]) -> None:
    if "{" in rendered or "}" in rendered or "```json" in rendered:
        raise ValueError("Human guide contains machine-shaped JSON or formula braces")
    required_tokens = [selected["selected_plan"]["plan_id"]]
    required_tokens.extend(item["id"] for item in design["steps"]["5"]["requirements"])
    required_tokens.extend(item["id"] for item in design["steps"]["9"]["questions"])
    required_tokens.extend(item["action_id"] for item in design["steps"]["10"]["evidence_columns"])
    missing = [value for value in required_tokens if value not in rendered]
    if missing:
        raise ValueError("Human guide is not equivalent to the machine design: {}".format(", ".join(missing)))
    for heading in ("## 1. Campaign at a glance", "## 16. Achieved versus not achieved"):
        if heading not in rendered:
            raise ValueError("Human guide is missing {}".format(heading))
