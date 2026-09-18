"""API-free company discovery plans for a human Clay operator.

Discovery happens after a campaign is selected but before any one prospective
company has been chosen.  Clay's Find Companies source creates the candidate
rows; exact canonical X capabilities may then enrich those rows.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Union

from .catalogue.loader import load_bundled_canonical_catalogue
from .schemas import CampaignVersion, CatalogueCapability


@dataclass(frozen=True)
class ResolvedEvidenceStep:
    x_id: str
    canonical_name: str
    provider: str
    purpose: str
    run_when: str
    estimated_cost: float
    cost_unit: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "x_id": self.x_id,
            "canonical_name": self.canonical_name,
            "provider": self.provider,
            "purpose": self.purpose,
            "run_when": self.run_when,
            "estimated_cost": self.estimated_cost,
            "cost_unit": self.cost_unit,
        }


def create_company_discovery_plan(
    selected_campaign_path: Union[Path, str],
    plan_input_path: Union[Path, str],
    output_directory: Union[Path, str],
) -> Dict[str, Path]:
    """Retired public path: it skipped canonical Company Intelligence steps 2–9."""
    raise ValueError(
        "Legacy discovery-plan is retired: a campaign-level Clay plan cannot authorize "
        "Company Intelligence X. Use framework-review for steps 0–11, then "
        "operator-plan after steps 0–10 are validated for a named company."
    )


def _create_legacy_discovery_plan_for_regression_tests(
    selected_campaign_path: Union[Path, str],
    plan_input_path: Union[Path, str],
    output_directory: Union[Path, str],
) -> Dict[str, Path]:
    """Validate a strategy-level discovery plan and render operator artifacts."""
    campaign = CampaignVersion.from_dict(json.loads(Path(selected_campaign_path).read_text()))
    plan = json.loads(Path(plan_input_path).read_text())
    _validate_plan_shape(plan)

    capabilities = {item.x_id: item for item in load_bundled_canonical_catalogue()}
    resolved_steps = _resolve_evidence_steps(plan["evidence_steps"], capabilities)
    worst_case_cost = sum(step.estimated_cost for step in resolved_steps)
    credit_cap = float(plan["per_company_credit_cap"])
    if worst_case_cost > credit_cap:
        raise ValueError(
            "Evidence steps cost {:.2f} per company, above the {:.2f} credit cap".format(
                worst_case_cost, credit_cap,
            )
        )
    ai_cost = float(plan["classification_automation"]["observed_credits_per_row"])
    pilot_count = int(plan["pilot_company_count"])

    normalized = {
        "campaign_id": campaign.campaign_id,
        "campaign_name": campaign.name,
        "campaign_hypothesis": campaign.hypothesis,
        "source": "Clay Find Companies",
        "source_is_catalogue_x": False,
        "source_filters": plan["source_filters"],
        "classification_rules": plan["classification_rules"],
        "classification_automation": plan["classification_automation"],
        "evidence_steps": [step.to_dict() for step in resolved_steps],
        "advance_condition": plan["advance_condition"],
        "reject_conditions": plan["reject_conditions"],
        "pilot_company_count": int(plan["pilot_company_count"]),
        "per_company_credit_cap": credit_cap,
        "worst_case_cost_per_company": worst_case_cost,
        "worst_case_pilot_cost": worst_case_cost * int(plan["pilot_company_count"]),
        "observed_ai_cost_per_processed_row": ai_cost,
        "combined_cost_per_ai_processed_company": worst_case_cost + ai_cost,
        "maximum_ai_cost_for_full_pilot": ai_cost * pilot_count,
        "maximum_combined_cost_for_full_pilot": (worst_case_cost + ai_cost) * pilot_count,
    }

    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    json_path = output_directory / "company_discovery_plan.json"
    markdown_path = output_directory / "clay_company_discovery_plan.md"
    json_path.write_text(json.dumps(normalized, indent=2, sort_keys=True) + "\n")
    markdown_path.write_text(_render_operator_plan(normalized))
    return {"json": json_path, "operator_plan": markdown_path}


def _validate_plan_shape(plan: Dict[str, Any]) -> None:
    required = {
        "source_filters", "classification_rules", "classification_automation", "evidence_steps", "advance_condition",
        "reject_conditions", "pilot_company_count", "per_company_credit_cap",
    }
    missing = required - set(plan)
    if missing:
        raise ValueError("Discovery plan is missing: {}".format(", ".join(sorted(missing))))
    if len(plan["source_filters"]) < 2:
        raise ValueError("Discovery plan requires at least two company-source filters")
    if not 1 <= int(plan["pilot_company_count"]) <= 100:
        raise ValueError("Pilot company count must be between 1 and 100")
    if float(plan["per_company_credit_cap"]) < 0:
        raise ValueError("Per-company credit cap cannot be negative")
    for rule in plan["source_filters"]:
        if not all(rule.get(key) for key in ("field", "operator", "value", "reason")):
            raise ValueError("Each source filter needs field, operator, value, and reason")
    _validate_classification_automation(plan["classification_automation"])


def _validate_classification_automation(automation: Dict[str, Any]) -> None:
    required = {
        "tool", "use_case", "input_column", "input_requirement", "column_reference",
        "preprocessing_steps", "run_condition", "prompt", "output_schema", "human_review_rule",
        "model_selection", "observed_credits_per_row", "cost_note",
    }
    missing = required - set(automation)
    if missing:
        raise ValueError("Classification automation is missing: {}".format(", ".join(sorted(missing))))
    if automation["tool"] != "Clay Use AI":
        raise ValueError("Classification automation must use Clay Use AI, not a web-research agent")
    if automation["use_case"] != "Create or modify content":
        raise ValueError(
            "Classification automation must use Clay's 'Create or modify content' use case"
        )
    if automation["column_reference"] not in automation["prompt"]:
        raise ValueError("Classification prompt must contain the declared Clay column reference")
    if not automation["preprocessing_steps"]:
        raise ValueError("Classification automation requires explicit preprocessing steps")
    if float(automation["observed_credits_per_row"]) < 0:
        raise ValueError("Observed Clay AI credits cannot be negative")
    schema = automation["output_schema"]
    required_outputs = {
        "senior_roles_found", "distinct_functions", "distinct_function_count", "decision", "reason",
    }
    if schema.get("type") != "object" or not required_outputs.issubset(schema.get("properties", {})):
        raise ValueError("Classification output schema is missing required decision fields")
    if not required_outputs.issubset(set(schema.get("required", []))):
        raise ValueError("Every required decision field must be required in the output schema")


def _resolve_evidence_steps(
    requested_steps: List[Dict[str, Any]],
    capabilities: Dict[str, CatalogueCapability],
) -> List[ResolvedEvidenceStep]:
    x_ids = [step.get("x_id") for step in requested_steps]
    if len(x_ids) != len(set(x_ids)):
        raise ValueError("A canonical X_ID may appear only once in a discovery plan")
    resolved = []
    for step in requested_steps:
        x_id = step.get("x_id")
        capability = capabilities.get(x_id)
        if capability is None:
            raise ValueError("Unknown canonical X_ID: {}".format(x_id))
        if capability.applies_to.casefold() not in {"company", "both"}:
            raise ValueError("{} does not apply to Company records".format(x_id))
        if capability.estimated_cost is None:
            raise ValueError("{} has no known estimated cost; it cannot enter a capped pilot".format(x_id))
        if capability.cost_unit != "credits_per_row":
            raise ValueError(
                "{} is billed as {}; a fixed per-company pilot cap cannot be guaranteed".format(
                    x_id, capability.cost_unit or "an unknown unit",
                )
            )
        if not step.get("purpose") or not step.get("run_when"):
            raise ValueError("Each evidence step needs purpose and run_when")
        resolved.append(ResolvedEvidenceStep(
            x_id=x_id,
            canonical_name=capability.canonical_name,
            provider=capability.provider,
            purpose=step["purpose"],
            run_when=step["run_when"],
            estimated_cost=capability.estimated_cost,
            cost_unit=capability.cost_unit or "credits",
        ))
    return resolved


def _render_operator_plan(plan: Dict[str, Any]) -> str:
    lines = [
        "# Clay Company Discovery Plan", "",
        "## Selected campaign", "",
        "- Campaign: {}".format(plan["campaign_name"]),
        "- Hypothesis: {}".format(plan["campaign_hypothesis"]), "",
        "## Important boundary", "",
        "Start with **Clay Find Companies**. This creates candidate company rows and is not a canonical X enrichment.",
        "Do not find people, write sequences, create signals, or update a CRM in this test.", "",
        "## Step 1 — Find candidate companies", "",
    ]
    for rule in plan["source_filters"]:
        lines.append("- **{}** {} **{}** — {}".format(
            rule["field"], rule["operator"], rule["value"], rule["reason"],
        ))
    lines.extend([
        "", "Return at most **{} companies** for the pilot.".format(plan["pilot_company_count"]),
        "", "## Step 2 — Add only these verified company enrichments", "",
    ])
    for index, step in enumerate(plan["evidence_steps"], start=1):
        lines.extend([
            "{}. **{}** (`{}`; provider: {}; estimated cost: {} {})".format(
                index, step["canonical_name"], step["x_id"], step["provider"],
                step["estimated_cost"], step["cost_unit"],
            ),
            "   - Purpose: {}".format(step["purpose"]),
            "   - Run when: {}".format(step["run_when"]),
        ])
    lines.extend(["", "## Step 3 — Classify the evidence automatically", ""])
    lines.extend("- {}".format(rule) for rule in plan["classification_rules"])
    automation = plan["classification_automation"]
    lines.extend([
        "", "### Prepare the AI input", "",
    ])
    lines.extend("{}. {}".format(index, step) for index, step in enumerate(
        automation["preprocessing_steps"], start=1,
    ))
    lines.extend([
        "", "### Exact Clay AI setup", "",
        "- Add column: **{}**".format(automation["tool"]),
        "- Use case: **{}**".format(automation["use_case"]),
        "- Model: **{}**".format(automation["model_selection"]),
        "- Observed AI price: **{} credits per processed row**".format(
            automation["observed_credits_per_row"],
        ),
        "- Input column: **{}**".format(automation["input_column"]),
        "- Input requirement: {}".format(automation["input_requirement"]),
        "- Only run if: `{}`".format(automation["run_condition"]),
        "", "### Copy-paste prompt", "", "```text", automation["prompt"], "```",
        "", "When inserting the data, type `/` in Clay and select **{}** so Clay creates the dynamic reference `{}`.".format(
            automation["input_column"], automation["column_reference"],
        ),
        "", "### Structured output schema", "", "```json",
        json.dumps(automation["output_schema"], indent=2, sort_keys=True), "```",
        "", "### Human review rule", "",
        automation["human_review_rule"],
    ])
    lines.extend([
        "", "## Decision", "",
        "- **Advance:** {}".format(plan["advance_condition"]),
    ])
    lines.extend("- **Reject:** {}".format(rule) for rule in plan["reject_conditions"])
    lines.extend([
        "", "## Credit guardrail", "",
        "- Validated maximum if every listed enrichment runs once: **{:.2f} credits per company**.".format(
            plan["worst_case_cost_per_company"],
        ),
        "- Maximum for the {}-company pilot: **{:.2f} credits**.".format(
            plan["pilot_company_count"], plan["worst_case_pilot_cost"],
        ),
        "- Conditional steps should be skipped when earlier evidence already rejects a company.", "",
        "- Measured AI classification cost: **{:.2f} credits per eligible row**.".format(
            plan["observed_ai_cost_per_processed_row"],
        ),
        "- Combined cost when both steps run: **{:.2f} credits per company**.".format(
            plan["combined_cost_per_ai_processed_company"],
        ),
        "- Maximum if AI runs on all {} pilot rows: **{:.2f} credits**.".format(
            plan["pilot_company_count"], plan["maximum_combined_cost_for_full_pilot"],
        ),
        "- Actual pilot formula: **{:.2f} + ({:.2f} × number of rows passing the AI gate)**.".format(
            plan["worst_case_pilot_cost"], plan["observed_ai_cost_per_processed_row"],
        ),
        "- Cost note: {}".format(
            automation["cost_note"],
        ), "",
    ])
    return "\n".join(lines)
