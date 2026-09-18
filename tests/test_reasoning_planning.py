import unittest

from company_intelligence.reasoning.contracts import (
    CampaignIntent, CampaignProposal, ClientCampaignContext, CriterionDraft, EvidenceRequirementDraft,
    YQuestionDraft,
)
from company_intelligence.reasoning.planning import DecisionSetBuilder, StaticReasoningProvider
from company_intelligence.schemas import CriterionRole


class ReasoningPlanningTests(unittest.TestCase):
    def setUp(self):
        self.campaign = CampaignProposal(
            name="API testing", hypothesis="The company has a material API testing need.",
            product_offer="API testing platform", target_company_context="Software company",
            objective="Prioritize relevant accounts", company_decision="Whether campaign fit is plausible",
            prediction_target="Material API testing need", exclusions=["People data"],
        )
        question = YQuestionDraft(
            question="Does the company actively build and maintain APIs?",
            why_it_matters="API activity is necessary for API testing to create value.",
            pathway_ids=["api_activity"],
        )
        criterion = CriterionDraft(
            criterion="Recent engineering activity references APIs or integrations.",
            why_it_matters="It is an observable sign of active API work.",
            role=CriterionRole.REQUIRED, pathway_id="api_activity",
        )
        provider = StaticReasoningProvider(
            campaigns=[self.campaign], questions=[question],
            criteria_by_question={question.question: [criterion]},
            requirements_by_criterion={criterion.criterion: [EvidenceRequirementDraft(
                requirement_text="Recent public evidence of API or integration work.",
                freshness_requirement="within 12 months", decision_impact="high",
            )]},
        )
        self.builder = DecisionSetBuilder(provider)

    def test_campaign_options_remain_available_for_human_selection(self):
        options = self.builder.propose_campaigns(
            ClientCampaignContext("Example Client", "https://example-client.invalid", "Executive search"), CampaignIntent())
        self.assertEqual(options, [self.campaign])

    def test_selected_campaign_becomes_connected_decision_set(self):
        decision_set = self.builder.frame_selected_campaign("run-123", self.campaign)
        self.assertEqual(len(decision_set.y_questions), 1)
        self.assertEqual(len(decision_set.criteria), 1)
        self.assertEqual(len(decision_set.evidence_requirements), 1)
        self.assertEqual(decision_set.criteria[0].y_id, decision_set.y_questions[0].y_id)
        self.assertEqual(decision_set.evidence_requirements[0].c_id, decision_set.criteria[0].c_id)

    def test_missing_criterion_is_rejected(self):
        provider = StaticReasoningProvider([self.campaign], [YQuestionDraft("Question", "Why")], {}, {})
        with self.assertRaisesRegex(ValueError, "no observable criteria"):
            DecisionSetBuilder(provider).frame_selected_campaign("run-123", self.campaign)
