import tempfile
import unittest
import zipfile
from pathlib import Path

from lxml import etree

from app.docx_builder import generate_guides
from app.models import Step, new_project, uid
from app.rich_text import is_blank

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = {"w": W_NS}
W = f"{{{W_NS}}}"

RICH_INTRO = (
    "<h1>Before you begin</h1>"
    '<p style="text-align: center">Read <strong>all</strong> of <em>this</em> <u>first</u>.</p>'
    "<p>Line one<br>Line two</p>"
    "<ul><li><p>Outer bullet</p><ul><li><p>Inner bullet</p></li></ul></li></ul>"
    "<ol><li><p>First ordered</p></li><li><p>Second ordered</p></li></ol>"
    '<p>See <a href="https://example.com/docs">the docs</a> or <a href="javascript:alert(1)">this</a>.</p>'
)


def _parts(path: Path):
    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
        rels = etree.fromstring(archive.read("word/_rels/document.xml.rels"))
        styles = etree.fromstring(archive.read("word/styles.xml"))
    return document, rels, styles


def _paragraph(document: etree._Element, snippet: str) -> etree._Element:
    for paragraph in document.iter(f"{W}p"):
        if snippet in "".join(text.text or "" for text in paragraph.iter(f"{W}t")):
            return paragraph
    raise AssertionError(f"No paragraph contains {snippet!r}")


def _style(paragraph: etree._Element) -> str:
    style = paragraph.find("w:pPr/w:pStyle", NS)
    return style.get(f"{W}val") if style is not None else ""


def _ilvl(paragraph: etree._Element) -> str | None:
    level = paragraph.find("w:pPr/w:numPr/w:ilvl", NS)
    return level.get(f"{W}val") if level is not None else None


def _table_with(document: etree._Element, snippet: str) -> etree._Element:
    for table in document.iter(f"{W}tbl"):
        if snippet in "".join(text.text or "" for text in table.iter(f"{W}t")):
            return table
    raise AssertionError(f"No table contains {snippet!r}")


def _row_with(table: etree._Element, snippet: str) -> etree._Element:
    for row in table.findall("w:tr", NS):
        if snippet in "".join(text.text or "" for text in row.iter(f"{W}t")):
            return row
    raise AssertionError(f"No row contains {snippet!r}")


def _num_id(paragraph: etree._Element) -> str | None:
    num = paragraph.find("w:pPr/w:numPr/w:numId", NS)
    return num.get(f"{W}val") if num is not None else None


