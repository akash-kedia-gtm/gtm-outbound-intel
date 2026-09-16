"""Repeatable, controlled assurance-outcome benchmarks.

These are not company research. They exercise the run loop with small, declared
mock facts so that every permitted assurance outcome has an auditable proof.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Union

from .execution import AssessmentProposal, EvidenceAssessmentService, EvidenceExecutionService, MockEvidenceProvider, MockEvidenceResponse
from .outputs import build_run_snapshot, write_markdown_report, write_run_json
from .reasoning.assurance import AssuranceEngine, AssuranceProposal, ReevaluationProposal, StateReevaluationService
from .schemas import (
    AssuranceAction, AssessmentResult, CampaignVersion, ClientProfile, Company, Criterion, CriterionRole,
    CriterionStatus, EvidenceRecord, ExecutionStatus, QuestionStatus, Run, XCandidate, YQuestion,
)
from .storage import CompanyIntelligenceStore


def run_assurance_benchmarks(output_directory: Union[Path, str]) -> Dict[str, Path]:
    """Run all four assurance outcomes and write an outcome-only summary."""
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    scenarios = {
        "continue": _scenario(
            AssessmentResult.SUPPORTS, QuestionStatus.ACTIVE, CriterionStatus.SUPPORTED,
            MockEvidenceResponse(ExecutionStatus.SUCCESS, {"release": "v2"}, {"api_activity": True}),
            AssuranceProposal(AssuranceAction.CONTINUE, "API activity is supported, but demand is unresolved.", [],
                              "More evidence could change campaign priority.",
                              residual_uncertainty=["Whether API work is strategically important"],
                              next_best_evidence="Recent engineering hiring evidence",
                              expected_impact_of_more_evidence="Could change account priority.", additional_cost=2),
        ),
        "reasonable_assurance": _scenario(
            AssessmentResult.SUPPORTS, QuestionStatus.RESOLVED_POSITIVE, CriterionStatus.SUPPORTED,
            MockEvidenceResponse(ExecutionStatus.SUCCESS, {"release": "v2"}, {"api_activity": True}),
            AssuranceProposal(AssuranceAction.STOP_REASONABLE_ASSURANCE, "The pathway is sufficiently supported.", [],
                              "Further evidence would not change this controlled pathway conclusion."),
        ),
        "unresolved": _scenario(
            AssessmentResult.UNRESOLVED, QuestionStatus.UNRESOLVED, CriterionStatus.UNRESOLVED,
            MockEvidenceResponse(ExecutionStatus.NO_DATA, {}, {}),
            AssuranceProposal(AssuranceAction.STOP_UNRESOLVED, "Material uncertainty remains.", [],
                              "No usable evidence route remains in this controlled scenario.",
                              residual_uncertainty=["Whether the company has private API work"]),
        ),
        "negative_assurance": _scenario(
            AssessmentResult.CONTRADICTS, QuestionStatus.RESOLVED_NEGATIVE, CriterionStatus.CONTRADICTED,
            MockEvidenceResponse(ExecutionStatus.SUCCESS, {"release": "none"}, {"api_activity": False}),
            AssuranceProposal(AssuranceAction.STOP_NEGATIVE_ASSURANCE, "The campaign condition is contradicted.", [],
                              "The observed mock fact conflicts with required API activity.",
                              material_contradictions=["Mock evidence states that public API activity is absent."]),
        ),
    }

    results = {}
    for name, configuration in scenarios.items():
        scenario_directory = output_directory / name
        store, run = _execute_scenario(scenario_directory, configuration)
        results[name] = {
            "json": str(write_run_json(store, run.run_id, scenario_directory / "run.json")),
            "report": str(write_markdown_report(store, run.run_id, scenario_directory / "run.md")),
            "action": build_run_snapshot(store, run.run_id)["run"]["current_assurance_action"],
            "run_status": build_run_snapshot(store, run.run_id)["run"]["status"],
        }
    summary = output_directory / "assurance_benchmark_summary.json"
    summary.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    return {"summary": summary}


def _scenario(assessment_result, question_status, criterion_status, response, assurance):
    return {
        "assessment_result": assessment_result, "question_status": question_status,
        "criterion_status": criterion_status, "response": response, "assurance": assurance,
    }


def _execute_scenario(output_directory: Path, configuration):
    store = CompanyIntelligenceStore(output_directory / "run.sqlite")
    client = store.save(ClientProfile(
        "Benchmark seller", "https://seller.example", "Controlled benchmark offer.",
    ))
    company = store.save(Company("Benchmark Acme", "https://acme.example"))
    campaign = store.save(CampaignVersion("API testing", "API need", "benchmark-v1", client_id=client.client_id))
    run = store.save(Run(company.company_id, campaign.campaign_id, budget=10))
    question = store.save(YQuestion(run.run_id, "Is API work active?", "Required for the campaign."))
    criterion = store.save(Criterion(question.y_id, "Recent API activity exists.", "Observable campaign condition.", CriterionRole.REQUIRED))
    candidate = store.save(XCandidate("Mock", "API activity lookup", "Returns controlled facts", "company", 2))
    evidence = EvidenceExecutionService(store, MockEvidenceProvider({candidate.x_id: configuration["response"]})).execute(run.run_id, candidate)
    EvidenceAssessmentService(store).assess(
        criterion, question, [evidence], AssessmentProposal(configuration["assessment_result"], "Controlled benchmark interpretation.")
    )
    StateReevaluationService(store).apply(question, [criterion], ReevaluationProposal(
        configuration["question_status"], {criterion.c_id: configuration["criterion_status"]},
        "Controlled benchmark pathway re-evaluation.",
    ))
    assurance = configuration["assurance"]
    assurance.evidence_basis = [evidence.e_id]
    AssuranceEngine(store).decide(run, assurance)
    return store, run
