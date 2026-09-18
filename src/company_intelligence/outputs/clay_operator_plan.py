"""Render a low-level manual Clay instruction sheet from a stored bundle.

The canonical user-facing workflow is framework_workflow.create_operator_plan;
this engine renderer is retained for controlled demos and internal composition.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Union

from ..schemas import CampaignVersion, ClientProfile, Company, EvidenceRequirement, Run, XBundle, XCandidate
from ..storage import CompanyIntelligenceStore


def render_clay_operator_plan(store: CompanyIntelligenceStore, run: Run, requirement: EvidenceRequirement,
                              bundle: XBundle, candidates: Iterable[XCandidate]) -> str:
    """Describe stored manual work; this function never connects to Clay."""
    if bundle.run_id != run.run_id:
        raise ValueError("The bundle must belong to the run")
    candidate_records = list(candidates)
    candidate_by_catalogue_id = {candidate.catalogue_x_id: candidate for candidate in candidate_records}
    missing = [x_id for x_id in bundle.execution_order if x_id not in candidate_by_catalogue_id]
    if missing:
        raise ValueError("The operator plan is missing candidates for: {}".format(", ".join(missing)))
    company = _required(store.get(Company, run.company_id), "prospect company")
    campaign = _required(store.get(CampaignVersion, run.campaign_id), "campaign")
    client = _required(store.get(ClientProfile, campaign.client_id), "client")
    lines = [
        "# Manual Clay Operator Plan", "",
        "This low-level plan was generated from a stored bundle. It does not prove Steps 0–10 were completed or authorize credit use. It does not log into Clay, spend credits, or assess the result.",
        "", "## Context", "",
        "- Client / seller: {}".format(client.name),
        "- Prospect company: {} ({})".format(company.name, company.website_url),
        "- Campaign: {}".format(campaign.name),
        "- Evidence question: {}".format(requirement.requirement_text),
        "- Planned maximum cost: {}".format(bundle.estimated_cost),
        "", "## Do in Clay", "",
    ]
    for number, canonical_id in enumerate(bundle.execution_order, start=1):
        candidate = candidate_by_catalogue_id[canonical_id]
        lines.extend([
            "### {}. {} [{}]".format(number, candidate.capability_name, canonical_id),
            "- Provider: {}".format(candidate.provider),
            "- Purpose: {}".format(candidate.capability_summary),
            "- Required inputs: {}".format(", ".join(candidate.input_requirements) or "None declared"),
            "- Estimated cost: {} {}".format(candidate.estimated_cost, candidate.cost_unit),
            "- In Clay: use this exact provider/capability on the prospect-company row; do not substitute a similarly named enrichment.",
            "- Return identifier: {}".format(candidate.x_id),
            "",
        ])
    template = {
        "run_id": run.run_id, "bundle_id": bundle.bundle_id,
        "results": [{
            "x_candidate_id": candidate_by_catalogue_id[x_id].x_id, "canonical_x_id": x_id,
            "execution_status": "success | partial | no_data | error", "actual_cost": 0,
            "raw_result": {}, "normalized_result": {}, "limitations": [],
        } for x_id in bundle.execution_order],
    }
    lines.extend([
        "## Bring the factual result back", "",
        "Record the exact result for each completed enrichment using this template. A `no_data` or `error` result is not negative evidence; it remains a factual execution outcome until assessed.",
        "", "```json", json.dumps(template, indent=2), "```",
    ])
    return "\n".join(lines) + "\n"


def write_clay_operator_plan(store: CompanyIntelligenceStore, run: Run, requirement: EvidenceRequirement,
                             bundle: XBundle, candidates: Iterable[XCandidate], output_path: Union[Path, str]) -> Path:
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_clay_operator_plan(store, run, requirement, bundle, candidates))
    return target


def _required(value, label):
    if value is None:
        raise ValueError("Operator plan is missing its {}".format(label))
    return value
