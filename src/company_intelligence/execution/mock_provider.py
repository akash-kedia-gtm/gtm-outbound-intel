"""Controlled evidence provider used until a real execution adapter exists."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional

from ..schemas import ExecutionStatus, XCandidate


@dataclass
class MockEvidenceResponse:
    """Facts only. Interpretation belongs to assessment, not to the provider."""

    execution_status: ExecutionStatus
    raw_result: Dict[str, Any]
    normalized_result: Dict[str, Any]
    limitations: List[str] = field(default_factory=list)
    actual_cost: Optional[float] = None


class MockEvidenceProvider:
    """Returns preconfigured evidence by X candidate ID; never calls an external service."""

    def __init__(self, responses: Mapping[str, MockEvidenceResponse]) -> None:
        self.responses = dict(responses)

    def execute(self, candidate: XCandidate) -> MockEvidenceResponse:
        return self.responses.get(candidate.x_id, MockEvidenceResponse(
            execution_status=ExecutionStatus.NO_DATA,
            raw_result={}, normalized_result={},
            limitations=["No mock response was configured for this capability."],
        ))
