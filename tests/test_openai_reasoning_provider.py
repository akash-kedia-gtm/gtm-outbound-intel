import unittest

from company_intelligence.reasoning.contracts import CampaignIntent, CampaignProposal, ClientCampaignContext, YQuestionDraft
from company_intelligence.reasoning.openai_provider import ModelResponseError, OpenAIReasoningProvider
from company_intelligence.schemas import CriterionRole


class FakeStructuredClient:
    def __init__(self, replies):
        self.replies = replies
        self.calls = []

    def create_json(self, **kwargs):
        self.calls.append(kwargs)
        return self.replies.pop(0)


class OpenAIReasoningProviderTests(unittest.TestCase):
    def setUp(self):
        self.client = FakeStructuredClient([
            {"campaigns": [{"name": "API campaign", "hypothesis": "API demand is plausible.",
                            "product_offer": "API testing", "target_company_context": "Software company",
                            "objective": "Prioritize accounts", "company_decision": "Whether fit is plausible",
                            "prediction_target": "API testing need", "exclusions": ["People data"]}]},
            {"questions": [{"question": "Is API work active?", "why_it_matters": "Need signal.",
                            "priority_reason": "Required", "pathway_ids": ["api"]}]},
            {"criteria": [{"criterion": "Public API work exists.", "why_it_matters": "Observable.",
                            "role": "required", "pathway_id": "api"}]},
            {"requirements": [{"requirement_text": "Recent API evidence.", "freshness_requirement": "12 months",
                               "scope": "company", "decision_impact": "high"}]},
        ])
        self.provider = OpenAIReasoningProvider(self.client, "configured-model")

    def test_live_provider_maps_strict_json_into_existing_drafts(self):
        campaign = self.provider.propose_campaigns(
            ClientCampaignContext("Example Client", "https://example-client.invalid", "Executive search"), CampaignIntent())[0]
        question = self.provider.generate_y_questions(campaign)[0]
        criterion = self.provider.generate_criteria(campaign, question)[0]
        requirement = self.provider.generate_evidence_requirements(campaign, criterion)[0]
        self.assertEqual(campaign.name, "API campaign")
        self.assertEqual(criterion.role, CriterionRole.REQUIRED)
        self.assertEqual(requirement.scope, "company")
        self.assertEqual([call["schema_name"] for call in self.client.calls],
                         ["campaign_options", "y_questions", "criteria", "evidence_requirements"])
        self.assertTrue(all(call["model"] == "configured-model" for call in self.client.calls))

    def test_invalid_provider_shape_is_rejected_before_planner_uses_it(self):
        provider = OpenAIReasoningProvider(FakeStructuredClient([{"criteria": [{"role": "wrong"}]}]), "model")
        campaign = CampaignProposal("Campaign", "Hypothesis", "Offer", "Context", "Objective", "Decision", "Target")
        with self.assertRaisesRegex(ModelResponseError, "invalid role or shape"):
            provider.generate_criteria(campaign, YQuestionDraft("Question", "Why"))

    def test_model_is_required(self):
        with self.assertRaisesRegex(ValueError, "model name"):
            OpenAIReasoningProvider(FakeStructuredClient([]), " ")
