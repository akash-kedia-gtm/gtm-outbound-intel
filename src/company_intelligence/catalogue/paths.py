"""Stable project-owned locations for the canonical X catalogue."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
CANONICAL_CATALOGUE_PATH = PROJECT_ROOT / "data" / "catalogue" / "Canonical_Clay_X_Catalogue_v3.xlsx"
CLAY_USE_AI_COSTS_PATH = PROJECT_ROOT / "data" / "catalogue" / "Clay_Use_AI_Model_Costs_2026-09-16.json"


def require_canonical_catalogue() -> Path:
    if not CANONICAL_CATALOGUE_PATH.is_file():
        raise FileNotFoundError(
            "Canonical X catalogue is missing: {}".format(CANONICAL_CATALOGUE_PATH)
        )
    return CANONICAL_CATALOGUE_PATH


def require_clay_use_ai_costs() -> Path:
    if not CLAY_USE_AI_COSTS_PATH.is_file():
        raise FileNotFoundError(
            "Clay Use AI cost catalogue is missing: {}".format(CLAY_USE_AI_COSTS_PATH)
        )
    return CLAY_USE_AI_COSTS_PATH
