"""Stable, serializable records used by the Company Intelligence run loop.

These are intentionally framework-shaped rather than provider-shaped. Future
reasoning and execution modules can exchange these contracts without knowing
whether evidence came from a mock provider, Clay, or another source.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Type, TypeVar, get_type_hints
from uuid import uuid4


def new_id() -> str:
    return str(uuid4())


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


class TextEnum(str, Enum):
    """An enum that remains straightforward to store in JSON and SQLite."""


class RunStatus(TextEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    STOPPED = "stopped"


class QuestionStatus(TextEnum):
    CANDIDATE = "candidate"
    ACTIVE = "active"
    RESOLVED_POSITIVE = "resolved_positive"
    RESOLVED_NEGATIVE = "resolved_negative"
    UNRESOLVED = "unresolved"


class CriterionRole(TextEnum):
    REQUIRED = "required"
    SUPPORTING = "supporting"
    ALTERNATIVE = "alternative"
    DISQUALIFYING = "disqualifying"


class CriterionStatus(TextEnum):
    PENDING = "pending"
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    UNRESOLVED = "unresolved"


class ExecutionStatus(TextEnum):
    PLANNED = "planned"
    SUCCESS = "success"
    PARTIAL = "partial"
    NO_DATA = "no_data"
    ERROR = "error"


class AssessmentResult(TextEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    UNRESOLVED = "unresolved"
    NOT_APPLICABLE = "not_applicable"


class AssuranceAction(TextEnum):
    CONTINUE = "continue"
    CONTINUE_MORE_X = "continue_more_x"
    CONTINUE_REVISE_PATHWAY = "continue_revise_pathway"
    CONTINUE_ADD_C = "continue_add_c"
    CONTINUE_ADD_Y = "continue_add_y"
    STOP_REASONABLE_ASSURANCE = "stop_reasonable_assurance"
    STOP_UNRESOLVED = "stop_unresolved"
    STOP_NEGATIVE_ASSURANCE = "stop_negative_assurance"


T = TypeVar("T", bound="Record")


@dataclass
class Record:
    """Base behavior shared by all persisted contracts."""

    def to_dict(self) -> Dict[str, Any]:
        def convert(value: Any) -> Any:
            if isinstance(value, Enum):
                return value.value
            if isinstance(value, list):
                return [convert(item) for item in value]
            if isinstance(value, dict):
                return {key: convert(item) for key, item in value.items()}
            return value

        return convert(asdict(self))

    @classmethod
    def from_dict(cls: Type[T], payload: Dict[str, Any]) -> T:
        values = dict(payload)
        type_hints = get_type_hints(cls)
        for definition in fields(cls):
            enum_type = type_hints[definition.name]
            if isinstance(enum_type, type) and issubclass(enum_type, Enum):
                values[definition.name] = enum_type(values[definition.name])
        return cls(**values)


@dataclass
class Company(Record):
    """A prospective buyer company being evaluated for the client's campaign."""

    name: str
    website_url: str
    company_id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=now_utc)
    updated_at: str = field(default_factory=now_utc)


@dataclass
class ClientProfile(Record):
    """The seller/client whose GTM motion this system is operating."""

    name: str
    website_url: str
    offer_summary: str
    client_id: str = field(default_factory=new_id)
    approved_proof_points: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc)
    updated_at: str = field(default_factory=now_utc)


@dataclass
class CampaignVersion(Record):
    name: str
    hypothesis: str
    version: str
    campaign_id: str = field(default_factory=new_id)
    client_id: Optional[str] = None
    selection_id: Optional[str] = None
    created_at: str = field(default_factory=now_utc)


@dataclass
class CampaignSelection(Record):
    """A durable set of campaign options awaiting explicit human convergence."""

    client_id: str
    campaign_options: List[Dict[str, Any]]
    selection_id: str = field(default_factory=new_id)
    company_id: Optional[str] = None
    selected_campaign_name: Optional[str] = None
    selected_campaign_names: List[str] = field(default_factory=list)
    status: str = "proposed"
    created_at: str = field(default_factory=now_utc)
    selected_at: Optional[str] = None


