"""Fill the Workday guide templates. Cover, styles, headers, and numbering stay."""

from __future__ import annotations

import json
import re
import secrets
import struct
import subprocess
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from app import rich_text
from app.issg import consolidate_permissions
from app.models import (
    AppendixTopic,
    FaqItem,
    GuideProject,
    GuideTable,
    IntegrationSecurity,
    Procedure,
    Step,
    VersionRow,
    sync_user_guide_personas,
)

ROOT = Path(__file__).resolve().parents[2]
CREATE_ISU_IMAGE = "default-create-isu"
CREATE_ISSG_IMAGE = "default-create-issg"
TEMPLATES = {
    "deployment": ROOT / "WorkdayTemplates" / "BoW Deployment Guide Template v1.1.docx",
    "user": ROOT / "WorkdayTemplates" / "BoW User Guide Template.docx",
}

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

NS = {"w": W_NS}
W = f"{{{W_NS}}}"
R = f"{{{R_NS}}}"
WP = f"{{{WP_NS}}}"
A = f"{{{A_NS}}}"
PIC = f"{{{PIC_NS}}}"
REL = f"{{{REL_NS}}}"
CT = f"{{{CT_NS}}}"

EMU_PER_INCH = 914400
MAX_WIDTH = int(6.3 * EMU_PER_INCH)
MAX_HEIGHT = int(7.5 * EMU_PER_INCH)
LOGO_WIDTH = int(1.6 * EMU_PER_INCH)
LOGO_HEIGHT = int(0.6 * EMU_PER_INCH)
PARTNER_LOGO = "<< Partner logo here >>"

CONTENT_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "gif": "image/gif",
}


def generate_guides(
    project: GuideProject,
    images: dict[str, bytes],
    output_dir: Path,
    *,
    update_fields: bool = True,
) -> dict[str, Path]:
    sync_user_guide_personas(project)
    output_dir.mkdir(parents=True, exist_ok=True)
    deployment_path = output_dir / _guide_filename(project, "deployment")
    user_path = output_dir / _guide_filename(project, "user")
    _build_document(
        template=TEMPLATES["deployment"],
        output=deployment_path,
        project=project,
        images=images,
        kind="deployment",
    )
    _build_document(
        template=TEMPLATES["user"],
        output=user_path,
        project=project,
        images=images,
        kind="user",
    )
    if update_fields:
        _update_word_fields([deployment_path, user_path])
    return {"deployment": deployment_path, "user": user_path}


def _update_word_fields(paths: list[Path]) -> None:
    """Open each file in Word and save the calculated table of contents."""
    paths_json = json.dumps([str(path.resolve()) for path in paths])
    script = f"""
$ErrorActionPreference = 'Stop'
$word = $null
try {{
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $paths = ConvertFrom-Json @'
{paths_json}
'@
  foreach ($path in @($paths)) {{
    $doc = $word.Documents.Open($path, $false, $false, $false)
    $doc.Repaginate()
    if ($doc.TablesOfContents.Count -eq 0) {{
      throw "Word did not find a table of contents in $path"
    }}
    foreach ($toc in @($doc.TablesOfContents)) {{
      [void]$toc.Update()
    }}
    $doc.Save()
    $doc.Close(0)
  }}
}} finally {{
  if ($null -ne $word) {{
    $word.Quit()
  }}
}}
"""
    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Word did not finish updating the table of contents.") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "Word could not update the files.").strip()
        raise RuntimeError(detail)


def _with_default_screenshots(images: dict[str, bytes]) -> dict[str, bytes]:
    merged = dict(images)
    folder = ROOT / "Screenshots"
    for image_id, filename in (
        (CREATE_ISU_IMAGE, "createISU.png"),
        (CREATE_ISSG_IMAGE, "createSecurityGroup.png"),
    ):
        path = folder / filename
        if path.is_file():
            merged[image_id] = path.read_bytes()
    return merged


def _safe_name(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]', "", name).strip()
    return cleaned or "Application"


def _guide_filename(project: GuideProject, kind: str) -> str:
    label = "Deployment" if kind == "deployment" else "User"
    company = project.company_name.strip()
    prefix = f"{_safe_name(company)} - " if company else ""
    return f"{prefix}BoW {label} Guide - {_safe_name(project.app_name)}.docx"


def _build_document(
    *,
    template: Path,
    output: Path,
    project: GuideProject,
    images: dict[str, bytes],
    kind: str,
) -> None:
    if not template.exists():
        raise FileNotFoundError(f"Template not found: {template}")

    with zipfile.ZipFile(template) as zin:
        files = {info.filename: zin.read(info.filename) for info in zin.infolist()}

    document = etree.fromstring(files["word/document.xml"])
    numbering = etree.fromstring(files["word/numbering.xml"])
    settings = etree.fromstring(files["word/settings.xml"])
    rels = etree.fromstring(files["word/_rels/document.xml.rels"])
    content_types = etree.fromstring(files["[Content_Types].xml"])
    styles = etree.fromstring(files["word/styles.xml"])

    body = document.find("w:body", NS)
    if body is None:
        raise ValueError("Template is missing a document body")

    images = _with_default_screenshots(images)
    _remove_partner_block(body)
    _ensure_toc_starts_new_page(body)
    _replace_cover(body, project.app_name, project.company_name)
    _remove_body_sections(body)

    ctx = BuildContext(
        images=images,
        numbering=Numbering(numbering),
        rels=rels,
        content_types=content_types,
        styles=styles,
    )
    if kind == "deployment":
        nodes = _deployment_nodes(project, ctx)
    else:
        nodes = _user_nodes(project, ctx)

    sect = body.find("w:sectPr", NS)
    if sect is None:
        raise ValueError("Template is missing section properties")
    for node in nodes:
        sect.addprevious(node)

    _clean_content_controls(body)
    _enable_update_fields(settings)
    _apply_header_logo(files, project, ctx)

    files["word/document.xml"] = _xml_bytes(document)
    files["word/numbering.xml"] = _xml_bytes(numbering)
    files["word/settings.xml"] = _xml_bytes(settings)
    files["word/styles.xml"] = _xml_bytes(styles)
    files["word/_rels/document.xml.rels"] = _xml_bytes(rels)
    files["[Content_Types].xml"] = _xml_bytes(content_types)
    for name, data in ctx.media:
        files[name] = data

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)


