import base64
import tempfile
import unittest
import zipfile
from pathlib import Path

from lxml import etree

from app.examples import reference_section
from app.models import GuideProject, SecurityDomain, SecurityPersona, new_project, uid
from app.docx_builder import generate_guides

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _text(path: Path):
    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
        rels = archive.read("word/_rels/document.xml.rels")
        names = archive.namelist()
    full = "".join(node.text or "" for node in document.findall(".//w:t", NS))
    body = document.find("w:body", NS)
    parts = []
    for child in body:
        if child.tag == f"{{{W_NS}}}sdt":
            continue
        parts.append("".join(node.text or "" for node in child.findall(".//w:t", NS)))
    return "".join(parts), full, rels, names


def _header(path: Path):
    with zipfile.ZipFile(path) as archive:
        header = etree.fromstring(archive.read("word/header1.xml"))
        names = archive.namelist()
        rels_name = "word/_rels/header1.xml.rels"
        rels = archive.read(rels_name) if rels_name in names else b""
    text = "".join(node.text or "" for node in header.findall(".//w:t", NS))
    return text, rels, names


def _break_before_is_on(paragraph: etree._Element) -> bool:
    marker = paragraph.find("w:pPr/w:pageBreakBefore", NS)
    if marker is None:
        return False
    value = (marker.get(f"{{{W_NS}}}val") or "true").lower()
    return value not in {"0", "false", "off"}


def _paragraph_has_page_break(paragraph: etree._Element) -> bool:
    if _break_before_is_on(paragraph):
        return True
    return any(br.get(f"{{{W_NS}}}type") == "page" for br in paragraph.findall("w:r/w:br", NS))


def _contents_page_breaks(path: Path) -> tuple[int, bool]:
    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
    body = document.find("w:body", NS)
    breaks = 0
    saw_title = False
    for child in body:
        if child.tag != f"{{{W_NS}}}p":
            continue
        text = "".join(node.text or "" for node in child.findall(".//w:t", NS)).strip()
        style = child.find("w:pPr/w:pStyle", NS)
        style_id = style.get(f"{{{W_NS}}}val") if style is not None else ""
        if text == "Table of Contents":
            if _break_before_is_on(child):
                breaks += 1
            return breaks, saw_title
        if style_id == "Title" and text:
            saw_title = True
        if not text and _paragraph_has_page_break(child):
            breaks += 1
    raise AssertionError("Table of Contents was not written")


def _heading_starts_new_page(path: Path, heading: str) -> bool:
    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
    body = document.find("w:body", NS)
    seen_contents = False
    for child in body:
        if child.tag != f"{{{W_NS}}}p":
            continue
        text = "".join(node.text or "" for node in child.findall(".//w:t", NS)).strip()
        if text == "Table of Contents":
            seen_contents = True
        if text == heading:
            return seen_contents and _break_before_is_on(child)
    return False


def _list_start(path: Path, snippet: str) -> str | None:
    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
        numbering = etree.fromstring(archive.read("word/numbering.xml"))
    num_id = None
    for paragraph in document.findall(".//w:p", NS):
        text = "".join(node.text or "" for node in paragraph.findall(".//w:t", NS))
        if snippet not in text:
            continue
        ref = paragraph.find("w:pPr/w:numPr/w:numId", NS)
        if ref is None:
            return None
        num_id = ref.get(f"{{{W_NS}}}val")
        break
    if num_id is None:
        return None
    for num in numbering.findall("w:num", NS):
        if num.get(f"{{{W_NS}}}numId") != num_id:
            continue
        for override in num.findall("w:lvlOverride", NS):
            if override.get(f"{{{W_NS}}}ilvl") != "0":
                continue
            start = override.find("w:startOverride", NS)
            if start is None:
                return None
            return start.get(f"{{{W_NS}}}val")
    return None


def _ilvl(path: Path, snippet: str) -> str | None:
    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
    for paragraph in document.findall(".//w:p", NS):
        text = "".join(node.text or "" for node in paragraph.findall(".//w:t", NS))
        if snippet not in text:
            continue
        level = paragraph.find("w:pPr/w:numPr/w:ilvl", NS)
        if level is None:
            return None
        return level.get(f"{{{W_NS}}}val")
    return None


