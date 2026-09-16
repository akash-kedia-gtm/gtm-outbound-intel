"""Validated access to the dated Clay Use AI model-cost snapshot."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Union

from .paths import require_clay_use_ai_costs


@dataclass(frozen=True)
class ClayAIModelCost:
    model: str
    credits_per_row: float


@dataclass(frozen=True)
class ClayAICostCatalogue:
    observed_at: str
    source: str
    cost_unit: str
    pricing_note: str
    options: List[ClayAIModelCost]

    def by_model(self) -> Dict[str, ClayAIModelCost]:
        return {option.model: option for option in self.options}

    def require_model(self, model: str) -> ClayAIModelCost:
        option = self.by_model().get(model)
        if option is None:
            raise ValueError("Unknown Clay Use AI model in the stored cost snapshot: {}".format(model))
        return option


def load_clay_use_ai_costs(path: Union[Path, str]) -> ClayAICostCatalogue:
    payload = json.loads(Path(path).read_text())
    required = {"observed_at", "source", "cost_unit", "pricing_note", "options"}
    missing = required - set(payload)
    if missing:
        raise ValueError("Clay Use AI cost catalogue is missing: {}".format(", ".join(sorted(missing))))
    options = []
    for item in payload["options"]:
        model = str(item.get("model", "")).strip()
        if not model:
            raise ValueError("Every Clay Use AI option requires an exact model name")
        credits = float(item["credits_per_row"])
        if credits < 0:
            raise ValueError("Clay Use AI credits cannot be negative")
        options.append(ClayAIModelCost(model=model, credits_per_row=credits))
    names = [option.model for option in options]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ValueError("Duplicate Clay Use AI models: {}".format(", ".join(duplicates)))
    return ClayAICostCatalogue(
        observed_at=str(payload["observed_at"]),
        source=str(payload["source"]),
        cost_unit=str(payload["cost_unit"]),
        pricing_note=str(payload["pricing_note"]),
        options=options,
    )


def load_bundled_clay_use_ai_costs() -> ClayAICostCatalogue:
    return load_clay_use_ai_costs(require_clay_use_ai_costs())