def _xml_bytes(element: etree._Element) -> bytes:
    return etree.tostring(element, xml_declaration=True, encoding="UTF-8", standalone=True)


def _para_text(paragraph: etree._Element) -> str:
    return "".join(text.text or "" for text in paragraph.findall(".//w:t", NS)).strip()


def _style_of(paragraph: etree._Element) -> str:
    style = paragraph.find("w:pPr/w:pStyle", NS)
    if style is None:
        return ""
    return style.get(f"{W}val") or ""


def _replace_cover(body: etree._Element, app_name: str, company_name: str) -> None:
    placeholder = "<< BoW App Name Here >>"
    for paragraph in body.findall("w:p", NS):
        joined = "".join(text.text or "" for text in paragraph.findall(".//w:t", NS))
        if placeholder not in joined:
            continue
        _set_paragraph_text(paragraph, joined.replace(placeholder, app_name))
    company = company_name.strip()
    if not company:
        return
    for paragraph in body.findall("w:p", NS):
        if _style_of(paragraph) != "Title":
            continue
        _set_paragraph_text(paragraph, company)
        return


def _set_paragraph_text(paragraph: etree._Element, text: str) -> None:
    for child in list(paragraph):
        if child.tag == f"{W}r":
            paragraph.remove(child)
    _add_run(paragraph, text)


def _apply_header_logo(files: dict[str, bytes], project: GuideProject, ctx: BuildContext) -> None:
    name = "word/header1.xml"
    if name not in files:
        return
    header = etree.fromstring(files[name])
    rels_name = "word/_rels/header1.xml.rels"
    header_rels = etree.fromstring(files[rels_name]) if rels_name in files else etree.Element(f"{REL}Relationships")
    logo_added = False
    targets = [
        paragraph
        for paragraph in header.findall(".//w:p", NS)
        if PARTNER_LOGO in "".join(text.text or "" for text in paragraph.findall(".//w:t", NS))
    ]
    for paragraph in targets:
        run = ctx.header_logo_run(project.logo_id, header_rels) if project.logo_id else None
        if run is None:
            parent = paragraph.getparent()
            if parent is not None:
                parent.remove(paragraph)
            continue
        for child in list(paragraph):
            if child.tag == f"{W}r":
                paragraph.remove(child)
        paragraph.append(run)
        logo_added = True
    files[name] = _xml_bytes(header)
    if logo_added:
        files[rels_name] = _xml_bytes(header_rels)


def _remove_partner_block(body: etree._Element) -> None:
    children = list(body)
    start = None
    end = None
    for index, child in enumerate(children):
        if child.tag != f"{W}p":
            continue
        text = _para_text(child)
        if start is None and text.startswith("PLEASE REMOVE"):
            start = index
        elif start is not None and text == "Table of Contents":
            end = index
            break
    if start is None or end is None:
        return
    page_breaks = [child for child in children[start:end] if _is_page_break_paragraph(child)]
    keep = page_breaks[-1] if page_breaks else None
    for child in children[start:end]:
        if child is keep:
            continue
        body.remove(child)


def _break_before_is_on(paragraph: etree._Element) -> bool:
    marker = paragraph.find("w:pPr/w:pageBreakBefore", NS)
    if marker is None:
        return False
    value = (marker.get(f"{W}val") or "true").lower()
    return value not in {"0", "false", "off"}


def _is_page_break_paragraph(paragraph: etree._Element | None) -> bool:
    if paragraph is None or paragraph.tag != f"{W}p" or _para_text(paragraph):
        return False
    if _break_before_is_on(paragraph):
        return True
    return any(br.get(f"{W}type") == "page" for br in paragraph.findall("w:r/w:br", NS))


def _ensure_toc_starts_new_page(body: etree._Element) -> None:
    """The contents follow the cover. One break, so the cover does not gain a blank page."""
    for child in body:
        if child.tag != f"{W}p" or _para_text(child) != "Table of Contents":
            continue
        if _is_page_break_paragraph(child.getprevious()):
            return
        _set_page_break_before(child)
        return


def _set_page_break_before(paragraph: etree._Element) -> None:
    props = paragraph.find(f"{W}pPr")
    if props is None:
        props = etree.Element(f"{W}pPr")
        paragraph.insert(0, props)
    marker = props.find(f"{W}pageBreakBefore")
    if marker is None:
        marker = etree.Element(f"{W}pageBreakBefore")
        style = props.find(f"{W}pStyle")
        if style is not None:
            style.addnext(marker)
        else:
            props.insert(0, marker)
    marker.set(f"{W}val", "true")


def _remove_body_sections(body: etree._Element) -> None:
    children = list(body)
    start = None
    for index, child in enumerate(children):
        if child.tag == f"{W}sdt":
            start = index + 1
            break
    if start is None:
        for index, child in enumerate(children):
            if child.tag == f"{W}p" and _style_of(child) == "Heading1":
                start = index
                break
    if start is None:
        return
    for child in children[start:]:
        if child.tag == f"{W}sectPr":
            break
        body.remove(child)


def _clean_content_controls(body: etree._Element) -> None:
    """Replace the cached table of contents so removed sections and placeholders do not linger."""
    for control in body.findall("w:sdt", NS):
        content = control.find("w:sdtContent", NS)
        if content is None:
            continue
        for child in list(content):
            content.remove(child)
        content.append(_toc_field())


