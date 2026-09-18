"""File-driven, API-free campaign strategy review and human selection."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Dict, Union

from .reasoning.contracts import CampaignIntent, CampaignProposal
from .reasoning.planning import StaticReasoningProvider
from .runtime import CampaignSelectionService, ClientInput
from .schemas import CampaignSelection, CampaignVersion, ClientProfile
from .storage import CompanyIntelligenceStore


def create_strategy_review(input_path: Union[Path, str], output_directory: Union[Path, str]) -> Dict[str, Path]:
    """Persist supplied AI/human campaign options and render them for review."""
    source = Path(input_path)
    payload = json.loads(source.read_text())
    try:
        client = ClientInput(**payload["client"])
        intent = CampaignIntent(**payload.get("intent", {}))
        options = [CampaignProposal(**item) for item in payload["campaign_options"]]
    except (KeyError, TypeError) as error:
        raise ValueError("Strategy input does not match the required client/intent/campaign_options contract") from error
    if len(options) < 2:
        raise ValueError("A strategy review requires at least two campaign options")

    output_directory = Path(output_directory)
    database_path = output_directory / "strategy.sqlite"
    store = CompanyIntelligenceStore(database_path)
    provider = StaticReasoningProvider(options, [], {}, {})
    selection = CampaignSelectionService(store, provider).propose(client, intent)
    review_path = output_directory / "campaign_options.md"
    review_path.parent.mkdir(parents=True, exist_ok=True)
    review_path.write_text(render_strategy_review(store, selection))
    manifest_path = output_directory / "campaign_selection.json"
    manifest_path.write_text(json.dumps(selection.to_dict(), indent=2, sort_keys=True) + "\n")
    return {"database": database_path, "review": review_path, "selection": manifest_path}


def select_strategy(database_path: Union[Path, str], selection_id: str, campaign_name: str,
                    output_path: Union[Path, str]) -> Path:
    """Freeze exactly one stored option and export the selected campaign."""
    store = CompanyIntelligenceStore(database_path)
    campaign = CampaignSelectionService(store, None).choose(selection_id, campaign_name)
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(campaign.to_dict(), indent=2, sort_keys=True) + "\n")
    return target


def register_direct_selected_campaign(input_path: Union[Path, str],
                                      output_directory: Union[Path, str]) -> Dict[str, Path]:
    """Save a campaign the owner already selected; do not invent alternatives."""
    payload = json.loads(Path(input_path).read_text())
    try:
        client = ClientInput(**payload["client"])
        chosen = CampaignProposal(**payload["selected_campaign"])
    except (KeyError, TypeError) as error:
        raise ValueError("Direct campaign input requires client and selected_campaign") from error
    output_directory = Path(output_directory)
    database_path = output_directory / "strategy.sqlite"
    campaign_path = output_directory / "selected_campaign.json"
    if database_path.exists() or campaign_path.exists():
        raise ValueError("Direct campaign output already exists; do not overwrite a saved selection")
    store = CompanyIntelligenceStore(database_path)
    from .runtime import validate_client_input
    checked = validate_client_input(client)
    saved_client = store.save(ClientProfile(
        checked.client_name, checked.client_url, checked.offer_summary,
        approved_proof_points=checked.approved_proof_points or [],
    ))
    selection = store.save(CampaignSelection(saved_client.client_id, [asdict(chosen)]))
    campaign = CampaignSelectionService(store, None).choose(selection.selection_id, chosen.name)
    output_directory.mkdir(parents=True, exist_ok=True)
    campaign_path.write_text(json.dumps(campaign.to_dict(), indent=2, sort_keys=True) + "\n")
    return {"database": database_path, "campaign": campaign_path}


def render_strategy_review(store: CompanyIntelligenceStore, selection: CampaignSelection) -> str:
    client = store.get(ClientProfile, selection.client_id)
    if client is None:
        raise ValueError("Strategy review is missing its client")
    lines = [
        "# Campaign Strategy Review", "", "## Client", "",
        "- Client / seller: {}".format(client.name),
        "- Offer: {}".format(client.offer_summary),
        "- Selection ID: {}".format(selection.selection_id),
        "", "## Campaign options", "",
    ]
    for index, option in enumerate(selection.campaign_options, start=1):
        lines.extend([
            "### {}. {}".format(index, option["name"]), "",
            "- Hypothesis: {}".format(option["hypothesis"]),
            "- Target-company context: {}".format(option["target_company_context"]),
            "- Objective: {}".format(option["objective"]),
            "- Decision to make: {}".format(option["company_decision"]),
            "- Prediction target: {}".format(option["prediction_target"]),
            "- Exclusions: {}".format(", ".join(option["exclusions"]) or "None"), "",
        ])
    lines.extend([
        "## Human checkpoint", "",
        "Choose one option by its exact name. No prospect company is required at this stage.",
    ])
    return "\n".join(lines) + "\n"