class RichTextExportTests(unittest.TestCase):
    def test_editor_formatting_becomes_native_word(self) -> None:
        project = new_project("RichApp", "Northwind")
        project.deployment.audience = "<p>Admins who <strong>install</strong> apps.</p>"
        project.deployment.setup_intro = RICH_INTRO
        topic = project.deployment.setup_topics[0]
        topic.steps.append(
            Step(id=uid(), text="<p>Open <strong>Security</strong>.</p><p>Then confirm the change.</p>")
        )
        project.user_guide.assumption = '<p>Read the <a href="https://example.com/deploy">deployment guide</a>.</p>'

        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder), update_fields=False)
            document, rels, _ = _parts(paths["deployment"])
            user_document, user_rels, user_styles = _parts(paths["user"])

        heading = _paragraph(document, "Before you begin")
        self.assertEqual(_style(heading), "Heading2")

        centered = _paragraph(document, "Read all of this first.")
        self.assertEqual(centered.find("w:pPr/w:jc", NS).get(f"{W}val"), "center")
        runs = {
            "".join(text.text or "" for text in run.iter(f"{W}t")): run
            for run in centered.findall("w:r", NS)
        }
        self.assertIsNotNone(runs["all"].find("w:rPr/w:b", NS))
        self.assertIsNotNone(runs["this"].find("w:rPr/w:i", NS))
        self.assertEqual(runs["first"].find("w:rPr/w:u", NS).get(f"{W}val"), "single")

        self.assertIsNotNone(_paragraph(document, "Line one").find(".//w:br", NS))

        outer = _paragraph(document, "Outer bullet")
        inner = _paragraph(document, "Inner bullet")
        self.assertEqual(_ilvl(outer), "0")
        self.assertEqual(_ilvl(inner), "1")
        self.assertEqual(_num_id(outer), _num_id(inner))

        first = _paragraph(document, "First ordered")
        second = _paragraph(document, "Second ordered")
        self.assertEqual(_num_id(first), _num_id(second))
        self.assertNotEqual(_num_id(first), _num_id(outer))

        link_paragraph = _paragraph(document, "See the docs")
        link = link_paragraph.find("w:hyperlink", NS)
        self.assertIsNotNone(link)
        self.assertEqual(link.find("w:r/w:rPr/w:rStyle", NS).get(f"{W}val"), "Hyperlink")
        relation = {
            rel.get("Id"): rel for rel in rels.findall(f"{{{REL_NS}}}Relationship")
        }[link.get(f"{{{R_NS}}}id")]
        self.assertEqual(relation.get("Target"), "https://example.com/docs")
        self.assertEqual(relation.get("TargetMode"), "External")
        self.assertEqual(len(link_paragraph.findall("w:hyperlink", NS)), 1)
        self.assertNotIn(b"javascript", etree.tostring(rels))

        audience = _paragraph(document, "Admins who install apps.")
        first_run = audience.find("w:r", NS)
        self.assertEqual("".join(t.text for t in first_run.iter(f"{W}t")), "Audience: ")
        self.assertIsNotNone(first_run.find("w:rPr/w:b", NS))

        step = _paragraph(document, "Open Security.")
        self.assertIsNotNone(step.find("w:pPr/w:numPr", NS))
        follow = _paragraph(document, "Then confirm the change.")
        self.assertIsNone(follow.find("w:pPr/w:numPr", NS))
        self.assertEqual(follow.find("w:pPr/w:ind", NS).get(f"{W}left"), "720")

        text = "".join(node.text or "" for node in document.iter(f"{W}t"))
        for raw in ("<p>", "<strong>", "&lt;", "<h1>", "<ul>"):
            self.assertNotIn(raw, text)

        self.assertIsNotNone(_paragraph(user_document, "deployment guide").find("w:hyperlink", NS))
        style_ids = {style.get(f"{W}styleId") for style in user_styles.iter(f"{W}style")}
        self.assertIn("Hyperlink", style_ids)
        self.assertIn(b"TargetMode=\"External\"", etree.tostring(user_rels))

    def test_legacy_plain_text_still_becomes_paragraphs(self) -> None:
        project = new_project("Legacy", "Northwind")
        project.deployment.setup_intro = "First line\n\nSecond line"
        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder), update_fields=False)
            document, _, _ = _parts(paths["deployment"])
        self.assertEqual(_style(_paragraph(document, "First line")), "Normal")
        self.assertEqual(_style(_paragraph(document, "Second line")), "Normal")

    def test_blank_detection_ignores_empty_markup(self) -> None:
        self.assertTrue(is_blank(""))
        self.assertTrue(is_blank("<p></p>"))
        self.assertTrue(is_blank("<p>&nbsp;</p>"))
        self.assertFalse(is_blank("<p>x</p>"))
        self.assertFalse(is_blank("plain"))
        self.assertFalse(is_blank("<table><tbody><tr><td><p></p></td></tr></tbody></table>"))

    def test_editor_table_becomes_a_word_table(self) -> None:
        project = new_project("Tables", "Northwind")
        project.deployment.setup_intro = (
            "<p>Each analysis type uses four reports.</p>"
            "<h2>Step 1: Review Required Reports</h2>"
            "<h3>Month-over-Month (MoM)</h3>"
            "<table><tbody>"
            "<tr><th><p>Report Name</p></th><th><p>Purpose</p></th></tr>"
            "<tr><td><p>VARIANCE_ANALYSIS_MoM_CURRENT</p></td>"
            "<td><p>Current month financial summary</p></td></tr>"
            "<tr><td colspan=\"2\"><p>See <strong>details</strong> in "
            '<a href="https://example.com/reports">the report</a>.</p></td></tr>'
            "</tbody></table>"
        )
        topic = project.deployment.setup_topics[0]
        topic.steps.append(
            Step(
                id=uid(),
                text=(
                    "<p>Open the task.</p>"
                    "<table><tbody><tr><th><p>Name</p></th></tr>"
                    "<tr><td><p>MoM report</p></td></tr></tbody></table>"
                ),
            )
        )

        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder), update_fields=False)
            document, rels, _ = _parts(paths["deployment"])

        table = _table_with(document, "VARIANCE_ANALYSIS_MoM_CURRENT")
        grid = table.findall("w:tblGrid/w:gridCol", NS)
        self.assertEqual(len(grid), 2)
        header = _row_with(table, "Report Name")
        self.assertIsNotNone(header.find("w:trPr/w:tblHeader", NS))
        header_cells = header.findall("w:tc", NS)
        self.assertEqual(len(header_cells), 2)
        self.assertEqual(header_cells[0].find("w:tcPr/w:shd", NS).get(f"{W}fill"), "CFE2F3")
        self.assertIsNotNone(header_cells[0].find(".//w:r/w:rPr/w:b", NS))

        span = table.find(".//w:gridSpan", NS)
        self.assertIsNotNone(span)
        self.assertEqual(span.get(f"{W}val"), "2")
        details = _paragraph(document, "See details in the report.")
        self.assertIsNotNone(details.find(".//w:rPr/w:b", NS))
        link = details.find("w:hyperlink", NS)
        self.assertIsNotNone(link)
        relation = {rel.get("Id"): rel for rel in rels.findall(f"{{{REL_NS}}}Relationship")}
        self.assertEqual(relation[link.get(f"{{{R_NS}}}id")].get("Target"), "https://example.com/reports")

        step = _paragraph(document, "Open the task.")
        self.assertIsNotNone(step.find("w:pPr/w:numPr", NS))
        step_table = _table_with(document, "MoM report")
        self.assertEqual(len(step_table.findall("w:tblGrid/w:gridCol", NS)), 1)


if __name__ == "__main__":
    unittest.main()