def _toc_field() -> etree._Element:
    paragraph = etree.Element(f"{W}p")

    def field_char(kind: str) -> None:
        run = etree.SubElement(paragraph, f"{W}r")
        char = etree.SubElement(run, f"{W}fldChar")
        char.set(f"{W}fldCharType", kind)
        if kind == "begin":
            char.set(f"{W}dirty", "true")

    field_char("begin")
    run = etree.SubElement(paragraph, f"{W}r")
    instruction = etree.SubElement(run, f"{W}instrText")
    instruction.set(XML_SPACE, "preserve")
    instruction.text = ' TOC \\o "1-3" \\h \\z \\u '
    field_char("separate")
    hint = etree.SubElement(paragraph, f"{W}r")
    hint_text = etree.SubElement(hint, f"{W}t")
    hint_text.text = "Update this field to refresh the table of contents."
    field_char("end")
    return paragraph


def _enable_update_fields(settings: etree._Element) -> None:
    existing = settings.find("w:updateFields", NS)
    if existing is None:
        existing = etree.Element(f"{W}updateFields")
        zoom = settings.find("w:zoom", NS)
        if zoom is not None:
            zoom.addnext(existing)
        else:
            settings.insert(0, existing)
    existing.set(f"{W}val", "true")


class Numbering:
    def __init__(self, root: etree._Element) -> None:
        self.root = root
        self.bullet_id = self._find_num("bullet")
        decimal_abstract = self._find_abstract("decimal")
        if decimal_abstract is None:
            decimal_abstract = self._add_decimal_abstract()
        self.decimal_abstract = decimal_abstract
        if self.bullet_id is None:
            abstract = self._add_bullet_abstract()
            self.bullet_id = self._add_num(abstract)

    def new_decimal_list(self, start: int = 1) -> str:
        num_id = self._add_num(self.decimal_abstract)
        num = self._num(num_id)
        if num is not None:
            override = etree.SubElement(num, f"{W}lvlOverride")
            override.set(f"{W}ilvl", "0")
            start_override = etree.SubElement(override, f"{W}startOverride")
            start_override.set(f"{W}val", str(start))
        return num_id

    def _find_abstract(self, fmt: str) -> str | None:
        for abstract in self.root.findall("w:abstractNum", NS):
            if self._level_format(abstract) == fmt:
                return abstract.get(f"{W}abstractNumId")
        return None

    def _find_num(self, fmt: str) -> str | None:
        for num in self.root.findall("w:num", NS):
            abstract_id = self._abstract_id(num)
            abstract = self._abstract(abstract_id)
            if abstract is not None and self._level_format(abstract) == fmt:
                return num.get(f"{W}numId")
        return None

    def _abstract(self, abstract_id: str | None) -> etree._Element | None:
        if not abstract_id:
            return None
        for abstract in self.root.findall("w:abstractNum", NS):
            if abstract.get(f"{W}abstractNumId") == abstract_id:
                return abstract
        return None

    def _num(self, num_id: str) -> etree._Element | None:
        for num in self.root.findall("w:num", NS):
            if num.get(f"{W}numId") == num_id:
                return num
        return None

    def _abstract_id(self, num: etree._Element) -> str | None:
        ref = num.find("w:abstractNumId", NS)
        if ref is None:
            return None
        return ref.get(f"{W}val")

    def _level_format(self, abstract: etree._Element) -> str:
        for level in abstract.findall("w:lvl", NS):
            if level.get(f"{W}ilvl") == "0":
                fmt = level.find("w:numFmt", NS)
                return fmt.get(f"{W}val") if fmt is not None else ""
        return ""

    def _next_abstract_id(self) -> str:
        ids = [int(node.get(f"{W}abstractNumId") or 0) for node in self.root.findall("w:abstractNum", NS)]
        return str(max(ids, default=0) + 1)

    def _next_num_id(self) -> str:
        ids = [int(node.get(f"{W}numId") or 0) for node in self.root.findall("w:num", NS)]
        return str(max(ids, default=0) + 1)

    def _add_num(self, abstract_id: str) -> str:
        num_id = self._next_num_id()
        num = etree.SubElement(self.root, f"{W}num")
        num.set(f"{W}numId", num_id)
        ref = etree.SubElement(num, f"{W}abstractNumId")
        ref.set(f"{W}val", abstract_id)
        return num_id

    def _add_decimal_abstract(self) -> str:
        cycle = [("decimal", "%{n}."), ("lowerLetter", "%{n}."), ("lowerRoman", "%{n}.")]
        return self._add_abstract([cycle[index % 3] for index in range(9)])

    def _add_bullet_abstract(self) -> str:
        cycle = [("bullet", "•"), ("bullet", "o"), ("bullet", "▪")]
        return self._add_abstract([cycle[index % 3] for index in range(9)])

    def _add_abstract(self, levels: list[tuple[str, str]]) -> str:
        abstract_id = self._next_abstract_id()
        abstract = etree.Element(f"{W}abstractNum")
        abstract.set(f"{W}abstractNumId", abstract_id)
        nsid = etree.SubElement(abstract, f"{W}nsid")
        nsid.set(f"{W}val", secrets.token_hex(4).upper())
        multi = etree.SubElement(abstract, f"{W}multiLevelType")
        multi.set(f"{W}val", "hybridMultilevel")
        for index, (fmt, lvl_text) in enumerate(levels):
            level = etree.SubElement(abstract, f"{W}lvl")
            level.set(f"{W}ilvl", str(index))
            start = etree.SubElement(level, f"{W}start")
            start.set(f"{W}val", "1")
            num_fmt = etree.SubElement(level, f"{W}numFmt")
            num_fmt.set(f"{W}val", fmt)
            text = etree.SubElement(level, f"{W}lvlText")
            text.set(f"{W}val", lvl_text.replace("{n}", str(index + 1)))
            justify = etree.SubElement(level, f"{W}lvlJc")
            justify.set(f"{W}val", "left")
            props = etree.SubElement(level, f"{W}pPr")
            indent = etree.SubElement(props, f"{W}ind")
            indent.set(f"{W}left", str(720 * (index + 1)))
            indent.set(f"{W}hanging", "360")
        first_num = self.root.find("w:num", NS)
        if first_num is not None:
            first_num.addprevious(abstract)
        else:
            self.root.append(abstract)
        return abstract_id


