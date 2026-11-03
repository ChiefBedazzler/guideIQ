"""Convert the editor's HTML (or legacy plain text) into native WordprocessingML."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, replace
from typing import Protocol

import lxml.html
from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
W = f"{{{W_NS}}}"
R = f"{{{R_NS}}}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

TAG_RE = re.compile(r"<\/?[a-zA-Z][^>]*>")
ALIGN_RE = re.compile(r"text-align\s*:\s*(left|center|right|justify)", re.IGNORECASE)
JC = {"left": "left", "center": "center", "right": "right", "justify": "both"}
SAFE_LINK = re.compile(r"^(https?:|mailto:)", re.IGNORECASE)
HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 3, "h5": 3, "h6": 3}
LIST_TAGS = {"ul", "ol"}
BLOCK_TAGS = {"p", "div", "table", *HEADINGS, *LIST_TAGS}
LIST_INDENT = 720
MAX_ILVL = 8
TABLE_WIDTH = 9360
HEADER_FILL = "CFE2F3"


class Numbering(Protocol):
    bullet_id: str

    def new_decimal_list(self, start: int = 1) -> str: ...


class RichContext(Protocol):
    numbering: Numbering

    def hyperlink(self, url: str) -> str: ...


@dataclass(frozen=True)
class Marks:
    bold: bool = False
    italic: bool = False
    underline: bool = False
    link: bool = False


def is_html(value: str) -> bool:
    return bool(value and TAG_RE.search(value))


def is_blank(value: str | None) -> bool:
    if not value:
        return True
    if re.search(r"<table[\s>]", value, re.IGNORECASE):
        return False
    return not html.unescape(TAG_RE.sub("", value)).replace("\xa0", " ").strip()


def blocks(ctx: RichContext, value: str | None, base_level: int = 1, list_depth: int = 0) -> list[etree._Element]:
    """Body elements for one rich field. Editor heading levels nest below base_level."""
    if is_blank(value):
        return []
    assert value is not None
    if not is_html(value):
        return [_plain_paragraph(line.strip()) for line in value.splitlines() if line.strip()]
    root = lxml.html.fragment_fromstring(value, create_parent="div")
    out: list[etree._Element] = []
    _container(ctx, root, base_level, list_depth, out)
    while out and _is_empty_paragraph(out[0]):
        out.pop(0)
    while out and _is_empty_paragraph(out[-1]):
        out.pop()
    return out


def labeled(ctx: RichContext, label: str, value: str | None) -> list[etree._Element]:
    """Bold label at the start of the first paragraph, like "Audience: ..."."""
    nodes = blocks(ctx, value)
    if nodes and _is_plain_body_paragraph(nodes[0]):
        first = nodes[0]
        run = _run(label, Marks(bold=True))
        props = first.find(f"{W}pPr")
        if props is not None:
            props.addnext(run)
        else:
            first.insert(0, run)
        return nodes
    paragraph = _paragraph("Normal")
    paragraph.append(_run(label, Marks(bold=True)))
    return [paragraph, *nodes]


def numbered_step(ctx: RichContext, num_id: str, value: str | None, base_level: int = 1) -> list[etree._Element]:
    """First paragraph carries the step number; the rest sit indented beneath it."""
    nodes = blocks(ctx, value, base_level=base_level, list_depth=1)
    if nodes and _is_plain_body_paragraph(nodes[0]):
        first, rest = nodes[0], nodes[1:]
    else:
        first, rest = _paragraph("Normal"), nodes
    _set_numbering(first, num_id, 0)
    for node in rest:
        if node.tag == f"{W}p" and _is_plain_body_paragraph(node):
            _set_indent(node, LIST_INDENT)
    return [first, *rest]


def ensure_hyperlink_style(styles: etree._Element) -> None:
    for style in styles.findall(f"{W}style"):
        if style.get(f"{W}styleId") == "Hyperlink":
            return
    style = etree.SubElement(styles, f"{W}style")
    style.set(f"{W}type", "character")
    style.set(f"{W}styleId", "Hyperlink")
    name = etree.SubElement(style, f"{W}name")
    name.set(f"{W}val", "Hyperlink")
    priority = etree.SubElement(style, f"{W}uiPriority")
    priority.set(f"{W}val", "99")
    etree.SubElement(style, f"{W}unhideWhenUsed")
    props = etree.SubElement(style, f"{W}rPr")
    color = etree.SubElement(props, f"{W}color")
    color.set(f"{W}val", "0563C1")
    underline = etree.SubElement(props, f"{W}u")
    underline.set(f"{W}val", "single")


def _tag(node: etree._Element) -> str:
    return node.tag.lower() if isinstance(node.tag, str) else ""


def _container(ctx: RichContext, node: etree._Element, base_level: int, list_depth: int, out: list[etree._Element]) -> None:
    pending: etree._Element | None = None

    def pending_paragraph() -> etree._Element:
        nonlocal pending
        if pending is None:
            pending = _paragraph("Normal")
            out.append(pending)
        return pending

    if node.text and node.text.strip():
        _add_text(pending_paragraph(), node.text, Marks())
    for child in node:
        tag = _tag(child)
        if tag in BLOCK_TAGS:
            pending = None
            _block(ctx, child, base_level, list_depth, out)
        elif tag:
            _inline(ctx, child, Marks(), pending_paragraph())
        if child.tail and child.tail.strip():
            _add_text(pending_paragraph(), child.tail, Marks())


def _block(ctx: RichContext, node: etree._Element, base_level: int, list_depth: int, out: list[etree._Element]) -> None:
    tag = _tag(node)
    if tag == "table":
        out.append(_html_table(ctx, node, base_level))
        return
    if tag in LIST_TAGS:
        _list(ctx, node, tag == "ol", list_depth, None, base_level, out)
        return
    if tag in HEADINGS:
        level = min(base_level + HEADINGS[tag], 6)
        paragraph = _paragraph(f"Heading{level}")
    else:
        if any(_tag(child) in BLOCK_TAGS for child in node):
            _container(ctx, node, base_level, list_depth, out)
            return
        paragraph = _paragraph("Normal")
    _apply_alignment(paragraph, node)
    _inline_children(ctx, node, Marks(), paragraph)
    out.append(paragraph)


def _list_start(node: etree._Element) -> int:
    raw = node.get("start")
    if not raw:
        return 1
    try:
        start = int(raw)
    except (TypeError, ValueError):
        return 1
    return start if start > 1 else 1


def _list(
    ctx: RichContext,
    node: etree._Element,
    ordered: bool,
    depth: int,
    num_id: str | None,
    base_level: int,
    out: list[etree._Element],
) -> None:
    if num_id is None:
        num_id = ctx.numbering.new_decimal_list(_list_start(node)) if ordered else ctx.numbering.bullet_id
    level = min(depth, MAX_ILVL)
    for item in node:
        if _tag(item) != "li":
            continue
        numbered: etree._Element | None = None

        def current() -> etree._Element:
            nonlocal numbered
            if numbered is None:
                numbered = _paragraph("Normal")
                _set_numbering(numbered, num_id, level)
                out.append(numbered)
            return numbered

        if item.text and item.text.strip():
            _add_text(current(), item.text, Marks())
        for child in item:
            tag = _tag(child)
            if tag in LIST_TAGS:
                if numbered is None:
                    current()
                child_ordered = tag == "ol"
                nested_id = num_id if child_ordered == ordered else None
                _list(ctx, child, child_ordered, depth + 1, nested_id, base_level, out)
            elif tag == "table":
                if numbered is None:
                    current()
                out.append(_html_table(ctx, child, base_level))
            elif tag in {"p", "div"} or tag in HEADINGS:
                if numbered is None:
                    paragraph = current()
                    _apply_alignment(paragraph, child)
                    _inline_children(ctx, child, Marks(), paragraph)
                else:
                    paragraph = _paragraph("Normal")
                    _set_indent(paragraph, LIST_INDENT * (level + 1))
                    _apply_alignment(paragraph, child)
                    _inline_children(ctx, child, Marks(), paragraph)
                    out.append(paragraph)
            elif tag:
                _inline(ctx, child, Marks(), current())
            if child.tail and child.tail.strip():
                _add_text(current(), child.tail, Marks())
        if numbered is None:
            current()


def _inline_children(ctx: RichContext, node: etree._Element, marks: Marks, target: etree._Element) -> None:
    if node.text:
        _add_text(target, node.text, marks)
    for child in node:
        _inline(ctx, child, marks, target)
        if child.tail:
            _add_text(target, child.tail, marks)


def _inline(ctx: RichContext, node: etree._Element, marks: Marks, target: etree._Element) -> None:
    tag = _tag(node)
    if tag == "br":
        run = etree.SubElement(target, f"{W}r")
        _run_props(run, marks)
        etree.SubElement(run, f"{W}br")
        return
    if tag in {"strong", "b"}:
        marks = replace(marks, bold=True)
    elif tag in {"em", "i"}:
        marks = replace(marks, italic=True)
    elif tag == "u":
        marks = replace(marks, underline=True)
    elif tag == "a":
        href = (node.get("href") or "").strip()
        if SAFE_LINK.match(href) and not marks.link:
            link = etree.SubElement(target, f"{W}hyperlink")
            link.set(f"{R}id", ctx.hyperlink(href))
            link.set(f"{W}history", "1")
            _inline_children(ctx, node, replace(marks, link=True), link)
            return
    _inline_children(ctx, node, marks, target)


def _add_text(target: etree._Element, text: str, marks: Marks) -> None:
    text = re.sub(r"[ \t\r\n]+", " ", text)
    if not text:
        return
    target.append(_run(text, marks))


def _run(text: str, marks: Marks) -> etree._Element:
    run = etree.Element(f"{W}r")
    _run_props(run, marks)
    text_el = etree.SubElement(run, f"{W}t")
    text_el.set(XML_SPACE, "preserve")
    text_el.text = text.replace("\xa0", " ")
    return run


def _run_props(run: etree._Element, marks: Marks) -> None:
    if not (marks.bold or marks.italic or marks.underline or marks.link):
        return
    props = etree.SubElement(run, f"{W}rPr")
    if marks.link:
        style = etree.SubElement(props, f"{W}rStyle")
        style.set(f"{W}val", "Hyperlink")
    if marks.bold:
        etree.SubElement(props, f"{W}b")
    if marks.italic:
        etree.SubElement(props, f"{W}i")
    if marks.underline and not marks.link:
        underline = etree.SubElement(props, f"{W}u")
        underline.set(f"{W}val", "single")


def _paragraph(style: str) -> etree._Element:
    paragraph = etree.Element(f"{W}p")
    props = etree.SubElement(paragraph, f"{W}pPr")
    style_el = etree.SubElement(props, f"{W}pStyle")
    style_el.set(f"{W}val", style)
    return paragraph


def _plain_paragraph(text: str) -> etree._Element:
    paragraph = _paragraph("Normal")
    paragraph.append(_run(text, Marks()))
    return paragraph


def _props(paragraph: etree._Element) -> etree._Element:
    props = paragraph.find(f"{W}pPr")
    if props is None:
        props = etree.Element(f"{W}pPr")
        paragraph.insert(0, props)
    return props


def _set_numbering(paragraph: etree._Element, num_id: str, ilvl: int) -> None:
    props = _props(paragraph)
    existing = props.find(f"{W}numPr")
    if existing is not None:
        props.remove(existing)
    num = etree.Element(f"{W}numPr")
    level = etree.SubElement(num, f"{W}ilvl")
    level.set(f"{W}val", str(ilvl))
    ref = etree.SubElement(num, f"{W}numId")
    ref.set(f"{W}val", num_id)
    style = props.find(f"{W}pStyle")
    if style is not None:
        style.addnext(num)
    else:
        props.insert(0, num)


def _set_indent(paragraph: etree._Element, left: int) -> None:
    props = _props(paragraph)
    indent = props.find(f"{W}ind")
    if indent is None:
        indent = etree.Element(f"{W}ind")
        jc = props.find(f"{W}jc")
        if jc is not None:
            jc.addprevious(indent)
        else:
            props.append(indent)
    indent.set(f"{W}left", str(left))


def _html_table(ctx: RichContext, node: etree._Element, base_level: int) -> etree._Element:
    rows = _table_rows(node)
    columns = max((_row_span(row) for row in rows), default=1)
    width = max(TABLE_WIDTH // columns, 800)
    table = etree.Element(f"{W}tbl")
    props = etree.SubElement(table, f"{W}tblPr")
    table_width = etree.SubElement(props, f"{W}tblW")
    table_width.set(f"{W}w", str(width * columns))
    table_width.set(f"{W}type", "dxa")
    borders = etree.SubElement(props, f"{W}tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = etree.SubElement(borders, f"{W}{edge}")
        border.set(f"{W}val", "single")
        border.set(f"{W}sz", "4")
        border.set(f"{W}space", "0")
        border.set(f"{W}color", "000000")
    grid = etree.SubElement(table, f"{W}tblGrid")
    for _ in range(columns):
        column = etree.SubElement(grid, f"{W}gridCol")
        column.set(f"{W}w", str(width))
    for row in rows:
        table.append(_html_row(ctx, row, width, base_level))
    return table


def _table_rows(node: etree._Element) -> list[etree._Element]:
    rows: list[etree._Element] = []
    for child in node:
        tag = _tag(child)
        if tag == "tr":
            rows.append(child)
        elif tag in {"thead", "tbody", "tfoot"}:
            rows.extend(row for row in child if _tag(row) == "tr")
    return rows


def _row_span(row: etree._Element) -> int:
    total = 0
    for cell in row:
        if _tag(cell) in {"td", "th"}:
            total += _cell_span(cell)
    return total or 1


def _cell_span(cell: etree._Element) -> int:
    raw = cell.get("colspan")
    if not raw:
        return 1
    try:
        span = int(raw)
    except ValueError:
        return 1
    return span if span > 0 else 1


def _html_row(ctx: RichContext, row: etree._Element, width: int, base_level: int) -> etree._Element:
    cells = [cell for cell in row if _tag(cell) in {"td", "th"}]
    header = bool(cells) and all(_tag(cell) == "th" for cell in cells)
    word_row = etree.Element(f"{W}tr")
    if header:
        props = etree.SubElement(word_row, f"{W}trPr")
        etree.SubElement(props, f"{W}tblHeader")
    for cell in cells:
        word_row.append(_html_cell(ctx, cell, width, base_level))
    return word_row


def _html_cell(ctx: RichContext, cell: etree._Element, width: int, base_level: int) -> etree._Element:
    span = _cell_span(cell)
    word_cell = etree.Element(f"{W}tc")
    props = etree.SubElement(word_cell, f"{W}tcPr")
    cell_width = etree.SubElement(props, f"{W}tcW")
    cell_width.set(f"{W}w", str(width * span))
    cell_width.set(f"{W}type", "dxa")
    if span > 1:
        grid_span = etree.SubElement(props, f"{W}gridSpan")
        grid_span.set(f"{W}val", str(span))
    if _tag(cell) == "th":
        shading = etree.SubElement(props, f"{W}shd")
        shading.set(f"{W}val", "clear")
        shading.set(f"{W}color", "auto")
        shading.set(f"{W}fill", HEADER_FILL)
    content: list[etree._Element] = []
    _container(ctx, cell, base_level, 0, content)
    if not content:
        content = [_paragraph("Normal")]
    for node in content:
        if _tag(cell) == "th":
            _ensure_bold(node)
        word_cell.append(node)
    return word_cell


def _ensure_bold(node: etree._Element) -> None:
    for run in node.iter(f"{W}r"):
        props = run.find(f"{W}rPr")
        if props is None:
            props = etree.Element(f"{W}rPr")
            run.insert(0, props)
        if props.find(f"{W}b") is None:
            etree.SubElement(props, f"{W}b")


def _apply_alignment(paragraph: etree._Element, node: etree._Element) -> None:
    match = ALIGN_RE.search(node.get("style") or "")
    if not match:
        return
    value = JC[match.group(1).lower()]
    if value == "left":
        return
    jc = etree.SubElement(_props(paragraph), f"{W}jc")
    jc.set(f"{W}val", value)


def _is_heading(paragraph: etree._Element) -> bool:
    style = paragraph.find(f"{W}pPr/{W}pStyle")
    return style is not None and (style.get(f"{W}val") or "").startswith("Heading")


def _is_plain_body_paragraph(node: etree._Element) -> bool:
    if node.tag != f"{W}p" or _is_heading(node):
        return False
    props = node.find(f"{W}pPr")
    return props is None or (props.find(f"{W}numPr") is None and props.find(f"{W}ind") is None)


def _is_empty_paragraph(node: etree._Element) -> bool:
    if node.tag != f"{W}p":
        return False
    if node.find(f".//{W}br") is not None or node.find(f".//{W}drawing") is not None:
        return False
    if node.find(f"{W}pPr/{W}numPr") is not None:
        return False
    return not "".join(text.text or "" for text in node.iter(f"{W}t")).strip()
