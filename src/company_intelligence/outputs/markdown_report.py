"""Render a concise, audit-oriented report from a JSON-style run snapshot."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Union

from .json_export import build_run_snapshot
from ..storage import CompanyIntelligenceStore


def render_markdown_report(snapshot: Dict[str, Any]) -> str:
    company = snapshot["company"]
    client = snapshot.get("client")
    campaign = snapshot["campaign"]
    run = snapshot["run"]
    decision = snapshot["assurance_decisions"][-1] if snapshot["assurance_decisions"] else None
    lines = [
        "# Company Intelligence Run Report",
        "",
        "## Run",
        "",
        "- Client / seller: {}".format(client["name"] if client else "Not recorded (legacy run)"),
        "- Prospect company: {}".format(company["name"]),
        "- Prospect website: {}".format(company["website_url"]),
        "- Campaign: {} ({})".format(campaign["name"], campaign["version"]),
        "- Run status: {}".format(run["status"]),
        "- Budget used: {} of {}".format(run["budget_used"], run["budget"]),
        "",
        "## Current decision",
        "",
    ]
    if decision:
        lines.extend([
            "- Action: {}".format(decision["action"]),
            "- Conclusion: {}".format(decision["current_conclusion"]),
            "- Reason: {}".format(decision["reason"]),
        ])
    else:
        lines.append("No assurance decision has been recorded yet.")

    lines.extend(["", "## Decision set", ""])
    for question in snapshot["decision_set"]:
        lines.append("### Y: {}".format(question["question"]))
        lines.append("Status: {}".format(question["status"]))
        lines.append("")
        for criterion in question["criteria"]:
            lines.append("- C ({}): {}".format(criterion["status"], criterion["criterion"]))
            for requirement in criterion["evidence_requirements"]:
                lines.append("  - Evidence need: {}".format(requirement["requirement_text"]))
        lines.append("")

    lines.extend(["## Evidence", ""])
    if not snapshot["evidence"]:
        lines.append("No evidence records have been captured.")
    for evidence in snapshot["evidence"]:
        lines.extend([
            "- X: {}".format(evidence["x_candidate"]["capability_name"] if evidence["x_candidate"] else evidence["x_id"]),
            "  - Execution: {}".format(evidence["execution_status"]),
            "  - Facts: {}".format(evidence["normalized_result"]),
        ])

    lines.extend(["", "## Transition history", ""])
    for event in snapshot["history"]:
        lines.append("- {} -> {}: {}".format(event["from_state"], event["to_state"], event["reason"]))
    return "\n".join(lines) + "\n"


def write_markdown_report(store: CompanyIntelligenceStore, run_id: str, output_path: Union[Path, str]) -> Path:
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_markdown_report(build_run_snapshot(store, run_id)))
    return target
