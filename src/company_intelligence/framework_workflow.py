"""Auditable, file-backed implementation of Company Intelligence steps 0–11.

This is a planning gate, not a research agent or permission to spend credits.
The case file records analyst-supplied outputs for each step. Missing or invalid
predecessors prevent a later step from being treated as ready.
"""

from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Union

from .catalogue.loader import load_bundled_canonical_catalogue


STEP_NAMES = (
    "Select a bounded campaign",
    "Write the campaign brief",
    "State the core customer value",
    "Derive necessary customer conditions",
    "Define measurable observables",
    "Specify factual evidence requirements",
    "Collect low-cost known facts",
    "Subtract what known facts answer",
    "Validate the named company",
    "Frame remaining questions and pathways",
    "Choose an exact, costed evidence bundle",
    "Assess evidence and decide assurance",
)


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _require_text(item: Mapping[str, Any], fields: tuple[str, ...]) -> None:
    for field in fields:
        if not _nonempty(item.get(field)):
            raise ValueError("requires non-empty {}".format(field))


def _require_list(item: Mapping[str, Any], field: str) -> List[Any]:
    value = item.get(field)
    if not isinstance(value, list) or not value:
        raise ValueError("requires a non-empty {} list".format(field))
    return value


def _unique_ids(items: List[Mapping[str, Any]], label: str) -> set[str]:
    identifiers = [item.get("id") for item in items]
    if any(not _nonempty(identifier) for identifier in identifiers):
        raise ValueError("{} need non-empty IDs".format(label))
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("{} IDs must be unique".format(label))
    return set(identifiers)


