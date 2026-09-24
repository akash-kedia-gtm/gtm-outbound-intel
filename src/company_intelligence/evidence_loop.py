"""Import factual Clay E and execute the documented reassessment loop."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, Union

from .reasoning.assurance import (
    AssuranceEngine, AssuranceProposal, ReevaluationProposal, StateReevaluationService,
)
from .schemas import (
    Assessment, AssessmentResult, AssuranceAction, Criterion, CriterionStatus, EvidenceRecord,
    EvidenceRequirement, ExecutionStatus, QuestionStatus, Run, XBundle, XCandidate, YQuestion,
)
from .storage import CompanyIntelligenceStore


def review_returned_evidence(database_path: Union[Path, str], input_path: Union[Path, str],
                             output_directory: Union[Path, str]) -> Dict[str, Path]:
    """Commit the complete evidence loop atomically, or leave the run unchanged."""
    database_path = Path(database_path)
    output_directory = Path(output_directory)
    final_paths = {
        "ledger": output_directory / "assurance_ledger.json",
        "report": output_directory / "assurance_report.md",
    }
    if any(path.exists() for path in final_paths.values()):
        raise ValueError("Evidence review output already exists; preserve append-only history")
    if not database_path.exists():
        raise ValueError("Evidence review requires an existing Company Intelligence database")

    # Store methods use short independent SQLite connections. Running the full
    # workflow against a same-filesystem copy prevents a late semantic failure
    # from leaving evidence, spend, or Y/C state partially committed.
    with tempfile.TemporaryDirectory(prefix="evidence-review-", dir=str(database_path.parent)) as directory:
        temporary_root = Path(directory)
        temporary_database = temporary_root / database_path.name
        temporary_output = temporary_root / "outputs"
        shutil.copy2(database_path, temporary_database)
        staged_paths = _review_returned_evidence_in_place(
            temporary_database, input_path, temporary_output,
        )
        output_directory.mkdir(parents=True, exist_ok=True)
        os.replace(temporary_database, database_path)
        for name, staged_path in staged_paths.items():
            shutil.copy2(staged_path, final_paths[name])
    return final_paths


def _review_returned_evidence_in_place(database_path: Union[Path, str], input_path: Union[Path, str],
                                       output_directory: Union[Path, str]) -> Dict[str, Path]:
    """Persist facts, reassess all declared affected nodes, and record one branch."""
    store = CompanyIntelligenceStore(database_path)
    payload = json.loads(Path(input_path).read_text())
    run = store.get(Run, payload.get("run_id", ""))
    if run is None:
        raise ValueError("Evidence review requires a known run_id")
    rows = payload.get("evidence")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Evidence review requires at least one factual E record")
    refs: Dict[str, EvidenceRecord] = {}
    required_pairs: set[tuple[str, str]] = set()
    approved_x_ids = {
        x_id for bundle in store.list_for_run(XBundle, run.run_id) for x_id in bundle.x_ids
    }
    existing_action_ids = {
        item.action_id for item in store.list_for_run(EvidenceRecord, run.run_id) if item.action_id
    }
    for item in rows:
        submission_id = item.get("submission_id")
        if not isinstance(submission_id, str) or not submission_id.strip() or submission_id in refs:
            raise ValueError("Every returned E needs a unique submission_id")
        candidate = store.get(XCandidate, item.get("x_candidate_id", ""))
        if candidate is None:
            raise ValueError("Returned E requires a stored X candidate")
        if candidate.catalogue_x_id not in approved_x_ids:
            raise ValueError("Returned E must belong to an approved X bundle for this run")
        try:
            status = ExecutionStatus(item["execution_status"])
        except (KeyError, ValueError) as error:
            raise ValueError("Returned E has an invalid execution_status") from error
        if status is ExecutionStatus.PLANNED:
            raise ValueError("Returned E cannot retain planned status")
        cost = item.get("actual_data_credits")
        actions = item.get("actual_clay_actions")
        if (not isinstance(cost, (int, float)) or isinstance(cost, bool) or cost < 0
                or not isinstance(actions, int) or isinstance(actions, bool) or actions < 0):
            raise ValueError("Returned E needs non-negative actual credits and Actions")
        for field in ("source_url", "event_at", "observed_at", "literal_fact", "action_id"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError("Returned E requires {}".format(field))
        if item["action_id"] in existing_action_ids:
            raise ValueError("This action already has returned E for the run")
        existing_action_ids.add(item["action_id"])
        identity = item.get("entity_identity")
        if not isinstance(identity, dict) or not identity.get("company_id") or not identity.get("domain"):
            raise ValueError("Returned E requires company_id and domain identity")
        pairs = item.get("affected_pairs")
        if not isinstance(pairs, list) or not pairs:
            raise ValueError("Returned E must declare every affected C and Y pair")
        requirement_ids: set[str] = set()
        c_ids: set[str] = set()
        y_ids: set[str] = set()
        for pair in pairs:
            criterion = store.get(Criterion, pair.get("c_id", ""))
            question = store.get(YQuestion, pair.get("y_id", ""))
            if criterion is None or question is None or criterion.y_id != question.y_id or question.run_id != run.run_id:
                raise ValueError("Affected C/Y pair does not belong to this run")
            linked_requirements = pair.get("requirement_ids")
            if not isinstance(linked_requirements, list) or not linked_requirements:
                raise ValueError("Affected C/Y pair needs exact requirement IDs")
            for requirement_id in linked_requirements:
                requirement = store.get(EvidenceRequirement, requirement_id)
                if requirement is None or requirement.c_id != criterion.c_id:
                    raise ValueError("Affected requirement does not belong to the declared criterion")
            required_pairs.add((criterion.c_id, question.y_id))
            c_ids.add(criterion.c_id)
            y_ids.add(question.y_id)
            requirement_ids.update(linked_requirements)
        evidence = store.save(EvidenceRecord(
            run_id=run.run_id, x_id=candidate.x_id, execution_status=status,
            raw_result=item.get("raw_result", {"literal_fact": item["literal_fact"]}),
            normalized_result=item.get("normalized_result", {"literal_fact": item["literal_fact"]}),
            source="manual:clay:{}".format(candidate.provider), cost=float(cost),
            observed_at=item["observed_at"], limitations=list(item.get("limitations") or []),
            action_id=item["action_id"], source_url=item["source_url"], event_at=item["event_at"],
            actual_clay_actions=actions, affected_requirement_ids=sorted(requirement_ids),
            affected_c_ids=sorted(c_ids), affected_y_ids=sorted(y_ids), entity_identity=identity,
        ))
        store.charge_run(run.run_id, float(cost))
        refs[submission_id] = evidence

    assessments = payload.get("assessments")
    if not isinstance(assessments, list) or not assessments:
        raise ValueError("Evidence review requires separate assessments for every affected C/Y pair")
    covered_pairs: set[tuple[str, str]] = set()
    saved_assessments = []
    for item in assessments:
        pair = (item.get("c_id"), item.get("y_id"))
        if pair not in required_pairs or pair in covered_pairs:
            raise ValueError("Assessments must cover each affected C/Y pair exactly once")
        covered_pairs.add(pair)
        try:
            result = AssessmentResult(item["result"])
        except (KeyError, ValueError) as error:
            raise ValueError("Assessment has an invalid result") from error
        evidence_refs = item.get("evidence_refs")
        if not isinstance(evidence_refs, list) or not evidence_refs or not set(evidence_refs).issubset(refs):
            raise ValueError("Assessment must cite returned E submission IDs")
        linked_evidence = [refs[value] for value in evidence_refs]
        if result in {AssessmentResult.SUPPORTS, AssessmentResult.CONTRADICTS} and any(
            value.execution_status in {ExecutionStatus.NO_DATA, ExecutionStatus.ERROR} for value in linked_evidence
        ):
            raise ValueError("No-data or provider-error E cannot support or contradict a criterion")
        reason = item.get("reason")
        if not isinstance(reason, str) or len(reason.split()) < 4:
            raise ValueError("Assessment requires a substantive reason")
        saved_assessments.append(store.save(Assessment(
            run_id=run.run_id, c_id=pair[0], y_id=pair[1], result=result, reason=reason,
            e_ids=[value.e_id for value in linked_evidence], materiality=item.get("materiality", "material"),
        )))
    if covered_pairs != required_pairs:
        raise ValueError("Evidence review must reassess every affected C and Y")

    reevaluations = payload.get("reevaluations")
    affected_y_ids = {y_id for _, y_id in required_pairs}
    if (not isinstance(reevaluations, list)
            or {item.get("y_id") for item in reevaluations} != affected_y_ids
            or len(reevaluations) != len(affected_y_ids)):
        raise ValueError("Evidence review requires one current-state reevaluation for every affected Y")
    reevaluated_questions = []
    for item in reevaluations:
        question = store.get(YQuestion, item["y_id"])
        criteria = store.list_by(Criterion, "y_id", question.y_id)
        try:
            question_status = QuestionStatus(item["question_status"])
            criterion_statuses = {
                key: CriterionStatus(value) for key, value in item["criterion_statuses"].items()
            }
        except (KeyError, ValueError, AttributeError) as error:
            raise ValueError("Y reevaluation has invalid question or criterion status") from error
        reevaluated_questions.append(StateReevaluationService(store).apply(
            question, criteria, ReevaluationProposal(
                question_status=question_status, criterion_statuses=criterion_statuses,
                reason=item.get("reason", ""),
            ),
        ))

    decision_input = payload.get("assurance_decision")
    if not isinstance(decision_input, dict):
        raise ValueError("Evidence review requires one explicit assurance-loop branch")
    try:
        action = AssuranceAction(decision_input["action"])
    except (KeyError, ValueError) as error:
        raise ValueError("Assurance decision has an invalid loop branch") from error
    basis_refs = decision_input.get("evidence_refs")
    if not isinstance(basis_refs, list) or not basis_refs or not set(basis_refs).issubset(refs):
        raise ValueError("Assurance decision must cite returned E submission IDs")
    proposal = AssuranceProposal(
        action=action, current_conclusion=decision_input.get("current_conclusion", ""),
        evidence_basis=[refs[value].e_id for value in basis_refs], reason=decision_input.get("reason", ""),
        material_contradictions=list(decision_input.get("material_contradictions") or []),
        residual_uncertainty=list(decision_input.get("residual_uncertainty") or []),
        decision_risk=decision_input.get("decision_risk"),
        next_best_evidence=decision_input.get("next_best_evidence"),
        expected_impact_of_more_evidence=decision_input.get("expected_impact_of_more_evidence"),
        additional_cost=float(decision_input.get("additional_cost", 0)),
    )
    decision = AssuranceEngine(store).decide(store.get(Run, run.run_id), proposal)

    result = {
        "run_id": run.run_id, "evidence": [value.to_dict() for value in refs.values()],
        "assessments": [value.to_dict() for value in saved_assessments],
        "reevaluated_questions": [value.to_dict() for value in reevaluated_questions],
        "assurance_decision": decision.to_dict(), "history": [value.to_dict() for value in store.run_history(run.run_id)],
    }
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    json_path = output_directory / "assurance_ledger.json"
    report_path = output_directory / "assurance_report.md"
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    report_path.write_text(_render_assurance_report(result))
    return {"ledger": json_path, "report": report_path}


def _render_assurance_report(result: Dict[str, Any]) -> str:
    decision = result["assurance_decision"]
    lines = [
        "# Assurance Report", "", "Run: {}".format(result["run_id"]), "",
        "## Returned factual evidence", "",
        "| E ID | Status | Source | Observed | Credits | Actions |",
        "| --- | --- | --- | --- | ---: | ---: |",
    ]
    for item in result["evidence"]:
        lines.append("| {} | {} | {} | {} | {} | {} |".format(
            item["e_id"], item["execution_status"], item.get("source_url") or item["source"],
            item["observed_at"], item["cost"], item["actual_clay_actions"],
        ))
    lines.extend(["", "## Separate assessments", "",
                  "| C | Y | Result | Reason |", "| --- | --- | --- | --- |"])
    for item in result["assessments"]:
        lines.append("| {} | {} | {} | {} |".format(item["c_id"], item["y_id"], item["result"], item["reason"]))
    lines.extend(["", "## Re-evaluated Y state", "",
                  "| Y | Status |", "| --- | --- |"])
    for item in result["reevaluated_questions"]:
        lines.append("| {} | {} |".format(item["y_id"], item["status"]))
    lines.extend(["", "## Current assurance branch", "",
                  "1. Action: {}".format(decision["action"]), "",
                  "2. Conclusion: {}".format(decision["current_conclusion"]), "",
                  "3. Reason: {}".format(decision["reason"]), "",
                  "4. Incremental cost if continuing: {}".format(decision["additional_cost"]), "",
                  "## Stage status", "", "| Category | Items |", "| --- | --- |",
                  "| Achieved | Factual E recorded; affected C/Y assessed; one loop branch recorded |",
                  "| Not achieved | Purchase intent is not claimed |",
                  "| Blocked | See residual uncertainty and capability gaps in the ledger |",
                  "| Awaiting owner authority | Any additional spend named by a continuation decision |", ""])
    return "\n".join(lines)