@dataclass
class CampaignBrief(Record):
    """The complete business frame for one campaign version.

    It intentionally records downstream targeting intent even when People
    Intelligence is outside the current execution scope.  This prevents the
    company-discovery layer from choosing enrichments without knowing what the
    eventual outbound motion must support.
    """

    campaign_id: str
    product_offer: str
    target_company_context: str
    objective: str
    company_decision: str
    prediction_target: str
    brief_id: str = field(default_factory=new_id)
    exclusions: List[str] = field(default_factory=list)
    target_company_filters: List[Dict[str, Any]] = field(default_factory=list)
    target_designations: List[str] = field(default_factory=list)
    evidence_requirements: List[Dict[str, Any]] = field(default_factory=list)
    freshness_rules: Dict[str, Any] = field(default_factory=dict)
    qualification_rules: List[str] = field(default_factory=list)
    rejection_rules: List[str] = field(default_factory=list)
    review_rules: List[str] = field(default_factory=list)
    downstream_intent: List[str] = field(default_factory=list)
    volume_and_budget: Dict[str, Any] = field(default_factory=dict)
    quality_assurance: List[str] = field(default_factory=list)
    status: str = "draft"
    created_at: str = field(default_factory=now_utc)


@dataclass
class CampaignFramework(Record):
    """Immutable approved campaign-specific outputs for canonical Steps 0–5.

    The engine owns the step structure; these values belong to exactly one
    selected campaign version. Company runs refer to this snapshot by ID.
    """

    campaign_id: str
    campaign_version: str
    steps: Dict[str, Any]
    content_sha256: str
    approved_by: str
    framework_id: str = field(default_factory=new_id)
    approved_at: str = field(default_factory=now_utc)


@dataclass
class CampaignPlanSelection(Record):
    """Immutable human choice from a validated campaign-level plan portfolio."""

    campaign_id: str
    campaign_version: str
    selected_plan_id: str
    selected_export: Dict[str, Any]
    content_sha256: str
    selected_by: str
    plan_selection_id: str = field(default_factory=new_id)
    selected_at: str = field(default_factory=now_utc)


@dataclass
class ClaySystemDesign(Record):
    """Versioned, pre-execution Clay instructions for one selected campaign."""

    campaign_id: str
    campaign_version: str
    plan_selection_id: str
    content_sha256: str
    design: Dict[str, Any]
    design_id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=now_utc)


@dataclass
class Run(Record):
    company_id: str
    campaign_id: str
    budget: float
    campaign_framework_id: Optional[str] = None
    plan_selection_id: Optional[str] = None
    run_id: str = field(default_factory=new_id)
    budget_used: float = 0.0
    status: RunStatus = RunStatus.DRAFT
    active_y_id: Optional[str] = None
    active_pathway_id: Optional[str] = None
    active_bundle_id: Optional[str] = None
    current_assurance_action: Optional[AssuranceAction] = None
    final_outcome: Optional[str] = None
    started_at: str = field(default_factory=now_utc)
    updated_at: str = field(default_factory=now_utc)
    completed_at: Optional[str] = None


@dataclass
class YQuestion(Record):
    run_id: str
    question: str
    why_it_matters: str
    y_id: str = field(default_factory=new_id)
    status: QuestionStatus = QuestionStatus.CANDIDATE
    priority_reason: Optional[str] = None
    pathway_ids: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc)
    updated_at: str = field(default_factory=now_utc)


@dataclass
class Criterion(Record):
    y_id: str
    criterion: str
    why_it_matters: str
    role: CriterionRole
    c_id: str = field(default_factory=new_id)
    pathway_id: Optional[str] = None
    status: CriterionStatus = CriterionStatus.PENDING
    created_at: str = field(default_factory=now_utc)
    updated_at: str = field(default_factory=now_utc)


@dataclass
class EvidenceRequirement(Record):
    c_id: str
    requirement_text: str
    evidence_requirement_id: str = field(default_factory=new_id)
    freshness_requirement: Optional[str] = None
    scope: Optional[str] = None
    decision_impact: Optional[str] = None
    status: str = "pending"