def _validate_step(number: int, case: Dict[str, Any], campaign: Dict[str, Any],
                   selected_plan: Optional[Dict[str, Any]]) -> None:
    steps = case["steps"]
    item = steps[str(number)]
    if not isinstance(item, dict):
        raise ValueError("step output must be an object")
    if number == 0:
        if not _nonempty(campaign.get("selection_id")):
            raise ValueError("campaign has no recorded human selection")
        if item.get("campaign_id") != campaign.get("campaign_id"):
            raise ValueError("selected campaign ID does not match the case")
        _require_text(item, ("selection_reason",))
    elif number == 1:
        _require_text(item, ("offer", "target_context", "objective", "company_decision", "prediction", "exclusions_note"))
        if selected_plan is not None:
            brief = selected_plan.get("campaign_brief", {})
            for case_field, brief_field in (
                ("offer", "product_offer"), ("target_context", "target_company_context"),
                ("objective", "objective"), ("company_decision", "company_decision"),
                ("prediction", "prediction_target"),
            ):
                if item[case_field] != brief.get(brief_field):
                    raise ValueError("Step 1 {} differs from the selected plan's holistic brief".format(case_field))
    elif number == 2:
        _require_text(item, ("customer_outcome", "why_the_offer_creates_it"))
    elif number == 3:
        conditions = _require_list(item, "conditions")
        _unique_ids(conditions, "Conditions")
        for condition in conditions:
            _require_text(condition, ("condition", "why_value_depends_on_it"))
    elif number == 4:
        observables = _require_list(item, "observables")
        condition_ids = _unique_ids(steps["3"]["conditions"], "Conditions")
        _unique_ids(observables, "Observables")
        for observable in observables:
            _require_text(observable, ("condition_id", "measure", "limitations"))
            if observable["condition_id"] not in condition_ids:
                raise ValueError("observable refers to an unknown condition")
        if {item["condition_id"] for item in observables} != condition_ids:
            raise ValueError("every necessary condition needs an observable")
    elif number == 5:
        requirements = _require_list(item, "requirements")
        observable_ids = _unique_ids(steps["4"]["observables"], "Observables")
        _unique_ids(requirements, "Evidence requirements")
        for requirement in requirements:
            _require_text(requirement, ("observable_id", "fact_needed", "scope", "freshness", "supports", "challenges", "rules_out"))
            if requirement["observable_id"] not in observable_ids:
                raise ValueError("evidence requirement refers to an unknown observable")
        if {item["observable_id"] for item in requirements} != observable_ids:
            raise ValueError("every observable needs a factual evidence requirement")
    elif number == 6:
        facts = item.get("facts")
        if not isinstance(facts, list):
            raise ValueError("facts must be a list, even if empty")
        _require_text(item, ("search_methods",))
        if not facts:
            _require_text(item, ("no_facts_reason",))
        _unique_ids(facts, "Known facts")
        for fact in facts:
            _require_text(fact, ("statement", "source", "observed_at", "limitations"))
    elif number == 7:
        coverage = _require_list(item, "coverage")
        requirement_ids = _unique_ids(steps["5"]["requirements"], "Evidence requirements")
        fact_ids = _unique_ids(steps["6"]["facts"], "Known facts")
        if {entry.get("requirement_id") for entry in coverage} != requirement_ids or len(coverage) != len(requirement_ids):
            raise ValueError("coverage must classify every evidence requirement exactly once")
        for entry in coverage:
            if entry.get("status") not in {"answered", "contradicted", "irrelevant", "unknown"}:
                raise ValueError("coverage status must be answered, contradicted, irrelevant, or unknown")
            _require_text(entry, ("reason",))
            linked = entry.get("fact_ids", [])
            if not isinstance(linked, list) or not set(linked).issubset(fact_ids):
                raise ValueError("coverage references an unknown known-fact ID")
            if entry["status"] in {"answered", "contradicted"} and not linked:
                raise ValueError("answered/contradicted coverage needs a cited known fact")
            if entry["status"] == "unknown" and linked:
                raise ValueError("unknown coverage cannot claim a resolving known fact")
    elif number == 8:
        _require_text(item, ("company_name", "domain", "source", "checked_at", "verified_by", "identity_reason"))
        if item["company_name"] != case.get("company_name"):
            raise ValueError("validated company name does not match the case")
        if item.get("status") != "verified":
            raise ValueError("company identity is not verified; no paid evidence planning")
        for check in ("active_domain", "operating_company", "correct_entity", "not_duplicate"):
            if item.get(check) is not True:
                raise ValueError("company validation requires {}=true".format(check))
    elif number == 9:
        unknown_ids = {entry["requirement_id"] for entry in steps["7"]["coverage"] if entry["status"] == "unknown"}
        questions = item.get("questions")
        if not isinstance(questions, list):
            raise ValueError("questions must be a list, even if none remain")
        if unknown_ids and not questions:
            raise ValueError("remaining unknown evidence needs questions and pathways")
        covered: set[str] = set()
        _unique_ids(questions, "Questions")
        for question in questions:
            _require_text(question, ("question", "why_it_matters"))
            pathways = _require_list(question, "pathways")
            _unique_ids(pathways, "Pathways")
            for pathway in pathways:
                _require_text(pathway, ("name", "reason"))
                criteria = _require_list(pathway, "criteria")
                for criterion in criteria:
                    _require_text(criterion, ("requirement_id", "criterion", "role"))
                    if criterion["role"] not in {"required", "supporting", "alternative", "disqualifying"}:
                        raise ValueError("criterion role is invalid")
                    if criterion["requirement_id"] not in unknown_ids:
                        raise ValueError("Step 9 may pursue only still-unknown requirements")
                    covered.add(criterion["requirement_id"])
        if covered != unknown_ids:
            raise ValueError("Step 9 must frame every remaining material unknown")
    elif number == 10:
        if selected_plan is None:
            raise ValueError("Step 10 requires a human-selected preliminary plan")
        if selected_plan.get("campaign_id") != campaign.get("campaign_id") or selected_plan.get("plan_selection", {}).get("status") != "selected":
            raise ValueError("selected plan must match the campaign and human selection")
        plan_id = selected_plan.get("selected_plan", {}).get("plan_id")
        if item.get("selected_plan_id") != plan_id:
            raise ValueError("Step 10 must name the selected plan")
        unknown_ids = {entry["requirement_id"] for entry in steps["7"]["coverage"] if entry["status"] == "unknown"}
        if not unknown_ids:
            if item.get("status") != "no_bundle_needed" or item.get("evidence_steps") != []:
                raise ValueError("known facts resolve all needs; no paid bundle is justified")
            _require_text(item, ("reason",))
            return
        if item.get("status") not in {"planned", "capability_gap"}:
            raise ValueError("Step 10 must be planned, capability_gap, or no_bundle_needed")
        evidence_steps = item.get("evidence_steps")
        gaps = item.get("capability_gaps", [])
        if not isinstance(evidence_steps, list) or not isinstance(gaps, list):
            raise ValueError("Step 10 evidence_steps and capability_gaps must be lists")
        if item["status"] == "planned" and not evidence_steps:
            raise ValueError("planned Step 10 requires evidence steps")
        if item["status"] == "capability_gap" and (evidence_steps or not gaps):
            raise ValueError("capability_gap must have gaps and no executable X")
        allowed = {step["x_id"] for step in selected_plan["selected_plan"]["evidence_steps"]}
        catalogue = {capability.x_id: capability for capability in load_bundled_canonical_catalogue()}
        seen: set[str] = set()
        covered: set[str] = set()
        total = 0.0
        for step in evidence_steps:
            _require_text(step, ("x_id", "why_needed", "run_when"))
            requirement_ids = _require_list(step, "requirement_ids")
            if not all(_nonempty(identifier) for identifier in requirement_ids):
                raise ValueError("Step 10 X needs valid requirement IDs")
            x_id = step["x_id"]
            if x_id in seen or x_id not in allowed or x_id not in catalogue:
                raise ValueError("Step 10 uses a duplicate or unselected canonical X ID")
            seen.add(x_id)
            if not set(requirement_ids).issubset(unknown_ids):
                raise ValueError("Step 10 X must address a remaining unknown requirement")
            capability = catalogue[x_id]
            if capability.applies_to.casefold() not in {"company", "both"} or capability.estimated_cost is None or capability.cost_unit != "credits_per_row":
                raise ValueError("Step 10 X lacks a fixed Company-level per-row cost")
            total += capability.estimated_cost
            covered.update(requirement_ids)
        for gap in gaps:
            _require_text(gap, ("requirement_id", "reason"))
            if gap["requirement_id"] not in unknown_ids:
                raise ValueError("capability gap must address a remaining unknown")
            covered.add(gap["requirement_id"])
        if covered != unknown_ids:
            raise ValueError("Step 10 bundle leaves a material unknown without a capability or explicit gap")
        cap = selected_plan["campaign_brief"]["volume_and_budget"]["maximum_credits_per_row"]
        if cap != "no_limit" and total > cap:
            raise ValueError("Step 10 bundle exceeds the campaign credit cap")
        if "claimed_credits_per_row" in item and float(item["claimed_credits_per_row"]) != total:
            raise ValueError("Step 10 claimed cost differs from canonical catalogue cost")
    elif number == 11:
        _require_text(item, ("decision_reason", "assessor"))
        if item.get("action") not in {"continue", "stop_reasonable_assurance", "stop_unresolved", "stop_negative"}:
            raise ValueError("Step 11 requires one of the four assurance actions")
        evidence = item.get("evidence")
        assessments = item.get("assessments")
        if not isinstance(evidence, list) or not isinstance(assessments, list):
            raise ValueError("Step 11 needs separate factual evidence and assessments lists")
        evidence_ids = _unique_ids(evidence, "Evidence records")
        known_fact_ids = _unique_ids(steps["6"]["facts"], "Known facts")
        requirement_ids = _unique_ids(steps["5"]["requirements"], "Evidence requirements")
        for fact in evidence:
            _require_text(fact, ("source", "observed_at", "factual_result", "status"))
            if fact["status"] not in {"found", "no_data", "error"}:
                raise ValueError("evidence status is invalid")
        for assessment in assessments:
            _require_text(assessment, ("interpretation", "requirement_id", "verdict"))
            if assessment["verdict"] not in {"supports", "challenges", "contradicts", "unresolved"}:
                raise ValueError("assessment verdict is invalid")
            if assessment["requirement_id"] not in requirement_ids:
                raise ValueError("assessment cites an unknown evidence requirement")
            cited_evidence = assessment.get("evidence_id")
            cited_known = assessment.get("known_fact_id")
            if bool(cited_evidence) == bool(cited_known):
                raise ValueError("assessment must cite exactly one evidence or known-fact record")
            if cited_evidence and cited_evidence not in evidence_ids:
                raise ValueError("assessment cites an unknown evidence record")
            if cited_known and cited_known not in known_fact_ids:
                raise ValueError("assessment cites an unknown known fact")
        if item["action"] in {"stop_reasonable_assurance", "stop_negative"} and not assessments:
            raise ValueError("a definitive decision requires an evidence assessment")
        if item["action"] in {"stop_reasonable_assurance", "stop_negative"}:
            found_ids = {fact["id"] for fact in evidence if fact["status"] == "found"}
            usable = any(a.get("evidence_id") in found_ids or a.get("known_fact_id") in known_fact_ids for a in assessments)
            if not usable:
                raise ValueError("no_data and errors are not evidence for a definitive decision")
        if item["action"] == "stop_negative":
            contradicted = {entry["requirement_id"] for entry in steps["7"]["coverage"] if entry["status"] == "contradicted"}
            if not any(a["verdict"] == "contradicts" and (a["requirement_id"] in contradicted or a.get("evidence_id") in {
                fact["id"] for fact in evidence if fact["status"] == "found"
            }) for a in assessments):
                raise ValueError("negative decision requires contradiction, not no_data or error")
        if item["action"] == "stop_reasonable_assurance" and not any(
            a["verdict"] == "supports" for a in assessments
        ):
            raise ValueError("reasonable assurance needs a supporting assessment")


