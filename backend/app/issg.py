"""Read a Workday View Integration System Security Group export."""

from __future__ import annotations

import re
from dataclasses import dataclass
from io import BytesIO

from openpyxl import load_workbook

PERMISSION_COLUMNS = [
    "Operation",
    "Domain Security Policy",
    "Domain Security Policies Inheriting Permission",
    "Functional Areas",
]
CONSOLIDATED_COLUMNS = ["Domain Security Policy", "Operation"]


@dataclass(frozen=True)
class ParsedSecurityGroup:
    security_group_name: str
    isu_names: list[str]
    columns: list[str]
    rows: list[list[str]]


def parse_issg(data: bytes) -> ParsedSecurityGroup:
    try:
        workbook = load_workbook(BytesIO(data), data_only=False)
    except Exception as exc:
        raise ValueError("That file is not an Excel .xlsx security group sheet") from exc
    if not workbook.worksheets:
        raise ValueError("That workbook has no sheets")
    last_error = "This sheet does not look like a View Integration System Security Group export. It needs a Domain Security Policy Permissions table."
    for sheet in workbook.worksheets:
        try:
            return _parse_sheet(_sheet_rows(sheet))
        except ValueError as exc:
            last_error = str(exc)
    raise ValueError(last_error)


def _sheet_rows(sheet) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in sheet.iter_rows(values_only=True):
        cells = [_cell(value) for value in row]
        while cells and not cells[-1]:
            cells.pop()
        rows.append(cells)
    return rows


def _parse_sheet(rows: list[list[str]]) -> ParsedSecurityGroup:
    header_index = next((index for index, row in enumerate(rows) if _is_permission_header(row)), None)
    if header_index is None:
        raise ValueError(
            "This sheet does not look like a View Integration System Security Group export. "
            "It needs a Domain Security Policy Permissions table."
        )
    group_name = ""
    isu_names: list[str] = []
    for row in rows[:header_index]:
        label = _norm(row[0]) if row else ""
        value = row[1] if len(row) > 1 else ""
        if label == "name" and value:
            group_name = value
        elif label == "integration system users" and value:
            isu_names = _unique([line.strip() for line in value.splitlines() if line.strip()])
    if not group_name:
        group_name = _title_name(rows[:header_index])
    columns = [cell for cell in rows[header_index] if cell] or list(PERMISSION_COLUMNS)
    width = len(columns)
    permissions: list[list[str]] = []
    for row in rows[header_index + 1 :]:
        padded = row[:width] + [""] * max(width - len(row), 0)
        if not any(padded):
            break
        permissions.append(padded)
    consolidated_columns, consolidated_rows = consolidate_permissions(columns, permissions)
    return ParsedSecurityGroup(
        security_group_name=group_name,
        isu_names=isu_names,
        columns=consolidated_columns,
        rows=consolidated_rows,
    )


def consolidate_permissions(columns: list[str], rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    """Keep Domain Security Policy, then Operation, and merge repeated policies."""
    policy_index = _header_index(columns, "Domain Security Policy")
    operation_index = _header_index(columns, "Operation")
    if policy_index is None:
        policy_index = 0 if operation_index == 1 else 1
    if operation_index is None:
        operation_index = 1 if policy_index == 0 else 0
    grouped: dict[str, list[str]] = {}
    for row in rows:
        policy = _at(row, policy_index)
        operation = _at(row, operation_index)
        if not policy and not operation:
            continue
        operations = grouped.setdefault(policy, [])
        for part in operation.split(", "):
            cleaned = part.strip()
            if cleaned and cleaned not in operations:
                operations.append(cleaned)
    return list(CONSOLIDATED_COLUMNS), [[policy, ", ".join(operations)] for policy, operations in grouped.items()]


def _header_index(columns: list[str], name: str) -> int | None:
    target = _norm(name)
    for index, column in enumerate(columns):
        if _norm(column) == target:
            return index
    return None


def _at(row: list[str], index: int) -> str:
    if index < 0 or index >= len(row):
        return ""
    return row[index].strip()


def _title_name(rows: list[list[str]]) -> str:
    for row in rows:
        for cell in row:
            if ":" in cell and "security group" in cell.casefold():
                return cell.split(":", 1)[1].strip()
    return ""


def _is_permission_header(row: list[str]) -> bool:
    if len(row) < 2 or _norm(row[0]) != "operation":
        return False
    return "domain security policy" in _norm(row[1])


def _cell(value: object) -> str:
    if value is None:
        return ""
    return str(value).replace("\r\n", "\n").replace("\r", "\n").strip()


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _unique(names: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for name in names:
        if name and name not in seen:
            seen.add(name)
            unique.append(name)
    return unique
