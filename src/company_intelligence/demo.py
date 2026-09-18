"""A deterministic end-to-end Company Intelligence demonstration run."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Union

from .execution import (
    AssessmentProposal, EvidenceAssessmentService, EvidenceExecutionService,
    MockEvidenceProvider, MockEvidenceResponse,
)
from .outputs import write_markdown_report, write_run_json
from .reasoning.assurance import AssuranceEngine, AssuranceProposal, ReevaluationProposal, StateReevaluationService
from .reasoning.contracts import CampaignProposal, CriterionDraft, EvidenceRequirementDraft, YQuestionDraft
from .reasoning.planning import DecisionSetBuilder, StaticReasoningProvider
from .schemas import (
    AssuranceAction, AssessmentResult, CampaignBrief, CampaignVersion, CatalogueCapability, ClientProfile, Company,
    CriterionRole, CriterionStatus, ExecutionStatus, QuestionStatus, Run, XCandidate,
)
from .storage import CompanyIntelligenceStore


def run_demo(output_directory: Union[Path, str]) -> Dict[str, Path]:
    """Create one transparent mock run; it does not make live research claims."""
    output_directory = Path(output_directory)
    store = CompanyIntelligenceStore(output_directory / "company_intelligence_demo.sqlite")
    client = store.save(ClientProfile(
        "Example Client", "https://example-client.invalid", "Executive search for consequential leadership hires.",
    ))
    company = store.save(Company("Acme", "https://acme.example"))
    campaign = store.save(CampaignVersion(
        "API testing", "Acme has a material API testing need.", "v1", client_id=client.client_id,
    ))
    store.save(CampaignBrief(
        campaign.campaign_id, "API testing platform", "Software company", "Prioritize relevant accounts",
        "Whether campaign fit is plausible", "Material API testing need", exclusions=["People Intelligence"],
    ))
    run = store.save(Run(company.company_id, campaign.campaign_id, budget=10))

    proposal = CampaignProposal(
        campaign.name, campaign.hypothesis, "API testing platform", "Software company",
        "Prioritize relevant accounts", "Whether campaign fit is plausible", "Material API testing need",
    )
    y_draft = YQuestionDraft("Does Acme actively build and maintain APIs?", "API work is necessary for this offer.")
    c_draft = CriterionDraft("Recent public API activity exists.", "It is observable evidence of API work.", CriterionRole.REQUIRED)
    reasoning = StaticReasoningProvider(
        [proposal], [y_draft], {y_draft.question: [c_draft]}, {c_draft.criterion: [EvidenceRequirementDraft(
            "Recent public evidence of API activity.", "within 12 months", "company", "high"
        )]},
    )
    decision_set = DecisionSetBuilder(reasoning).frame_selected_campaign(run.run_id, proposal)
    for record in decision_set.y_questions + decision_set.criteria + decision_set.evidence_requirements:
        store.save(record)
    question, criterion = decision_set.y_questions[0], decision_set.criteria[0]

    capability = CatalogueCapability(
        "X-DEMO-API", "Public API release search", "Mock provider", "Company", "search",
        "Find factual public API releases.", 2, "credits_per_row",
    )
    candidate = store.save(XCandidate(
        provider=capability.provider, capability_name=capability.canonical_name,
        capability_summary=capability.capability_summary, entity_type="company",
        estimated_cost=capability.estimated_cost or 0, catalogue_x_id=capability.x_id,
    ))
    evidence = EvidenceExecutionService(store, MockEvidenceProvider({candidate.x_id: MockEvidenceResponse(
        ExecutionStatus.SUCCESS, {"release_note": "Public API v2 released"}, {"public_api_release": True}
    )})).execute(run.run_id, candidate)
    EvidenceAssessmentService(store).assess(
        criterion, question, [evidence], AssessmentProposal(
            AssessmentResult.SUPPORTS, "The release is direct factual support for API activity."
        )
    )
    StateReevaluationService(store).apply(question, [criterion], ReevaluationProposal(
        QuestionStatus.RESOLVED_POSITIVE, {criterion.c_id: CriterionStatus.SUPPORTED},
        "The available evidence supports the active API-activity pathway.",
    ))
    AssuranceEngine(store).decide(run, AssuranceProposal(
        AssuranceAction.STOP_REASONABLE_ASSURANCE, "The demo pathway is sufficiently supported.",
        [evidence.e_id], "For this controlled demonstration, more evidence would not change the pathway conclusion.",
    ))
    return {
        "database": output_directory / "company_intelligence_demo.sqlite",
        "json": write_run_json(store, run.run_id, output_directory / "acme_demo_run.json"),
        "report": write_markdown_report(store, run.run_id, output_directory / "acme_demo_run.md"),
    }
