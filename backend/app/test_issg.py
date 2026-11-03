import unittest
from io import BytesIO

from openpyxl import Workbook

from app.issg import parse_issg


def _workbook() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet["A1"] = "View Integration System Security Group (Unconstrained): ISSG_Demo"
    sheet["A2"] = "Name"
    sheet["B2"] = "ISSG_Demo"
    sheet["A3"] = "Context Type"
    sheet["B3"] = "Unconstrained"
    sheet["A4"] = "Integration System Users"
    sheet["B4"] = "ISU_Demo\n\nISU_Demo_MoM\nISU_Demo"
    sheet["A5"] = "Domain Security Policy Permissions"
    sheet["A6"] = "Operation"
    sheet["B6"] = "Domain Security Policy"
    sheet["C6"] = "Domain Security Policies Inheriting Permission"
    sheet["D6"] = "Functional Areas"
    sheet["A7"] = "View and Modify"
    sheet["B7"] = "Integration Reports"
    sheet["D7"] = "Integration"
    sheet["A8"] = "Get and Put"
    sheet["B8"] = "Integration Process"
    sheet["D8"] = "Integration"
    sheet["A9"] = "View and Modify"
    sheet["B9"] = "Manage Variance Analysis"
    sheet["C9"] = "Inherited"
    sheet["D9"] = "Application"
    sheet["A10"] = "Get and Put"
    sheet["B10"] = "Manage Variance Analysis"
    sheet["D10"] = "Application"
    sheet["A11"] = "View and Modify"
    sheet["B11"] = "Manage Variance Analysis"
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


class IssgParserTests(unittest.TestCase):
    def test_reads_group_users_and_permission_rows(self) -> None:
        parsed = parse_issg(_workbook())
        self.assertEqual(parsed.security_group_name, "ISSG_Demo")
        self.assertEqual(parsed.isu_names, ["ISU_Demo", "ISU_Demo_MoM"])
        self.assertEqual(parsed.columns, ["Domain Security Policy", "Operation"])
        self.assertEqual(parsed.rows[0], ["Integration Reports", "View and Modify"])
        self.assertEqual(parsed.rows[1], ["Integration Process", "Get and Put"])
        self.assertEqual(parsed.rows[2], ["Manage Variance Analysis", "View and Modify, Get and Put"])
        self.assertNotIn("Inherited", [cell for row in parsed.rows for cell in row])
        self.assertNotIn("Application", [cell for row in parsed.rows for cell in row])

    def test_uses_the_title_when_the_name_row_is_blank(self) -> None:
        workbook = Workbook()
        sheet = workbook.active
        sheet["A1"] = "View Integration System Security Group (Unconstrained): ISSG_FromTitle"
        sheet["A2"] = "Operation"
        sheet["B2"] = "Domain Security Policy"
        sheet["A3"] = "View Only"
        sheet["B3"] = "Reports: Financial Accounting"
        buffer = BytesIO()
        workbook.save(buffer)
        parsed = parse_issg(buffer.getvalue())
        self.assertEqual(parsed.security_group_name, "ISSG_FromTitle")
        self.assertEqual(parsed.isu_names, [])
        self.assertEqual(parsed.rows, [["Reports: Financial Accounting", "View Only"]])

    def test_rejects_a_file_that_is_not_a_security_group_sheet(self) -> None:
        workbook = Workbook()
        workbook.active["A1"] = "Hello"
        buffer = BytesIO()
        workbook.save(buffer)
        with self.assertRaises(ValueError):
            parse_issg(buffer.getvalue())
        with self.assertRaises(ValueError):
            parse_issg(b"not an excel file")


if __name__ == "__main__":
    unittest.main()