@dataclass
class KnownFact(Record):
    """A low-cost, already-known company fact kept separate from newly executed evidence."""

    run_id: str
    fact_key: str
    value: Dict[str, Any]
    source: str
    fact_id: str = field(default_factory=new_id)
    observed_at: str = field(default_factory=now_utc)


@dataclass
class KnownFactCoverage(Record):
    """Explains why an evidence requirement was satisfied without a new X execution."""

    run_id: str
    evidence_requirement_id: str
    fact_ids: List[str]
    reason: str
    coverage_id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=now_utc)


@dataclass
class XCandidate(Record):
    provider: str
    capability_name: str
    capability_summary: str
    entity_type: str
    estimated_cost: float
    x_id: str = field(default_factory=new_id)
    catalogue_x_id: Optional[str] = None
    cost_unit: str = "credit"
    input_requirements: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    relevance_reason: Optional[str] = None


@dataclass
class XBundle(Record):
    run_id: str
    x_ids: List[str]
    why_this_bundle: str
    estimated_cost: float
    execution_order: List[str]
    bundle_id: str = field(default_factory=new_id)
    status: ExecutionStatus = ExecutionStatus.PLANNED


@dataclass
class CapabilityGap(Record):
    """A material evidence need with no currently known executable X method."""

    run_id: str
    evidence_requirement_id: str
    reason: str
    gap_id: str = field(default_factory=new_id)
    status: str = "open"
    created_at: str = field(default_factory=now_utc)


@dataclass
class EvidenceRecord(Record):
    run_id: str
    x_id: str
    execution_status: ExecutionStatus
    raw_result: Dict[str, Any]
    normalized_result: Dict[str, Any]
    source: str
    cost: float
    e_id: str = field(default_factory=new_id)
    observed_at: str = field(default_factory=now_utc)
    limitations: List[str] = field(default_factory=list)
    action_id: Optional[str] = None
    source_url: Optional[str] = None
    event_at: Optional[str] = None
    actual_clay_actions: int = 0
    affected_requirement_ids: List[str] = field(default_factory=list)
    affected_c_ids: List[str] = field(default_factory=list)
    affected_y_ids: List[str] = field(default_factory=list)
    entity_identity: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Assessment(Record):
    run_id: str
    c_id: str
    y_id: str
    result: AssessmentResult
    reason: str
    e_ids: List[str] = field(default_factory=list)
    assessment_id: str = field(default_factory=new_id)
    materiality: str = "material"
    created_at: str = field(default_factory=now_utc)


@dataclass
class AssuranceDecision(Record):
    run_id: str
    action: AssuranceAction
    current_conclusion: str
    evidence_basis: List[str]
    reason: str
    decision_id: str = field(default_factory=new_id)
    material_contradictions: List[str] = field(default_factory=list)
    residual_uncertainty: List[str] = field(default_factory=list)
    decision_risk: Optional[str] = None
    next_best_evidence: Optional[str] = None
    expected_impact_of_more_evidence: Optional[str] = None
    additional_cost: float = 0.0
    created_at: str = field(default_factory=now_utc)


@dataclass
class TransitionEvent(Record):
    run_id: str
    from_state: str
    to_state: str
    reason: str
    transition_id: str = field(default_factory=new_id)
    affected_object_ids: List[str] = field(default_factory=list)
    cost_delta: float = 0.0
    decision_author: str = "system"
    timestamp: str = field(default_factory=now_utc)


@dataclass
class CatalogueCapability(Record):
    """One normalized, executable capability from the canonical X catalogue."""

    x_id: str
    canonical_name: str
    provider: str
    applies_to: str
    capability_type: str
    capability_summary: str
    estimated_cost: Optional[float]
    cost_unit: Optional[str]
    explanation: Optional[str] = None
    evidence_capabilities: List[str] = field(default_factory=list)
    typical_output: Optional[str] = None
    input_requirements: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    geographic_constraints: Optional[str] = None
    industry_constraints: Optional[str] = None
    company_type_constraints: Optional[str] = None
    cost_type: Optional[str] = None
    cost_is_estimate: bool = False
    raw_cost: Optional[str] = None
    source_match_status: Optional[str] = None
    source_notes: Optional[str] = None