@dataclass
class BuildContext:
    images: dict[str, bytes]
    numbering: Numbering
    rels: etree._Element
    content_types: etree._Element
    styles: etree._Element
    media: list[tuple[str, bytes]] = field(default_factory=list)
    next_image: int = 1
    next_docpr: int = 1
    next_link: int = 1

    def hyperlink(self, url: str) -> str:
        rich_text.ensure_hyperlink_style(self.styles)
        relation_id = f"rIdLink{self.next_link}"
        self.next_link += 1
        rel = etree.SubElement(self.rels, f"{REL}Relationship")
        rel.set("Id", relation_id)
        rel.set("Type", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink")
        rel.set("Target", url)
        rel.set("TargetMode", "External")
        return relation_id

    def image_paragraph(self, image_id: str | None) -> etree._Element | None:
        if not image_id or image_id not in self.images:
            return None
        data = self.images[image_id]
        ext = _image_ext(data)
        width, height = _image_pixels(data)
        cx, cy = _fit_emu(width, height)
        filename = f"image{self.next_image}.{ext}"
        self.next_image += 1
        relation_id = f"rIdImg{self.next_image}"
        self.media.append((f"word/media/{filename}", data))
        self._add_relationship(self.rels, relation_id, f"media/{filename}")
        self._ensure_content_type(ext)
        doc_id = self.next_docpr
        self.next_docpr += 1
        return _image_paragraph(relation_id, cx, cy, doc_id, filename)

    def header_logo_run(self, image_id: str | None, header_rels: etree._Element) -> etree._Element | None:
        if not image_id or image_id not in self.images:
            return None
        data = self.images[image_id]
        ext = _image_ext(data)
        width, height = _image_pixels(data)
        cx, cy = _logo_emu(width, height)
        filename = f"image{self.next_image}.{ext}"
        self.next_image += 1
        relation_id = f"rIdImg{self.next_image}"
        self.media.append((f"word/media/{filename}", data))
        self._add_relationship(header_rels, relation_id, f"media/{filename}")
        self._ensure_content_type(ext)
        doc_id = self.next_docpr
        self.next_docpr += 1
        paragraph = _image_paragraph(relation_id, cx, cy, doc_id, filename)
        return paragraph.find(f"{W}r")

    def _add_relationship(self, root: etree._Element, relation_id: str, target: str) -> None:
        rel = etree.SubElement(root, f"{REL}Relationship")
        rel.set("Id", relation_id)
        rel.set("Type", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image")
        rel.set("Target", target)

    def _ensure_content_type(self, ext: str) -> None:
        for default in self.content_types.findall(f"{CT}Default"):
            if (default.get("Extension") or "").lower() == ext:
                return
        default = etree.SubElement(self.content_types, f"{CT}Default")
        default.set("Extension", ext)
        default.set("ContentType", CONTENT_TYPES[ext])


def _tenant_config_nodes(ctx: BuildContext, project: GuideProject) -> list[etree._Element]:
    config = project.deployment.tenant_config
    items = [
        item
        for item in config.items
        if item.implementation_type.strip() or any(name.strip() for name in item.instances)
    ]
    if not config.enabled or not items:
        return []
    app = project.app_name.strip() or "the application"
    bullet = ctx.numbering.bullet_id
    steps = ctx.numbering.new_decimal_list()
    nodes: list[etree._Element] = [_heading(2, "Install Tenant Configuration")]
    nodes.append(_numbered(steps, f"Open the {app}"))
    nodes.append(_bullet(bullet, "Navigate to App Manager.", "1"))
    nodes.append(_bullet(bullet, f"Locate the {app}", "1"))
    nodes.append(_bullet(bullet, "Click Configure.", "1"))
    nodes.append(_numbered(steps, "Under Tenant Configuration, click on the Action, Install"))
    nodes.append(_numbered(steps, "Click Launch Object Transporter in Customer Central"))
    nodes.append(_numbered(steps, "Click Install."))
    nodes.append(_numbered(steps, "You have successfully imported the following Tenant Config"))
    for item in items:
        implementation_type = item.implementation_type.strip()
        instances = [name.strip() for name in item.instances if name.strip()]
        if implementation_type:
            nodes.append(_bullet(bullet, implementation_type, "1"))
            nodes.extend(_bullet(bullet, name, "2") for name in instances)
        else:
            nodes.extend(_bullet(bullet, name, "1") for name in instances)
    return nodes


def _integration_nodes(ctx: BuildContext, security: IntegrationSecurity) -> list[etree._Element]:
    names = _unique_names(security.isu_names)
    if not security.enabled or not names:
        return []
    group = security.security_group_name.strip()
    bullet = ctx.numbering.bullet_id
    nodes: list[etree._Element] = [_heading(2, "Create Integration System User")]
    nodes.extend(rich_text.blocks(ctx, security.intro, base_level=2))
    nodes.append(_heading(3, "Steps to Create the ISU"))
    create_user = ctx.numbering.new_decimal_list()
    nodes.append(_numbered(create_user, "Search for the Task"))
    nodes.append(_bullet(
        bullet,
        "In the Workday search bar, type: Create Integration System User, Select and run the task.",
        "1",
    ))
    nodes.append(_numbered(create_user, "Enter User Details"))
    nodes.append(_bullet(bullet, "Username:", "1"))
    nodes.extend(_bullet(bullet, name, "2") for name in names)
    nodes.append(_bullet(bullet, "Password: Enter a secure password following your org's policy", "1"))
    nodes.append(_bullet(bullet, "Session Timeout Minutes: Leave as 0", "1"))
    nodes.append(_bullet(bullet, "Prevents session timeouts that could interrupt integrations", "2"))
    nodes.append(_bullet(bullet, "Do Not Allow UI Sessions: Check this box", "1"))
    nodes.append(_bullet(bullet, "Blocks UI access (optional, but recommended)", "2"))
    image = ctx.image_paragraph(CREATE_ISU_IMAGE)
    if image is not None:
        nodes.append(image)
    nodes.append(_numbered(create_user, "Click OK, then Done"))

    nodes.append(_heading(3, "Prevent ISU Password from Expiring"))
    nodes.append(_paragraph("To avoid integration failures due to password expiration:"))
    expire = ctx.numbering.new_decimal_list()
    nodes.append(_numbered(expire, "Search for and open the Maintain Password Rules task."))
    nodes.append(_numbered(
        expire,
        'In the field "System Users Exempt from Password Expiration", add:',
    ))
    nodes.extend(_bullet(bullet, name, "1") for name in names)
    nodes.append(_numbered(expire, "Click OK, then Done."))

    nodes.append(_heading(2, "Create Integration System Security Group (Unconstrained)"))
    nodes.append(_paragraph(
        "An Integration System Security Group (Unconstrained) is needed in order to give "
        f"{_name_phrase(names)} domain access for the app."
    ))
    nodes.append(_heading(3, "Steps to Create and Configure the Security Group"))
    create_group = ctx.numbering.new_decimal_list()
    nodes.append(_numbered(create_group, "Launch the Task"))
    nodes.append(_bullet(bullet, 'In the Workday search bar, type "Create Security Group".', "1"))
    nodes.append(_bullet(bullet, "Click on the Task from the search results.", "1"))
    nodes.append(_numbered(create_group, "Create security group"))
    nodes.append(_bullet(
        bullet,
        "Type of Tenanted Security Group: Integration System Security Group (Unconstrained)",
        "1",
    ))
    nodes.append(_bullet(bullet, f"Name: {group or 'the security group'} (Click Ok)", "1"))
    image = ctx.image_paragraph(CREATE_ISSG_IMAGE)
    if image is not None:
        nodes.append(image)
    nodes.append(_numbered(create_group, "Assign ISU to security group"))
    nodes.append(_bullet(bullet, "Add the following into the Integration System Users field (Click Ok):", "1"))
    nodes.extend(_bullet(bullet, name, "2") for name in names)

    columns, rows = _permission_table(security.permissions)
    if rows:
        nodes.append(_heading(2, "Domain Security Policy Permissions"))
        nodes.extend(_table_nodes(GuideTable(id=security.permissions.id, columns=columns, rows=rows)))
    return nodes


def _unique_names(names: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for name in names:
        cleaned = name.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            unique.append(cleaned)
    return unique


def _name_phrase(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return f"{', '.join(names[:-1])}, and {names[-1]}"


def _permission_table(table: GuideTable) -> tuple[list[str], list[list[str]]]:
    return consolidate_permissions(table.columns, table.rows)


def _security_domain_nodes(ctx: BuildContext, project: GuideProject) -> list[etree._Element]:
    section = project.deployment.security_domains
    domains = [domain for domain in section.domains if domain.name.strip()]
    if not section.enabled or not domains:
        return []
    personas = [persona for persona in section.personas if persona.name.strip()]
    app = project.app_name.strip() or "the application"
    domain_phrase = "1 security domain is" if len(domains) == 1 else f"{len(domains)} security domains are"
    nodes: list[etree._Element] = [_heading(2, "Set Up Application Security Domains")]
    nodes.append(_paragraph(
        f"{domain_phrase} delivered with the application by default. Before you can assign "
        "security groups to these domains, they must first be created. This can be done "
        "directly from the App Manager > Configure."
    ))
    nodes.append(_paragraph(
        "Click on each Security domain and use the following Matrix to select appropriate permissions"
    ))
    if personas:
        persona_phrase = "1 primary persona" if len(personas) == 1 else f"{len(personas)} primary personas"
        nodes.append(_heading(3, "Personas"))
        nodes.append(_paragraph(f"The {app} supports {persona_phrase}:"))
        numbers = ctx.numbering.new_decimal_list()
        bullet = ctx.numbering.bullet_id
        for persona in personas:
            name = persona.name.strip()
            nodes.append(_numbered(numbers, name))
            for node in rich_text.blocks(ctx, persona.summary, base_level=3):
                if node.tag == f"{W}p" and node.find("w:pPr/w:numPr", NS) is None:
                    _indent_left(node)
                nodes.append(node)
            capabilities = [line.strip() for line in persona.capabilities if line.strip()]
            if capabilities:
                nodes.append(_indented_paragraph(f"{name} can:", bold=True))
                nodes.extend(_bullet(bullet, line, "1") for line in capabilities)
    nodes.append(_heading(3, "Security Domains"))
    nodes.append(_table(
        ["Security Domain", "Purpose", "Assigned Security Group", "Access"],
        [[domain.name, domain.purpose, domain.security_group, domain.access] for domain in domains],
    ))
    return nodes


def _deployment_nodes(project: GuideProject, ctx: BuildContext) -> list[etree._Element]:
    guide = project.deployment
    nodes: list[etree._Element] = []
    nodes.append(_heading(1, "About this Guide", page_break=True))
    nodes.extend(rich_text.labeled(ctx, "Audience: ", guide.audience))
    nodes.extend(rich_text.labeled(ctx, "Purpose: ", guide.purpose))
    nodes.extend(_bullets(ctx, ["User Guide", *[doc for doc in project.related_docs if doc.strip()]]))

    nodes.append(_heading(1, "Prerequisites for this Application"))
    nodes.append(_heading(2, "Workday Tenant"))
    nodes.extend(rich_text.blocks(ctx, guide.tenant_notes, base_level=2))
    if guide.accounts_enabled:
        nodes.append(_heading(2, "Workday Accounts"))
        nodes.extend(rich_text.blocks(ctx, guide.accounts, base_level=2))
    nodes.append(_heading(2, "Roles and Skills"))
    nodes.extend(rich_text.blocks(ctx, guide.roles_notes, base_level=2))

    nodes.append(_heading(1, "Installation Package Content"))
    nodes.append(_paragraph("The installation package includes the following:"))
    nodes.extend(_bullets(ctx, [item.label for item in guide.package_items if item.checked and item.label.strip()]))

    nodes.extend(rich_text.blocks(ctx, guide.installation, base_level=0))

    nodes.append(_heading(1, "Application Set Up"))
    nodes.extend(rich_text.blocks(ctx, guide.setup_intro, base_level=1))
    nodes.extend(_tenant_config_nodes(ctx, project))
    nodes.extend(_integration_nodes(ctx, guide.integration_security))
    nodes.extend(_security_domain_nodes(ctx, project))
    for topic in guide.setup_topics:
        nodes.extend(_procedure_nodes(ctx, topic, level=2))

    if guide.wd_config_enabled:
        nodes.append(_heading(1, "Workday Configuration Installation"))
        nodes.extend(rich_text.blocks(ctx, guide.wd_config_intro, base_level=1))
        for topic in guide.wd_config_topics:
            nodes.extend(_procedure_nodes(ctx, topic, level=2))

    if guide.data_load_enabled:
        nodes.append(_heading(1, "Instructions for Loading Data"))
        nodes.extend(_procedure_body(ctx, guide.data_load, include_title_level=2))

    nodes.extend(_faq_nodes(ctx, guide.faqs, guide.faqs_not_applicable, guide.faqs_not_applicable_note))
    nodes.extend(_version_nodes(project.versions))
    nodes.extend(_support_nodes(ctx, project))
    if guide.appendix_enabled:
        nodes.extend(_appendix_nodes(ctx, guide.appendix))
    return nodes


def _user_nodes(project: GuideProject, ctx: BuildContext) -> list[etree._Element]:
    guide = project.user_guide
    nodes: list[etree._Element] = []
    nodes.append(_heading(1, "About this Guide", page_break=True))
    nodes.extend(rich_text.labeled(ctx, "Audience: ", guide.audience))
    nodes.extend(rich_text.labeled(ctx, "Purpose: ", guide.purpose))
    nodes.extend(_bullets(ctx, ["Deployment Guide", *[doc for doc in project.related_docs if doc.strip()]]))
    nodes.extend(rich_text.blocks(ctx, guide.assumption, base_level=1))

    for persona in guide.personas:
        if not persona.enabled:
            continue
        nodes.append(_heading(1, f"Application Usage - {persona.name.strip() or 'Persona'}"))
        for task in persona.tasks:
            nodes.extend(_procedure_nodes(ctx, task, level=2))

    nodes.extend(_faq_nodes(ctx, guide.faqs, guide.faqs_not_applicable, guide.faqs_not_applicable_note))
    nodes.extend(_version_nodes(project.versions))
    nodes.extend(_support_nodes(ctx, project))
    if guide.appendix_enabled:
        nodes.extend(_appendix_nodes(ctx, guide.appendix))
    return nodes


def _procedure_nodes(ctx: BuildContext, procedure: Procedure, level: int) -> list[etree._Element]:
    title = procedure.title.strip()
    if not title and not _procedure_has_body(procedure):
        return []
    nodes = [_heading(level, title or "Untitled")]
    nodes.extend(_procedure_body(ctx, procedure, include_title_level=None, level=level))
    return nodes


def _procedure_body(
    ctx: BuildContext,
    procedure: Procedure,
    include_title_level: int | None,
    level: int = 1,
) -> list[etree._Element]:
    nodes: list[etree._Element] = []
    if include_title_level and procedure.title.strip():
        nodes.append(_heading(include_title_level, procedure.title.strip()))
        level = include_title_level
    if procedure.not_applicable:
        note = rich_text.blocks(ctx, procedure.not_applicable_note, base_level=level)
        nodes.extend(note or [_paragraph("Not applicable for this application.")])
        return nodes
    nodes.extend(rich_text.blocks(ctx, procedure.intro, base_level=level))
    nodes.extend(_steps(ctx, procedure.steps, base_level=level))
    for table in procedure.tables:
        nodes.extend(_table_nodes(table))
    for subsection in procedure.subsections:
        nodes.extend(_procedure_nodes(ctx, subsection, level=3))
    return nodes


def _procedure_has_body(procedure: Procedure) -> bool:
    return bool(
        not rich_text.is_blank(procedure.intro)
        or procedure.steps
        or procedure.tables
        or procedure.subsections
        or procedure.not_applicable
    )


def _steps(ctx: BuildContext, steps: list[Step], base_level: int = 1) -> list[etree._Element]:
    visible = [step for step in steps if not rich_text.is_blank(step.text) or step.image_id]
    if not visible:
        return []
    num_id = ctx.numbering.new_decimal_list()
    nodes: list[etree._Element] = []
    for step in visible:
        if not rich_text.is_blank(step.text):
            nodes.extend(rich_text.numbered_step(ctx, num_id, step.text, base_level=base_level))
        image = ctx.image_paragraph(step.image_id)
        if image is not None:
            nodes.append(image)
        if step.caption.strip():
            nodes.append(_paragraph(step.caption.strip(), italic=True))
    return nodes


def _faq_nodes(ctx: BuildContext, faqs: list[FaqItem], not_applicable: bool, note: str) -> list[etree._Element]:
    nodes = [_heading(1, "FAQs")]
    if not_applicable:
        nodes.extend(rich_text.blocks(ctx, note, base_level=1) or [_paragraph("No application-specific FAQs.")])
        return nodes
    written = [faq for faq in faqs if faq.question.strip() or not rich_text.is_blank(faq.answer)]
    if not written:
        nodes.append(_paragraph("No application-specific FAQs."))
        return nodes
    for faq in written:
        nodes.append(_heading(2, faq.question.strip() or "Question"))
        nodes.extend(rich_text.blocks(ctx, faq.answer, base_level=2) or [_paragraph("")])
    return nodes


def _version_nodes(versions: list[VersionRow]) -> list[etree._Element]:
    rows = [row for row in versions if any([row.version.strip(), row.date.strip(), row.reason.strip(), row.by.strip()])]
    table_rows = [[row.version, row.date, row.reason, row.by] for row in rows] or [["", "", "", ""]]
    return [
        _heading(1, "Version Control"),
        _table(
            ["Version Number", "Date", "Reason/Comments/Approvals", "By"],
            table_rows,
        ),
    ]


def _support_nodes(ctx: BuildContext, project: GuideProject) -> list[etree._Element]:
    lines = [line for line in (project.support_name, project.support_email) if line.strip()]
    nodes = [_heading(1, "Application Support")]
    nodes.extend(_paragraph(line.strip()) for line in lines)
    nodes.extend(rich_text.blocks(ctx, project.support_notes, base_level=1))
    if len(nodes) == 1:
        nodes.append(_paragraph("Support contact has not been provided."))
    return nodes


def _appendix_nodes(ctx: BuildContext, topics: list[AppendixTopic]) -> list[etree._Element]:
    nodes = [_heading(1, "Appendix")]
    if not topics:
        nodes.append(_paragraph(""))
        return nodes
    for topic in topics:
        level = 1
        if topic.title.strip():
            nodes.append(_heading(2, topic.title.strip()))
            level = 2
        nodes.extend(rich_text.blocks(ctx, topic.body, base_level=level))
        nodes.extend(_steps(ctx, topic.steps, base_level=level))
        for table in topic.tables:
            nodes.extend(_table_nodes(table))
    return nodes


def _bullets(ctx: BuildContext, labels: list[str]) -> list[etree._Element]:
    return [_bullet(ctx.numbering.bullet_id, label) for label in labels if label.strip()]


def _table_nodes(table: GuideTable) -> list[etree._Element]:
    columns = [column.strip() or "Column" for column in table.columns] or ["Column"]
    rows = [list(row) + [""] * (len(columns) - len(row)) for row in table.rows]
    rows = [row[: len(columns)] for row in rows] or [[""] * len(columns)]
    nodes: list[etree._Element] = []
    if table.title.strip():
        nodes.append(_paragraph(table.title.strip(), bold=True))
    nodes.append(_table(columns, rows))
    return nodes


def _heading(level: int, text: str, *, page_break: bool = False) -> etree._Element:
    paragraph = _styled_paragraph(f"Heading{level}", text)
    if page_break:
        _set_page_break_before(paragraph)
    return paragraph


def _paragraph(text: str, *, bold: bool = False, italic: bool = False) -> etree._Element:
    return _styled_paragraph("Normal", text, bold=bold, italic=italic)


def _indent_left(paragraph: etree._Element, left: str = "720") -> None:
    props = paragraph.find(f"{W}pPr")
    if props is None:
        props = etree.Element(f"{W}pPr")
        paragraph.insert(0, props)
    indent = props.find(f"{W}ind")
    if indent is None:
        indent = etree.SubElement(props, f"{W}ind")
    indent.set(f"{W}left", left)


def _indented_paragraph(text: str, *, bold: bool = False) -> etree._Element:
    paragraph = _paragraph(text, bold=bold)
    _indent_left(paragraph)
    return paragraph


def _bullet(num_id: str, text: str, ilvl: str = "0") -> etree._Element:
    return _list_paragraph(num_id, text, ilvl)


def _numbered(num_id: str, text: str, ilvl: str = "0") -> etree._Element:
    return _list_paragraph(num_id, text, ilvl)


def _list_paragraph(num_id: str, text: str, ilvl: str = "0") -> etree._Element:
    paragraph = etree.Element(f"{W}p")
    props = etree.SubElement(paragraph, f"{W}pPr")
    style = etree.SubElement(props, f"{W}pStyle")
    style.set(f"{W}val", "Normal")
    num = etree.SubElement(props, f"{W}numPr")
    level = etree.SubElement(num, f"{W}ilvl")
    level.set(f"{W}val", ilvl)
    num_ref = etree.SubElement(num, f"{W}numId")
    num_ref.set(f"{W}val", num_id)
    _add_run(paragraph, text)
    return paragraph


def _styled_paragraph(style: str, text: str, *, bold: bool = False, italic: bool = False) -> etree._Element:
    paragraph = etree.Element(f"{W}p")
    props = etree.SubElement(paragraph, f"{W}pPr")
    style_el = etree.SubElement(props, f"{W}pStyle")
    style_el.set(f"{W}val", style)
    if text:
        _add_run(paragraph, text, bold=bold, italic=italic)
    return paragraph


def _add_run(paragraph: etree._Element, text: str, *, bold: bool = False, italic: bool = False, preserve: bool = False) -> None:
    run = etree.SubElement(paragraph, f"{W}r")
    if bold or italic:
        props = etree.SubElement(run, f"{W}rPr")
        if bold:
            etree.SubElement(props, f"{W}b")
        if italic:
            etree.SubElement(props, f"{W}i")
    text_el = etree.SubElement(run, f"{W}t")
    if preserve or text.startswith(" ") or text.endswith(" "):
        text_el.set(XML_SPACE, "preserve")
    text_el.text = text


def _table(columns: list[str], rows: list[list[str]]) -> etree._Element:
    total = 9360
    width = max(total // max(len(columns), 1), 800)
    table = etree.Element(f"{W}tbl")
    props = etree.SubElement(table, f"{W}tblPr")
    table_width = etree.SubElement(props, f"{W}tblW")
    table_width.set(f"{W}w", str(width * len(columns)))
    table_width.set(f"{W}type", "dxa")
    borders = etree.SubElement(props, f"{W}tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = etree.SubElement(borders, f"{W}{edge}")
        border.set(f"{W}val", "single")
        border.set(f"{W}sz", "4")
        border.set(f"{W}space", "0")
        border.set(f"{W}color", "000000")
    grid = etree.SubElement(table, f"{W}tblGrid")
    for _ in columns:
        column = etree.SubElement(grid, f"{W}gridCol")
        column.set(f"{W}w", str(width))
    table.append(_table_row(columns, width, header=True))
    for row in rows:
        padded = list(row) + [""] * (len(columns) - len(row))
        table.append(_table_row(padded[: len(columns)], width, header=False))
    return table


def _table_row(values: list[str], width: int, *, header: bool) -> etree._Element:
    row = etree.Element(f"{W}tr")
    for value in values:
        cell = etree.SubElement(row, f"{W}tc")
        props = etree.SubElement(cell, f"{W}tcPr")
        cell_width = etree.SubElement(props, f"{W}tcW")
        cell_width.set(f"{W}w", str(width))
        cell_width.set(f"{W}type", "dxa")
        if header:
            shading = etree.SubElement(props, f"{W}shd")
            shading.set(f"{W}val", "clear")
            shading.set(f"{W}color", "auto")
            shading.set(f"{W}fill", "CFE2F3")
        cell.append(_paragraph(value, bold=header))
    return row


def _image_paragraph(relation_id: str, cx: int, cy: int, doc_id: int, name: str) -> etree._Element:
    paragraph = etree.Element(f"{W}p")
    run = etree.SubElement(paragraph, f"{W}r")
    drawing = etree.SubElement(run, f"{W}drawing")
    inline = etree.SubElement(drawing, f"{WP}inline")
    for attr in ("distT", "distB", "distL", "distR"):
        inline.set(attr, "0")
    extent = etree.SubElement(inline, f"{WP}extent")
    extent.set("cx", str(cx))
    extent.set("cy", str(cy))
    effect = etree.SubElement(inline, f"{WP}effectExtent")
    for attr in ("l", "t", "r", "b"):
        effect.set(attr, "0")
    doc_pr = etree.SubElement(inline, f"{WP}docPr")
    doc_pr.set("id", str(doc_id))
    doc_pr.set("name", name)
    frame = etree.SubElement(inline, f"{WP}cNvGraphicFramePr")
    locks = etree.SubElement(frame, f"{A}graphicFrameLocks")
    locks.set("noChangeAspect", "1")
    graphic = etree.SubElement(inline, f"{A}graphic")
    data = etree.SubElement(graphic, f"{A}graphicData")
    data.set("uri", PIC_NS)
    pic = etree.SubElement(data, f"{PIC}pic")
    nv = etree.SubElement(pic, f"{PIC}nvPicPr")
    nv_pr = etree.SubElement(nv, f"{PIC}cNvPr")
    nv_pr.set("id", "0")
    nv_pr.set("name", name)
    etree.SubElement(nv, f"{PIC}cNvPicPr")
    blip_fill = etree.SubElement(pic, f"{PIC}blipFill")
    blip = etree.SubElement(blip_fill, f"{A}blip")
    blip.set(f"{R}embed", relation_id)
    stretch = etree.SubElement(blip_fill, f"{A}stretch")
    etree.SubElement(stretch, f"{A}fillRect")
    shape = etree.SubElement(pic, f"{PIC}spPr")
    xfrm = etree.SubElement(shape, f"{A}xfrm")
    off = etree.SubElement(xfrm, f"{A}off")
    off.set("x", "0")
    off.set("y", "0")
    ext = etree.SubElement(xfrm, f"{A}ext")
    ext.set("cx", str(cx))
    ext.set("cy", str(cy))
    geom = etree.SubElement(shape, f"{A}prstGeom")
    geom.set("prst", "rect")
    etree.SubElement(geom, f"{A}avLst")
    return paragraph


def _image_ext(data: bytes) -> str:
    if data.startswith(b"\x89PNG"):
        return "png"
    if data.startswith(b"\xff\xd8"):
        return "jpeg"
    if data.startswith(b"GIF"):
        return "gif"
    return "png"


def _image_pixels(data: bytes) -> tuple[int, int]:
    if data.startswith(b"\x89PNG") and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data.startswith(b"GIF") and len(data) >= 10:
        return struct.unpack("<HH", data[6:10])
    if data.startswith(b"\xff\xd8"):
        size = _jpeg_size(data)
        if size:
            return size
    return 800, 600


def _jpeg_size(data: bytes) -> tuple[int, int] | None:
    index = 2
    while index + 8 < len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        index += 2
        if marker in {0xD8, 0xD9}:
            continue
        if index + 2 > len(data):
            return None
        length = struct.unpack(">H", data[index : index + 2])[0]
        if marker in {0xC0, 0xC1, 0xC2} and index + 7 < len(data):
            height, width = struct.unpack(">HH", data[index + 3 : index + 7])
            return width, height
        index += length
    return None


def _fit_emu(width_px: int, height_px: int) -> tuple[int, int]:
    cx = max(int(width_px * EMU_PER_INCH / 96), 1)
    cy = max(int(height_px * EMU_PER_INCH / 96), 1)
    scale = min(MAX_WIDTH / cx, MAX_HEIGHT / cy, 1)
    return int(cx * scale), int(cy * scale)


def _logo_emu(width_px: int, height_px: int) -> tuple[int, int]:
    if width_px < 1 or height_px < 1:
        return LOGO_WIDTH, LOGO_HEIGHT
    cx = LOGO_WIDTH
    cy = max(int(cx * height_px / width_px), 1)
    if cy > LOGO_HEIGHT:
        cy = LOGO_HEIGHT
        cx = max(int(cy * width_px / height_px), 1)
    return cx, cy
