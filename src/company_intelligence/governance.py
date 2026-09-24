"""Cross-stage governance for the reusable Company Intelligence workflow.

The functions in this module are deliberately deterministic. They do not
pretend to judge whether a campaign or evidence source is commercially right;
they make the owner-visible exploration, identity, specificity, and lifecycle
requirements impossible to omit silently.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Union


MIN_CAMPAIGN_OPTIONS = 10
MIN_PATHWAY_CANDIDATES = 15

RUN_MODES = {"fresh", "resume_exact_version", "audit_only"}
CAMPAIGN_EVALUATION_FIELDS = {
    "outcome_fit", "observability", "repeatability", "market_breadth",
    "sales_friction", "signal_diversity", "risk",
}
COMPARISON_DIMENSIONS = {
    "evidence_coverage", "source_quality", "cost", "manual_effort", "failure_modes",
}

_GENERIC_VALUES = {
    "configured campaign industries", "configured industries", "target geography",
    "target industry", "target industries", "campaign industries", "relevant companies",
    "relevant roles", "exact query", "exact filters", "exact setup", "tbd", "todo",
    "placeholder", "replace me", "replace-with-value", "as configured",
}
_PLACEHOLDER_PATTERN = re.compile(
    r"\b(?:tbd|todo|placeholder|replace(?:-|\s+)(?:with|me)|as configured|to be confirmed)\b",
    re.IGNORECASE,
)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _substantive(value: Any, minimum_words: int = 4) -> bool:
    return _text(value) and len(value.split()) >= minimum_words


def validate_run_manifest(manifest: Any, allowed_modes: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """Validate an explicit run declaration so old client state cannot leak in."""
    if not isinstance(manifest, dict):
        raise ValueError("A run_manifest is required; declare fresh, resume_exact_version, or audit_only")
    mode = manifest.get("mode")
    if mode not in RUN_MODES:
        raise ValueError("run_manifest.mode must be fresh, resume_exact_version, or audit_only")
    if allowed_modes is not None and mode not in set(allowed_modes):
        raise ValueError("Run mode {} is not allowed for this command".format(mode))
    for field in ("client_workspace", "repository_revision", "declared_by"):
        if not _text(manifest.get(field)):
            raise ValueError("run_manifest requires {}".format(field))
    source = manifest.get("source_campaign")
    if mode == "fresh" and source not in (None, {}):
        raise ValueError("A fresh run cannot inherit a prior campaign")
    if mode == "resume_exact_version":
        if not isinstance(source, dict):
            raise ValueError("resume_exact_version requires source_campaign")
        for field in ("campaign_id", "version", "content_sha256"):
            if not _text(source.get(field)):
                raise ValueError("resume_exact_version source_campaign requires {}".format(field))
    normalized = dict(manifest)
    normalized["mode"] = mode
    normalized["scope"] = "client_specific_company_intelligence"
    normalized.setdefault("declared_at", datetime.now(timezone.utc).isoformat())
    return normalized


def create_run_manifest(input_path: Union[Path, str], output_path: Union[Path, str]) -> Path:
    """Create one immutable declaration, including audit-only runs."""
    manifest = validate_run_manifest(json.loads(Path(input_path).read_text()))
    target = Path(output_path)
    if target.exists():
        raise ValueError("Run manifest already exists; do not overwrite run identity")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x") as handle:
        handle.write(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return target


def validate_campaign_options(options: Sequence[Any]) -> None:
    """Enforce breadth and a decision-oriented comparison for a fresh run."""
    if len(options) < MIN_CAMPAIGN_OPTIONS:
        raise ValueError(
            "A fresh strategy review requires at least {} campaign options".format(MIN_CAMPAIGN_OPTIONS)
        )
    raw_names = [getattr(option, "name", "") for option in options]
    if any(not _text(name) for name in raw_names):
        raise ValueError("Every campaign option needs a non-empty name")
    names = [name.strip().casefold() for name in raw_names]
    if len(names) != len(set(names)):
        raise ValueError("Campaign option names must be unique")
    for option in options:
        evaluation = getattr(option, "evaluation", None)
        if not isinstance(evaluation, dict) or set(evaluation) != CAMPAIGN_EVALUATION_FIELDS:
            raise ValueError(
                "Campaign {} must evaluate {}".format(
                    getattr(option, "name", "<unnamed>"), ", ".join(sorted(CAMPAIGN_EVALUATION_FIELDS))
                )
            )
        for field, value in evaluation.items():
            if not _substantive(value, 3):
                raise ValueError("Campaign {} needs a substantive {} assessment".format(option.name, field))


def campaign_identity_payload(campaign: Any, brief: Dict[str, Any]) -> Dict[str, Any]:
    """Return only the immutable business identity fields used across stages."""
    return {
        "campaign_id": campaign.campaign_id,
        "campaign_version": campaign.version,
        "campaign_name": campaign.name,
        "campaign_hypothesis": campaign.hypothesis,
        "product_offer": brief["product_offer"],
        "target_company_context": brief["target_company_context"],
        "objective": brief["objective"],
        "company_decision": brief["company_decision"],
        "prediction_target": brief["prediction_target"],
    }


def campaign_identity_sha256(campaign: Any, brief: Dict[str, Any]) -> str:
    payload = campaign_identity_payload(campaign, brief)
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_pathway_candidates(review: Dict[str, Any], requirement_ids: set[str]) -> List[Dict[str, Any]]:
    """Require at least fifteen distinct evidence-pathway ideas before composition."""
    pathways = review.get("pathway_candidates")
    if not isinstance(pathways, list) or len(pathways) < MIN_PATHWAY_CANDIDATES:
        raise ValueError(
            "Route-space review requires at least {} evidence-pathway candidates before composition".format(
                MIN_PATHWAY_CANDIDATES
            )
        )
    seen = set()
    allowed = {"candidate", "included", "infeasible", "redundant", "outside_scope"}
    for item in pathways:
        if not isinstance(item, dict) or not _text(item.get("pathway_id")):
            raise ValueError("Every evidence pathway needs a pathway_id")
        pathway_id = item["pathway_id"]
        if pathway_id in seen:
            raise ValueError("Evidence pathway IDs must be unique")
        seen.add(pathway_id)
        for field in ("name", "evidence_family", "distinctive_axis", "source_quality", "failure_mode"):
            if not _substantive(item.get(field), 3):
                raise ValueError("Evidence pathway {} needs a substantive {}".format(pathway_id, field))
        linked = item.get("requirement_ids")
        if (not isinstance(linked, list) or not linked or not set(linked).issubset(requirement_ids)
                or len(linked) != len(set(linked))):
            raise ValueError("Evidence pathway {} must cite exact Step 5 requirement IDs".format(pathway_id))
        y_ids = item.get("y_ids")
        if not isinstance(y_ids, list) or not y_ids or any(not _text(value) for value in y_ids):
            raise ValueError("Evidence pathway {} must cite at least one material Y".format(pathway_id))
        if item.get("disposition") not in allowed:
            raise ValueError("Evidence pathway {} has an invalid disposition".format(pathway_id))
    return pathways


def validate_composition_review(review: Dict[str, Any], plans: Sequence[Dict[str, Any]]) -> None:
    """Validate AND/OR composition, dominance decisions, and arithmetic."""
    composition = review.get("composition_review")
    if not isinstance(composition, dict):
        raise ValueError("A route composition review is required before plan selection")
    if composition.get("logic") != "AND_across_material_Y_OR_within_alternative_pathways":
        raise ValueError("Composition must use AND across material Y and OR within alternative pathways")
    for field in ("shared_action_policy", "fallback_policy", "dominance_policy"):
        if not _substantive(composition.get(field), 5):
            raise ValueError("Composition review needs a substantive {}".format(field))
    composites = composition.get("composites")
    if not isinstance(composites, list) or len(composites) < 2:
        raise ValueError("Composition review requires at least two complete composite alternatives")
    plan_by_id = {item["plan_id"]: item for item in plans}
    if (len(composites) != len(plan_by_id)
            or {item.get("plan_id") for item in composites} != set(plan_by_id)):
        raise ValueError("Each execution plan needs exactly one composition analysis")
    pathway_ids = {item["pathway_id"] for item in review["pathway_candidates"]}
    for item in composites:
        plan_id = item["plan_id"]
        included = item.get("pathway_ids")
        if (not isinstance(included, list) or not included or not set(included).issubset(pathway_ids)
                or len(included) != len(set(included))):
            raise ValueError("Composite {} must cite valid pathway IDs".format(plan_id))
        for field in ("shared_action_ids", "conditional_fallback_action_ids", "dominance_decisions"):
            if not isinstance(item.get(field), list):
                raise ValueError("Composite {} requires {}".format(plan_id, field))
        cost = plan_by_id[plan_id]["cost_model"]
        composite_credits = cost["worst_case_credits_per_row"]
        composite_actions = cost["clay_actions_per_row"]
        if (item.get("composite_worst_case_credits_per_row") not in (None, composite_credits)
                or item.get("composite_actions_per_row") not in (None, composite_actions)):
            raise ValueError("Composite {} cost must match the normalized execution plan".format(plan_id))
        item["composite_worst_case_credits_per_row"] = composite_credits
        item["composite_actions_per_row"] = composite_actions
        independent_credits = item.get("independent_worst_case_credits_per_row")
        independent_actions = item.get("independent_actions_per_row")
        if (not isinstance(independent_credits, (int, float)) or isinstance(independent_credits, bool)
                or independent_credits < composite_credits
                or not isinstance(independent_actions, int) or isinstance(independent_actions, bool)
                or independent_actions < composite_actions):
            raise ValueError("Composite {} independent baseline cannot be below composite cost".format(plan_id))
        expected_credit_saving = 0 if independent_credits == 0 else round(
            100 * (independent_credits - composite_credits) / independent_credits, 1
        )
        expected_action_saving = 0 if independent_actions == 0 else round(
            100 * (independent_actions - composite_actions) / independent_actions, 1
        )
        if item.get("credit_savings_percent") not in (None, expected_credit_saving):
            raise ValueError("Composite {} credit-savings math is incorrect".format(plan_id))
        if item.get("action_savings_percent") not in (None, expected_action_saving):
            raise ValueError("Composite {} action-savings math is incorrect".format(plan_id))
        item["credit_savings_percent"] = expected_credit_saving
        item["action_savings_percent"] = expected_action_saving
    recommended = composition.get("recommended_plan_id")
    if recommended not in plan_by_id:
        raise ValueError("Composition recommendation must name a reviewed execution plan")


def _reject_generic(value: Any, label: str, minimum_words: int = 2) -> None:
    if not _text(value) or len(value.split()) < minimum_words:
        raise ValueError("{} must be operationally specific".format(label))
    normalized = value.strip().casefold()
    if normalized in _GENERIC_VALUES or _PLACEHOLDER_PATTERN.search(value):
        raise ValueError("{} contains a generic placeholder".format(label))


def validate_operational_specificity(design: Dict[str, Any], *, lifecycle: str) -> None:
    """Reject non-empty but non-buildable Clay setup text."""
    steps = design["steps"]
    find = steps["6"]["find_companies"]
    for item in find["filters"]:
        _reject_generic(item.get("field"), "Find Companies filter field", 1)
        _reject_generic(item.get("operator"), "Find Companies filter operator", 1)
        _reject_generic(str(item.get("value", "")), "Find Companies filter value", 1)
        if not _substantive(item.get("reason"), 2):
            raise ValueError("Each Find Companies filter needs a substantive reason")
    for item in find["baseline_columns"]:
        _reject_generic(item.get("name"), "Baseline column name", 1)
        _reject_generic(item.get("clay_source"), "Baseline Clay source", 1)
        if not _substantive(item.get("purpose"), 3):
            raise ValueError("Each baseline column needs a substantive purpose")
    for item in steps["10"]["evidence_columns"]:
        spec = item.get("operational_spec")
        if not isinstance(spec, dict):
            raise ValueError("Step 10 action {} requires operational_spec".format(item.get("action_id")))
        if not isinstance(spec.get("input_mapping"), dict) or not spec["input_mapping"]:
            raise ValueError("Step 10 action {} requires exact input_mapping".format(item["action_id"]))
        if not isinstance(spec.get("provider_parameters"), dict) or not spec["provider_parameters"]:
            raise ValueError("Step 10 action {} requires provider_parameters".format(item["action_id"]))
        _reject_generic(spec.get("operation_type"), "Action operation type", 1)
        for mapping_name in ("input_mapping", "provider_parameters"):
            for key, value in spec[mapping_name].items():
                _reject_generic(str(key), "{} key".format(mapping_name), 1)
                if isinstance(value, str):
                    _reject_generic(value, "{} value".format(mapping_name), 1)
        _reject_generic(spec.get("freshness_rule"), "Action freshness rule", 2)
        result_limit = spec.get("result_limit")
        if not isinstance(result_limit, int) or isinstance(result_limit, bool) or result_limit < 1:
            raise ValueError("Step 10 action {} requires a positive result_limit".format(item["action_id"]))
        output_fields = spec.get("output_fields")
        if not isinstance(output_fields, list) or not output_fields or any(not _text(value) for value in output_fields):
            raise ValueError("Step 10 action {} requires exact output_fields".format(item["action_id"]))
        for value in output_fields:
            _reject_generic(value, "Action output field", 1)
        if spec.get("operation_type") == "search":
            search_terms = spec.get("search_terms")
            if not isinstance(search_terms, list) or not search_terms or any(not _text(value) for value in search_terms):
                raise ValueError("Search action {} requires search_terms".format(item["action_id"]))
            for value in search_terms:
                _reject_generic(value, "Search term", 1)
            for field in ("title_filters", "description_filters"):
                values = spec.get(field)
                if not isinstance(values, list) or any(not _text(value) for value in values):
                    raise ValueError("Search action {} requires {}".format(item["action_id"], field))
                for value in values:
                    _reject_generic(value, "Search {} value".format(field), 1)
    validate_lifecycle_assumptions(design.get("pre_execution_assumptions"), lifecycle)


def validate_lifecycle_assumptions(assumptions: Any, lifecycle: str) -> None:
    if not isinstance(assumptions, list) or not assumptions:
        raise ValueError("Pre-execution assumptions are required")
    forbidden = {
        "selected": ("after selection", "once selected", "will be selected"),
        "frozen": ("after selection", "once selected", "will be selected", "after the owner selects",
                   "will be frozen", "to be frozen"),
    }
    lowered = [str(item).casefold() for item in assumptions]
    for phrase in forbidden.get(lifecycle, ()):
        if any(phrase in item for item in lowered):
            raise ValueError("Lifecycle-stale assumption found at {} stage: {}".format(lifecycle, phrase))


def validate_status_table(status: Any) -> None:
    required = {"achieved", "not_achieved", "blocked", "awaiting_owner_authority"}
    if not isinstance(status, dict) or set(status) != required:
        raise ValueError("Every report requires achieved, not_achieved, blocked, and awaiting_owner_authority status")
    if any(not isinstance(status[key], list) for key in required):
        raise ValueError("Every report status category must be a list")
