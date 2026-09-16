"""Normalize the human-maintained canonical X workbook without changing it."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Union
from xml.etree import ElementTree as ET

from ..schemas import CatalogueCapability
from .paths import require_canonical_catalogue


_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PACKAGE_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_REQUIRED_HEADERS = {
    "X_ID", "Canonical_X_Name", "Provider", "Applies_To", "Capability_Type",
    "Capability_Summary", "Cost_Value", "Cost_Unit",
}


def load_canonical_catalogue(workbook_path: Union[Path, str]) -> List[CatalogueCapability]:
    """Read the canonical catalogue sheet from an .xlsx file using only Python's stdlib."""
    rows = _read_xlsx_sheet(Path(workbook_path), "Canonical_X_Catalogue")
    if not rows:
        raise ValueError("Canonical_X_Catalogue is empty")
    headers = rows[0]
    missing = _REQUIRED_HEADERS - set(headers)
    if missing:
        raise ValueError("Catalogue is missing required columns: {}".format(", ".join(sorted(missing))))

    capabilities = []
    for row in rows[1:]:
        values = dict(zip(headers, row))
        if not _text(values.get("X_ID")):
            continue
        capabilities.append(CatalogueCapability(
            x_id=_required(values, "X_ID"),
            canonical_name=_required(values, "Canonical_X_Name"),
            provider=_required(values, "Provider"),
            applies_to=_required(values, "Applies_To"),
            capability_type=_required(values, "Capability_Type"),
            capability_summary=_required(values, "Capability_Summary"),
            estimated_cost=_number(values.get("Cost_Value")),
            cost_unit=_text(values.get("Cost_Unit")),
            explanation=_text(values.get("Explanation")),
            evidence_capabilities=_list(values.get("Evidence_Capabilities")),
            typical_output=_text(values.get("Typical_Output")),
            input_requirements=_list(values.get("Input_Requirements")),
            limitations=_list(values.get("Limitations")),
            geographic_constraints=_text(values.get("Geographic_Constraints")),
            industry_constraints=_text(values.get("Industry_Constraints")),
            company_type_constraints=_text(values.get("Company_Type_Constraints")),
            cost_type=_text(values.get("Cost_Type")),
            cost_is_estimate=_boolean(values.get("Cost_Is_Estimate")),
            raw_cost=_text(values.get("Raw_Cost")),
            source_match_status=_text(values.get("Source_Match_Status")),
            source_notes=_text(values.get("Source_Notes")),
        ))
    duplicate_ids = _duplicates(item.x_id for item in capabilities)
    if duplicate_ids:
        raise ValueError("Catalogue contains duplicate X_ID values: {}".format(", ".join(duplicate_ids)))
    return capabilities


def load_bundled_canonical_catalogue() -> List[CatalogueCapability]:
    """Load the project-owned v3 catalogue, not a transient uploaded attachment."""
    return load_canonical_catalogue(require_canonical_catalogue())


def write_normalized_catalogue(workbook_path: Union[Path, str], output_path: Union[Path, str]) -> List[CatalogueCapability]:
    """Create a stable JSON snapshot for runtime use; never edits the Excel source."""
    capabilities = load_canonical_catalogue(workbook_path)
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps([item.to_dict() for item in capabilities], indent=2, sort_keys=True) + "\n")
    return capabilities


def _read_xlsx_sheet(workbook_path: Path, sheet_name: str) -> List[List[Optional[str]]]:
    with zipfile.ZipFile(workbook_path) as archive:
        shared_strings = _shared_strings(archive)
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        sheet = next((item for item in workbook.findall(_MAIN + "sheets/" + _MAIN + "sheet")
                      if item.attrib.get("name") == sheet_name), None)
        if sheet is None:
            raise ValueError("Workbook has no sheet named {}".format(sheet_name))
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        relation_id = sheet.attrib[_REL + "id"]
        target = next(item.attrib["Target"] for item in relationships.findall(_PACKAGE_REL + "Relationship")
                      if item.attrib["Id"] == relation_id)
        target_path = target.lstrip("/")
        if not target_path.startswith("xl/"):
            target_path = "xl/" + target_path
        sheet_xml = ET.fromstring(archive.read(target_path))
        output = []
        for row in sheet_xml.findall(_MAIN + "sheetData/" + _MAIN + "row"):
            cells = {}
            for cell in row.findall(_MAIN + "c"):
                cells[_column_index(cell.attrib.get("r", "A1"))] = _cell_value(cell, shared_strings)
            output.append([cells.get(index) for index in range(max(cells, default=-1) + 1)])
        return output


def _shared_strings(archive: zipfile.ZipFile) -> List[str]:
    try:
        root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    except KeyError:
        return []
    return ["".join(node.text or "" for node in item.iter(_MAIN + "t"))
            for item in root.findall(_MAIN + "si")]


def _cell_value(cell: ET.Element, shared_strings: Sequence[str]) -> Optional[str]:
    kind = cell.attrib.get("t")
    if kind == "inlineStr":
        return "".join(node.text or "" for node in cell.iter(_MAIN + "t"))
    value = cell.find(_MAIN + "v")
    if value is None:
        return None
    if kind == "s":
        return shared_strings[int(value.text)]
    return value.text


def _column_index(cell_reference: str) -> int:
    letters = re.match(r"[A-Z]+", cell_reference).group(0)
    value = 0
    for letter in letters:
        value = value * 26 + ord(letter) - ord("A") + 1
    return value - 1


def _text(value: Optional[str]) -> Optional[str]:
    if value is None or str(value).strip().lower() in {"", "nan", "none"}:
        return None
    return str(value).strip()


def _required(values: Dict[str, Optional[str]], header: str) -> str:
    value = _text(values.get(header))
    if value is None:
        raise ValueError("Catalogue row has no {}".format(header))
    return value


def _number(value: Optional[str]) -> Optional[float]:
    text = _text(value)
    return float(text) if text is not None else None


def _boolean(value: Optional[str]) -> bool:
    return _text(value) == "True"


def _list(value: Optional[str]) -> List[str]:
    text = _text(value)
    if text is None:
        return []
    return [piece.strip() for piece in re.split(r"[;\n]", text) if piece.strip()]


def _duplicates(values: Sequence[str]) -> List[str]:
    seen, duplicates = set(), set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        seen.add(value)
    return sorted(duplicates)
