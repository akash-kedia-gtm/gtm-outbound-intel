"""Stable project-owned locations for the canonical X catalogue."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
CANONICAL_CATALOGUE_PATH = PROJECT_ROOT / "data" / "catalogue" / "Canonical_Clay_X_Catalogue_v3.xlsx"


def require_canonical_catalogue() -> Path:
    if not CANONICAL_CATALOGUE_PATH.is_file():
        raise FileNotFoundError(
            "Canonical X catalogue is missing: {}".format(CANONICAL_CATALOGUE_PATH)
        )
    return CANONICAL_CATALOGUE_PATH
