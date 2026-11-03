import unittest
from io import BytesIO

from openpyxl import Workbook

from app.tenant_config import parse_tenant_config


def _workbook() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet["A1"] = "Contents"
    sheet["A2"] = "Implementation Type"
    sheet["B2"] = "Selection Clause"
    sheet["C2"] = "Instances"
    sheet["A3"] = "Custom Reports"
    sheet["B3"] = "Manually Selected Instances"
    sheet["C3"] = "VARIANCE_ANALYSIS_MoM_CURRENT\n\nVARIANCE_ANALYSIS_QoQ"
    sheet["A4"] = "Integration System Users (All)"
    sheet["B4"] = "Manually Selected Instances"
    sheet["C4"] = "ISU_One\n\nISU_Two"
    sheet["A5"] = "Integration Systems"
    sheet["B5"] = "Manually Selected Instances"
    sheet["C5"] = "INT_One"
    sheet["D5"] = "Edit Instances"
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


class TenantConfigTests(unittest.TestCase):
    def test_reads_types_and_instances_and_skips_blank_lines(self) -> None:
        items = parse_tenant_config(_workbook())
        self.assertEqual(
            [(item.implementation_type, item.instances) for item in items],
            [
                ("Custom Reports", ["VARIANCE_ANALYSIS_MoM_CURRENT", "VARIANCE_ANALYSIS_QoQ"]),
                ("Integration System Users (All)", ["ISU_One", "ISU_Two"]),
                ("Integration Systems", ["INT_One"]),
            ],
        )
        joined = " ".join(name for item in items for name in item.instances)
        self.assertNotIn("Manually Selected Instances", joined)
        self.assertNotIn("Edit Instances", joined)

    def test_rejects_a_sheet_without_the_header(self) -> None:
        workbook = Workbook()
        workbook.active["A1"] = "Name"
        buffer = BytesIO()
        workbook.save(buffer)
        with self.assertRaisesRegex(ValueError, "Implementation Type"):
            parse_tenant_config(buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
