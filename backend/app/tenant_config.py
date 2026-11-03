"""Read a tenant configuration export."""

from __future__ import annotations

import re
from dataclasses import dataclass
from io import BytesIO

from openpyxl import load_workbook


@dataclass(frozen=True)
class ParsedTenantConfigItem:
    implementation_type: str
    instances: list[str]


def parse_tenant_config(data: bytes) -> list[ParsedTenantConfigItem]:
    try:
        workbook = load_workbook(BytesIO(data), data_only=False)
    except Exception as exc:
        raise ValueError("That file is not an Excel .xlsx tenant configuration sheet") from exc
    if not workbook.worksheets:
        raise ValueError("That workbook has no sheets")
    last_error = (
        "This sheet does not look like a tenant configuration export. "
        "It needs Implementation Type and Instances columns."
    )
    for sheet in workbook.worksheets:
        try:
            return _parse_rows(_sheet_rows(sheet))
        except ValueError as exc:
            last_error = str(exc)
    raise ValueError(last_error)


def _sheet_rows(sheet) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in sheet.iter_rows(values_only=True):
        rows.append([_cell(value) for value in row])
    return rows


def _parse_rows(rows: list[list[str]]) -> list[ParsedTenantConfigItem]:
    header_index = None
    type_index = 0
    instance_index = 0
    for index, row in enumerate(rows):
        labels = {_norm(cell): position for position, cell in enumerate(row) if cell}
        if "implementation type" in labels and "instances" in labels:
            header_index = index
            type_index = labels["implementation type"]
            instance_index = labels["instances"]
            break
    if header_index is None:
        raise ValueError(
            "This sheet does not look like a tenant configuration export. "
            "It needs Implementation Type and Instances columns."
        )
    items: list[ParsedTenantConfigItem] = []
    for row in rows[header_index + 1 :]:
        if not any(cell.strip() for cell in row):
            break
        implementation_type = row[type_index].strip() if type_index < len(row) else ""
        raw_instances = row[instance_index] if instance_index < len(row) else ""
        instances = [line.strip() for line in raw_instances.splitlines() if line.strip()]
        if not implementation_type and not instances:
            continue
        items.append(ParsedTenantConfigItem(implementation_type, instances))
    return items


def _cell(value: object) -> str:
    if value is None:
        return ""
    return str(value).replace("\r\n", "\n").replace("\r", "\n").strip()


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()
