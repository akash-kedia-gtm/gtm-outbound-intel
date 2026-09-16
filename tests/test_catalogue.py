import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from company_intelligence.catalogue.loader import (
    load_bundled_canonical_catalogue, load_canonical_catalogue, write_normalized_catalogue,
)
from company_intelligence.catalogue.paths import CANONICAL_CATALOGUE_PATH
from company_intelligence.catalogue.retrieval import CatalogueRetriever, HardFilters


HEADERS = [
    "X_ID", "Canonical_X_Name", "Provider", "Explanation", "Applies_To",
    "Capability_Type", "Capability_Summary", "Evidence_Capabilities", "Typical_Output",
    "Input_Requirements", "Limitations", "Cost_Value", "Cost_Unit", "Cost_Type",
    "Cost_Is_Estimate", "Raw_Cost", "Source_Match_Status", "Source_Notes",
]


def _write_catalogue_workbook(path: Path, extra_rows=None) -> None:
    rows = [HEADERS, [
        "X-001", "Engineering job search", "Mock provider", "Recent technical jobs",
        "Company", "search", "Find engineering job postings and hiring signals.",
        "job postings; hiring", "Role title and date", "company domain", "public data only",
        "1.5", "credits_per_row", "fixed", "False", "1.5", "Confident Match", "test source",
    ], [
        "X-002", "Engineering job search", "Alternative provider", "Alternative technical jobs",
        "Company", "search", "Find engineering job postings from a separate provider.",
        "job postings; hiring", "Role title and date", "company domain", "public data only",
        "1", "credits_per_row", "fixed", "False", "1", "Confident Match", "test source",
    ]]
    rows.extend(extra_rows or [])
    strings = [value for row in rows for value in row]
    unique = list(dict.fromkeys(strings))
    lookup = {value: index for index, value in enumerate(unique)}
    shared = "".join("<si><t>{}</t></si>".format(value) for value in unique)
    xml_rows = "".join("<row r=\"{}\">{}</row>".format(
        index + 1, "".join("<c r=\"{}{}\" t=\"s\"><v>{}</v></c>".format(
            chr(65 + column), index + 1, lookup[value]) for column, value in enumerate(row)))
        for index, row in enumerate(rows))
    with zipfile.ZipFile(path, "w") as workbook:
        workbook.writestr("xl/workbook.xml", """<workbook xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\" xmlns:r=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships\"><sheets><sheet name=\"Canonical_X_Catalogue\" sheetId=\"1\" r:id=\"rId1\"/></sheets></workbook>""")
        workbook.writestr("xl/_rels/workbook.xml.rels", """<Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\"><Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet\" Target=\"worksheets/sheet1.xml\"/></Relationships>""")
        workbook.writestr("xl/sharedStrings.xml", """<sst xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\">{}</sst>""".format(shared))
        workbook.writestr("xl/worksheets/sheet1.xml", """<worksheet xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\"><sheetData>{}</sheetData></worksheet>""".format(xml_rows))


class CatalogueTests(unittest.TestCase):
    def test_project_contains_the_canonical_v3_catalogue(self):
        self.assertTrue(CANONICAL_CATALOGUE_PATH.is_file())
        capabilities = load_bundled_canonical_catalogue()
        self.assertEqual(len(capabilities), 1224)
        self.assertEqual(len({item.x_id for item in capabilities}), 1224)

    def test_loader_normalizes_workbook_and_writes_json(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_path = Path(temporary_directory)
            source = temporary_path / "catalogue.xlsx"
            output = temporary_path / "catalogue.json"
            _write_catalogue_workbook(source)

            capabilities = write_normalized_catalogue(source, output)

            self.assertEqual(len(capabilities), 2)
            self.assertEqual(capabilities[0].estimated_cost, 1.5)
            self.assertEqual(capabilities[0].evidence_capabilities, ["job postings", "hiring"])
            self.assertEqual(json.loads(output.read_text())[0]["x_id"], "X-001")

    def test_duplicate_x_ids_are_rejected_but_provider_alternatives_are_preserved(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = Path(temporary_directory) / "catalogue.xlsx"
            duplicate = [
                "X-001", "Different capability name", "Another provider", "Different method", "Company",
                "search", "Different capability", "different", "Output", "domain", "", "1",
                "credits_per_row", "fixed", "False", "1", "Confident Match", "test source",
            ]
            _write_catalogue_workbook(source, [duplicate])
            with self.assertRaisesRegex(ValueError, "duplicate X_ID values: X-001"):
                load_canonical_catalogue(source)

            alternative_source = Path(temporary_directory) / "alternatives.xlsx"
            _write_catalogue_workbook(alternative_source)
            alternatives = load_canonical_catalogue(alternative_source)
            self.assertEqual([item.x_id for item in alternatives], ["X-001", "X-002"])
            self.assertNotEqual(alternatives[0].provider, alternatives[1].provider)

    def test_retrieval_hard_filters_before_ranking(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = Path(temporary_directory) / "catalogue.xlsx"
            _write_catalogue_workbook(source)
            retriever = CatalogueRetriever(load_canonical_catalogue(source))

            results = retriever.retrieve(
                "recent engineering hiring and job postings",
                HardFilters(entity_type="Company", capability_types=["search"], max_estimated_cost=2,
                            available_inputs=["company domain"]),
            )

            self.assertEqual([result.x_id for result in results], ["X-001", "X-002"])

            missing_input_results = retriever.retrieve(
                "recent engineering hiring and job postings",
                HardFilters(entity_type="Company", capability_types=["search"]),
            )
            self.assertEqual(missing_input_results, [])