def review_case(case: Dict[str, Any], campaign: Dict[str, Any],
                selected_plan: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Return a visible step ledger; never silently skip a predecessor."""
    if not isinstance(case.get("steps"), dict):
        raise ValueError("Framework case requires a steps object")
    if not _nonempty(case.get("case_id")):
        raise ValueError("Framework case requires a stable case_id")
    ledger = []
    blocked = False
    for number, name in enumerate(STEP_NAMES):
        item = case["steps"].get(str(number))
        if blocked:
            status, note = "not_reached", "Earlier step is incomplete or invalid"
        elif item is None:
            status, note = "pending", "Record this step before continuing"
            blocked = True
        else:
            try:
                _validate_step(number, case, campaign, selected_plan)
                status, note = "complete", "Validated output recorded"
            except (ValueError, TypeError, KeyError) as error:
                status, note = "blocked", str(error)
                blocked = True
        ledger.append({"step": number, "name": name, "status": status, "note": note})
    complete_through = next((entry["step"] - 1 for entry in ledger if entry["status"] != "complete"), 11)
    return {
        "case_id": case["case_id"], "company_name": case.get("company_name"),
        "campaign_id": campaign.get("campaign_id"), "complete_through": complete_through,
        "step_10_ready": complete_through >= 9,
        "operator_plan_ready": complete_through >= 10,
        "decision_complete": complete_through == 11, "ledger": ledger,
        "credit_execution_authorized": False,
    }


def create_framework_review(case_path: Union[Path, str], campaign_path: Union[Path, str],
                            output_directory: Union[Path, str],
                            selected_plan_path: Union[Path, str, None] = None,
                            *, database_path: Union[Path, str]) -> Dict[str, Path]:
    case = json.loads(Path(case_path).read_text())
    campaign = json.loads(Path(campaign_path).read_text())
    from .campaign_framework import validate_bound_case
    from .storage import CompanyIntelligenceStore
    store = CompanyIntelligenceStore(database_path)
    validate_bound_case(store, case, campaign)
    from .plan_portfolio import require_selected_plan, validate_selected_plan_export
    selection = require_selected_plan(store, campaign["campaign_id"], case["plan_selection_id"])
    if selected_plan_path:
        validate_selected_plan_export(selection, json.loads(Path(selected_plan_path).read_text()))
    selected = selection.selected_export
    review = review_case(case, campaign, selected)
    target = Path(output_directory)
    target.mkdir(parents=True, exist_ok=True)
    # Preserve every reviewed case version even if the working case file changes.
    case_bytes = (json.dumps(case, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    digest = hashlib.sha256(case_bytes).hexdigest()
    history = target / "case_history"
    history.mkdir(parents=True, exist_ok=True)
    snapshot = history / "{}.json".format(digest)
    if not snapshot.exists():
        with snapshot.open("xb") as handle:
            handle.write(case_bytes)
    review["case_sha256"] = digest
    review["case_snapshot"] = str(snapshot)
    json_path = target / "framework_review.json"
    markdown_path = target / "framework_review.md"
    json_path.write_text(json.dumps(review, indent=2) + "\n")
    lines = ["# Company Intelligence framework review", "",
             "Case: `{}`".format(review["case_id"]), "",
             "Reviewed case snapshot: `{}`".format(digest), "",
             "This is a planning audit. It does not authorize Clay credits or execute enrichment.", ""]
    for entry in review["ledger"]:
        lines.append("- **Step {} — {}:** {}. {}".format(entry["step"], entry["name"], entry["status"], entry["note"]))
    lines.extend(["", "Step 10 ready: **{}**. Operator plan ready: **{}**.".format(
        review["step_10_ready"], review["operator_plan_ready"]), ""])
    markdown_path.write_text("\n".join(lines))
    return {"json": json_path, "review": markdown_path}


def create_operator_plan(case_path: Union[Path, str], campaign_path: Union[Path, str],
                         selected_plan_path: Union[Path, str],
                         output_path: Union[Path, str], *, database_path: Union[Path, str]) -> Path:
    """Render a no-execution plan only after this company's steps 0–10 pass."""
    case = json.loads(Path(case_path).read_text())
    campaign = json.loads(Path(campaign_path).read_text())
    from .campaign_framework import validate_bound_case
    from .storage import CompanyIntelligenceStore
    store = CompanyIntelligenceStore(database_path)
    validate_bound_case(store, case, campaign)
    from .plan_portfolio import require_selected_plan, validate_selected_plan_export
    selection = require_selected_plan(store, campaign["campaign_id"], case["plan_selection_id"])
    validate_selected_plan_export(selection, json.loads(Path(selected_plan_path).read_text()))
    selected = selection.selected_export
    review = review_case(case, campaign, selected)
    if not review["operator_plan_ready"]:
        entry = next(entry for entry in review["ledger"] if entry["status"] in {"pending", "blocked"})
        raise ValueError("Operator plan blocked at Step {}: {}".format(entry["step"], entry["note"]))
    step = case["steps"]["10"]
    capabilities = {capability.x_id: capability for capability in load_bundled_canonical_catalogue()}
    lines = ["# Company Intelligence operator plan", "",
             "Campaign: **{}**".format(campaign["name"]),
             "Company: **{}** ({})".format(case["company_name"], case["steps"]["8"]["domain"]),
             "Case revision (SHA-256): `{}`".format(hashlib.sha256(
                 (json.dumps(case, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
             ).hexdigest()),
             "Selected preliminary plan: `{}`".format(step["selected_plan_id"]), "",
             "Steps 0–9 were validated for this named company before selecting X.",
             "**Planning only. Do not run credit-consuming Clay actions without prior explicit approval.**", ""]
    if step["status"] == "no_bundle_needed":
        lines.extend(["Known facts resolved the evidence needs. No X bundle is justified.", ""])
    elif step["status"] == "capability_gap":
        lines.extend(["No catalogue X was suitable. Do not run Clay for this case.", "",
                      "Remaining capability gaps:", ""])
        for gap in step["capability_gaps"]:
            lines.append("- `{}`: {}".format(gap["requirement_id"], gap["reason"]))
        lines.append("")
    else:
        lines.extend(["## Exact evidence bundle", ""])
        for index, item in enumerate(step["evidence_steps"], start=1):
            capability = capabilities[item["x_id"]]
            lines.extend(["{}. **{}** (`{}`; {})".format(index, capability.canonical_name,
                          capability.x_id, capability.provider),
                          "   - Answers evidence requirements: {}".format(", ".join("`{}`".format(x) for x in item["requirement_ids"])),
                          "   - Why: {}".format(item["why_needed"]),
                          "   - Run only when: {}".format(item["run_when"]),
                          "   - Estimated cost: {} {}".format(capability.estimated_cost, capability.cost_unit)])
        lines.extend(["", "Estimated maximum for this bundle: **{} credits per row**.".format(
            sum(capabilities[item["x_id"]].estimated_cost for item in step["evidence_steps"])), ""])
        for gap in step.get("capability_gaps", []):
            lines.append("- Unresolved capability gap `{}`: {}".format(gap["requirement_id"], gap["reason"]))
    lines.extend(["## Return factual results for Step 11", "",
                  "For each X, record the source, observed time, factual result, and status ",
                  "(`found`, `no_data`, or `error`). Then write a separate interpretation and",
                  "choose continue, stop with reasonable assurance, stop unresolved, or stop negative.",
                  "No data or an execution error is not negative evidence.", ""])
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines))
    return target
