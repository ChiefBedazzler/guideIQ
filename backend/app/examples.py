"""Read matching sections from the reference guides for the example panel."""

from __future__ import annotations

import re
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}
W = f"{{{W_NS}}}"

REFERENCES = [
    {
        "id": "ccm",
        "name": "Change Control Manager",
        "deployment": ROOT / "DeploymentGuideReference" / "BoW Deployment Guide - Change Control Manager.docx",
        "user": ROOT / "UserguideReference" / "BoW User Guide - Change Control Manager.docx",
    },
    {
        "id": "flexflow",
        "name": "FlexFlow",
        "deployment": ROOT / "DeploymentGuideReference" / "BoW Deployment Guide - FlexFlow - V1 (1).docx",
        "user": ROOT / "UserguideReference" / "BoW User Guide - FlexFlow V1 (1).docx",
    },
    {
        "id": "t2200",
        "name": "T2200 Express",
        "deployment": ROOT / "DeploymentGuideReference" / "BoW Deployment Guide T2200 Express - V1.3.docx",
        "user": ROOT / "UserguideReference" / "BoW User Guide - T2200 Express.docx",
    },
]

EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")
MARKER_RE = re.compile(r"\[(req|opt)\]", re.IGNORECASE)
EXAMPLE_RE = re.compile(r"^example:\s*", re.IGNORECASE)


def list_references() -> list[dict[str, str]]:
    return [{"id": item["id"], "name": item["name"]} for item in REFERENCES]


def reference_section(reference_id: str, guide: str, heading: str) -> dict:
    ref = next((item for item in REFERENCES if item["id"] == reference_id), None)
    if ref is None:
        raise KeyError(reference_id)
    if guide not in {"deployment", "user"}:
        raise ValueError("guide must be deployment or user")
    path: Path = ref[guide]
    blocks = _read_blocks(path)
    match = _match_heading(blocks, heading)
    if match is None:
        return {
            "reference_id": ref["id"],
            "reference_name": ref["name"],
            "guide": guide,
            "matched_heading": None,
            "headings": [block["text"] for block in blocks if block["level"] > 0][:40],
            "blocks": [],
        }
    index, _ = match
    level = blocks[index]["level"]
    selected = [blocks[index]]
    for block in blocks[index + 1 :]:
        if block["level"] and block["level"] <= level:
            break
        selected.append(block)
        if len(selected) >= 80:
            break
    return {
        "reference_id": ref["id"],
        "reference_name": ref["name"],
        "guide": guide,
        "matched_heading": blocks[index]["text"],
        "headings": [],
        "blocks": selected,
    }


def _read_blocks(path: Path) -> list[dict]:
    if not path.exists():
        return []
    import zipfile

    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
    body = document.find("w:body", NS)
    blocks = []
    if body is None:
        return blocks
    for child in body:
        if child.tag != f"{W}p":
            if child.tag == f"{W}tbl":
                blocks.append({"level": 0, "text": "[Table]"})
            continue
        text = "".join(node.text or "" for node in child.findall(".//w:t", NS)).strip()
        style = child.find("w:pPr/w:pStyle", NS)
        style_id = style.get(f"{W}val") if style is not None else ""
        level = _heading_level(style_id or "")
        has_image = child.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}blip") is not None
        if has_image and not text:
            text = "[Screenshot]"
        elif has_image:
            text = f"{text} [Screenshot]"
        if not text:
            continue
        if level == 1 and text.lower() == "table of contents":
            continue
        blocks.append({"level": level, "text": text})
    return blocks


def _heading_level(style_id: str) -> int:
    if style_id.startswith("Heading") and style_id[-1].isdigit():
        return int(style_id[-1])
    return 0


def _norm(value: str) -> str:
    text = EMOJI_RE.sub("", value).replace("–", "-").replace("—", "-")
    text = MARKER_RE.sub("", text)
    text = EXAMPLE_RE.sub("", text.strip())
    return re.sub(r"\s+", " ", text).strip().lower()


def _squash(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", _norm(value))


def _match_heading(blocks: list[dict], query: str) -> tuple[int, dict] | None:
    target = _norm(query)
    squashed = _squash(query)
    headings = [(index, block) for index, block in enumerate(blocks) if block["level"] > 0 and block["text"].strip()]
    for index, block in headings:
        if _norm(block["text"]) == target:
            return index, block
    for index, block in headings:
        if _squash(block["text"]) == squashed:
            return index, block
    for index, block in headings:
        name = _squash(block["text"])
        if squashed and (squashed in name or name in squashed) and len(name) > 8:
            return index, block
    return None