class DocxBuilderTests(unittest.TestCase):
    def test_guides_follow_the_template_and_skip_optional_sections(self) -> None:
        project = new_project("FlexTest", "Northwind")
        logo_id = uid()
        project.logo_id = logo_id
        project.deployment.accounts_enabled = False
        project.deployment.wd_config_enabled = False
        project.deployment.data_load_enabled = False
        project.deployment.appendix_enabled = False
        from app.models import Step

        image_id = uid()
        topic = project.deployment.setup_topics[0]
        topic.steps.append(Step(id=uid(), text="Activate the security domains.", image_id=image_id, caption="Domain list"))
        project.user_guide.personas[0].enabled = False
        project.user_guide.appendix_enabled = False
        project.support_name = "Guide team"
        project.support_email = "guides@example.com"

        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {image_id: PNG, logo_id: PNG}, Path(folder), update_fields=False)
            deployment, deployment_full, rels, names = _text(paths["deployment"])
            user, user_full, _, user_names = _text(paths["user"])
            deployment_header, deployment_header_rels, _ = _header(paths["deployment"])
            user_header, user_header_rels, _ = _header(paths["user"])
            ready_level = _ilvl(paths["deployment"], "Ready to Install")
            permission_level = _ilvl(paths["deployment"], "If your security permissions")

        self.assertEqual(paths["deployment"].name, "Northwind - BoW Deployment Guide - FlexTest.docx")
        self.assertEqual(paths["user"].name, "Northwind - BoW User Guide - FlexTest.docx")
        self.assertIn("Northwind", deployment)
        self.assertIn("Northwind", user)
        self.assertIn("FlexTest", deployment)
        self.assertIn("FlexTest", user)
        self.assertIn("Northwind updates and deploys a new version", deployment)
        self.assertNotIn("producer that created the app", deployment)
        self.assertNotIn("don't need to reinstall", deployment)
        self.assertIn("Manage: App Manager", deployment)
        self.assertIn("Click Configure next to FlexTest", deployment)
        self.assertEqual(permission_level, "1")
        self.assertEqual(ready_level, "2")
        for header_text, header_rels in (
            (deployment_header, deployment_header_rels),
            (user_header, user_header_rels),
        ):
            self.assertNotIn("Partner logo", header_text)
            self.assertNotIn("<<", header_text)
            self.assertIn(b"relationships/image", header_rels)
        for document in (deployment_full, user_full):
            self.assertNotIn("[REQ]", document)
            self.assertNotIn("[OPT]", document)
            self.assertNotIn("PLEASE REMOVE", document)
            self.assertNotIn("<<", document)
        self.assertIn("About this Guide", deployment)
        self.assertIn("Roles and Skills", deployment)
        self.assertNotIn("Set Up Application Security Domains", deployment)
        self.assertIn("Set Up Domain Security Policy: WQL for Workday Extend", deployment)
        self.assertIn("Activate the security domains.", deployment)
        self.assertIn("Domain list", deployment)
        self.assertNotIn("Workday Accounts", deployment)
        self.assertNotIn("Create Integration System User", deployment)
        self.assertNotIn("Domain Security Policy Permissions", deployment)
        self.assertNotIn("Workday Configuration Installation", deployment)
        self.assertNotIn("Instructions for Loading Data", deployment)
        self.assertNotIn("Appendix", deployment)
        self.assertIn("Application Installation", deployment)
        self.assertIn("Sign in to the tenant", deployment)
        self.assertIn("header1.xml", " ".join(names))
        self.assertTrue(any(name.startswith("word/media/") for name in names))
        self.assertIn(b"relationships/image", rels)

        self.assertIn("Application Usage - User", user)
        self.assertNotIn("Application Usage - Admin", user)
        self.assertNotIn("Appendix", user)
        self.assertIn("Guide team", user)
        self.assertIn("guides@example.com", deployment)
        self.assertIn("word/header1.xml", user_names)

        project.logo_id = None
        with tempfile.TemporaryDirectory() as folder:
            plain = generate_guides(project, {image_id: PNG}, Path(folder), update_fields=False)
            header_text, header_rels, header_names = _header(plain["deployment"])
            user_header_text, _, _ = _header(plain["user"])
        self.assertNotIn("Partner logo", header_text)
        self.assertNotIn("Partner logo", user_header_text)
        self.assertNotIn("word/_rels/header1.xml.rels", header_names)
        self.assertEqual(header_rels, b"")

    def test_integration_security_writes_isu_steps_accounts_and_permissions(self) -> None:
        project = new_project("FlexTest", "Northwind")
        security = project.deployment.integration_security
        security.enabled = True
        security.isu_names = ["ISU_FlexTest", "ISU_FlexTest_MoM"]
        security.security_group_name = "ISSG_FlexTest"
        security.permissions.columns = [
            "Operation",
            "Domain Security Policy",
            "Domain Security Policies Inheriting Permission",
            "Functional Areas",
        ]
        security.permissions.rows = [
            ["View and Modify", "Integration Reports", "", "Integration"],
            ["Get and Put", "Integration Reports", "Inherited policy", "Integration"],
        ]
        project.deployment.accounts_enabled = True
        project.deployment.accounts = (
            "<p>Implementer account</p>"
            "<ul><li><p>ISU_FlexTest</p></li><li><p>ISU_FlexTest_MoM</p></li></ul>"
        )

        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder))
            deployment, _, _, _ = _text(paths["deployment"])
            with zipfile.ZipFile(paths["deployment"]) as archive:
                media = [archive.read(name) for name in archive.namelist() if name.startswith("word/media/")]

        self.assertLess(
            deployment.find("Workday Accounts"),
            deployment.find("Create Integration System User"),
        )
        self.assertLess(
            deployment.find("Create Integration System User"),
            deployment.find("Set Up Domain Security Policy"),
        )
        self.assertIn("Implementer account", deployment)
        self.assertIn("ISU_FlexTest", deployment)
        self.assertIn("ISU_FlexTest_MoM", deployment)
        self.assertIn("ISSG_FlexTest", deployment)
        self.assertIn("Maintain Password Rules", deployment)
        self.assertIn("Do Not Allow UI Sessions", deployment)
        self.assertIn("Domain Security Policy Permissions", deployment)
        self.assertIn("Integration Reports", deployment)
        self.assertLess(deployment.find("Integration Reports"), deployment.find("View and Modify, Get and Put"))
        self.assertNotIn("Domain Security Policies Inheriting Permission", deployment)
        self.assertNotIn("Inherited policy", deployment)
        screenshots = Path(__file__).resolve().parents[2] / "Screenshots"
        self.assertIn((screenshots / "createISU.png").read_bytes(), media)
        self.assertIn((screenshots / "createSecurityGroup.png").read_bytes(), media)

        project.deployment.integration_security.enabled = False
        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder))
            deployment, _, _, _ = _text(paths["deployment"])
        self.assertNotIn("Create Integration System User", deployment)
        self.assertNotIn("Domain Security Policy Permissions", deployment)
        self.assertIn("Workday Accounts", deployment)
        self.assertIn("Implementer account", deployment)
        self.assertIn("ISU_FlexTest", deployment)

    def test_old_prerequisite_checklists_migrate_to_rich_text(self) -> None:
        raw = new_project("App", "Co").model_dump()
        raw["deployment"].pop("tenant_notes")
        raw["deployment"].pop("roles_notes")
        raw["deployment"]["tenant_components"] = [
            {"id": "1", "label": "Built on Workday", "checked": True, "locked": True},
            {"id": "2", "label": "Workday Prism Analytics", "checked": False, "locked": False},
        ]
        raw["deployment"]["roles"] = [
            {"id": "3", "label": "Workday Security Administrator", "checked": True, "locked": False},
            {"id": "4", "label": "Workday Prism Administrator", "checked": False, "locked": False},
        ]
        loaded = GuideProject.model_validate(raw)
        notes = loaded.deployment
        self.assertIn("Built on Workday", notes.tenant_notes)
        self.assertNotIn("Workday Prism Analytics", notes.tenant_notes)
        self.assertIn("Workday Security Administrator", notes.roles_notes)
        self.assertNotIn("Workday Prism Administrator", notes.roles_notes)
        saved = loaded.model_dump()["deployment"]
        self.assertNotIn("tenant_components", saved)
        self.assertNotIn("roles", saved)

    def test_old_install_notes_join_the_standard_steps(self) -> None:
        raw = new_project("FlexTest", "Northwind").model_dump()
        raw["deployment"].pop("installation")
        raw["deployment"]["install_notes"] = "<p>Bring the CLAR file.</p>"
        loaded = GuideProject.model_validate(raw)
        installation = loaded.deployment.installation
        self.assertIn("Application Installation", installation)
        self.assertIn("Click Configure next to FlexTest", installation)
        self.assertIn("Bring the CLAR file.", installation)
        self.assertEqual(installation.count("Additional installation notes"), 1)
        self.assertNotIn("install_notes", loaded.model_dump()["deployment"])

        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(loaded, {}, Path(folder), update_fields=False)
            deployment, _, _, _ = _text(paths["deployment"])
            with zipfile.ZipFile(paths["deployment"]) as archive:
                numbering = etree.fromstring(archive.read("word/numbering.xml"))
        self.assertEqual(deployment.count("Additional installation notes"), 1)
        self.assertEqual(deployment.count("Bring the CLAR file."), 1)
        self.assertIn("Manage: App Manager", deployment)
        self.assertIn("Northwind updates and deploys a new version", deployment)
        starts = [node.get(f"{{{W_NS}}}val") for node in numbering.findall(".//w:startOverride", NS)]
        self.assertIn("6", starts)

    def test_reference_panel_reads_a_matching_section(self) -> None:
        result = reference_section("ccm", "deployment", "About this Guide")
        self.assertEqual(result["matched_heading"], "About this Guide")
        self.assertTrue(result["blocks"])
        joined = " ".join(block["text"] for block in result["blocks"])
        self.assertIn("Audience", joined)

        missing = reference_section("flexflow", "deployment", "Instructions for Loading Data")
        self.assertIsNone(missing["matched_heading"])
        self.assertTrue(missing["headings"])

    def test_word_writes_the_table_of_contents(self) -> None:
        project = new_project("TocCheck", "Northwind")
        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder))
            for path in paths.values():
                with zipfile.ZipFile(path) as archive:
                    document = etree.fromstring(archive.read("word/document.xml"))
                text = "".join(node.text or "" for node in document.findall(".//w:t", NS))
                styles = {
                    (style.get(f"{{{W_NS}}}val") or "")
                    for style in document.findall(".//w:pStyle", NS)
                }
                instructions = " ".join(node.text or "" for node in document.findall(".//w:instrText", NS))
                self.assertNotIn("Update this field to refresh the table of contents.", text)
                self.assertIn("TOC1", styles)
                self.assertIn("About this Guide", text)
                self.assertIn("PAGEREF", instructions)


    def test_tenant_configuration_is_written_only_when_enabled(self) -> None:
        from app.models import TenantConfig, TenantConfigItem

        project = new_project("Variance Analysis", "Northwind")
        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder), update_fields=False)
            deployment, _, _, _ = _text(paths["deployment"])
        self.assertNotIn("Install Tenant Configuration", deployment)

        project.deployment.tenant_config = TenantConfig(
            enabled=True,
            source_filename="tenant.xlsx",
            items=[
                TenantConfigItem(
                    implementation_type="Custom Reports",
                    instances=["VARIANCE_ANALYSIS_MoM_CURRENT", "VARIANCE_ANALYSIS_QoQ"],
                )
            ],
        )
        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder), update_fields=False)
            deployment, _, _, _ = _text(paths["deployment"])
            self.assertIn("Install Tenant Configuration", deployment)
            self.assertIn("Open the Variance Analysis", deployment)
            self.assertIn("Navigate to App Manager.", deployment)
            self.assertIn("VARIANCE_ANALYSIS_MoM_CURRENT", deployment)
            self.assertLess(
                deployment.index("Once the application is downloaded"),
                deployment.index("Install Tenant Configuration"),
            )
            self.assertEqual(_ilvl(paths["deployment"], "Custom Reports"), "1")
            self.assertEqual(_ilvl(paths["deployment"], "VARIANCE_ANALYSIS_MoM_CURRENT"), "2")

    def test_contents_and_about_start_new_pages_and_steps_restart(self) -> None:
        project = new_project("FlexTest", "Northwind")
        security = project.deployment.integration_security
        security.enabled = True
        security.isu_names = ["ISU_FlexTest"]
        security.security_group_name = "ISSG_FlexTest"

        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder), update_fields=False)
            for path in paths.values():
                breaks, title_before_break = _contents_page_breaks(path)
                self.assertEqual(breaks, 1)
                self.assertTrue(title_before_break)
                self.assertTrue(_heading_starts_new_page(path, "About this Guide"))
            self.assertEqual(_list_start(paths["deployment"], "Search for the Task"), "1")

    def test_security_domains_are_optional_and_follow_the_matrix(self) -> None:
        raw = new_project("Variance Analysis Agent", "Trintech").model_dump()
        raw["deployment"]["setup_topics"].insert(
            0,
            {
                "id": "old-domains",
                "title": "Set Up Application Security Domains",
                "intro": "",
                "not_applicable": False,
                "not_applicable_note": "",
                "steps": [],
                "tables": [],
                "subsections": [],
            },
        )
        loaded = GuideProject.model_validate(raw)
        self.assertNotIn(
            "Set Up Application Security Domains",
            [topic.title for topic in loaded.deployment.setup_topics],
        )

        kept = new_project("Variance Analysis Agent", "Trintech").model_dump()
        kept["deployment"]["setup_topics"].insert(
            0,
            {
                "id": "kept-domains",
                "title": "Set Up Application Security Domains",
                "intro": "<p>Custom domain steps.</p>",
                "not_applicable": False,
                "not_applicable_note": "",
                "steps": [],
                "tables": [],
                "subsections": [],
            },
        )
        kept_project = GuideProject.model_validate(kept)
        self.assertEqual(kept_project.deployment.setup_topics[0].title, "Set Up Application Security Domains")
        self.assertIn("Custom domain steps.", kept_project.deployment.setup_topics[0].intro)

        project = new_project("Variance Analysis Agent", "Trintech")
        project.deployment.integration_security.enabled = True
        project.deployment.integration_security.isu_names = ["ISU_TrintechVarianceAnalysisAgent"]
        section = project.deployment.security_domains
        section.enabled = True
        section.personas = [
            SecurityPersona(
                id=uid(),
                name="Administrator",
                summary="Configures and maintains the Variance Analysis Agent.",
                can_label="Administrators can:",
                capabilities=["Maintain Trintech API configuration and credentials."],
            ),
            SecurityPersona(
                id=uid(),
                name="Employee / Analyst",
                summary="Uses the Variance Analysis Agent to perform variance analysis.",
                can_label="Employees and analysts can:",
                capabilities=["Access the Variance Analysis Agent."],
            ),
        ]
        section.domains = [
            SecurityDomain(
                id=uid(),
                name="MANAGE VARIANCE ANALYSIS",
                purpose="Allows the service account to launch Variance Analysis integrations.",
                security_group="ISSG_TrintechVarianceAnalysisAgent",
                access="View/Modify, Get/Put",
            ),
            SecurityDomain(
                id=uid(),
                name="VIEW VARIANCE ANALYSIS",
                purpose="Provides access to the Trintech Variance Analysis Agent task.",
                security_group="Employee / Analyst Security Group",
                access="View",
            ),
        ]

        with tempfile.TemporaryDirectory() as folder:
            paths = generate_guides(project, {}, Path(folder), update_fields=False)
            deployment, _, _, _ = _text(paths["deployment"])
            user, _, _, _ = _text(paths["user"])
            self.assertEqual(_list_start(paths["deployment"], "Employee / Analyst"), "1")

        self.assertIn("2 security domains are delivered with the application by default.", deployment)
        self.assertIn("directly from the App Manager > Configure.", deployment)
        self.assertIn("use the following Matrix to select appropriate permissions", deployment)
        self.assertIn("The Variance Analysis Agent supports 2 primary personas:", deployment)
        self.assertIn("Administrator can:", deployment)
        self.assertNotIn("Administrators can:", deployment)
        self.assertIn("Maintain Trintech API configuration and credentials.", deployment)
        self.assertIn("Employee / Analyst can:", deployment)
        self.assertNotIn("Employees and analysts can:", deployment)
        self.assertIn("Access the Variance Analysis Agent.", deployment)
        self.assertIn("Application Usage - Administrator", user)
        self.assertIn("Application Usage - Employee / Analyst", user)
        self.assertIn("MANAGE VARIANCE ANALYSIS", deployment)
        self.assertIn("ISSG_TrintechVarianceAnalysisAgent", deployment)
        self.assertIn("View/Modify, Get/Put", deployment)
        self.assertIn("VIEW VARIANCE ANALYSIS", deployment)
        self.assertLess(
            deployment.find("supports 2 primary personas"),
            deployment.find("Configures and maintains the Variance Analysis Agent."),
        )
        self.assertLess(
            deployment.find("Configures and maintains the Variance Analysis Agent."),
            deployment.find("MANAGE VARIANCE ANALYSIS"),
        )
        self.assertLess(
            deployment.find("Create Integration System User"),
            deployment.find("Set Up Application Security Domains"),
        )
        self.assertLess(
            deployment.find("Set Up Application Security Domains"),
            deployment.find("Set Up Domain Security Policy"),
        )

    def test_named_security_personas_sync_into_the_user_guide(self) -> None:
        project = new_project("Variance Analysis Agent", "Trintech")
        dumped = project.model_dump()
        dumped["deployment"]["security_domains"] = {
            "enabled": True,
            "personas": [
                {
                    "id": "sec-admin",
                    "name": "Administrator",
                    "summary": "",
                    "can_label": "Administrators can:",
                    "capabilities": ["Maintain configuration."],
                },
                {
                    "id": "sec-analyst",
                    "name": "Employee / Analyst",
                    "summary": "",
                    "can_label": "Employees and analysts can:",
                    "capabilities": ["Access the agent."],
                },
            ],
            "domains": [],
        }
        synced = GuideProject.model_validate(dumped)
        self.assertEqual(
            [persona.name for persona in synced.user_guide.personas],
            ["Admin", "User", "Administrator", "Employee / Analyst"],
        )
        added = synced.user_guide.personas[2]
        self.assertTrue(added.enabled)
        self.assertTrue(added.required)
        self.assertEqual(added.source_id, "sec-admin")
        self.assertEqual(synced.user_guide.personas[3].source_id, "sec-analyst")

        renamed_dump = synced.model_dump()
        renamed_dump["deployment"]["security_domains"]["personas"][0]["name"] = "Owner"
        renamed = GuideProject.model_validate(renamed_dump)
        self.assertEqual(renamed.user_guide.personas[2].name, "Owner")
        self.assertEqual(renamed.user_guide.personas[2].id, added.id)

        removed_dump = renamed.model_dump()
        removed_dump["deployment"]["security_domains"]["personas"] = removed_dump["deployment"]["security_domains"]["personas"][1:]
        removed = GuideProject.model_validate(removed_dump)
        self.assertNotIn("Owner", [persona.name for persona in removed.user_guide.personas])
        self.assertIn("Employee / Analyst", [persona.name for persona in removed.user_guide.personas])

        kept_dump = synced.model_dump()
        kept_dump["user_guide"]["personas"][3]["tasks"] = [
            {
                "id": "task-1",
                "title": "Run analysis",
                "intro": "",
                "not_applicable": False,
                "not_applicable_note": "",
                "steps": [],
                "tables": [],
                "subsections": [],
            }
        ]
        kept_dump["deployment"]["security_domains"]["personas"] = kept_dump["deployment"]["security_domains"]["personas"][:1]
        kept = GuideProject.model_validate(kept_dump)
        self.assertIn("Employee / Analyst", [persona.name for persona in kept.user_guide.personas])

        linked_dump = new_project("App", "Co").model_dump()
        linked_dump["deployment"]["security_domains"]["enabled"] = True
        linked_dump["deployment"]["security_domains"]["personas"] = [
            {
                "id": "sec-user",
                "name": "User",
                "summary": "",
                "can_label": "Users can:",
                "capabilities": ["Open the app."],
            }
        ]
        linked = GuideProject.model_validate(linked_dump)
        users = [persona for persona in linked.user_guide.personas if persona.name == "User"]
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0].source_id, "sec-user")
        self.assertTrue(users[0].required)

        quiet_dump = new_project("App", "Co").model_dump()
        quiet_dump["deployment"]["security_domains"]["personas"] = [
            {
                "id": "sec-admin",
                "name": "Administrator",
                "summary": "",
                "can_label": "",
                "capabilities": [],
            }
        ]
        quiet = GuideProject.model_validate(quiet_dump)
        self.assertEqual([persona.name for persona in quiet.user_guide.personas], ["Admin", "User"])


if __name__ == "__main__":
    unittest.main()
