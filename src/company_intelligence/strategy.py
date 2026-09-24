"""File-driven, API-free campaign strategy review and human selection."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Optional, Union

from .reasoning.contracts import CampaignIntent, CampaignProposal
from .reasoning.planning import StaticReasoningProvider
from .runtime import CampaignSelectionService, ClientInput
from .schemas import CampaignSelection, CampaignVersion, ClientProfile
from .storage import CompanyIntelligenceStore
from .governance import validate_campaign_options, validate_run_manifest


def create_strategy_review(input_path: Union[Path, str], output_directory: Union[Path, str],
                           run_manifest_path: Optional[Union[Path, str]] = None) -> Dict[str, Path]:
    """Persist supplied AI/human campaign options and render them for review."""
    source = Path(input_path)
    payload = json.loads(source.read_text())
    run_manifest = _resolve_run_manifest(payload, run_manifest_path, {"fresh"})
    try:
        client = ClientInput(**payload["client"])
        intent = CampaignIntent(**payload.get("intent", {}))
        options = [CampaignProposal(**item) for item in payload["campaign_options"]]
    except (KeyError, TypeError) as error:
        raise ValueError("Strategy input does not match the required client/intent/campaign_options contract") from error
    validate_campaign_options(options)

    output_directory = Path(output_directory)
    database_path = output_directory / "strategy.sqlite"
    expected_outputs = [
        database_path, output_directory / "campaign_options.md", output_directory / "campaign_selection.json",
        output_directory / "run_manifest.json", output_directory / "client_offer_brief.md",
    ]
    if any(path.exists() for path in expected_outputs):
        raise ValueError("Strategy-review output already exists; do not overwrite run history")
    store = CompanyIntelligenceStore(database_path)
    provider = StaticReasoningProvider(options, [], {}, {})
    selection = CampaignSelectionService(store, provider).propose(client, intent)
    review_path = output_directory / "campaign_options.md"
    review_path.parent.mkdir(parents=True, exist_ok=True)
    review_path.write_text(render_strategy_review(store, selection))
    manifest_path = output_directory / "campaign_selection.json"
    manifest_path.write_text(json.dumps(selection.to_dict(), indent=2, sort_keys=True) + "\n")
    run_manifest_path = output_directory / "run_manifest.json"
    run_manifest_path.write_text(json.dumps(run_manifest, indent=2, sort_keys=True) + "\n")
    client_brief_path = output_directory / "client_offer_brief.md"
    client_brief_path.write_text(render_client_offer_brief(payload["client"], run_manifest))
    return {
        "database": database_path, "run_manifest": run_manifest_path,
        "client_brief": client_brief_path, "review": review_path, "selection": manifest_path,
    }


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
                                      output_directory: Union[Path, str],
                                      run_manifest_path: Optional[Union[Path, str]] = None) -> Dict[str, Path]:
    """Save a campaign the owner already selected; do not invent alternatives."""
    payload = json.loads(Path(input_path).read_text())
    run_manifest = _resolve_run_manifest(payload, run_manifest_path, {"fresh"})
    try:
        client = ClientInput(**payload["client"])
        chosen = CampaignProposal(**payload["selected_campaign"])
    except (KeyError, TypeError) as error:
        raise ValueError("Direct campaign input requires client and selected_campaign") from error
    output_directory = Path(output_directory)
    database_path = output_directory / "strategy.sqlite"
    campaign_path = output_directory / "selected_campaign.json"
    run_manifest_path = output_directory / "run_manifest.json"
    if database_path.exists() or campaign_path.exists() or run_manifest_path.exists():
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
    run_manifest_path.write_text(json.dumps(run_manifest, indent=2, sort_keys=True) + "\n")
    return {"database": database_path, "run_manifest": run_manifest_path, "campaign": campaign_path}


def resume_exact_campaign(database_path: Union[Path, str], run_manifest_path: Union[Path, str],
                          output_directory: Union[Path, str]) -> Dict[str, Path]:
    """Re-export one already stored campaign only when exact identity matches."""
    manifest = validate_run_manifest(json.loads(Path(run_manifest_path).read_text()), {"resume_exact_version"})
    source = manifest["source_campaign"]
    store = CompanyIntelligenceStore(database_path)
    campaign = store.get(CampaignVersion, source["campaign_id"])
    if campaign is None or campaign.version != source["version"]:
        raise ValueError("Resume manifest does not match a stored campaign ID and version")
    if _campaign_record_sha256(campaign) != source["content_sha256"]:
        raise ValueError("Resume manifest campaign hash does not match stored content")
    selection = store.get(CampaignSelection, campaign.selection_id or "")
    selected_names = [] if selection is None else list(selection.selected_campaign_names)
    if selection is not None and not selected_names and selection.selected_campaign_name:
        selected_names.append(selection.selected_campaign_name)
    if (selection is None or selection.status != "selected" or campaign.name not in selected_names
            or selection.client_id != campaign.client_id):
        raise ValueError("Resume requires the exact stored human-selected campaign")
    output_directory = Path(output_directory)
    campaign_path = output_directory / "selected_campaign.json"
    copied_manifest_path = output_directory / "run_manifest.json"
    if campaign_path.exists() or copied_manifest_path.exists():
        raise ValueError("Resume output already exists; do not overwrite run history")
    output_directory.mkdir(parents=True, exist_ok=True)
    campaign_path.write_text(json.dumps(campaign.to_dict(), indent=2, sort_keys=True) + "\n")
    copied_manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return {"campaign": campaign_path, "run_manifest": copied_manifest_path}


def _campaign_record_sha256(campaign: CampaignVersion) -> str:
    return hashlib.sha256(
        json.dumps(campaign.to_dict(), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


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
            "- Exclusions: {}".format(", ".join(option["exclusions"]) or "None"),
            "- Outcome fit: {}".format(option["evaluation"]["outcome_fit"]),
            "- Observability: {}".format(option["evaluation"]["observability"]),
            "- Repeatability: {}".format(option["evaluation"]["repeatability"]),
            "- Market breadth: {}".format(option["evaluation"]["market_breadth"]),
            "- Sales friction: {}".format(option["evaluation"]["sales_friction"]),
            "- Signal diversity: {}".format(option["evaluation"]["signal_diversity"]),
            "- Risk: {}".format(option["evaluation"]["risk"]), "",
        ])
    lines.extend([
        "## Human checkpoint", "",
        "Choose one or more options by exact name. No target company is required at this stage.", "",
        "## Stage status", "",
        "| Category | Items |", "| --- | --- |",
        "| Achieved | Fresh run declared; client and offer recorded; at least ten campaigns compared |",
        "| Not achieved | Campaign selection; Steps 0–11 design; live Clay execution; evidence assessment |",
        "| Blocked | None |",
        "| Awaiting owner authority | Exact campaign selection |",
    ])
    return "\n".join(lines) + "\n"


def render_client_offer_brief(client: Dict[str, Any], run_manifest: Dict[str, Any]) -> str:
    proof = client.get("approved_proof_points") or []
    lines = [
        "# Client and Offer Brief", "",
        "1. Client: {}".format(client["client_name"]), "",
        "2. Website: {}".format(client["client_url"]), "",
        "3. Offer: {}".format(client["offer_summary"]), "",
        "4. Run mode: {}".format(run_manifest["mode"]), "",
        "5. Client workspace: {}".format(run_manifest["client_workspace"]), "",
        "6. Repository revision: {}".format(run_manifest["repository_revision"]), "",
        "## Approved proof points", "",
    ]
    lines.extend("{}. {}".format(index, value) for index, value in enumerate(proof, 1))
    if not proof:
        lines.append("1. No approved proof points were supplied; treat product claims as assumptions until sourced.")
    lines.extend([
        "", "## Stage status", "", "| Category | Items |", "| --- | --- |",
        "| Achieved | Run declaration and supplied client context |",
        "| Not achieved | Campaign selection, prospect qualification, or live evidence |",
        "| Blocked | None |",
        "| Awaiting owner authority | Campaign selection after the campaign report is complete |", "",
    ])
    return "\n".join(lines)


def _resolve_run_manifest(payload: Dict[str, Any], run_manifest_path: Optional[Union[Path, str]],
                          allowed_modes: set[str]) -> Dict[str, Any]:
    embedded = payload.get("run_manifest")
    supplied = None if run_manifest_path is None else json.loads(Path(run_manifest_path).read_text())
    if embedded is not None and supplied is not None:
        embedded_normalized = validate_run_manifest(embedded, allowed_modes)
        supplied_normalized = validate_run_manifest(supplied, allowed_modes)
        comparable_embedded = dict(embedded_normalized)
        comparable_supplied = dict(supplied_normalized)
        # Ignore a generated timestamp only when neither source declared it.
        if "declared_at" not in embedded and "declared_at" not in supplied:
            comparable_embedded.pop("declared_at", None)
            comparable_supplied.pop("declared_at", None)
        if comparable_embedded != comparable_supplied:
            raise ValueError("Embedded and separately supplied run manifests do not match")
        return supplied_normalized
    return validate_run_manifest(supplied if supplied is not None else embedded, allowed_modes)
