"""Create a portable JSON snapshot of one complete Company Intelligence run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Union

from ..schemas import (
    Assessment, AssuranceDecision, CampaignBrief, CampaignSelection, CampaignVersion, CapabilityGap, ClientProfile, Company,
    Criterion, EvidenceRecord, EvidenceRequirement, Run, XBundle, XCandidate, YQuestion,
)
from ..storage import CompanyIntelligenceStore


def build_run_snapshot(store: CompanyIntelligenceStore, run_id: str) -> Dict[str, Any]:
    """Build a self-contained export without modifying the run or its history."""
    run = _required(store.get(Run, run_id), "run")
    company = _required(store.get(Company, run.company_id), "company")
    campaign = _required(store.get(CampaignVersion, run.campaign_id), "campaign")
    client = store.get(ClientProfile, campaign.client_id) if campaign.client_id else None
    selection = store.get(CampaignSelection, campaign.selection_id) if campaign.selection_id else None
    questions = store.list_for_run(YQuestion, run_id)
    evidence = store.list_for_run(EvidenceRecord, run_id)

    question_entries = []
    for question in questions:
        criteria = store.list_by(Criterion, "y_id", question.y_id)
        criterion_entries = []
        for criterion in criteria:
            criterion_entries.append({
                **criterion.to_dict(),
                "evidence_requirements": [item.to_dict() for item in store.list_by(
                    EvidenceRequirement, "c_id", criterion.c_id
                )],
            })
        question_entries.append({**question.to_dict(), "criteria": criterion_entries})

    evidence_entries = []
    for record in evidence:
        candidate = store.get(XCandidate, record.x_id)
        evidence_entries.append({
            **record.to_dict(),
            "x_candidate": candidate.to_dict() if candidate else None,
        })

    return {
        "client": client.to_dict() if client else None,
        "campaign_selection": selection.to_dict() if selection else None,
        "company": company.to_dict(),
        "campaign": campaign.to_dict(),
        "campaign_briefs": [item.to_dict() for item in store.list_by(CampaignBrief, "campaign_id", run.campaign_id)],
        "run": run.to_dict(),
        "decision_set": question_entries,
        "x_bundles": [item.to_dict() for item in store.list_for_run(XBundle, run_id)],
        "capability_gaps": [item.to_dict() for item in store.list_for_run(CapabilityGap, run_id)],
        "evidence": evidence_entries,
        "assessments": [item.to_dict() for item in store.list_for_run(Assessment, run_id)],
        "assurance_decisions": [item.to_dict() for item in store.list_for_run(AssuranceDecision, run_id)],
        "history": [item.to_dict() for item in store.run_history(run_id)],
    }


def write_run_json(store: CompanyIntelligenceStore, run_id: str, output_path: Union[Path, str]) -> Path:
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(build_run_snapshot(store, run_id), indent=2, sort_keys=True) + "\n")
    return target


def _required(value: Any, label: str) -> Any:
    if value is None:
        raise ValueError("Run export is missing its {}".format(label))
    return value
