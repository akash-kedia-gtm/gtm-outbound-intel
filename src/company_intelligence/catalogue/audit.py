"""Full-inventory, requirement-led audit before claiming route coverage."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Iterable, List

from ..schemas import CatalogueCapability


def company_inventory(capabilities: Iterable[CatalogueCapability]) -> List[CatalogueCapability]:
    return sorted((item for item in capabilities if item.applies_to.casefold() in {"company", "both"}),
                  key=lambda item: item.x_id)


def inventory_digest(capabilities: Iterable[CatalogueCapability]) -> str:
    payload = [item.to_dict() for item in company_inventory(capabilities)]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def review_metadata(item: CatalogueCapability) -> Dict[str, Any]:
    return {
        "name": item.canonical_name,
        "provider": item.provider,
        "capability_type": item.capability_type,
        "summary": item.capability_summary,
        "evidence_capabilities": item.evidence_capabilities,
        "typical_output": item.typical_output,
        "input_requirements": item.input_requirements,
        "limitations": item.limitations,
        "geographic_constraints": item.geographic_constraints,
        "industry_constraints": item.industry_constraints,
        "company_type_constraints": item.company_type_constraints,
        "estimated_cost": item.estimated_cost,
        "cost_unit": item.cost_unit,
        "cost_type": item.cost_type,
        "source_match_status": item.source_match_status,
        "source_notes": item.source_notes,
    }


def audit_template(capabilities: Iterable[CatalogueCapability]) -> Dict[str, Any]:
    """A scaffold, not a completed review. Every item must receive a real assessment."""
    inventory = company_inventory(capabilities)
    return {
        "inventory_sha256": inventory_digest(inventory),
        "scope": "all_company_and_both_including_unpriced",
        "method": "full_inventory_requirement_by_requirement",
        "assessments": [
            {"x_id": item.x_id, "metadata": review_metadata(item),
             "disposition": "unreviewed", "requirement_ids": [], "reason": ""}
            for item in inventory
        ],
    }


def validate_catalogue_audit(audit: Any, capabilities: Iterable[CatalogueCapability],
                             requirement_ids: set[str], plans: List[Dict[str, Any]]) -> None:
    inventory = company_inventory(capabilities)
    by_id = {item.x_id: item for item in inventory}
    if not isinstance(audit, dict) or audit.get("scope") != "all_company_and_both_including_unpriced":
        raise ValueError("Full Company/Both catalogue audit is required; a priced or keyword subset is not enough")
    if audit.get("method") != "full_inventory_requirement_by_requirement":
        raise ValueError("Catalogue audit must evaluate the full inventory against the Step 5 requirements")
    if audit.get("inventory_sha256") != inventory_digest(inventory):
        raise ValueError("Catalogue audit does not match the current canonical workbook")
    rows = audit.get("assessments")
    if not isinstance(rows, list) or len(rows) != len(by_id):
        raise ValueError("Catalogue audit must assess every Company/Both capability, including unpriced ones")
    seen = set()
    relevant = set()
    for row in rows:
        if not isinstance(row, dict) or row.get("x_id") not in by_id or row["x_id"] in seen:
            raise ValueError("Catalogue audit contains an unknown or duplicate Company/Both X_ID")
        x_id = row["x_id"]
        seen.add(x_id)
        if row.get("metadata") != review_metadata(by_id[x_id]):
            raise ValueError("Catalogue metadata differs from the current workbook: {}".format(x_id))
        if row.get("disposition") == "unreviewed":
            raise ValueError("Unreviewed catalogue capability blocks plan review: {}".format(x_id))
        linked = row.get("requirement_ids")
        if not isinstance(linked, list) or len(linked) != len(set(linked)) or not set(linked).issubset(requirement_ids):
            raise ValueError("Catalogue assessment has invalid Step 5 requirement IDs: {}".format(x_id))
        if not isinstance(row.get("reason"), str) or len(row["reason"].split()) < 4:
            raise ValueError("Catalogue assessment needs a substantive evidence-fit reason: {}".format(x_id))
        disposition = row.get("disposition")
        if disposition == "not_relevant":
            if linked:
                raise ValueError("Irrelevant capability must not claim a Step 5 link: {}".format(x_id))
        elif disposition in {"candidate", "feasibility_gap"}:
            if not linked:
                raise ValueError("Relevant capability must cite a Step 5 requirement: {}".format(x_id))
            relevant.add(x_id)
            for field in ("input_review", "output_review", "limitations_review", "source_review", "constraints_review"):
                if not isinstance(row.get(field), str) or len(row[field].split()) < 4:
                    raise ValueError("Relevant capability {} needs a substantive {}".format(x_id, field))
            item = by_id[x_id]
            fixed_price = item.estimated_cost is not None and item.cost_unit == "credits_per_row"
            if disposition == "candidate" and not fixed_price:
                raise ValueError("Unpriced or non-per-row capability must be a feasibility_gap: {}".format(x_id))
        else:
            raise ValueError("Unreviewed catalogue capability blocks plan review: {}".format(x_id))
    if seen != set(by_id):
        raise ValueError("Catalogue audit omitted Company/Both capabilities")
    used = {step["x_id"] for plan in plans for step in plan.get("evidence_steps", []) if "x_id" in step}
    if not used.issubset(relevant):
        raise ValueError("Every planned Clay X must have a relevant catalogue assessment")
    for requirement_id in requirement_ids:
        if not any(requirement_id in row["requirement_ids"] for row in rows):
            raise ValueError("No catalogue candidate or feasibility gap was mapped to Step 5 requirement {}".format(requirement_id))
