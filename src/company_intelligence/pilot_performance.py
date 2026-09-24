"""Create empirical pilot metrics without changing a frozen route automatically."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Optional, Union

from .schemas import (
    Assessment, AssessmentResult, AssuranceDecision, EvidenceRecord, EvidenceRequirement,
    ExecutionStatus, QuestionStatus, Run, YQuestion,
)
from .storage import CompanyIntelligenceStore


def create_pilot_performance_report(database_path: Union[Path, str], output_directory: Union[Path, str],
                                    labels_path: Optional[Union[Path, str]] = None) -> Dict[str, Path]:
    store = CompanyIntelligenceStore(database_path)
    runs = _all(store, Run)
    evidence = _all(store, EvidenceRecord)
    assessments = _all(store, Assessment)
    decisions = _all(store, AssuranceDecision)
    questions = _all(store, YQuestion)
    requirements = _all(store, EvidenceRequirement)
    attempts = len(evidence)
    found = sum(item.execution_status in {ExecutionStatus.SUCCESS, ExecutionStatus.PARTIAL} for item in evidence)
    errors = sum(item.execution_status is ExecutionStatus.ERROR for item in evidence)
    no_data = sum(item.execution_status is ExecutionStatus.NO_DATA for item in evidence)
    resolved_assessments = [
        item for item in assessments if item.result in {AssessmentResult.SUPPORTS, AssessmentResult.CONTRADICTS}
    ]
    evidence_by_id = {item.e_id: item for item in evidence}
    attempted_requirement_ids = {
        requirement_id for item in evidence for requirement_id in item.affected_requirement_ids
    }
    resolved_requirement_ids = {
        requirement_id
        for assessment in resolved_assessments
        for e_id in assessment.e_ids
        if e_id in evidence_by_id
        for requirement_id in evidence_by_id[e_id].affected_requirement_ids
    }
    resolved_y = {
        item.y_id for item in questions
        if item.status in {QuestionStatus.RESOLVED_POSITIVE, QuestionStatus.RESOLVED_NEGATIVE}
    }
    credits = sum(item.cost for item in evidence)
    actions = sum(item.actual_clay_actions for item in evidence)
    stop_decisions = sum(item.action.value.startswith("stop_") for item in decisions)
    decisions_by_run: Dict[str, list[AssuranceDecision]] = defaultdict(list)
    for item in decisions:
        decisions_by_run[item.run_id].append(item)
    decision_transitions = sum(max(len(items) - 1, 0) for items in decisions_by_run.values())
    decision_changes = sum(
        current.action != previous.action or current.current_conclusion != previous.current_conclusion
        for items in decisions_by_run.values()
        for previous, current in zip(items, items[1:])
    )
    metrics: Dict[str, Any] = {
        "run_count": len(runs), "evidence_attempts": attempts,
        "found_rate": _ratio(found, attempts), "provider_error_rate": _ratio(errors, attempts),
        "no_data_rate": _ratio(no_data, attempts),
        "requirement_count": len(requirements),
        "attempted_requirement_count": len(attempted_requirement_ids),
        "resolved_requirement_count": len(resolved_requirement_ids),
        "requirement_resolution_yield": _ratio(
            len(resolved_requirement_ids), len(attempted_requirement_ids),
        ),
        "question_count": len(questions), "resolved_y_count": len(resolved_y),
        "y_resolution_yield": _ratio(len(resolved_y), len(questions)),
        "assurance_decision_count": len(decisions), "decision_transition_count": decision_transitions,
        "decision_change_count": decision_changes,
        "decision_change_yield": _ratio(decision_changes, decision_transitions),
        "stop_decision_rate": _ratio(stop_decisions, len(decisions)),
        "actual_data_credits": credits, "actual_clay_actions": actions,
        "cost_per_resolved_y": None if not resolved_y else round(credits / len(resolved_y), 4),
        "false_positive_rate": None,
        "false_positive_note": "Unavailable until outcome labels are supplied.",
    }
    if labels_path is not None:
        labels = json.loads(Path(labels_path).read_text())
        rows = labels.get("outcomes") if isinstance(labels, dict) else None
        if not isinstance(rows, list) or not rows:
            raise ValueError("Outcome labels require a non-empty outcomes list")
        run_ids = {item.run_id for item in runs}
        if any(item.get("run_id") not in run_ids for item in rows):
            raise ValueError("Outcome labels must belong to runs in this database")
        predicted_positive = [item for item in rows if item.get("predicted_advance") is True]
        false_positive = sum(item.get("observed_outcome") == "negative" for item in predicted_positive)
        metrics["false_positive_rate"] = _ratio(false_positive, len(predicted_positive))
        metrics["false_positive_note"] = "Calculated only from supplied observed outcome labels."

    by_action: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "attempts": 0, "found": 0, "errors": 0, "credits": 0.0, "actions": 0,
    })
    for item in evidence:
        key = item.action_id or item.x_id
        row = by_action[key]
        row["attempts"] += 1
        row["found"] += item.execution_status in {ExecutionStatus.SUCCESS, ExecutionStatus.PARTIAL}
        row["errors"] += item.execution_status is ExecutionStatus.ERROR
        row["credits"] += item.cost
        row["actions"] += item.actual_clay_actions
    optimizer_actions = []
    for action_id, row in sorted(by_action.items()):
        optimizer_actions.append({
            "action_id": action_id, "attempts": row["attempts"],
            "observed_found_rate": _ratio(row["found"], row["attempts"]),
            "observed_error_rate": _ratio(row["errors"], row["attempts"]),
            "average_data_credits": round(row["credits"] / row["attempts"], 4),
            "average_clay_actions": round(row["actions"] / row["attempts"], 4),
        })
    optimizer_input = {
        "status": "empirical_input_requires_human_route_revision",
        "actions": optimizer_actions,
        "rules": [
            "Do not change a frozen route automatically.",
            "Prefer observed resolution and decision-change yield over guessed success probabilities.",
            "Create a new campaign version for material route changes.",
        ],
    }
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    metrics_path = output_directory / "pilot_performance.json"
    optimizer_path = output_directory / "route_optimizer_input.json"
    report_path = output_directory / "pilot_performance_report.md"
    if any(path.exists() for path in (metrics_path, optimizer_path, report_path)):
        raise ValueError("Pilot report output already exists; preserve historical measurements")
    metrics_path.write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n")
    optimizer_path.write_text(json.dumps(optimizer_input, indent=2, sort_keys=True) + "\n")
    report_path.write_text(_render(metrics, optimizer_actions))
    return {"metrics": metrics_path, "optimizer_input": optimizer_path, "report": report_path}


def _all(store: CompanyIntelligenceStore, record_type: Any) -> list:
    table = store._TABLES[record_type]
    with store._connection() as connection:
        rows = connection.execute("SELECT payload FROM {} ORDER BY rowid".format(table)).fetchall()
    return [record_type.from_dict(json.loads(row["payload"])) for row in rows]


def _ratio(numerator: int, denominator: int) -> Optional[float]:
    return None if denominator == 0 else round(numerator / denominator, 4)


def _render(metrics: Dict[str, Any], actions: list[Dict[str, Any]]) -> str:
    lines = [
        "# Pilot Performance Report", "", "## Portfolio metrics", "",
        "| Metric | Result |", "| --- | ---: |",
    ]
    for key, value in metrics.items():
        if key.endswith("_note"):
            continue
        lines.append("| {} | {} |".format(key.replace("_", " ").title(), "Unavailable" if value is None else value))
    lines.extend(["", "False-positive note: {}".format(metrics["false_positive_note"]), "",
                  "## Observed action performance", "",
                  "| Action | Attempts | Found rate | Error rate | Average credits | Average Actions |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"])
    for item in actions:
        lines.append("| {} | {} | {} | {} | {} | {} |".format(
            item["action_id"], item["attempts"], item["observed_found_rate"], item["observed_error_rate"],
            item["average_data_credits"], item["average_clay_actions"],
        ))
    lines.extend(["", "## Stage status", "", "| Category | Items |", "| --- | --- |",
                  "| Achieved | Observed pilot metrics and optimizer input calculated from stored E |",
                  "| Not achieved | Generalization beyond this pilot |",
                  "| Blocked | False-positive rate when no outcome labels are supplied |",
                  "| Awaiting owner authority | Scale, revise, or stop decision |", ""])
    return "\n".join(lines)
