"""Optional OpenAI-backed semantic reasoning, isolated from system state.

This module never writes to SQLite, executes an X capability, or reads an API
key from a project file. It only turns a structured model response into the
same drafts used by ``DecisionSetBuilder``.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict
from typing import Any, Dict, List, Protocol

from ..schemas import CriterionRole
from .contracts import CampaignIntent, CampaignProposal, ClientCampaignContext, CriterionDraft, EvidenceRequirementDraft, YQuestionDraft


class ModelResponseError(ValueError):
    """A model reply could not be safely interpreted as the requested contract."""


class StructuredResponseClient(Protocol):
    """Small seam that permits offline contract tests without an API call."""

    def create_json(self, *, model: str, instructions: str, input_text: str,
                    schema_name: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        ...


class OpenAIResponsesClient:
    """Thin Responses API adapter, loaded only when a live provider is requested."""

    def __init__(self, api_key: str) -> None:
        try:
            from openai import OpenAI
        except ImportError as error:  # pragma: no cover - optional dependency
            raise RuntimeError("Install the optional 'openai' dependency before using live reasoning") from error
        self._client = OpenAI(api_key=api_key)

    def create_json(self, *, model: str, instructions: str, input_text: str,
                    schema_name: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        response = self._client.responses.create(
            model=model, instructions=instructions, input=input_text,
            text={"format": {"type": "json_schema", "name": schema_name,
                              "strict": True, "schema": schema}}, store=False,
        )
        if not response.output_text:
            raise ModelResponseError("The model returned no structured text")
        try:
            payload = json.loads(response.output_text)
        except json.JSONDecodeError as error:
            raise ModelResponseError("The model returned invalid JSON") from error
        if not isinstance(payload, dict):
            raise ModelResponseError("The model response must be a JSON object")
        return payload


class OpenAIReasoningProvider:
    """A live semantic adviser that implements the deterministic planner protocol."""

    _INSTRUCTIONS = (
        "You are the semantic reasoning component in a Company Intelligence system. "
        "Return only the requested JSON schema. Do not claim to have retrieved facts, "
        "do not invent provider capabilities, and do not make a final assurance decision. "
        "Design decision-relevant company questions, observable criteria, and evidence needs. "
        "People, CRM, sequencing, and audience logic are out of scope. For fresh campaign exploration, "
        "return at least ten materially distinct company-level campaigns and assess each campaign's outcome fit, "
        "observability, repeatability, market breadth, sales friction, signal diversity, and risk."
    )

    def __init__(self, client: StructuredResponseClient, model: str) -> None:
        if not model.strip():
            raise ValueError("A model name is required for live reasoning")
        self.client = client
        self.model = model

    @classmethod
    def from_environment(cls) -> "OpenAIReasoningProvider":
        """Use runtime variables only; no secrets are stored or logged here."""
        api_key = os.environ.get("OPENAI_API_KEY")
        model = os.environ.get("OPENAI_MODEL")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for live reasoning")
        if not model:
            raise RuntimeError("OPENAI_MODEL is required for live reasoning")
        return cls(OpenAIResponsesClient(api_key), model)

    def propose_campaigns(self, context: ClientCampaignContext, intent: CampaignIntent) -> List[CampaignProposal]:
        payload = self._request("campaign_options", {"client_context": asdict(context), "intent": asdict(intent)}, _campaign_schema())
        return [CampaignProposal(**item) for item in _list(payload, "campaigns")]

    def generate_y_questions(self, campaign: CampaignProposal) -> List[YQuestionDraft]:
        payload = self._request("y_questions", {"campaign": asdict(campaign)}, _y_schema())
        return [YQuestionDraft(**item) for item in _list(payload, "questions")]

    def generate_criteria(self, campaign: CampaignProposal, question: YQuestionDraft) -> List[CriterionDraft]:
        payload = self._request("criteria", {"campaign": asdict(campaign), "question": asdict(question)}, _criteria_schema())
        drafts = []
        for item in _list(payload, "criteria"):
            try:
                item = dict(item)
                item["role"] = CriterionRole(item["role"])
                drafts.append(CriterionDraft(**item))
            except (KeyError, TypeError, ValueError) as error:
                raise ModelResponseError("A criterion has an invalid role or shape") from error
        return drafts

    def generate_evidence_requirements(self, campaign: CampaignProposal,
                                       criterion: CriterionDraft) -> List[EvidenceRequirementDraft]:
        payload = self._request("evidence_requirements", {
            "campaign": asdict(campaign),
            "criterion": {**asdict(criterion), "role": criterion.role.value},
        }, _evidence_schema())
        return [EvidenceRequirementDraft(**item) for item in _list(payload, "requirements")]

    def _request(self, schema_name: str, context: Dict[str, Any], schema: Dict[str, Any]) -> Dict[str, Any]:
        try:
            return self.client.create_json(model=self.model, instructions=self._INSTRUCTIONS,
                                           input_text=json.dumps(context, sort_keys=True),
                                           schema_name=schema_name, schema=schema)
        except ModelResponseError:
            raise
        except Exception as error:
            raise ModelResponseError("Live reasoning request failed without changing run state") from error


def _list(payload: Dict[str, Any], key: str) -> List[Dict[str, Any]]:
    values = payload.get(key)
    if not isinstance(values, list) or not all(isinstance(value, dict) for value in values):
        raise ModelResponseError("Model response has no valid '{}' list".format(key))
    return values


def _object(properties: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "properties": properties, "required": required}


def _text() -> Dict[str, Any]:
    return {"type": "string"}


def _text_list() -> Dict[str, Any]:
    return {"type": "array", "items": _text()}


def _campaign_schema() -> Dict[str, Any]:
    evaluation = _object({
        "outcome_fit": _text(), "observability": _text(), "repeatability": _text(),
        "market_breadth": _text(), "sales_friction": _text(), "signal_diversity": _text(),
        "risk": _text(),
    }, ["outcome_fit", "observability", "repeatability", "market_breadth", "sales_friction",
        "signal_diversity", "risk"])
    item = _object({"name": _text(), "hypothesis": _text(), "product_offer": _text(),
                    "target_company_context": _text(), "objective": _text(), "company_decision": _text(),
                    "prediction_target": _text(), "exclusions": _text_list(), "evaluation": evaluation},
                   ["name", "hypothesis", "product_offer", "target_company_context", "objective",
                    "company_decision", "prediction_target", "exclusions", "evaluation"])
    return _object({"campaigns": {"type": "array", "items": item, "minItems": 10}}, ["campaigns"])


def _y_schema() -> Dict[str, Any]:
    item = _object({"question": _text(), "why_it_matters": _text(), "priority_reason": _text(),
                    "pathway_ids": _text_list()}, ["question", "why_it_matters", "priority_reason", "pathway_ids"])
    return _object({"questions": {"type": "array", "items": item}}, ["questions"])


def _criteria_schema() -> Dict[str, Any]:
    item = _object({"criterion": _text(), "why_it_matters": _text(),
                    "role": {"type": "string", "enum": [role.value for role in CriterionRole]},
                    "pathway_id": _text()}, ["criterion", "why_it_matters", "role", "pathway_id"])
    return _object({"criteria": {"type": "array", "items": item}}, ["criteria"])


def _evidence_schema() -> Dict[str, Any]:
    item = _object({"requirement_text": _text(), "freshness_requirement": _text(), "scope": _text(),
                    "decision_impact": _text()}, ["requirement_text", "freshness_requirement", "scope", "decision_impact"])
    return _object({"requirements": {"type": "array", "items": item}}, ["requirements"])
