#!/usr/bin/env python3
"""Phase 1 Deterministic Parser: msaccess-vcs-addin v5.1 Export -> Canonical APP_IR.json + SCHEMA_MAPPING.json.

Parses scrubbed legacy_exports/ deterministically (100% Python stdlib — zero LLM involvement):
  - tbldefs/*.xml (preferred W3C XSD + officedata metadata) with automatic fallback to tbldefs/*.sql
  - tbldefs/*.json (split Access backend & external ODBC linked tables)
  - relations/*.json (foreign key constraints & cascade attributes)
  - queries/*.sql, forms/*.form, reports/*.report, macros/*.macro, modules/*.bas|.cls (object catalog)
  - Optional ir_overrides.json (human/Stage-2 exclusions, read-only tables, label/domain overrides)

Emits:
  1. APP_IR.json — Single canonical Intermediate Representation consumed by scripts/generate_from_ir.py.
  2. SCHEMA_MAPPING.json (optional --emit-schema-mapping) — TMPL-02 contract consumed by
     scripts/load_access_data.py, scripts/parity_check.py, and scripts/transpile_access_sql.py.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

XSD_NS = "{http://www.w3.org/2001/XMLSchema}"
OD_NS = "{urn:schemas-microsoft-com:officedata}"

ORACLE_RESERVED_WORDS = {
    "ACCESS", "ADD", "ALL", "ALTER", "AND", "ANY", "AS", "ASC", "AUDIT", "BETWEEN",
    "BY", "CHAR", "CHECK", "CLUSTER", "COLUMN", "COMMENT", "COMPRESS", "CONNECT",
    "CREATE", "CURRENT", "DATE", "DECIMAL", "DEFAULT", "DELETE", "DESC", "DISTINCT",
    "DROP", "ELSE", "EXCLUSIVE", "EXISTS", "FILE", "FLOAT", "FOR", "FROM", "GRANT",
    "GROUP", "HAVING", "IDENTIFIED", "IMMEDIATE", "IN", "INCREMENT", "INDEX", "INITIAL",
    "INSERT", "INTEGER", "INTERSECT", "INTO", "IS", "LEVEL", "LIKE", "LOCK", "LONG",
    "MAXEXTENTS", "MINUS", "MLSLABEL", "MODE", "MODIFY", "NOAUDIT", "NOCOMPRESS", "NOT",
    "NOWAIT", "NULL", "NUMBER", "OF", "OFFLINE", "ON", "ONLINE", "OPTION", "OR", "ORDER",
    "PCTFREE", "PRIOR", "PUBLIC", "RAW", "RENAME", "RESOURCE", "REVOKE", "ROW", "ROWID",
    "ROWNUM", "ROWS", "SELECT", "SESSION", "SET", "SHARE", "SIZE", "SMALLINT", "START",
    "SUCCESSFUL", "SYNONYM", "SYSDATE", "TABLE", "THEN", "TO", "TRIGGER", "UID", "UNION",
    "UNIQUE", "UPDATE", "USER", "VALIDATE", "VALUES", "VARCHAR", "VARCHAR2", "VIEW",
    "WHENEVER", "WHERE", "WITH",
}

FACTORY_AUDIT_COLS = {"VERSION", "CREATED_AT", "CREATED_BY", "UPDATED_AT", "UPDATED_BY"}

HEX_ESCAPE_RE = re.compile(r"_x([0-9A-Fa-f]{4})_")
SQL_COL_RE = re.compile(
    r"^\s*\[([^\]]+)\]\s+([A-Z]+(?:\s*\(\s*\d+(?:\s*,\s*\d+)?\s*\))?)(.*)$",
    re.IGNORECASE,
)
BANDED_REPORT_RE = re.compile(r"(?i)\b(?:Begin\s+BreakLevel|GroupLevel|ForceNewPage|Begin\s+SubReport)\b")

QUERY_TRAPS: list[tuple[str, re.Pattern[str]]] = [
    ("TOP_N_TIES", re.compile(r"(?i)\bSELECT\s+(?:DISTINCT\s+)?TOP\s+\d+")),
    ("DATEDIFF_BOUNDARY", re.compile(r"(?i)\bDateDiff\s*\(")),
    ("ACCESS_LIKE_WILDCARD", re.compile(r"(?i)\bLIKE\s+['\"][^'\"]*[\*\?\#\[][^'\"]*['\"]")),
    ("FIRST_LAST_AGG", re.compile(r"(?i)\b(?:First|Last)\s*\(")),
    ("IIF_EXPR", re.compile(r"(?i)\bIIf\s*\(")),
    ("AMPERSAND_CONCAT", re.compile(r"(?<!&)&(?!&)")),
    ("DELETE_DISTINCTROW", re.compile(r"(?i)\bDELETE\s+DISTINCTROW\b")),
    ("CROSSTAB_PIVOT", re.compile(r"(?i)\bTRANSFORM\b[\s\S]*\bPIVOT\b")),
    ("FORM_PARAM_REF", re.compile(r"(?i)\[Forms\]!")),
]

UI_ONLY_MACRO_ACTIONS = {
    "openform", "openreport", "close", "closewindow", "requery", "gotocontrol",
    "gotorecord", "setvalue", "msgbox", "beep", "stopmacro", "setproperty",
    "maximize", "restore", "minimize", "settempvar", "removetempvar", "runmacro",
    "selectobject", "repaint", "showallrecords",
}
ASM05_MACRO_ACTIONS = {"applyfilter"}
COM_MACRO_ACTIONS = {"sendobject", "emaildatabaseobject", "transferspreadsheet", "outputto"}

VBA_PROC_START_RE = re.compile(
    r"^\s*(?:(Public|Private|Friend)\s+)?(?:Static\s+)?"
    r"(Sub|Function|Property\s+Get|Property\s+Let|Property\s+Set)\s+"
    r"([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)(?:\s+As\s+([A-Za-z0-9_.()]+))?",
    re.IGNORECASE,
)
VBA_PROC_END_RE = re.compile(r"^\s*End\s+(?:Sub|Function|Property)\b", re.IGNORECASE)
VBA_TYPE_MAP: dict[str, str] = {
    "string": "str",
    "long": "int",
    "longlong": "int",
    "integer": "int",
    "byte": "int",
    "currency": "Decimal",
    "double": "float",
    "single": "float",
    "boolean": "bool",
    "date": "datetime",
    "variant": "Any",
    "object": "Any",
}
VBA_TRAPS: list[tuple[str, re.Pattern[str]]] = [
    ("BANKERS_ROUNDING", re.compile(r"(?i)\bRound\s*\(")),
    ("IIF_EAGER_EVAL", re.compile(r"(?i)\bIIf\s*\(")),
    ("DAO_RECORDSET_LOOP", re.compile(r"(?i)\b(?:OpenRecordset|MoveNext|CurrentDb|DAO\.Recordset)\b")),
    ("COM_OUTLOOK", re.compile(r"(?i)(?:Outlook\.Application|DoCmd\.SendObject|CDO\.Message)")),
    ("COM_EXCEL", re.compile(r"(?i)(?:Excel\.Application|TransferSpreadsheet)")),
    ("COM_FSO_UNC", re.compile(r"(?i)(?:Scripting\.FileSystemObject|\\\\[A-Za-z0-9_.-]+\\)")),
    ("WIN32_OR_ACTIVEX", re.compile(r"(?i)(?:Declare\s+(?:PtrSafe\s+)?(?:Function|Sub)|ActiveX|SendKeys)")),
    ("ON_ERROR_RESUME_NEXT", re.compile(r"(?i)\bOn\s+Error\s+Resume\s+Next\b")),
]
VBA_UI_ONLY_RE = re.compile(r"(?i)\b(?:Me\.|DoCmd\.|Screen\.|MsgBox\b|FollowHyperlink\b)")
VBA_BACKEND_HINT_RE = re.compile(
    r"(?i)\b(?:OpenRecordset|CurrentDb|Execute\b|DLookup|DSum|DCount|DMax|DMin|Round\s*\(|SQL|INSERT\s+INTO|UPDATE\s+|DELETE\s+FROM)\b"
)


def decode_access_xml_name(raw: str) -> str:
    return HEX_ESCAPE_RE.sub(lambda m: chr(int(m.group(1), 16)), raw)


def to_slug(name: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name.strip())
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_").lower()
    if not s or not s[0].isalpha():
        s = f"obj_{s}" if s else "obj"
    return s[:40].rstrip("_")


def _field_attr(name: str) -> str:
    """Convert an Access field/control name to the generated snake_case attr_name."""
    base = str(name or "").strip().strip("[]")
    snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", base).lower()
    return re.sub(r"[^a-z0-9_]+", "_", snake).strip("_")


def to_oracle_ident(name: str, *, suffix: str = "COL", max_len: int = 56) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name.strip())
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").upper()
    if not s or not s[0].isalpha():
        s = f"T_{s}" if s else "T_COL"
    if s in ORACLE_RESERVED_WORDS:
        s = f"{s}_{suffix}"
    return s[:max_len].rstrip("_")


def to_pascal_case(snake_or_name: str) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", snake_or_name)
    res = "".join(p.capitalize() for p in parts) or "Entity"
    if res[0].isdigit():
        res = f"Model{res}"
    return res


def parse_value_list(raw_row_source: str) -> list[str]:
    """Parse MS Access semicolon-delimited Value List strings (e.g. '"(1) Great";"(2) Good"')."""
    if not raw_row_source:
        return []
    values: list[str] = []
    buf: list[str] = []
    in_quotes = False
    i = 0
    while i < len(raw_row_source):
        ch = raw_row_source[i]
        if ch == '"':
            if in_quotes and i + 1 < len(raw_row_source) and raw_row_source[i + 1] == '"':
                buf.append('"')
                i += 2
                continue
            in_quotes = not in_quotes
        elif ch == ";" and not in_quotes:
            item = "".join(buf).strip()
            if item:
                values.append(item)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        values.append(tail)
    return values


def map_jet_type(
    jet_type: str,
    *,
    max_length: int | None,
    not_null: bool,
    target_col: str,
    is_hyperlink: bool = False,
) -> dict[str, Any]:
    jt = jet_type.lower().strip()
    nn = " NOT NULL" if not_null else ""

    if jt == "autonumber":
        return {
            "access_type": "AutoNumber (Increment)",
            "oracle_type": "NUMBER(19) GENERATED BY DEFAULT AS IDENTITY",
            "sa_type": "BigInteger",
            "py_type": "int",
            "is_identity": True,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt in ("replicationid", "guid"):
        return {
            "access_type": "AutoNumber (Replication ID)",
            "oracle_type": f"VARCHAR2(36 CHAR){nn}",
            "sa_type": "String(36)",
            "py_type": "str",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": True,
            "max_length": 36,
        }
    if jt == "byte":
        return {
            "access_type": "Byte",
            "oracle_type": f"NUMBER(3){nn}",
            "sa_type": "SmallInteger",
            "py_type": "int",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt in ("integer", "short"):
        return {
            "access_type": "Integer",
            "oracle_type": f"NUMBER(5){nn}",
            "sa_type": "SmallInteger",
            "py_type": "int",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt in ("longinteger", "long"):
        return {
            "access_type": "Long Integer",
            "oracle_type": f"NUMBER(10){nn}",
            "sa_type": "Integer",
            "py_type": "int",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt in ("bigint", "largeinteger"):
        return {
            "access_type": "Large Number",
            "oracle_type": f"NUMBER(19){nn}",
            "sa_type": "BigInteger",
            "py_type": "int",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt in ("currency", "money"):
        return {
            "access_type": "Currency",
            "oracle_type": f"NUMBER(19,4){nn}",
            "sa_type": "Numeric(19, 4)",
            "py_type": "Decimal",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt == "decimal":
        return {
            "access_type": "Decimal",
            "oracle_type": f"NUMBER(19,4){nn}",
            "sa_type": "Numeric(19, 4)",
            "py_type": "Decimal",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt in ("single", "float"):
        return {
            "access_type": "Single",
            "oracle_type": f"BINARY_FLOAT{nn}",
            "sa_type": "Float",
            "py_type": "float",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt == "double":
        return {
            "access_type": "Double",
            "oracle_type": f"BINARY_DOUBLE{nn}",
            "sa_type": "Float",
            "py_type": "float",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt in ("yesno", "bit", "boolean"):
        return {
            "access_type": "Yes/No",
            "oracle_type": f"NUMBER(1) DEFAULT 0 NOT NULL CHECK ({target_col} IN (0, 1))",
            "sa_type": "SmallInteger",
            "py_type": "int",
            "is_identity": False,
            "boolean_neg1_to_1": True,
            "is_free_text": False,
            "max_length": None,
        }
    if jt in ("datetime", "date"):
        return {
            "access_type": "Date/Time",
            "oracle_type": f"TIMESTAMP(3){nn}",
            "sa_type": "DateTime",
            "py_type": "datetime",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt in ("datetimeextended", "datetime2"):
        return {
            "access_type": "Date/Time Extended",
            "oracle_type": f"TIMESTAMP(6){nn}",
            "sa_type": "DateTime",
            "py_type": "datetime",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": False,
            "max_length": None,
        }
    if jt == "hyperlink" or is_hyperlink:
        return {
            "access_type": "Hyperlink",
            "oracle_type": f"VARCHAR2(2048 CHAR){nn}",
            "sa_type": "String(2048)",
            "py_type": "str",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": True,
            "max_length": 2048,
        }
    if jt in ("memo", "longtext", "ntext"):
        return {
            "access_type": "Long Text (Memo)",
            "oracle_type": f"CLOB{nn}",
            "sa_type": "Text",
            "py_type": "str",
            "is_identity": False,
            "boolean_neg1_to_1": False,
            "is_free_text": True,
            "max_length": None,
        }

    # Default: Short Text -> VARCHAR2(N CHAR)
    length = max_length if (max_length and 0 < max_length <= 4000) else 255
    return {
        "access_type": f"Short Text({length})",
        "oracle_type": f"VARCHAR2({length} CHAR){nn}",
        "sa_type": f"String({length})",
        "py_type": "str",
        "is_identity": False,
        "boolean_neg1_to_1": False,
        "is_free_text": True,
        "max_length": length,
    }


def compute_column_widths(
    *,
    label: str,
    py_type: str,
    jet_type: str,
    max_length: int | None,
    is_pk: bool,
    boolean_neg1_to_1: bool,
    column_width_twips: int | None,
) -> tuple[int, int]:
    """Convert MS Access ColumnWidth (twips; 15 twips = 1 CSS px @ 96 DPI) into (width_px, min_width_px).

    Preserves proportional MS Access column widths while guaranteeing column header labels are never clipped.
    """
    label_min = max(85, len(label.strip()) * 8 + 42)
    min_px = min(label_min, 240)
    if column_width_twips is not None and column_width_twips > 0:
        access_px = max(80, min(480, round(column_width_twips / 15)))
        return max(access_px, label_min), min_px

    jt = jet_type.lower()
    if is_pk or (py_type == "int" and not boolean_neg1_to_1):
        base_px = 96
    elif boolean_neg1_to_1:
        base_px = 100
    elif py_type in ("Decimal", "float"):
        base_px = 135
    elif py_type == "datetime":
        base_px = 155
    elif jt in ("memo", "longtext", "ntext"):
        base_px = 280
    elif jt == "hyperlink":
        base_px = 240
    elif max_length is not None and max_length <= 30:
        base_px = 145
    elif max_length is not None and max_length <= 100:
        base_px = 175
    else:
        base_px = 220

    return max(base_px, label_min), min_px


def parse_table_xml(xml_path: Path, exclude_attachments: bool) -> dict[str, Any]:
    raw_bytes = xml_path.read_bytes()
    # Strip UTF-8 BOM if present
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    root = ET.fromstring(text)

    table_elem = None
    for child in root.findall(f"{XSD_NS}element"):
        if child.attrib.get("name") != "dataroot":
            table_elem = child
            break
    if table_elem is None:
        raise ValueError(f"Could not find table xsd:element in {xml_path}")

    legacy_name = decode_access_xml_name(table_elem.attrib.get("name", xml_path.stem))
    indexes: list[dict[str, Any]] = []
    pk_legacy_cols: list[str] = []
    table_props: dict[str, str] = {}

    ann = table_elem.find(f"{XSD_NS}annotation/{XSD_NS}appinfo")
    if ann is not None:
        for idx in ann.findall(f"{OD_NS}index"):
            idx_name = idx.attrib.get("index-name", "")
            raw_keys = [decode_access_xml_name(k) for k in idx.attrib.get("index-key", "").split() if k]
            is_pk = idx.attrib.get("primary", "no").lower() == "yes"
            is_unique = idx.attrib.get("unique", "no").lower() == "yes"
            if is_pk:
                pk_legacy_cols = raw_keys
            indexes.append(
                {
                    "legacy_name": idx_name,
                    "legacy_columns": raw_keys,
                    "primary": is_pk,
                    "unique": is_unique,
                }
            )
        for prop in ann.findall(f"{OD_NS}tableProperty"):
            pname = prop.attrib.get("name", "")
            if pname:
                table_props[pname] = prop.attrib.get("value", "")

    columns: list[dict[str, Any]] = []
    excluded_columns: list[dict[str, str]] = []
    mvf_columns: list[dict[str, Any]] = []

    seq = table_elem.find(f"{XSD_NS}complexType/{XSD_NS}sequence")
    used_target_cols: set[str] = set()

    if seq is not None:
        for col_el in seq.findall(f"{XSD_NS}element"):
            legacy_col = decode_access_xml_name(col_el.attrib.get("name", ""))
            jet_type = (col_el.attrib.get(f"{OD_NS}jetType") or "text").lower()
            jet_complex = col_el.attrib.get(f"{OD_NS}jetComplexType") or ""

            fprops: dict[str, str] = {}
            fann = col_el.find(f"{XSD_NS}annotation/{XSD_NS}appinfo")
            if fann is not None:
                for fp in fann.findall(f"{OD_NS}fieldProperty"):
                    fn = fp.attrib.get("name", "")
                    if fn:
                        fprops[fn] = fp.attrib.get("value", "")

            # ASM-01: Attachment & OLE Object handling
            is_attachment = (
                jet_type == "complex" and "attachment" in jet_complex.lower()
            ) or jet_type == "oleobject"
            if is_attachment:
                if exclude_attachments:
                    excluded_columns.append(
                        {
                            "legacy_column": legacy_col,
                            "reason": f"ASM-01 excluded ({jet_type}/{jet_complex or 'oleobject'})",
                        }
                    )
                    continue
                raise ValueError(
                    f"ASM-01 violation in {legacy_name}.{legacy_col}: {jet_type}/{jet_complex}. "
                    "Pass --exclude-attachments (default) or re-evaluate ASM-01."
                )

            # Non-attachment MVF (AllowMultipleValues = 1 or complex non-attachment)
            if fprops.get("AllowMultipleValues") == "1" or jet_type == "complex":
                mvf_columns.append(
                    {
                        "legacy_column": legacy_col,
                        "jet_complex_type": jet_complex,
                        "row_source": fprops.get("RowSource", ""),
                    }
                )
                continue

            max_len: int | None = None
            ml_el = col_el.find(f"{XSD_NS}simpleType/{XSD_NS}restriction/{XSD_NS}maxLength")
            if ml_el is not None and ml_el.attrib.get("value", "").isdigit():
                max_len = int(ml_el.attrib["value"])

            not_null = (
                col_el.attrib.get("minOccurs") == "1"
                or col_el.attrib.get(f"{OD_NS}nonNullable", "no").lower() == "yes"
                or fprops.get("Required") == "1"
                or legacy_col in pk_legacy_cols
                or jet_type == "yesno"
            )

            target_col = to_oracle_ident(legacy_col, suffix="COL")
            if target_col in FACTORY_AUDIT_COLS:
                target_col = f"LEGACY_{target_col}"
            base_tc = target_col
            idx_num = 2
            while target_col in used_target_cols:
                target_col = f"{base_tc}_{idx_num}"
                idx_num += 1
            used_target_cols.add(target_col)

            is_hyperlink = fprops.get("IsHyperlink") == "1" or jet_type == "hyperlink"
            tinfo = map_jet_type(
                jet_type,
                max_length=max_len,
                not_null=not_null,
                target_col=target_col,
                is_hyperlink=is_hyperlink,
            )

            row_source_type = fprops.get("RowSourceType", "")
            value_list = (
                parse_value_list(fprops.get("RowSource", ""))
                if row_source_type.lower() == "value list"
                else []
            )
            label_str = fprops.get("Caption") or legacy_col
            raw_cw = fprops.get("ColumnWidth", "")
            cw_twips = int(raw_cw) if raw_cw.lstrip("-").isdigit() else None
            raw_co = fprops.get("ColumnOrder", "")
            col_order = int(raw_co) if raw_co.isdigit() else 0
            col_hidden = fprops.get("ColumnHidden") == "1"
            width_px, min_width_px = compute_column_widths(
                label=label_str,
                py_type=tinfo["py_type"],
                jet_type=jet_type,
                max_length=tinfo["max_length"],
                is_pk=legacy_col in pk_legacy_cols,
                boolean_neg1_to_1=tinfo["boolean_neg1_to_1"],
                column_width_twips=cw_twips,
            )

            raw_cws = [
                int(x.strip().rstrip("twip"))
                for x in str(fprops.get("ColumnWidths") or "").split(";")
                if x.strip().rstrip("twip").lstrip("-").isdigit()
            ]
            raw_dp = str(fprops.get("DecimalPlaces") or "").strip()
            dec_places = int(raw_dp) if raw_dp.isdigit() and int(raw_dp) < 255 else None
            columns.append(
                {
                    "legacy_name": legacy_col,
                    "target_col": target_col,
                    "attr_name": target_col.lower(),
                    "label": label_str,
                    "jet_type": jet_type,
                    "access_type": tinfo["access_type"],
                    "oracle_type": tinfo["oracle_type"],
                    "sa_type": tinfo["sa_type"],
                    "py_type": tinfo["py_type"],
                    "max_length": tinfo["max_length"],
                    "nullable": not not_null,
                    "is_pk": legacy_col in pk_legacy_cols,
                    "is_identity": tinfo["is_identity"],
                    "boolean_neg1_to_1": tinfo["boolean_neg1_to_1"],
                    "is_free_text": tinfo["is_free_text"],
                    "is_hyperlink": is_hyperlink,
                    "append_only": fprops.get("AppendOnly") == "1",
                    "default_value": fprops.get("DefaultValue") or None,
                    "validation_rule": fprops.get("ValidationRule") or None,
                    "validation_text": fprops.get("ValidationText") or None,
                    "input_mask": fprops.get("InputMask") or None,
                    "format": fprops.get("Format") or None,
                    "decimal_places": dec_places,
                    "limit_to_list": fprops.get("LimitToList") == "1",
                    "allow_zero_length": fprops.get("AllowZeroLength") == "1",
                    "description": fprops.get("Description") or None,
                    "column_widths_twips": raw_cws,
                    "row_source_type": row_source_type or None,
                    "row_source": fprops.get("RowSource") or None,
                    "value_list": value_list,
                    "column_width_twips": cw_twips,
                    "width_px": width_px,
                    "min_width_px": min_width_px,
                    "column_order": col_order,
                    "column_hidden": col_hidden,
                    "ordinal_position": int(fprops["OrdinalPosition"])
                    if fprops.get("OrdinalPosition", "").isdigit()
                    else len(columns),
                }
            )

    return {
        "legacy_name": legacy_name,
        "columns": columns,
        "excluded_columns": excluded_columns,
        "mvf_columns": mvf_columns,
        "pk_legacy_cols": pk_legacy_cols,
        "indexes": indexes,
        "table_validation_rule": table_props.get("ValidationRule") or None,
        "table_validation_text": table_props.get("ValidationText") or None,
    }


def parse_table_sql(sql_path: Path, exclude_attachments: bool) -> dict[str, Any]:
    text = sql_path.read_text(encoding="utf-8-sig", errors="replace")
    legacy_name = sql_path.stem
    m_tbl = re.search(r"CREATE\s+TABLE\s+\[([^\]]+)\]", text, re.IGNORECASE)
    if m_tbl:
        legacy_name = m_tbl.group(1)

    columns: list[dict[str, Any]] = []
    pk_legacy_cols: list[str] = []
    used_target_cols: set[str] = set()

    sql_type_map = {
        "AUTOINCREMENT": "autonumber",
        "COUNTER": "autonumber",
        "VARCHAR": "text",
        "CHAR": "text",
        "LONGTEXT": "memo",
        "MEMO": "memo",
        "CURRENCY": "currency",
        "DATETIME": "datetime",
        "LONG": "longinteger",
        "SHORT": "integer",
        "BYTE": "byte",
        "BIT": "yesno",
        "YESNO": "yesno",
        "SINGLE": "single",
        "DOUBLE": "double",
        "DECIMAL": "decimal",
        "GUID": "replicationid",
        "LONGBINARY": "oleobject",
    }

    for ln in text.splitlines():
        m = SQL_COL_RE.match(ln.rstrip(","))
        if not m:
            continue
        legacy_col, raw_type, rest = m.group(1), m.group(2).strip(), m.group(3)
        base_type = re.match(r"([A-Z]+)", raw_type, re.IGNORECASE)
        type_kw = base_type.group(1).upper() if base_type else "VARCHAR"
        len_m = re.search(r"\(\s*(\d+)", raw_type)
        max_len = int(len_m.group(1)) if len_m else None
        jet_type = sql_type_map.get(type_kw, "text")

        if jet_type == "oleobject" and exclude_attachments:
            continue

        is_pk = bool(re.search(r"\bPRIMARY\s+KEY\b", rest, re.IGNORECASE))
        not_null = is_pk or bool(re.search(r"\bNOT\s+NULL\b", rest, re.IGNORECASE)) or jet_type == "yesno"
        if is_pk:
            pk_legacy_cols.append(legacy_col)

        target_col = to_oracle_ident(legacy_col, suffix="COL")
        if target_col in FACTORY_AUDIT_COLS:
            target_col = f"LEGACY_{target_col}"
        base_tc = target_col
        n = 2
        while target_col in used_target_cols:
            target_col = f"{base_tc}_{n}"
            n += 1
        used_target_cols.add(target_col)

        tinfo = map_jet_type(jet_type, max_length=max_len, not_null=not_null, target_col=target_col)
        width_px, min_width_px = compute_column_widths(
            label=legacy_col,
            py_type=tinfo["py_type"],
            jet_type=jet_type,
            max_length=tinfo["max_length"],
            is_pk=is_pk,
            boolean_neg1_to_1=tinfo["boolean_neg1_to_1"],
            column_width_twips=None,
        )
        columns.append(
            {
                "legacy_name": legacy_col,
                "target_col": target_col,
                "attr_name": target_col.lower(),
                "label": legacy_col,
                "jet_type": jet_type,
                "access_type": tinfo["access_type"],
                "oracle_type": tinfo["oracle_type"],
                "sa_type": tinfo["sa_type"],
                "py_type": tinfo["py_type"],
                "max_length": tinfo["max_length"],
                "nullable": not not_null,
                "is_pk": is_pk,
                "is_identity": tinfo["is_identity"],
                "boolean_neg1_to_1": tinfo["boolean_neg1_to_1"],
                "is_free_text": tinfo["is_free_text"],
                "append_only": False,
                "default_value": None,
                "validation_rule": None,
                "validation_text": None,
                "row_source_type": None,
                "row_source": None,
                "value_list": [],
                "column_width_twips": None,
                "width_px": width_px,
                "min_width_px": min_width_px,
                "column_order": 0,
                "column_hidden": False,
                "ordinal_position": len(columns),
            }
        )

    return {
        "legacy_name": legacy_name,
        "columns": columns,
        "excluded_columns": [],
        "mvf_columns": [],
        "pk_legacy_cols": pk_legacy_cols,
        "indexes": [],
        "table_validation_rule": None,
        "table_validation_text": None,
    }


def parse_relations(exports_dir: Path) -> list[dict[str, Any]]:
    rel_dir = exports_dir / "relations"
    if not rel_dir.is_dir():
        return []
    relations: list[dict[str, Any]] = []
    for jf in sorted(rel_dir.glob("*.json")):
        try:
            data = json.loads(jf.read_text(encoding="utf-8-sig", errors="replace"))
        except json.JSONDecodeError:
            continue
        items = data.get("Items", data)
        parent_tbl = items.get("Table")
        child_tbl = items.get("ForeignTable")
        fields = items.get("Fields", [])
        if parent_tbl and child_tbl and fields:
            attrs = int(items.get("Attributes", 0) or 0)
            relations.append(
                {
                    "legacy_name": items.get("Name", jf.stem),
                    "parent_legacy_table": parent_tbl,
                    "child_legacy_table": child_tbl,
                    "fields": [
                        {"parent_col": f["Name"], "child_col": f["ForeignName"]}
                        for f in fields
                        if "Name" in f and "ForeignName" in f
                    ],
                    "cascade_update": bool(attrs & 0x00000100),
                    "cascade_delete": bool(attrs & 0x00001000),
                }
            )
    return relations


def unquote_access_str(val: str) -> str:
    s = val.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    return s.replace('\\"', '"').replace('""', '"')


def parse_access_tree(text: str) -> dict[str, Any]:
    """Parse MS Access SaveAsText / msaccess-vcs-addin 'Begin [Type] ... End' hierarchy."""
    root: dict[str, Any] = {"type": "Root", "props": {}, "children": []}
    stack: list[dict[str, Any]] = [root]
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        i += 1
        if not stripped:
            continue
        if stripped == "End":
            if len(stack) > 1:
                stack.pop()
            continue
        m_begin = re.match(r"^Begin(?:\s+([A-Za-z0-9_]+))?$", stripped)
        if m_begin:
            node: dict[str, Any] = {"type": m_begin.group(1) or "Block", "props": {}, "children": []}
            stack[-1]["children"].append(node)
            stack.append(node)
            continue
        # Key = Begin (embedded binary or macro block)
        m_kv_begin = re.match(r"^([A-Za-z0-9_]+)\s*=\s*Begin$", stripped)
        if m_kv_begin:
            key = m_kv_begin.group(1)
            blob_lines: list[str] = []
            depth = 1
            while i < len(lines) and depth > 0:
                bl = lines[i].strip()
                i += 1
                if bl == "End":
                    depth -= 1
                elif bl.startswith("Begin") and (bl == "Begin" or bl.startswith("Begin ")):
                    depth += 1
                    blob_lines.append(bl)
                else:
                    blob_lines.append(bl)
            stack[-1]["props"][key] = "\n".join(blob_lines)
            continue
        if "=" in stripped:
            k, v = stripped.split("=", 1)
            key = k.strip()
            val = v.strip()
            # Handle Access multi-line quoted string continuations
            if val.startswith('"'):
                parts = [unquote_access_str(val)]
                while i < len(lines) and lines[i].strip().startswith('"'):
                    parts.append(unquote_access_str(lines[i].strip()))
                    i += 1
                stack[-1]["props"][key] = "".join(parts)
            else:
                stack[-1]["props"][key] = val
    return root


def _twips_int(val: Any, default: int = 0) -> int:
    s = str(val or "").strip()
    if s and s.lstrip("-").isdigit():
        return int(s)
    return default


def _twips_to_px(twips: int) -> int:
    return round(twips / 15)


def _clean_access_caption(raw: Any) -> str:
    s = str(raw or "")
    s = s.replace("\\015\\012", "\n").replace("\\012", "\n").replace("\\r\\n", "\n")
    s = s.replace("&&", "\x00AMP\x00").replace("&", "").replace("\x00AMP\x00", "&")
    return s.strip()


_DEFAULT_OFFICE_THEME: dict[int, str] = {
    0: "#000000",  # dk1
    1: "#ffffff",  # lt1
    2: "#44546a",  # dk2
    3: "#e7e6e6",  # lt2
    4: "#5b9bd5",  # accent1
    5: "#ed7d31",  # accent2
    6: "#a5a5a5",  # accent3
    7: "#ffc000",  # accent4
    8: "#4472c4",  # accent5
    9: "#70ad47",  # accent6
    10: "#0563c1",  # hlink
    11: "#954f72",  # folHlink
}

_THEME_SLOT_TAGS: tuple[tuple[int, str], ...] = (
    (0, "dk1"),
    (1, "lt1"),
    (2, "dk2"),
    (3, "lt2"),
    (4, "accent1"),
    (5, "accent2"),
    (6, "accent3"),
    (7, "accent4"),
    (8, "accent5"),
    (9, "accent6"),
    (10, "hlink"),
    (11, "folHlink"),
)

_WIN_SYS_COLORS: dict[int, str] = {
    -2147483643: "#ffffff",  # COLOR_WINDOW
    -2147483640: "#0f172a",  # COLOR_WINDOWTEXT
    -2147483633: "#f0f0f0",  # COLOR_BTNFACE
    -2147483630: "#1f2937",  # COLOR_BTNTEXT
    -2147483615: "#1f2937",
    -2147483610: "#f8fafc",
    -2147483609: "#cbd5e1",
}


def _load_office_theme_palette(exports_dir: Path) -> dict[int, str]:
    """Parse legacy_exports/themes/*.thmx (theme1.xml) into MS Access ThemeColorIndex 0..11 hex map (FIND-038)."""
    palette = dict(_DEFAULT_OFFICE_THEME)
    tdir = exports_dir / "themes"
    if not tdir.is_dir():
        return palette
    thmx_files = sorted(tdir.glob("*.thmx"))
    if not thmx_files:
        return palette
    try:
        with zipfile.ZipFile(thmx_files[0]) as zf:
            xml_name = next((n for n in zf.namelist() if n.lower().endswith("theme1.xml")), None)
            if not xml_name:
                return palette
            root = ET.fromstring(zf.read(xml_name))
    except (OSError, zipfile.BadZipFile, ET.ParseError):
        return palette

    a_ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    clr_scheme = root.find(f".//{a_ns}clrScheme")
    if clr_scheme is None:
        return palette
    for idx, tag in _THEME_SLOT_TAGS:
        el = clr_scheme.find(f"{a_ns}{tag}")
        if el is None:
            continue
        srgb = el.find(f"{a_ns}srgbClr")
        sys_clr = el.find(f"{a_ns}sysClr")
        val = (
            srgb.attrib.get("val")
            if srgb is not None
            else (sys_clr.attrib.get("lastClr") if sys_clr is not None else None)
        )
        if val and re.fullmatch(r"[0-9A-Fa-f]{6}", val):
            palette[idx] = f"#{val.lower()}"
    return palette


def _apply_tint_shade(hex_color: str, tint: float | None = None, shade: float | None = None) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return hex_color
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    if tint is not None and 0.0 <= tint <= 100.0:
        f = tint / 100.0
        r = round(r * f + 255 * (1.0 - f))
        g = round(g * f + 255 * (1.0 - f))
        b = round(b * f + 255 * (1.0 - f))
    if shade is not None and 0.0 <= shade <= 100.0:
        f = shade / 100.0
        r = round(r * f)
        g = round(g * f)
        b = round(b * f)
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"


def _access_bgr_to_hex(raw: Any) -> str | None:
    if raw is None:
        return None
    try:
        val = int(float(str(raw).strip()))
    except ValueError:
        return None
    if val < 0:
        return _WIN_SYS_COLORS.get(val)
    if val > 0xFFFFFF:
        return None
    r = val & 0xFF
    g = (val >> 8) & 0xFF
    b = (val >> 16) & 0xFF
    return f"#{r:02x}{g:02x}{b:02x}"


def _parse_opt_float(raw: Any) -> float | None:
    if raw is None:
        return None
    try:
        return float(str(raw).strip())
    except ValueError:
        return None


def _resolve_access_color(
    props: dict[str, Any],
    *,
    color_key: str,
    theme_key: str,
    tint_key: str | None = None,
    shade_key: str | None = None,
    palette: dict[int, str],
) -> str | None:
    """Resolve an MS Access color from ThemeColorIndex + Tint/Shade or BGR integer."""
    if theme_key in props:
        try:
            tidx = int(str(props[theme_key]).strip())
        except ValueError:
            tidx = -1
        if tidx in palette:
            tint = _parse_opt_float(props.get(tint_key)) if tint_key else None
            shade = _parse_opt_float(props.get(shade_key)) if shade_key else None
            return _apply_tint_shade(palette[tidx], tint=tint, shade=shade)
    if color_key in props:
        return _access_bgr_to_hex(props.get(color_key))
    return None


def _extract_image_data_uri(props: dict[str, Any], exports_dir: Path) -> str | None:
    """Decode embedded MS Access ImageData/PictureData hex blobs (or images/ fallback) into a data URI."""
    raw_bytes: bytes | None = None
    blob_txt = str(props.get("ImageData") or props.get("PictureData") or "")
    if blob_txt:
        hex_chunks = re.findall(r"0x([0-9a-fA-F]+)", blob_txt)
        if hex_chunks:
            hex_str = "".join(hex_chunks)
            if len(hex_str) % 2 == 1:
                hex_str = hex_str[:-1]
            try:
                raw_bytes = bytes.fromhex(hex_str)
            except ValueError:
                raw_bytes = None
    if not raw_bytes:
        pic = str(props.get("Picture") or "").strip()
        if pic and pic.lower() != "(none)":
            pic_name = Path(pic).name
            images_dir = exports_dir / "images"
            cand = images_dir / pic_name
            if not cand.is_file() and "." not in pic_name:
                for ext in (".png", ".jpg", ".jpeg", ".bmp", ".gif"):
                    test_cand = images_dir / f"{pic_name}{ext}"
                    if test_cand.is_file():
                        cand = test_cand
                        break
            if not cand.is_file() and images_dir.is_dir():
                matches = sorted(images_dir.glob(f"*{pic_name}*.png"))
                if matches:
                    cand = matches[0]
            if cand.is_file():
                raw_bytes = cand.read_bytes()
    if not raw_bytes or len(raw_bytes) > 131072:
        return None

    mime: str | None = None
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif raw_bytes.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif raw_bytes.startswith((b"GIF87a", b"GIF89a")):
        mime = "image/gif"
    elif raw_bytes.startswith(b"BM"):
        mime = "image/bmp"
    if not mime:
        return None
    b64 = base64.b64encode(raw_bytes).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _parse_access_placeholder(fmt: Any) -> str:
    """Extract placeholder text from MS Access Format strings such as `@;[Black]\"Search\"`."""
    if not fmt:
        return ""
    m = re.search(r'"([^"]+)"', str(fmt))
    return m.group(1).strip() if m else ""


def _is_access_visible(props: dict[str, Any]) -> bool:
    raw = str(props.get("Visible", "1")).strip().lower()
    return raw not in ("0", "false", "notdefault")


def _find_child_label(ctrl_node: dict[str, Any], palette: dict[int, str] | None = None) -> dict[str, Any] | None:
    pal = palette or _DEFAULT_OFFICE_THEME
    for ch in ctrl_node.get("children", []):
        if ch["type"] == "Label":
            p = ch["props"]
            cap = _clean_access_caption(p.get("Caption"))
            if cap:
                return {
                    "caption": cap,
                    "left_twips": _twips_int(p.get("Left"), -1),
                    "top_twips": _twips_int(p.get("Top"), -1),
                    "width_twips": _twips_int(p.get("Width"), 0),
                    "height_twips": _twips_int(p.get("Height"), 0),
                    "font_name": str(p.get("FontName") or ""),
                    "font_size": _twips_int(p.get("FontSize"), 9),
                    "font_weight": _twips_int(p.get("FontWeight"), 400),
                    "text_align": _twips_int(p.get("TextAlign"), 1),
                    "fore_color": _resolve_access_color(
                        p,
                        color_key="ForeColor",
                        theme_key="ForeThemeColorIndex",
                        tint_key="ForeTint",
                        shade_key="ForeShade",
                        palette=pal,
                    ),
                }
        nested = _find_child_label(ch, pal)
        if nested:
            return nested
    return None


def _find_child_label_caption(ctrl_node: dict[str, Any]) -> str | None:
    info = _find_child_label(ctrl_node)
    return info["caption"] if info else None


def _find_option_buttons(opt_group_node: dict[str, Any]) -> list[dict[str, Any]]:
    options: list[dict[str, Any]] = []

    def _walk(node: dict[str, Any]) -> None:
        for ch in node.get("children", []):
            if ch["type"] == "OptionButton":
                p = ch["props"]
                val = str(p.get("OptionValue") or len(options) + 1).strip()
                cap = _find_child_label_caption(ch) or str(p.get("Name") or f"Option {val}")
                options.append({"value": val, "label": cap})
            else:
                _walk(ch)

    _walk(opt_group_node)
    return options


def _resolve_combobox_lookup(
    row_source: str | None,
    row_source_type: str | None,
    tbl_by_legacy: dict[str, dict[str, Any]],
    qry_to_tbl: dict[str, str] | None = None,
    qry_by_legacy: dict[str, dict[str, Any]] | None = None,
) -> dict[str, str] | None:
    if not row_source:
        return None
    if row_source_type and row_source_type.lower() == "value list":
        return None
    rs = row_source.strip()
    qry_map = qry_to_tbl or {}
    q_by_leg = qry_by_legacy or {}

    def _lookup_tbl(name_key: str) -> dict[str, Any] | None:
        if name_key in tbl_by_legacy:
            return tbl_by_legacy[name_key]
        mapped = qry_map.get(name_key)
        if mapped and mapped.lower() in tbl_by_legacy:
            return tbl_by_legacy[mapped.lower()]
        return None

    def _extract_select_attrs(sql_text: str) -> list[str]:
        m_s = re.search(r"SELECT\s+(?:DISTINCT\s+)?(.+?)\s+FROM\b", sql_text, re.I | re.S)
        if not m_s:
            return []
        out_attrs: list[str] = []
        for expr in m_s.group(1).split(","):
            tok = expr.strip()
            if not tok or tok == "*" or tok.endswith(".*"):
                continue
            alias_m = re.search(r"\bAS\s+(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\s*$", tok, re.I)
            if alias_m:
                raw_col = (alias_m.group(1) or alias_m.group(2) or "").strip()
            else:
                if "." in tok:
                    tok = tok.rsplit(".", 1)[-1].strip()
                raw_col = tok.strip("[]").strip()
            if raw_col:
                out_attrs.append(to_slug(raw_col))
        return out_attrs

    # Direct saved-query reference (FIND-069: support query-backed ComboBoxes like qrycboEmployees)
    direct_key = rs.strip("[]").lower()
    if direct_key in q_by_leg:
        q_obj = q_by_leg[direct_key]
        q_attrs = _extract_select_attrs(str(q_obj.get("raw_sql") or ""))
        tbl = _lookup_tbl(direct_key)
        val_attr = q_attrs[0] if q_attrs else (tbl["pk_columns"][0].lower() if tbl else "id")
        lbl_attr = q_attrs[1] if len(q_attrs) >= 2 else val_attr
        res: dict[str, str] = {
            "query_slug": q_obj["slug"],
            "value_attr": val_attr,
            "label_attr": lbl_attr,
        }
        if tbl is not None:
            res["table_slug"] = tbl["slug"]
        return res

    # Direct table reference
    tbl = _lookup_tbl(direct_key)
    if tbl is not None:
        pk_attr = tbl["pk_columns"][0].lower()
        lbl_col = next((c["attr_name"] for c in tbl["columns"] if c["py_type"] == "str"), pk_attr)
        return {"table_slug": tbl["slug"], "value_attr": pk_attr, "label_attr": lbl_col}

    # SQL SELECT ... FROM [TableOrQuery]
    m_from = re.search(r"\bFROM\s+(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))", rs, re.I)
    if not m_from:
        return None
    tbl_name = (m_from.group(1) or m_from.group(2) or "").strip().lower()
    tbl = _lookup_tbl(tbl_name)
    if not tbl:
        if tbl_name in q_by_leg:
            q_obj = q_by_leg[tbl_name]
            q_attrs = _extract_select_attrs(rs) or _extract_select_attrs(str(q_obj.get("raw_sql") or ""))
            if q_attrs:
                return {
                    "query_slug": q_obj["slug"],
                    "value_attr": q_attrs[0],
                    "label_attr": q_attrs[1] if len(q_attrs) >= 2 else q_attrs[0],
                }
        return None
    col_by_legacy = {c["legacy_name"].lower(): c["attr_name"] for c in tbl["columns"]}
    col_by_target = {c["target_col"].lower(): c["attr_name"] for c in tbl["columns"]}
    pk_attr = tbl["pk_columns"][0].lower()

    m_sel = re.search(r"SELECT\s+(?:DISTINCT\s+)?(.+?)\s+FROM\b", rs, re.I | re.S)
    selected_attrs: list[str] = []
    if m_sel:
        for expr in m_sel.group(1).split(","):
            tok = expr.strip()
            # Strip alias or table prefix: [Tbl].[Col] -> Col
            tok = re.sub(r"\s+AS\s+.+$", "", tok, flags=re.I).strip()
            if "." in tok:
                tok = tok.rsplit(".", 1)[-1].strip()
            tok = tok.strip("[]").lower()
            if tok in col_by_legacy:
                selected_attrs.append(col_by_legacy[tok])
            elif tok in col_by_target:
                selected_attrs.append(col_by_target[tok])
    val_attr = selected_attrs[0] if selected_attrs else pk_attr
    lbl_attr = selected_attrs[1] if len(selected_attrs) >= 2 else (
        selected_attrs[0] if selected_attrs else next((c["attr_name"] for c in tbl["columns"] if c["py_type"] == "str"), pk_attr)
    )
    return {"table_slug": tbl["slug"], "value_attr": val_attr, "label_attr": lbl_attr}


def _infer_button_action(
    btn_name: str,
    caption: str,
    em_text: str,
    actions: list[str],
    form_slug_lookup: dict[str, str],
    report_slug_lookup: dict[str, str],
    hyperlink_address: str | None = None,
) -> dict[str, Any]:
    low_actions = [a.lower() for a in actions]
    low_name = btn_name.lower()
    low_cap = caption.lower()

    if hyperlink_address and hyperlink_address.strip():
        return {"kind": "hyperlink", "href": hyperlink_address.strip()}

    if "searchgo" in low_name:
        return {"kind": "search_go"}
    if "searchclear" in low_name:
        return {"kind": "search_clear"}
    if "showhide" in low_name or "show/hide" in low_cap:
        return {"kind": "show_hide_columns"}

    # Look for OpenForm argument in embedded macro
    if "openform" in low_actions:
        m_arg = re.search(r'Action\s*=\s*"OpenForm".*?Argument\s*=\s*"([^"]+)"', em_text, re.I | re.S)
        if not m_arg:
            m_arg = re.search(r'Action Name="OpenForm".*?Argument Name="FormName">([^<]+)<', em_text, re.I | re.S)
        if m_arg:
            target_raw = m_arg.group(1).strip()
            tslug = form_slug_lookup.get(target_raw.lower()) or to_slug(target_raw)
            is_add_mode = bool(
                re.search(r'Argument Name="DataMode">\s*Add\s*<', em_text, re.I)
                or low_cap.startswith("new ")
                or "cmdnew" in low_name
            )
            res: dict[str, Any] = {"kind": "open_form", "target_slug": tslug, "target_name": target_raw}
            if is_add_mode:
                res["data_mode"] = "add"
            return res

    if "openreport" in low_actions:
        m_arg = re.search(r'Action\s*=\s*"OpenReport".*?Argument\s*=\s*"([^"]+)"', em_text, re.I | re.S)
        if not m_arg:
            m_arg = re.search(r'Action Name="OpenReport".*?Argument Name="ReportName">([^<]+)<', em_text, re.I | re.S)
        if m_arg:
            target_raw = m_arg.group(1).strip()
            rslug = report_slug_lookup.get(target_raw.lower()) or to_slug(target_raw)
            return {"kind": "open_report", "target_slug": rslug, "target_name": target_raw}

    if "saveandnew" in low_name or ("save" in low_cap and "new" in low_cap):
        return {"kind": "save_and_new"}
    if "gotorecord" in low_actions and re.search(r'Argument\s*=\s*"5"|New', em_text, re.I):
        return {"kind": "new_record"}
    if "new" in low_cap and ("cmdnew" in low_name or low_cap.startswith("new ")):
        return {"kind": "new_record"}
    if "printout" in low_actions or low_cap == "print" or "cmdprint" in low_name:
        return {"kind": "print"}
    if "deleterecord" in low_actions or low_cap == "delete" or "cmddelete" in low_name:
        return {"kind": "delete_record"}
    if "close" in low_actions or "closewindow" in low_actions or low_cap == "close" or "cmdclose" in low_name:
        return {"kind": "close"}
    return {"kind": "custom"}


def _assign_spatial_grid_layout(
    items: list[dict[str, Any]],
    *,
    container_left: int,
    container_width: int,
) -> None:
    """Assign responsive 12-column x N-row CSS Grid coordinates from MS Access twips geometry.

    Preserves side-by-side multi-column groups, full-width spans, and tall multi-row panels
    (such as Notes or Description beside stacked single-line inputs) without pixel overlap.
    """
    if not items:
        return

    # Sort deterministically top-to-bottom, left-to-right
    ordered = sorted(
        items,
        key=lambda it: (
            it["top_twips"],
            it["box_left_twips"],
            it.get("tab_index", 999),
        ),
    )

    # Determine effective horizontal origin & span
    min_left = min(it["box_left_twips"] for it in ordered)
    max_right = max(it["box_right_twips"] for it in ordered)
    origin_x = min(container_left, min_left) if container_left > 0 else min_left
    span_w = max(container_width - max(0, origin_x - container_left), max_right - origin_x, 3600)

    # Build vertical row bands (cluster tops within 240 twips ~= 16px)
    row_tol = 240
    row_bands: list[int] = []
    for it in ordered:
        t = it["top_twips"]
        if not row_bands or (t - row_bands[-1]) > row_tol:
            row_bands.append(t)

    # Track occupied (row, col) cells to prevent any grid cell overlap
    occupied: set[tuple[int, int]] = set()

    for it in ordered:
        t = it["top_twips"]
        b = t + max(it["height_twips"], 280)

        # Find row_start (1-based)
        r_start = 1
        for idx, band_t in enumerate(row_bands):
            if abs(t - band_t) <= row_tol or t >= band_t:
                r_start = idx + 1

        # Find row_end (1-based exclusive) spanning any bands clearly covered by a tall control
        r_end = r_start + 1
        for idx in range(r_start, len(row_bands)):
            if row_bands[idx] + 120 < b:
                r_end = idx + 2
            else:
                break
        # Cap excessive row spans on decorative/oversized boxes
        r_end = min(r_end, r_start + 8)

        rel_l = max(0.0, (it["box_left_twips"] - origin_x) / span_w)
        rel_r = min(1.0, max(rel_l + 0.08, (it["box_right_twips"] - origin_x) / span_w))

        col_start = max(1, min(12, int(round(rel_l * 12)) + 1))
        col_end = max(col_start + 1, min(13, int(round(rel_r * 12)) + 1))

        # Stretch near-full-width controls cleanly across all 12 columns
        if (rel_r - rel_l) >= 0.72:
            col_start = 1
            col_end = 13
        elif (col_end - col_start) < 3 and col_start <= 10:
            col_end = min(13, col_start + 3)

        # Resolve any overlap with already-placed controls in overlapping rows
        def _collides(rs: int, re_: int, cs: int, ce: int) -> bool:
            return any((r, c) in occupied for r in range(rs, re_) for c in range(cs, ce))

        if _collides(r_start, r_end, col_start, col_end):
            # First try shifting right on the same row
            span = col_end - col_start
            shifted = False
            for cand_cs in range(col_start + 1, 13 - span + 2):
                cand_ce = min(13, cand_cs + span)
                if not _collides(r_start, r_end, cand_cs, cand_ce):
                    col_start, col_end = cand_cs, cand_ce
                    shifted = True
                    break
            if not shifted:
                # Try shrinking span slightly to fit remaining space on same row
                for cand_cs in range(1, 12):
                    if not _collides(r_start, r_end, cand_cs, min(13, cand_cs + 3)):
                        col_start = cand_cs
                        col_end = min(13, cand_cs + 3)
                        while col_end < 13 and not _collides(r_start, r_end, col_start, col_end + 1) and (col_end - col_start) < span:
                            col_end += 1
                        shifted = True
                        break
            if not shifted:
                # Drop to next free row below
                max_row = max((r for r, _ in occupied), default=r_start)
                r_span = r_end - r_start
                r_start = max_row + 1
                r_end = r_start + r_span

        for r in range(r_start, r_end):
            for c in range(col_start, col_end):
                occupied.add((r, c))

        it["grid_col_start"] = col_start
        it["grid_col_end"] = col_end
        it["grid_row_start"] = r_start
        it["grid_row_end"] = r_end


def _collect_nodes_by_type(node: dict[str, Any], types: set[str], out: list[dict[str, Any]]) -> None:
    if node["type"] in types:
        out.append(node)
    for ch in node.get("children", []):
        _collect_nodes_by_type(ch, types, out)


def _access_bool(props: dict[str, Any], key: str, *, default: bool) -> bool:
    """Decode MS Access form/control boolean properties, honoring `NotDefault` inversion (FIND-036)."""
    if key not in props:
        return default
    raw = str(props[key]).strip().lower()
    if raw == "notdefault":
        return not default
    if raw in ("0", "false", "no"):
        return False
    if raw in ("1", "-1", "true", "yes"):
        return True
    return default


def _extract_document_tabs_enabled(exports_dir: Path, overrides: dict[str, Any]) -> bool:
    """Resolve MS Access Document Tabs workspace mode (FIND-037).

    Defaults to True (MS Access Tabbed Documents mode) unless explicitly disabled
    in ir_overrides.json (`document_tabs: false`) or `dbs-properties.json`
    (`ShowDocumentTabs.Value == false`).
    """
    if "document_tabs" in overrides:
        return bool(overrides["document_tabs"])
    dbs_props_path = exports_dir / "dbs-properties.json"
    if dbs_props_path.is_file():
        try:
            props = json.loads(dbs_props_path.read_text(encoding="utf-8-sig", errors="replace"))
            items = props.get("Items", {})
            if isinstance(items, dict):
                sdt = items.get("ShowDocumentTabs")
                if isinstance(sdt, dict) and sdt.get("Value") is False:
                    return False
        except json.JSONDecodeError:
            pass
    return True


_NAV_TYPE_TO_GROUP: dict[int, str] = {
    1: "tables",
    6: "tables",
    5: "queries",
    -32768: "forms",
    -32764: "reports",
    -32766: "macros",
}


def _parse_nav_pane_categories(
    exports_dir: Path,
    local_tables: list[dict[str, Any]],
    catalog: dict[str, Any],
    overrides: dict[str, Any],
) -> dict[str, Any]:
    """Parse MS Access custom Navigation Pane categories/groups from nav-pane-groups.json (FIND-048)."""
    # Build lookup: (group_key, legacy_name_lower) -> canonical object slug
    item_lookup: dict[tuple[str, str], dict[str, str]] = {}
    all_keys_ordered: list[tuple[str, str]] = []
    for tbl in local_tables:
        key = ("tables", str(tbl["legacy_name"]).lower())
        item_lookup[key] = {"group_key": "tables", "slug": str(tbl["slug"]), "legacy_name": str(tbl["legacy_name"])}
        all_keys_ordered.append(key)
    for gkey in ("queries", "forms", "reports", "macros"):
        for obj in catalog.get(gkey, []):
            key = (gkey, str(obj["legacy_name"]).lower())
            item_lookup[key] = {"group_key": gkey, "slug": str(obj["slug"]), "legacy_name": str(obj["legacy_name"])}
            all_keys_ordered.append(key)

    nav_path = exports_dir / "nav-pane-groups.json"
    custom_categories: list[dict[str, Any]] = []
    if nav_path.is_file():
        try:
            raw = json.loads(nav_path.read_text(encoding="utf-8-sig", errors="replace"))
            cats_raw = raw.get("Items", {}).get("Categories", [])
            if isinstance(cats_raw, list):
                for cat in sorted(cats_raw, key=lambda c: int(c.get("Position", 0))):
                    cat_name = str(cat.get("Name") or "").strip()
                    if not cat_name:
                        continue
                    cat_id = f"cat_{to_slug(cat_name)}"
                    assigned_keys: set[tuple[str, str]] = set()
                    parsed_groups: list[dict[str, Any]] = []
                    unassigned_grp_meta: dict[str, Any] | None = None

                    for grp in sorted(cat.get("Groups", []), key=lambda g: int(g.get("Position", 0))):
                        gname = str(grp.get("Name") or "").strip()
                        if not gname:
                            continue
                        gslug = to_slug(gname)
                        if gname.lower() == "unassigned objects":
                            unassigned_grp_meta = {"key": gslug, "label": gname}
                            continue
                        resolved_items: list[dict[str, str]] = []
                        seen_in_group: set[tuple[str, str]] = set()
                        for o in sorted(grp.get("Objects", []), key=lambda x: int(x.get("Position", 0))):
                            try:
                                mtype = int(o.get("Type", 0))
                            except (TypeError, ValueError):
                                continue
                            gkey = _NAV_TYPE_TO_GROUP.get(mtype)
                            oname = str(o.get("Name") or "").strip()
                            if not gkey or not oname:
                                continue
                            lk = (gkey, oname.lower())
                            if lk in item_lookup and lk not in seen_in_group:
                                seen_in_group.add(lk)
                                assigned_keys.add(lk)
                                resolved_items.append(item_lookup[lk])
                        if resolved_items:
                            parsed_groups.append({"key": gslug, "label": gname, "items": resolved_items})

                    # Populate Unassigned Objects with any catalog items not placed in a custom group
                    unassigned_items = [item_lookup[k] for k in all_keys_ordered if k not in assigned_keys]
                    if unassigned_items:
                        u_key = unassigned_grp_meta["key"] if unassigned_grp_meta else "unassigned_objects"
                        u_lbl = unassigned_grp_meta["label"] if unassigned_grp_meta else "Unassigned Objects"
                        parsed_groups.append({"key": u_key, "label": u_lbl, "items": unassigned_items})

                    if parsed_groups:
                        custom_categories.append({"id": cat_id, "label": cat_name, "groups": parsed_groups})
        except json.JSONDecodeError:
            pass

    # Determine default active category from dbs-properties.json (NavPane Category == 4 -> Custom)
    default_cat = "object_type"
    if custom_categories:
        dbs_props_path = exports_dir / "dbs-properties.json"
        if dbs_props_path.is_file():
            try:
                props = json.loads(dbs_props_path.read_text(encoding="utf-8-sig", errors="replace"))
                items = props.get("Items", {})
                if isinstance(items, dict):
                    nav_cat_num = (items.get("NavPane Category") or {}).get("Value")
                    nav_cat_name = str((items.get("NavPane Category Name") or {}).get("Value") or "").strip()
                    if nav_cat_num == 4:
                        matched = next(
                            (c["id"] for c in custom_categories if c["label"].lower() == nav_cat_name.lower()),
                            custom_categories[0]["id"],
                        )
                        default_cat = matched
            except json.JSONDecodeError:
                pass

    if overrides.get("nav_pane_default_category"):
        default_cat = str(overrides["nav_pane_default_category"])

    return {
        "default_category": default_cat,
        "categories": custom_categories,
    }


def _extract_startup_main_form_slug(exports_dir: Path) -> str | None:
    """Return the primary landing form slug from StartUpForm or AutoExec.macro first OpenForm."""
    dbs_props_path = exports_dir / "dbs-properties.json"
    if dbs_props_path.is_file():
        try:
            props = json.loads(dbs_props_path.read_text(encoding="utf-8-sig", errors="replace"))
            items = props.get("Items", {})
            if isinstance(items, dict):
                sf = items.get("StartUpForm")
                if isinstance(sf, dict) and sf.get("Value"):
                    return to_slug(str(sf["Value"]).strip())
        except json.JSONDecodeError:
            pass

    autoexec_path = exports_dir / "macros" / "AutoExec.macro"
    if autoexec_path.is_file():
        text = autoexec_path.read_text(encoding="utf-8-sig", errors="replace")
        for block in re.findall(r"Begin\s*\r?\n(.*?)\r?\nEnd", text, re.S):
            if re.search(r'Condition\s*=', block):
                continue
            act_m = re.search(r'Action\s*=\s*"([^"]+)"', block)
            if act_m and act_m.group(1).strip().lower() == "openform":
                arg_m = re.search(r'Argument\s*=\s*"([^"]+)"', block)
                if arg_m and arg_m.group(1).strip():
                    return to_slug(arg_m.group(1).strip())
    return None


def parse_forms_ir(
    exports_dir: Path,
    local_tables: list[dict[str, Any]],
    queries_ir: list[dict[str, Any]],
    overrides: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    fdir = exports_dir / "forms"
    if not fdir.is_dir():
        return []

    overrides = overrides or {}
    form_layouts_ov: dict[str, str] = {
        str(k).lower(): str(v).lower() for k, v in (overrides.get("form_layouts") or {}).items()
    }
    forms_ov: dict[str, dict[str, Any]] = {
        str(k).lower(): v for k, v in (overrides.get("forms") or {}).items() if isinstance(v, dict)
    }

    tbl_by_legacy = {t["legacy_name"].lower(): t for t in local_tables}
    qry_to_tbl: dict[str, str] = {}
    qry_by_legacy: dict[str, dict[str, Any]] = {}
    for q in queries_ir:
        qry_by_legacy[q["legacy_name"].lower()] = q
        if len(q.get("referenced_tables", [])) == 1:
            qry_to_tbl[q["legacy_name"].lower()] = q["referenced_tables"][0]
    # Transitive resolution for single-source queries referencing another saved query (FIND-069)
    for _ in range(4):
        changed = False
        for q_key, target in list(qry_to_tbl.items()):
            t_low = target.lower()
            if t_low not in tbl_by_legacy and t_low in qry_to_tbl and qry_to_tbl[t_low] != target:
                qry_to_tbl[q_key] = qry_to_tbl[t_low]
                changed = True
        if not changed:
            break

    theme_palette = _load_office_theme_palette(exports_dir)
    all_form_files = sorted(fdir.glob("*.form"))
    form_slug_lookup = {ff.stem.lower(): to_slug(ff.stem) for ff in all_form_files}
    rdir = exports_dir / "reports"
    report_slug_lookup = (
        {rf.stem.lower(): to_slug(rf.stem) for rf in sorted(rdir.glob("*.report"))}
        if rdir.is_dir()
        else {}
    )

    forms_out: list[dict[str, Any]] = []
    for ff in all_form_files:
        text = ff.read_text(encoding="utf-8-sig", errors="replace")
        tree = parse_access_tree(text)
        form_nodes: list[dict[str, Any]] = []
        _collect_nodes_by_type(tree, {"Form"}, form_nodes)
        fnode = form_nodes[0] if form_nodes else tree
        props = fnode["props"]

        record_source = props.get("RecordSource") or None
        _f_ov_early = forms_ov.get(ff.stem.lower()) or forms_ov.get(to_slug(ff.stem)) or {}
        _tbl_ov_key = str(_f_ov_early.get("table") or _f_ov_early.get("resolved_table") or "").strip().lower()
        tbl_by_slug = {t["slug"].lower(): t for t in local_tables}
        resolved_tbl = None
        if _tbl_ov_key:
            resolved_tbl = tbl_by_legacy.get(_tbl_ov_key) or tbl_by_slug.get(_tbl_ov_key)
        if resolved_tbl is None and record_source:
            rs_key = record_source.strip().strip("[]").lower()
            if rs_key in tbl_by_legacy:
                resolved_tbl = tbl_by_legacy[rs_key]
            elif rs_key in qry_to_tbl and qry_to_tbl[rs_key].lower() in tbl_by_legacy:
                resolved_tbl = tbl_by_legacy[qry_to_tbl[rs_key].lower()]
        elif record_source:
            rs_key = record_source.strip().strip("[]").lower()

        col_lookup = (
            {c["legacy_name"].lower(): c for c in resolved_tbl["columns"]} if resolved_tbl else {}
        )

        form_width_twips = _twips_int(props.get("Width"), 10800)
        if form_width_twips <= 0:
            form_width_twips = 10800
        form_width_px = max(480, min(1400, _twips_to_px(form_width_twips)))

        # Extract form-level DefaultControl property templates (before Section / FormHeader / FormFooter)
        # so `NotDefault` on control instances inverts accurately against the form's DefaultControl baseline (FIND-065).
        default_ctrl_props: dict[str, dict[str, Any]] = {}
        for _fch in fnode.get("children", []):
            _cands = _fch.get("children", []) if _fch.get("type") == "Block" else [_fch]
            for _dc in _cands:
                _dct = _dc.get("type") or ""
                if _dct and _dct not in ("Section", "FormHeader", "FormFooter", "Block"):
                    default_ctrl_props[_dct] = _dc.get("props") or {}

        def _ctrl_bool(nprops: dict[str, Any], ntype: str, key: str, builtin_default: bool) -> bool:
            dc_props = default_ctrl_props.get(ntype) or {}
            base_default = _access_bool(dc_props, key, default=builtin_default)
            return _access_bool(nprops, key, default=base_default)

        # Parse controls strictly inside actual Section / FormHeader / FormFooter (skipping default style templates)
        sections_nodes: list[dict[str, Any]] = []
        _collect_nodes_by_type(fnode, {"Section", "FormHeader", "FormFooter"}, sections_nodes)

        section_meta: dict[str, dict[str, Any]] = {}
        controls: list[dict[str, Any]] = []
        header_controls: list[dict[str, Any]] = []
        standalone_labels: list[dict[str, Any]] = []
        shapes: list[dict[str, Any]] = []
        images: list[dict[str, Any]] = []
        subforms: list[dict[str, Any]] = []
        tabs: list[str] = []
        tab_pages_meta: dict[str, dict[str, int]] = {}
        tab_ctl_meta: dict[str, Any] | None = None
        buttons: list[dict[str, Any]] = []
        seen_controls: set[str] = set()

        def _walk_section(
            node: dict[str, Any],
            section_name: str,
            current_tab: str | None = None,
            inside_data_ctrl: bool = False,
        ) -> None:
            nonlocal tab_ctl_meta
            ntype = node["type"]
            nprops = node["props"]

            if ntype in ("Tab", "TabCtl"):
                tab_ctl_meta = {
                    "name": str(nprops.get("Name") or "TabCtl"),
                    "section": section_name,
                    "left_twips": _twips_int(nprops.get("Left"), 0),
                    "top_twips": _twips_int(nprops.get("Top"), 0),
                    "width_twips": _twips_int(nprops.get("Width"), form_width_twips),
                    "height_twips": _twips_int(nprops.get("Height"), 4800),
                    "left_px": _twips_to_px(_twips_int(nprops.get("Left"), 0)),
                    "top_px": _twips_to_px(_twips_int(nprops.get("Top"), 0)),
                    "width_px": _twips_to_px(_twips_int(nprops.get("Width"), form_width_twips)),
                    "height_px": _twips_to_px(_twips_int(nprops.get("Height"), 4800)),
                }
                for ch in node["children"]:
                    _walk_section(ch, section_name, current_tab, False)
                return

            if ntype == "Page":
                tab_label = _clean_access_caption(nprops.get("Caption") or nprops.get("Name") or "Tab") or "Tab"
                if tab_label not in tabs:
                    tabs.append(tab_label)
                tab_pages_meta[tab_label] = {
                    "left_twips": _twips_int(nprops.get("Left"), 0),
                    "top_twips": _twips_int(nprops.get("Top"), 0),
                    "width_twips": _twips_int(nprops.get("Width"), form_width_twips),
                    "height_twips": _twips_int(nprops.get("Height"), 4200),
                }
                for ch in node["children"]:
                    _walk_section(ch, section_name, tab_label, False)
                return

            if ntype in ("Rectangle", "Line"):
                vis = _ctrl_bool(nprops, ntype, "Visible", True)
                left_t = _twips_int(nprops.get("Left"), 0)
                top_t = _twips_int(nprops.get("Top"), 0)
                width_t = _twips_int(nprops.get("Width"), 0)
                height_t = _twips_int(nprops.get("Height"), 0)
                back_style = _twips_int(nprops.get("BackStyle"), 0)
                back_col = _resolve_access_color(
                    nprops,
                    color_key="BackColor",
                    theme_key="BackThemeColorIndex",
                    tint_key="BackTint",
                    shade_key="BackShade",
                    palette=theme_palette,
                )
                if back_style == 1 and not back_col:
                    back_col = "#ffffff"
                border_col = _resolve_access_color(
                    nprops,
                    color_key="BorderColor",
                    theme_key="BorderThemeColorIndex",
                    tint_key="BorderTint",
                    shade_key="BorderShade",
                    palette=theme_palette,
                )
                shapes.append(
                    {
                        "shape_type": ntype,
                        "name": str(nprops.get("Name") or f"{ntype}_{len(shapes)}"),
                        "section": section_name,
                        "tab_name": current_tab,
                        "visible": vis,
                        "left_twips": left_t,
                        "top_twips": top_t,
                        "width_twips": width_t,
                        "height_twips": height_t,
                        "left_px": _twips_to_px(left_t),
                        "top_px": _twips_to_px(top_t),
                        "width_px": _twips_to_px(width_t),
                        "height_px": _twips_to_px(height_t),
                        "horizontal_anchor": _twips_int(nprops.get("HorizontalAnchor"), 0),
                        "back_style": back_style,
                        "back_color": back_col if back_style == 1 else None,
                        "border_color": border_col,
                        "border_width": max(1, _twips_int(nprops.get("BorderWidth"), 1))
                        if (border_col or ntype == "Line" or width_t == 0 or height_t == 0)
                        else 0,
                    }
                )
                return

            if ntype == "Image":
                vis = _ctrl_bool(nprops, ntype, "Visible", True)
                left_t = _twips_int(nprops.get("Left"), 0)
                top_t = _twips_int(nprops.get("Top"), 0)
                width_t = _twips_int(nprops.get("Width"), 480)
                height_t = _twips_int(nprops.get("Height"), 480)
                data_uri = _extract_image_data_uri(nprops, exports_dir)
                if data_uri:
                    images.append(
                        {
                            "name": str(nprops.get("Name") or f"img_{len(images)}"),
                            "section": section_name,
                            "tab_name": current_tab,
                            "visible": vis,
                            "picture": str(nprops.get("Picture") or ""),
                            "data_uri": data_uri,
                            "left_twips": left_t,
                            "top_twips": top_t,
                            "width_twips": width_t,
                            "height_twips": height_t,
                            "left_px": _twips_to_px(left_t),
                            "top_px": _twips_to_px(top_t),
                            "width_px": max(16, _twips_to_px(width_t)),
                            "height_px": max(16, _twips_to_px(height_t)),
                            "horizontal_anchor": _twips_int(nprops.get("HorizontalAnchor"), 0),
                            "size_mode": _twips_int(nprops.get("SizeMode"), 3),
                        }
                    )
                return

            if ntype in ("TextBox", "ComboBox", "ListBox", "CheckBox", "OptionGroup"):
                cs = nprops.get("ControlSource")
                cname = str(nprops.get("Name") or cs or f"{ntype}_{len(controls)}")
                visible = _ctrl_bool(nprops, ntype, "Visible", True)
                ctrl_locked = _ctrl_bool(nprops, ntype, "Locked", False)
                ctrl_enabled = _ctrl_bool(nprops, ntype, "Enabled", True)
                left_t = _twips_int(nprops.get("Left"), 0)
                top_t = _twips_int(nprops.get("Top"), 0)
                width_t = _twips_int(nprops.get("Width"), 2400 if ntype != "CheckBox" else 260)
                height_t = _twips_int(nprops.get("Height"), 315 if ntype != "CheckBox" else 260)
                lbl_info = _find_child_label(node, theme_palette)
                h_anchor = _twips_int(nprops.get("HorizontalAnchor"), 0)
                ctrl_fore = _resolve_access_color(
                    nprops,
                    color_key="ForeColor",
                    theme_key="ForeThemeColorIndex",
                    tint_key="ForeTint",
                    shade_key="ForeShade",
                    palette=theme_palette,
                )
                ctrl_back = _resolve_access_color(
                    nprops,
                    color_key="BackColor",
                    theme_key="BackThemeColorIndex",
                    tint_key="BackTint",
                    shade_key="BackShade",
                    palette=theme_palette,
                )
                ctrl_back_style = _twips_int(nprops.get("BackStyle"), 1)

                if not cs and section_name == "FormHeader" and visible:
                    low_cn = cname.lower()
                    role = (
                        "search_box"
                        if "search" in low_cn
                        else (
                            "show_retired"
                            if "retired" in low_cn
                            else ("go_to_record" if "goto" in low_cn else "unbound")
                        )
                    )
                    header_controls.append(
                        {
                            "control_type": ntype,
                            "name": cname,
                            "role": role,
                            "option_buttons": _find_option_buttons(node) if ntype == "OptionGroup" else [],
                            "caption": lbl_info["caption"] if lbl_info else _clean_access_caption(cname),
                            "placeholder": _parse_access_placeholder(nprops.get("Format"))
                            or ("Search" if role == "search_box" else ""),
                            "tooltip": str(nprops.get("ControlTipText") or ""),
                            "section": section_name,
                            "visible": visible,
                            "left_twips": left_t,
                            "top_twips": top_t,
                            "width_twips": width_t,
                            "height_twips": height_t,
                            "left_px": _twips_to_px(left_t),
                            "top_px": _twips_to_px(top_t),
                            "width_px": max(20 if ntype == "CheckBox" else 60, _twips_to_px(width_t)),
                            "height_px": max(18 if ntype == "CheckBox" else 22, _twips_to_px(height_t)),
                            "horizontal_anchor": h_anchor,
                            "fore_color": ctrl_fore,
                            "back_color": ctrl_back,
                            "back_style": ctrl_back_style,
                            "font_name": str(nprops.get("FontName") or ""),
                            "font_size": _twips_int(nprops.get("FontSize"), 10),
                            "label_geom": (
                                {
                                    "left_px": _twips_to_px(lbl_info["left_twips"]),
                                    "top_px": _twips_to_px(lbl_info["top_twips"]),
                                    "width_px": max(40, _twips_to_px(lbl_info["width_twips"])),
                                    "height_px": max(20, _twips_to_px(lbl_info["height_twips"])),
                                    "font_name": lbl_info.get("font_name") or "",
                                    "font_size": lbl_info.get("font_size") or 10,
                                    "font_weight": lbl_info.get("font_weight") or 400,
                                    "text_align": lbl_info.get("text_align") or 1,
                                    "fore_color": lbl_info.get("fore_color"),
                                }
                                if lbl_info and lbl_info["left_twips"] >= 0
                                else None
                            ),
                        }
                    )
                    return

                if (
                    cs
                    or ntype in ("CheckBox", "ComboBox", "ListBox")
                    or (ntype == "TextBox" and cname.lower().startswith("txt"))
                ) and cname.lower() not in seen_controls:
                    seen_controls.add(cname.lower())
                    cs_clean = str(cs).strip() if cs else ("ShowWelcome" if cname.lower() == "chkshowwelcome" else "")
                    is_calc = cs_clean.startswith("=")
                    matched_col = col_lookup.get(cs_clean.strip("[]").lower()) if (not is_calc and cs_clean) else None
                    if matched_col is None and not is_calc:
                        derived_attr = _field_attr(cs_clean or cname) or None
                    else:
                        derived_attr = None
                    rs_type = str(nprops.get("RowSourceType") or "")
                    row_src = nprops.get("RowSource") or None
                    vlist = (
                        parse_value_list(str(row_src or ""))
                        if rs_type.lower() == "value list"
                        else (matched_col["value_list"] if matched_col else [])
                    )
                    lookup_info = (
                        _resolve_combobox_lookup(
                            str(row_src) if row_src else None,
                            rs_type,
                            tbl_by_legacy,
                            qry_to_tbl=qry_to_tbl,
                            qry_by_legacy=qry_by_legacy,
                        )
                        if ntype in ("ComboBox", "ListBox") and not vlist
                        else None
                    )
                    caption = (lbl_info["caption"] if lbl_info else None) or (
                        matched_col["label"] if matched_col else cs_clean
                    )
                    py_type = matched_col["py_type"] if matched_col else "str"
                    jet_type = matched_col["jet_type"] if matched_col else ""
                    bool_flag = matched_col["boolean_neg1_to_1"] if matched_col else False
                    opt_buttons = _find_option_buttons(node) if ntype == "OptionGroup" else []

                    if is_calc:
                        widget_type = "readonly"
                    elif ntype == "CheckBox" or bool_flag:
                        widget_type = "checkbox"
                    elif ntype == "OptionGroup" and opt_buttons:
                        widget_type = "radio"
                    elif ntype in ("ComboBox", "ListBox") and (vlist or lookup_info):
                        widget_type = "select"
                    elif py_type == "datetime":
                        widget_type = "date"
                    elif py_type in ("int", "Decimal", "float"):
                        widget_type = "number"
                    elif height_t >= 560 or jet_type.lower() in ("memo", "longtext", "ntext"):
                        widget_type = "textarea"
                    else:
                        widget_type = "text"

                    textarea_rows = max(3, min(10, round(height_t / 280))) if widget_type == "textarea" else 1

                    # Bounding box includes attached child label when positioned on same horizontal band
                    box_left = left_t
                    box_right = left_t + max(width_t, 360)
                    if lbl_info and lbl_info["left_twips"] >= 0:
                        if abs(lbl_info["top_twips"] - top_t) <= 450:
                            box_left = min(box_left, lbl_info["left_twips"])
                            box_right = max(box_right, lbl_info["left_twips"] + lbl_info["width_twips"])

                    raw_col_ord = str(nprops.get("ColumnOrder", "")).strip()
                    col_order = int(raw_col_ord) if raw_col_ord.isdigit() else None
                    col_hidden = _access_bool(nprops, "ColumnHidden", default=False)
                    col_w_twips = _twips_int(nprops.get("ColumnWidth"), 0)
                    col_w_px = max(64, _twips_to_px(col_w_twips)) if col_w_twips > 0 else None
                    agg_type = {
                        "0": "sum",
                        "1": "avg",
                        "2": "count",
                        "3": "min",
                        "4": "max",
                    }.get(str(nprops.get("AggregateType", "")).strip())
                    is_open_link = bool(
                        is_calc
                        and ("open" in cname.lower() or '"open"' in cs_clean.lower())
                    )

                    ctrl_events = [
                        ev
                        for ev in (
                            "BeforeUpdate",
                            "AfterUpdate",
                            "OnChange",
                            "OnDblClick",
                            "OnClick",
                            "OnGotFocus",
                            "OnLostFocus",
                        )
                        if nprops.get(ev) or nprops.get(f"{ev}EmMacro")
                    ]

                    controls.append(
                        {
                            "control_type": ntype,
                            "widget_type": widget_type,
                            "textarea_rows": textarea_rows,
                            "rich_text": str(nprops.get("TextFormat") or "").strip() == "1",
                            "name": cname,
                            "control_source": cs_clean,
                            "attr_name": (matched_col["attr_name"] if matched_col else derived_attr),
                            "caption": caption,
                            "section": section_name,
                            "tab_name": current_tab,
                            "visible": visible,
                            "locked": ctrl_locked,
                            "enabled": ctrl_enabled,
                            "tab_index": int(nprops["TabIndex"]) if str(nprops.get("TabIndex", "")).isdigit() else 999,
                            "is_calculated": is_calc,
                            "is_open_link": is_open_link,
                            "column_order": col_order,
                            "column_hidden": col_hidden,
                            "column_width_twips": col_w_twips if col_w_twips > 0 else None,
                            "column_width_px": col_w_px,
                            "aggregate_type": agg_type,
                            "status_bar_text": str(nprops.get("StatusBarText") or "").strip() or None,
                            "control_tip_text": str(nprops.get("ControlTipText") or "").strip() or None,
                            "input_mask": str(nprops.get("InputMask") or "").strip() or (matched_col.get("input_mask") if matched_col else None),
                            "format": str(nprops.get("Format") or "").strip() or (matched_col.get("format") if matched_col else None),
                            "events": ctrl_events,
                            "py_type": py_type,
                            "nullable": matched_col["nullable"] if matched_col else True,
                            "boolean_neg1_to_1": bool_flag,
                            "value_list": vlist,
                            "lookup_source": lookup_info,
                            "option_buttons": opt_buttons,
                            "row_source_type": rs_type or None,
                            "row_source": row_src,
                            "left_twips": left_t,
                            "top_twips": top_t,
                            "width_twips": width_t,
                            "height_twips": height_t,
                            "left_px": _twips_to_px(left_t),
                            "top_px": _twips_to_px(top_t),
                            "width_px": max(22 if ntype == "CheckBox" else 48, _twips_to_px(width_t)),
                            "height_px": max(20 if ntype == "CheckBox" else 22, _twips_to_px(height_t)),
                            "horizontal_anchor": h_anchor,
                            "fore_color": ctrl_fore,
                            "back_color": ctrl_back,
                            "back_style": ctrl_back_style,
                            "font_name": str(nprops.get("FontName") or ""),
                            "font_size": _twips_int(nprops.get("FontSize"), 10),
                            "label_geom": (
                                {
                                    "left_px": _twips_to_px(lbl_info["left_twips"]),
                                    "top_px": _twips_to_px(lbl_info["top_twips"]),
                                    "width_px": max(40, _twips_to_px(lbl_info["width_twips"])),
                                    "height_px": max(20, _twips_to_px(lbl_info["height_twips"])),
                                    "font_name": lbl_info.get("font_name") or "",
                                    "font_size": lbl_info.get("font_size") or 9,
                                    "font_weight": lbl_info.get("font_weight") or 400,
                                    "text_align": lbl_info.get("text_align") or 1,
                                    "fore_color": lbl_info.get("fore_color"),
                                }
                                if lbl_info and lbl_info["left_twips"] >= 0
                                else None
                            ),
                            "box_left_twips": box_left,
                            "box_right_twips": box_right,
                        }
                    )
                # Do not treat attached child Label inside a data control as standalone
                return

            if ntype == "Subform":
                so = str(nprops.get("SourceObject") or "").replace("Form.", "").strip()
                sf_name = str(nprops.get("Name") or so)
                if not so:
                    # Support ir_overrides.json forms.<slug>.subform_sources for VBA late-bound tabs (FIND-069)
                    _f_ov_early = forms_ov.get(ff.stem.lower()) or forms_ov.get(to_slug(ff.stem)) or {}
                    _sf_ov = {
                        str(k).lower(): str(v).replace("Form.", "").strip()
                        for k, v in (_f_ov_early.get("subform_sources") or {}).items()
                        if v
                    }
                    so = _sf_ov.get(sf_name.lower(), "")
                if so:
                    left_t = _twips_int(nprops.get("Left"), 0)
                    top_t = _twips_int(nprops.get("Top"), 0)
                    width_t = _twips_int(nprops.get("Width"), form_width_twips)
                    height_t = _twips_int(nprops.get("Height"), 3600)
                    subforms.append(
                        {
                            "name": sf_name or so,
                            "source_object": so,
                            "source_slug": to_slug(so),
                            "section": section_name,
                            "tab_name": current_tab,
                            "visible": _ctrl_bool(nprops, ntype, "Visible", True),
                            "link_master_fields": nprops.get("LinkMasterFields") or None,
                            "link_child_fields": nprops.get("LinkChildFields") or None,
                            "left_twips": left_t,
                            "top_twips": top_t,
                            "width_twips": width_t,
                            "height_twips": height_t,
                            "left_px": _twips_to_px(left_t),
                            "top_px": _twips_to_px(top_t),
                            "width_px": max(240, _twips_to_px(width_t)),
                            "height_px": max(160, _twips_to_px(height_t)),
                            "box_left_twips": left_t,
                            "box_right_twips": left_t + width_t,
                        }
                    )
                return

            if ntype == "CommandButton":
                cap = _clean_access_caption(nprops.get("Caption") or "")
                bname = str(nprops.get("Name") or cap or f"btn_{len(buttons)}")
                em = str(nprops.get("OnClickEmMacro") or "")
                on_click = str(nprops.get("OnClick") or "")
                hyperlink_addr = str(nprops.get("HyperlinkAddress") or "").strip()
                actions = re.findall(r'Action\s*=\s*"([^"]+)"', em) + re.findall(r'Action Name="([^"]+)"', em)
                com_flags = [a for a in actions if a.lower() in COM_MACRO_ACTIONS]
                if "583" in em or "584" in em:
                    com_flags.append("OutlookRunCommand")
                if cap or hyperlink_addr or actions or on_click:
                    left_t = _twips_int(nprops.get("Left"), 0)
                    top_t = _twips_int(nprops.get("Top"), 0)
                    width_t = _twips_int(nprops.get("Width"), 1440)
                    height_t = _twips_int(nprops.get("Height"), 360)
                    b_back_style = _twips_int(nprops.get("BackStyle"), 1)
                    b_back_col = _resolve_access_color(
                        nprops,
                        color_key="BackColor",
                        theme_key="BackThemeColorIndex",
                        tint_key="BackTint",
                        shade_key="BackShade",
                        palette=theme_palette,
                    )
                    b_fore_col = _resolve_access_color(
                        nprops,
                        color_key="ForeColor",
                        theme_key="ForeThemeColorIndex",
                        tint_key="ForeTint",
                        shade_key="ForeShade",
                        palette=theme_palette,
                    )
                    b_hover_col = _resolve_access_color(
                        nprops,
                        color_key="HoverColor",
                        theme_key="HoverThemeColorIndex",
                        tint_key="HoverTint",
                        shade_key="HoverShade",
                        palette=theme_palette,
                    )
                    buttons.append(
                        {
                            "name": bname,
                            "caption": cap,
                            "tooltip": str(nprops.get("ControlTipText") or ""),
                            "hyperlink_address": hyperlink_addr or None,
                            "section": section_name,
                            "tab_name": current_tab,
                            "visible": _ctrl_bool(nprops, ntype, "Visible", True),
                            "macro_actions": sorted(set(actions)),
                            "com_traps": sorted(set(com_flags)),
                            "access_dirty_save": bool(re.search(r'Argument\s*=\s*"97"|SaveRecord', em, re.I)),
                            "ui_action": _infer_button_action(
                                bname,
                                cap,
                                em,
                                actions,
                                form_slug_lookup,
                                report_slug_lookup,
                                hyperlink_address=hyperlink_addr or None,
                            ),
                            "left_twips": left_t,
                            "top_twips": top_t,
                            "width_twips": width_t,
                            "height_twips": height_t,
                            "left_px": _twips_to_px(left_t),
                            "top_px": _twips_to_px(top_t),
                            "width_px": max(24 if not cap else 64, _twips_to_px(width_t)),
                            "height_px": max(24, _twips_to_px(height_t)),
                            "horizontal_anchor": _twips_int(nprops.get("HorizontalAnchor"), 0),
                            "back_style": b_back_style,
                            "back_color": b_back_col if b_back_style != 0 else None,
                            "fore_color": b_fore_col,
                            "hover_color": b_hover_col,
                            "font_name": str(nprops.get("FontName") or ""),
                            "font_size": _twips_int(nprops.get("FontSize"), 10),
                            "font_weight": _twips_int(nprops.get("FontWeight"), 400),
                            "font_underline": _access_bool(nprops, "FontUnderline", default=False),
                            "alignment": _twips_int(nprops.get("Alignment"), 0),
                            "box_left_twips": left_t,
                            "box_right_twips": left_t + width_t,
                        }
                    )
                return

            if ntype == "Label" and not inside_data_ctrl:
                cap = _clean_access_caption(nprops.get("Caption") or "")
                lname = str(nprops.get("Name") or "")
                # Skip empty, symbol-font glyphs (Wingdings/Webdings), or lone punctuation other than #, $, %
                font_lower = str(nprops.get("FontName") or "").strip().lower()
                is_symbol_font = any(s in font_lower for s in ("wingdings", "webdings", "symbol", "marlett"))
                if cap and not is_symbol_font and (len(cap) > 1 or cap.isalnum() or cap in ("#", "$", "%")):
                    left_t = _twips_int(nprops.get("Left"), 0)
                    top_t = _twips_int(nprops.get("Top"), 0)
                    width_t = _twips_int(nprops.get("Width"), 2400)
                    height_t = _twips_int(nprops.get("Height"), 360)
                    l_back_style = _twips_int(nprops.get("BackStyle"), 0)
                    standalone_labels.append(
                        {
                            "name": lname,
                            "caption": cap,
                            "section": section_name,
                            "tab_name": current_tab,
                            "visible": _ctrl_bool(nprops, ntype, "Visible", True),
                            "is_title": lname.lower() == "auto_title0",
                            "font_name": str(nprops.get("FontName") or ""),
                            "font_size": _twips_int(nprops.get("FontSize"), 10),
                            "font_weight": _twips_int(nprops.get("FontWeight"), 400),
                            "font_underline": _access_bool(nprops, "FontUnderline", default=False),
                            "text_align": _twips_int(nprops.get("TextAlign"), 1),
                            "fore_color": _resolve_access_color(
                                nprops,
                                color_key="ForeColor",
                                theme_key="ForeThemeColorIndex",
                                tint_key="ForeTint",
                                shade_key="ForeShade",
                                palette=theme_palette,
                            ),
                            "back_color": (
                                _resolve_access_color(
                                    nprops,
                                    color_key="BackColor",
                                    theme_key="BackThemeColorIndex",
                                    tint_key="BackTint",
                                    shade_key="BackShade",
                                    palette=theme_palette,
                                )
                                if l_back_style == 1
                                else None
                            ),
                            "left_twips": left_t,
                            "top_twips": top_t,
                            "width_twips": width_t,
                            "height_twips": height_t,
                            "left_px": _twips_to_px(left_t),
                            "top_px": _twips_to_px(top_t),
                            "width_px": max(48, _twips_to_px(width_t)),
                            "height_px": max(20, _twips_to_px(height_t)),
                            "horizontal_anchor": _twips_int(nprops.get("HorizontalAnchor"), 0),
                            "box_left_twips": left_t,
                            "box_right_twips": left_t + width_t,
                        }
                    )
                return

            for ch in node["children"]:
                _walk_section(ch, section_name, current_tab, inside_data_ctrl)

        for sec in sections_nodes:
            sec_raw_name = str(sec["props"].get("Name") or sec["type"])
            if sec["type"] == "FormHeader" or sec_raw_name.lower() == "formheader":
                sec_key = "FormHeader"
            elif sec["type"] == "FormFooter" or sec_raw_name.lower() == "formfooter":
                sec_key = "FormFooter"
            else:
                sec_key = "Detail"
            h_twips = _twips_int(sec["props"].get("Height"), 0)
            sec_bg = _resolve_access_color(
                sec["props"],
                color_key="BackColor",
                theme_key="BackThemeColorIndex",
                tint_key="BackTint",
                shade_key="BackShade",
                palette=theme_palette,
            )
            section_meta[sec_key] = {
                "height_twips": h_twips,
                "height_px": _twips_to_px(h_twips),
                "visible": _is_access_visible(sec["props"]),
                "back_color": sec_bg,
            }
            _walk_section(sec, sec_key)

        # Compute spatial 12-column CSS Grid placement per (section, tab_name) container
        tab_top_twips = tab_ctl_meta["top_twips"] if tab_ctl_meta else None
        containers: dict[tuple[str, str | None, str], list[dict[str, Any]]] = {}
        for ctrl in controls:
            if not ctrl["visible"]:
                continue
            band = "body"
            if ctrl["section"] == "Detail" and ctrl["tab_name"] is None and tab_top_twips is not None:
                band = "pre_tab" if ctrl["top_twips"] < tab_top_twips else "post_tab"
            ctrl["detail_band"] = band
            containers.setdefault((ctrl["section"], ctrl["tab_name"], band), []).append(ctrl)
        for lbl in standalone_labels:
            if not lbl["visible"] or lbl["is_title"] or lbl["section"] == "FormHeader":
                continue
            band = "body"
            if lbl["section"] == "Detail" and lbl["tab_name"] is None and tab_top_twips is not None:
                band = "pre_tab" if lbl["top_twips"] < tab_top_twips else "post_tab"
            lbl["detail_band"] = band
            containers.setdefault((lbl["section"], lbl["tab_name"], band), []).append(lbl)
        for sf in subforms:
            if not sf["visible"]:
                continue
            band = "body"
            if sf["section"] == "Detail" and sf["tab_name"] is None and tab_top_twips is not None:
                band = "pre_tab" if sf["top_twips"] < tab_top_twips else "post_tab"
            sf["detail_band"] = band
            containers.setdefault((sf["section"], sf["tab_name"], band), []).append(sf)

        for (sec_key, tab_key, _band), grp in containers.items():
            pm = tab_pages_meta.get(tab_key or "")
            c_left = pm["left_twips"] if pm and pm["left_twips"] > 0 else 0
            c_width = pm["width_twips"] if pm and pm["width_twips"] > 1200 else form_width_twips
            _assign_spatial_grid_layout(grp, container_left=c_left, container_width=c_width)

        # Sort controls & buttons deterministically for clean rendering
        controls.sort(
            key=lambda c: (
                0 if c["section"] == "FormHeader" else (1 if c["section"] == "Detail" else 2),
                tabs.index(c["tab_name"]) if c["tab_name"] in tabs else -1,
                c.get("grid_row_start", 999),
                c.get("grid_col_start", 999),
                c["tab_index"],
            )
        )
        buttons.sort(key=lambda b: (b["section"], b["top_twips"], b["left_twips"]))

        # Apply per-form overrides (FIND-038: High-Fidelity Original Canvas is the default; "grid" opt-in)
        fslug = to_slug(ff.stem)
        f_ov = forms_ov.get(ff.stem.lower()) or forms_ov.get(fslug) or {}
        layout_mode = str(
            f_ov.get("layout_mode")
            or form_layouts_ov.get(ff.stem.lower())
            or form_layouts_ov.get(fslug)
            or "canvas"
        ).lower()
        if layout_mode not in ("grid", "canvas"):
            layout_mode = "canvas"

        default_view = int(
            f_ov["default_view"]
            if "default_view" in f_ov
            else (int(props["DefaultView"]) if str(props.get("DefaultView", "")).isdigit() else 0)
        )
        split_orient = int(
            f_ov["split_form_orientation"]
            if "split_form_orientation" in f_ov
            else (
                int(props["SplitFormOrientation"])
                if str(props.get("SplitFormOrientation", "")).isdigit()
                else 1
            )
        )

        split_size_twips = _twips_int(props.get("SplitFormSize"), 0)
        split_splitter_bar = str(props.get("SplitFormSplitterBar", "1")).strip().lower() not in (
            "0",
            "false",
            "notdefault",
        )
        detail_sec_visible = bool((section_meta.get("Detail") or {}).get("visible", True))
        header_h_twips = int((section_meta.get("FormHeader") or {}).get("height_twips") or 0)
        inferred_detail_hidden = default_view == 5 and (
            (not detail_sec_visible)
            or (
                not split_splitter_bar
                and split_size_twips > 0
                and header_h_twips > 0
                and split_size_twips <= header_h_twips + 120
            )
        )
        detail_pane_hidden = (
            not bool(f_ov["show_detail_pane"])
            if "show_detail_pane" in f_ov
            else inferred_detail_hidden
        )

        button_actions_ov = {
            str(k).lower(): v
            for k, v in (overrides.get("button_actions") or {}).items()
            if isinstance(v, dict)
        }
        for btn in buttons:
            _bname = str(btn.get("name") or "").lower()
            _bov = button_actions_ov.get(f"{ff.stem}.{_bname}".lower()) or button_actions_ov.get(f"{fslug}.{_bname}")
            if _bov:
                btn["ui_action"] = {**(btn.get("ui_action") or {}), **_bov}
        # Runtime-visible buttons (e.g. Access Form_Current toggles Visible for
        # controls stored as Valid=NotDefault) can be explicitly kept visible
        # through generic ir_overrides.json forms.<slug>.force_visible_buttons (FIND-071).
        _force_visible_buttons = {
            str(_fv).strip().lower()
            for _fv in (f_ov.get("force_visible_buttons") or [])
            if str(_fv).strip()
        }
        if _force_visible_buttons:
            for btn in buttons:
                if str(btn.get("name") or "").lower() in _force_visible_buttons:
                    btn["visible"] = True
        # Read companion forms/<Name>.json for decoded ConditionalFormatting and print settings (FIND-051)
        form_cond_fmt: Any = None
        form_page_setup: dict[str, Any] | None = None
        f_json_path = ff.with_suffix(".json")
        if f_json_path.is_file():
            try:
                fj_items = (json.loads(f_json_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
                if isinstance(fj_items, dict):
                    if fj_items.get("ConditionalFormatting"):
                        form_cond_fmt = fj_items["ConditionalFormatting"]
                    pr = fj_items.get("Printer") if isinstance(fj_items.get("Printer"), dict) else {}
                    mg = fj_items.get("Margins") if isinstance(fj_items.get("Margins"), dict) else {}
                    if pr or mg:
                        form_page_setup = {
                            "orientation": str(pr.get("Orientation") or "").strip().lower() or None,
                            "paper_size": str(pr.get("PaperSize") or "Letter").strip(),
                            "left_in": mg.get("LeftMargin"),
                            "top_in": mg.get("TopMargin"),
                            "right_in": mg.get("RightMargin"),
                            "bottom_in": mg.get("BotMargin"),
                        }
            except (ValueError, TypeError):
                pass

        form_events = [
            ev
            for ev in ("OnOpen", "OnLoad", "OnCurrent", "BeforeUpdate", "AfterUpdate", "OnClose")
            if props.get(ev) or props.get(f"{ev}EmMacro")
        ]

        forms_out.append(
            {
                "legacy_name": ff.stem,
                "slug": fslug,
                "label": str(f_ov.get("label") or "").strip() or _clean_access_caption(props.get("Caption") or ff.stem) or ff.stem,
                "record_source": record_source,
                "resolved_query_slug": (
                    qry_by_legacy.get(rs_key, {}).get("slug") if record_source and "rs_key" in locals() else None
                ),
                "resolved_table_slug": resolved_tbl["slug"] if resolved_tbl else None,
                "layout_mode": layout_mode,
                "form_width_twips": form_width_twips,
                "form_width_px": form_width_px,
                "default_view": default_view,
                "split_form_orientation": split_orient,
                "split_form_size_twips": split_size_twips,
                "split_form_splitter_bar": split_splitter_bar,
                "detail_pane_hidden": detail_pane_hidden,
                "is_continuous": bool(
                    record_source
                    and (
                        detail_pane_hidden
                        or (default_view in (1, 2) and resolved_tbl is None)
                        or (
                            not f_ov.get("layout_mode")
                            and default_view == 0
                            and int((section_meta.get("Detail") or {}).get("height_twips") or 0) <= 600
                        )
                    )
                ),
                "detail_form_slug": (
                    str(f_ov.get("detail_form_slug") or f_ov.get("detail_form") or "").strip() or None
                ),
                "detail_pk_attr": str(f_ov.get("detail_pk_attr") or "").strip() or None,
                "close_target_form_slug": (
                    str(f_ov.get("close_target_form_slug") or f_ov.get("close_target_form") or "").strip() or None
                ),
                "sections": section_meta,
                "popup": _access_bool(props, "PopUp", default=False),
                "modal": _access_bool(props, "Modal", default=False),
                "navigation_buttons": (
                    bool(f_ov["navigation_buttons"])
                    if "navigation_buttons" in f_ov
                    else _access_bool(props, "NavigationButtons", default=True)
                ),
                "navigation_caption": _clean_access_caption(props.get("NavigationCaption") or ""),
                "allow_edits": _access_bool(props, "AllowEdits", default=True),
                "allow_additions": _access_bool(props, "AllowAdditions", default=True),
                "allow_deletions": _access_bool(props, "AllowDeletions", default=True),
                "allow_filters": _access_bool(props, "AllowFilters", default=True),
                "data_entry": _access_bool(props, "DataEntry", default=False),
                "form_filter": str(props.get("Filter") or "").strip() or None,
                "filter_on_load": _access_bool(props, "FilterOnLoad", default=False),
                "order_by": str(props.get("OrderBy") or "").strip() or None,
                "order_by_on_load": _access_bool(props, "OrderByOnLoad", default=False),
                "totals_row": _access_bool(props, "TotalsRow", default=False),
                "form_events": form_events,
                "conditional_formatting": form_cond_fmt,
                "page_setup": form_page_setup,
                "dynamic_labels": dict(f_ov.get("dynamic_labels") or {}),
                "control_styles": dict(f_ov.get("control_styles") or {}),
                "column_titles": dict(f_ov.get("column_titles") or {}),
                "grid_height": str(f_ov.get("grid_height") or "").strip() or None,
                "show_grid_header": f_ov.get("show_grid_header") if "show_grid_header" in f_ov else None,
                "option_group_modes": (
                    f_ov.get("option_group_modes")
                    if isinstance(f_ov.get("option_group_modes"), dict)
                    else None
                ),
                "has_code_behind": (fdir / f"{ff.stem}.cls").exists(),
                "tab_ctl": tab_ctl_meta,
                "tabs": tabs,
                "controls": controls,
                "header_controls": header_controls,
                "labels": standalone_labels,
                "shapes": shapes,
                "images": images,
                "subforms": subforms,
                "buttons": buttons,
                "min_role": "viewer",
                "source_file": ff.relative_to(exports_dir).as_posix(),
            }
        )

    # Resolve subform child table / FK attributes AND linked detail/close-target forms (FIND-031 / FIND-036)
    startup_main_slug = _extract_startup_main_form_slug(exports_dir)
    form_by_slug = {f["slug"]: f for f in forms_out}
    for f in forms_out:
        if f.get("detail_pane_hidden"):
            for btn in f.get("buttons", []):
                ua = btn.get("ui_action") or {}
                if ua.get("kind") == "open_form" and ua.get("target_slug"):
                    tgt = form_by_slug.get(ua["target_slug"])
                    if (
                        tgt
                        and tgt["slug"] != f["slug"]
                        and tgt.get("resolved_table_slug") == f.get("resolved_table_slug")
                        and int(tgt.get("default_view", 0)) == 0
                    ):
                        f["detail_form_slug"] = tgt["slug"]
                        tgt["close_target_form_slug"] = f["slug"]
                        break
        elif int(f.get("default_view", 0)) in (1, 2) and f.get("resolved_table_slug"):
            # Datasheet / continuous subforms on a table (e.g. Contact Assets Datasheet Subform)
            # open the companion single-record detail form on row double-click (FIND-050).
            companion_detail = next(
                (
                    other["slug"]
                    for other in forms_out
                    if other["slug"] != f["slug"]
                    and other.get("resolved_table_slug") == f.get("resolved_table_slug")
                    and int(other.get("default_view", 0)) == 0
                ),
                None,
            )
            if companion_detail:
                f["detail_form_slug"] = companion_detail
        parent_tbl = next((t for t in local_tables if t["slug"] == f.get("resolved_table_slug")), None)
        parent_col_map = {c["legacy_name"].lower(): c["attr_name"] for c in parent_tbl["columns"]} if parent_tbl else {}
        for sf in f["subforms"]:
            child_form = form_by_slug.get(sf["source_slug"])
            child_tslug = child_form.get("resolved_table_slug") if child_form else None
            sf["child_table_slug"] = child_tslug
            child_tbl = next((t for t in local_tables if t["slug"] == child_tslug), None)
            child_col_map = {c["legacy_name"].lower(): c["attr_name"] for c in child_tbl["columns"]} if child_tbl else {}
            raw_lm = str(sf.get("link_master_fields") or "").strip().strip("[]")
            raw_lc = str(sf.get("link_child_fields") or "").strip().strip("[]")
            lm = raw_lm.lower()
            lc = raw_lc.lower()
            sf["master_attr"] = (
                parent_col_map.get(lm)
                or (_field_attr(raw_lm) if raw_lm else "")
                or (parent_tbl["pk_columns"][0].lower() if parent_tbl else "id")
            )
            sf["child_fk_attr"] = child_col_map.get(lc) or (_field_attr(raw_lc) if raw_lc else None)

    # Fallback Close target: companion list/split form on same table, or primary AutoExec landing form for dialogs
    for f in forms_out:
        if f.get("close_target_form_slug"):
            continue
        f_tslug = f.get("resolved_table_slug")
        if f_tslug and int(f.get("default_view", 0)) == 0:
            companion = next(
                (
                    other["slug"]
                    for other in forms_out
                    if other["slug"] != f["slug"]
                    and other.get("resolved_table_slug") == f_tslug
                    and int(other.get("default_view", 0)) in (1, 2, 5)
                ),
                None,
            )
            if companion:
                f["close_target_form_slug"] = companion
                continue
        if (
            startup_main_slug
            and startup_main_slug in form_by_slug
            and startup_main_slug != f["slug"]
            and (f.get("popup") or not f.get("navigation_buttons", True))
        ):
            f["close_target_form_slug"] = startup_main_slug

    return forms_out


def _report_ctrl_visible(props: dict[str, Any]) -> bool:
    """Return False when Access VCS export marks a control hidden (Visible = NotDefault / 0)."""
    return str(props.get("Visible", "-1")).strip().lower() not in ("notdefault", "0", "false")


def _parse_twip(val: Any, default: int = 0) -> int:
    try:
        return int(str(val).strip())
    except (TypeError, ValueError):
        return default


def _classify_report_format(raw_fmt: str | None, py_type: str) -> str | None:
    fmt = (raw_fmt or "").strip()
    fl = fmt.lower()
    if fmt:
        if "$" in fmt or "currency" in fl:
            return "currency"
        if "%" in fmt or "percent" in fl:
            return "percent"
        if "date" in fl or "yyyy" in fl or "mm/dd" in fl:
            return "date"
    if py_type == "datetime":
        return "date"
    return None


def _parse_combobox_lookup(
    row_source: str | None,
    qry_by_legacy: dict[str, dict[str, Any]],
    tbl_by_legacy: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """Parse MS Access ComboBox SQL RowSource (`SELECT src.ID, src.[Display] FROM src ...`) into lookup metadata."""
    rs = (row_source or "").strip()
    if not rs:
        return None
    m = re.search(r"(?is)\bSELECT\s+(?:DISTINCT\s+)?(.+?)\s+FROM\s+(\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)", rs)
    if not m:
        return None
    proj_raw = m.group(1)
    src_raw = m.group(2).strip("[]").strip()
    src_key = src_raw.lower()
    src_q = qry_by_legacy.get(src_key)
    src_t = tbl_by_legacy.get(src_key)
    if not src_q and not src_t:
        return None

    parts = [p.strip() for p in proj_raw.split(",") if p.strip()]
    if not parts:
        return None

    def _extract_col_attr(expr: str) -> str:
        # Handle optional `AS [Alias]` or `src.[Col Name]` or `[Col Name]`
        alias_m = re.search(r"(?i)\bAS\s+(\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)\s*$", expr)
        if alias_m:
            return to_slug(alias_m.group(1).strip("[]"))
        dot_m = re.search(r"\.\s*(\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)\s*$", expr)
        if dot_m:
            return to_slug(dot_m.group(1).strip("[]"))
        return to_slug(expr.strip("[]"))

    key_attr = _extract_col_attr(parts[0])
    display_attr = _extract_col_attr(parts[1]) if len(parts) >= 2 else key_attr
    return {
        "source_query_slug": src_q["slug"] if src_q else None,
        "source_table_slug": src_t["slug"] if src_t else None,
        "key_attr": key_attr,
        "display_attr": display_attr,
    }


def _extract_query_output_cols(q_obj: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Extract computed AS aliases from a saved Access query SQL so reports can bind to them."""
    if not q_obj:
        return {}
    raw_sql = str(q_obj.get("raw_sql") or "")
    out: dict[str, dict[str, Any]] = {}
    for alias in re.findall(r"(?i)\bAS\s+\[([^\]]+)\]", raw_sql):
        clean = alias.strip()
        if clean:
            out[clean.lower()] = {
                "legacy_name": clean,
                "attr_name": to_slug(clean),
                "label": clean,
                "py_type": "str",
            }
    for alias in re.findall(r"(?i)\bAS\s+([A-Za-z_][A-Za-z0-9_]*)\b", raw_sql):
        clean = alias.strip()
        if clean and clean.lower() not in out:
            out[clean.lower()] = {
                "legacy_name": clean,
                "attr_name": to_slug(clean),
                "label": clean.replace("_", " ").title(),
                "py_type": "str",
            }
    return out


def _parse_report_filter_spec(
    raw_filter: str | None,
    filter_on_load: bool,
    col_lookup: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """Parse common MS Access report Filter clauses when FilterOnLoad is active."""
    if not filter_on_load or not raw_filter:
        return None
    f = " ".join(raw_filter.strip().split())
    m = re.match(
        r"(?i)^\[?([^\]=<>]+?)\]?\s+Is\s+Null\s+Or\s+\[?([^\]=<>]+?)\]?\s*(>=|>)\s*Date\s*\(\s*\)$",
        f,
    )
    if m and m.group(1).strip().lower() == m.group(2).strip().lower():
        mc = col_lookup.get(m.group(1).strip().lower())
        if mc:
            return {"kind": "null_or_after_today", "attr": mc["attr_name"], "inclusive": m.group(3) == ">="}
    m = re.match(r"(?i)^\[?([^\]=<>]+?)\]?\s*(<=|<)\s*Date\s*\(\s*\)$", f)
    if m:
        mc = col_lookup.get(m.group(1).strip().lower())
        if mc:
            return {"kind": "on_or_before_today", "attr": mc["attr_name"], "inclusive": m.group(2) == "<="}
    m = re.match(r"(?i)^\[?([^\]=<>]+?)\]?\s+Is\s+Null$", f)
    if m:
        mc = col_lookup.get(m.group(1).strip().lower())
        if mc:
            return {"kind": "is_null", "attr": mc["attr_name"]}
    m = re.match(r"(?i)^\[?([^\]=<>]+?)\]?\s+Is\s+Not\s+Null$", f)
    if m:
        mc = col_lookup.get(m.group(1).strip().lower())
        if mc:
            return {"kind": "is_not_null", "attr": mc["attr_name"]}
    return None


def _parse_decimal_places(raw: Any) -> int | None:
    """Parse MS Access DecimalPlaces property (0..15 explicit; 255 or unset = Auto -> None)."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s or not s.isdigit():
        return None
    val = int(s)
    if 0 <= val <= 15:
        return val
    return None


def _parse_report_aggregate_expr(
    cs: str,
    col_lookup: dict[str, dict[str, Any]],
    detail_cols: list[dict[str, Any]],
    left_twip: int,
    label_text: str | None,
    raw_fmt: str | None,
    decimal_places: int | None = None,
) -> dict[str, Any] | None:
    """Parse BreakFooter / ReportFooter aggregate expressions (=Sum, =Nz(Sum(...),0), =Count(*), =Avg/Min/Max)."""
    if not cs.startswith("="):
        return None

    kind: str | None = None
    source_attr: str | None = None
    m_cnt = re.search(r"(?i)\bCount\s*\(\s*(\*|\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)\s*\)", cs)
    if m_cnt:
        kind = "count"
        arg = m_cnt.group(1).strip()
        if arg != "*":
            mc = col_lookup.get(arg.strip("[]").lower())
            source_attr = mc["attr_name"] if mc else to_slug(arg.strip("[]"))
    else:
        for fn_name in ("Sum", "Avg", "Min", "Max"):
            m_fn = re.search(rf"(?i)\b{fn_name}\s*\(\s*(\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)\s*\)", cs)
            if m_fn:
                kind = fn_name.lower()
                arg = m_fn.group(1).strip("[]").strip()
                mc = col_lookup.get(arg.lower())
                source_attr = mc["attr_name"] if mc else to_slug(arg)
                break
    if not kind:
        return None

    # Choose alignment column in tabular display
    detail_attrs = [c["attr_name"] for c in detail_cols]
    align_attr: str | None = None
    if source_attr and source_attr in detail_attrs:
        align_attr = source_attr
    elif detail_cols:
        closest = min(detail_cols, key=lambda c: abs(int(c.get("left_twip", 0)) - left_twip))
        align_attr = closest["attr_name"]

    fmt = _classify_report_format(raw_fmt, "int" if kind == "count" else "Decimal")
    return {
        "kind": kind,
        "source_attr": source_attr,
        "align_attr": align_attr,
        "label": (label_text or ("Total" if kind == "count" else "Subtotal")).strip(),
        "format": fmt,
        "decimal_places": decimal_places,
    }


def parse_reports_ir(
    exports_dir: Path,
    local_tables: list[dict[str, Any]],
    queries_ir: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    rdir = exports_dir / "reports"
    if not rdir.is_dir():
        return []

    tbl_by_legacy = {t["legacy_name"].lower(): t for t in local_tables}
    qry_by_legacy = {q["legacy_name"].lower(): q for q in queries_ir}
    qry_to_tbl: dict[str, str] = {}
    for q in queries_ir:
        if len(q.get("referenced_tables", [])) == 1:
            qry_to_tbl[q["legacy_name"].lower()] = q["referenced_tables"][0]

    reports_out: list[dict[str, Any]] = []
    for rf in sorted(rdir.glob("*.report")):
        text = rf.read_text(encoding="utf-8-sig", errors="replace")
        tree = parse_access_tree(text)
        rep_nodes: list[dict[str, Any]] = []
        _collect_nodes_by_type(tree, {"Report"}, rep_nodes)
        rnode = rep_nodes[0] if rep_nodes else tree
        props = rnode["props"]

        record_source = props.get("RecordSource") or None
        resolved_tbl = None
        resolved_qry = None
        if record_source:
            rs_key = record_source.strip().strip("[]").lower()
            if rs_key in qry_by_legacy:
                resolved_qry = qry_by_legacy[rs_key]
            if rs_key in tbl_by_legacy:
                resolved_tbl = tbl_by_legacy[rs_key]
            elif rs_key in qry_to_tbl and qry_to_tbl[rs_key].lower() in tbl_by_legacy:
                resolved_tbl = tbl_by_legacy[qry_to_tbl[rs_key].lower()]

        col_lookup: dict[str, dict[str, Any]] = (
            {c["legacy_name"].lower(): c for c in resolved_tbl["columns"]} if resolved_tbl else {}
        )
        # Merge saved-query computed output aliases (e.g., [File As], [Contact Name])
        for k_alias, meta_alias in _extract_query_output_cols(resolved_qry).items():
            if k_alias not in col_lookup:
                col_lookup[k_alias] = meta_alias

        report_width_twip = _parse_twip(props.get("Width"), 10800)
        page_orientation = "landscape" if report_width_twip > 11520 else "portrait"
        # Read authoritative page setup from companion reports/<Name>.json (FIND-051)
        page_setup: dict[str, Any] = {
            "orientation": page_orientation,
            "paper_size": "Letter",
            "left_in": 0.5,
            "top_in": 0.5,
            "right_in": 0.5,
            "bottom_in": 0.5,
            "columns": 1,
            "column_spacing_in": 0.25,
            "item_layout": None,
        }
        r_json_path = rf.with_suffix(".json")
        if r_json_path.is_file():
            try:
                rj_items = (json.loads(r_json_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
                if isinstance(rj_items, dict):
                    pr = rj_items.get("Printer") if isinstance(rj_items.get("Printer"), dict) else {}
                    mg = rj_items.get("Margins") if isinstance(rj_items.get("Margins"), dict) else {}
                    ori_raw = str(pr.get("Orientation") or "").strip().lower()
                    if ori_raw in ("landscape", "portrait"):
                        page_orientation = ori_raw
                        page_setup["orientation"] = ori_raw
                    if pr.get("PaperSize"):
                        page_setup["paper_size"] = str(pr["PaperSize"]).strip()
                    for mk, pk in (
                        ("LeftMargin", "left_in"),
                        ("TopMargin", "top_in"),
                        ("RightMargin", "right_in"),
                        ("BotMargin", "bottom_in"),
                        ("Columns", "columns"),
                        ("ColumnSpacing", "column_spacing_in"),
                        ("ItemLayout", "item_layout"),
                    ):
                        if mg.get(mk) is not None:
                            page_setup[pk] = mg[mk]
            except (ValueError, TypeError):
                pass
        raw_filter = str(props.get("Filter") or "").strip() or None
        filter_on_load = str(props.get("FilterOnLoad") or "0").strip().lower() in ("255", "-1", "true", "notdefault")
        filter_spec = _parse_report_filter_spec(raw_filter, filter_on_load, col_lookup)

        # Collect PageHeader labels for accurate column header captions
        page_headers: list[dict[str, Any]] = []
        _collect_nodes_by_type(rnode, {"PageHeader"}, page_headers)
        page_header_height = max((_parse_twip(ph["props"].get("Height"), 0) for ph in page_headers), default=0)
        ph_labels: list[dict[str, Any]] = []
        for ph in page_headers:
            lbs: list[dict[str, Any]] = []
            _collect_nodes_by_type(ph, {"Label"}, lbs)
            for lb in lbs:
                lp = lb["props"]
                if not _report_ctrl_visible(lp):
                    continue
                cap = str(lp.get("Caption") or "").strip()
                if cap:
                    ph_labels.append(
                        {
                            "name": str(lp.get("Name") or "").strip(),
                            "caption": cap,
                            "left": _parse_twip(lp.get("Left"), 0),
                        }
                    )

        def _match_page_header_label(ctrl_name: str, ctrl_cs: str, left_twip: int) -> str | None:
            cand_names = {f"{ctrl_name}_label".lower(), f"{ctrl_cs}_label".lower()}
            for pl in ph_labels:
                if pl["name"].lower() in cand_names:
                    return pl["caption"]
            best = None
            best_dist = 260
            for pl in ph_labels:
                dist = abs(pl["left"] - left_twip)
                if dist < best_dist:
                    best_dist = dist
                    best = pl["caption"]
            return best

        # Extract ReportHeader (FormHeader) branding, criteria label, and embedded ModernChart metadata (FIND-077)
        form_headers: list[dict[str, Any]] = []
        _collect_nodes_by_type(rnode, {"FormHeader"}, form_headers)
        header_logo_uri: str | None = None
        header_title: str | None = None
        header_subtitle: str | None = None
        report_charts: list[dict[str, Any]] = []
        _CHART_TYPE_MAP = {9: "pie", 10: "doughnut", 1: "line", 2: "bar", 6: "bar"}
        for fh in form_headers:
            if _parse_twip(fh["props"].get("Height"), 0) == 0:
                continue
            if not header_logo_uri:
                fh_imgs: list[dict[str, Any]] = []
                _collect_nodes_by_type(fh, {"Image"}, fh_imgs)
                for im in fh_imgs:
                    if not _report_ctrl_visible(im["props"]):
                        continue
                    uri = _extract_image_data_uri(im["props"], exports_dir)
                    if uri:
                        header_logo_uri = uri
                        break
            fh_lbls: list[dict[str, Any]] = []
            _collect_nodes_by_type(fh, {"Label"}, fh_lbls)
            cand_hdr_labels: list[tuple[int, int, str, str]] = []
            for lb in fh_lbls:
                lp = lb["props"]
                if not _report_ctrl_visible(lp):
                    continue
                cap = str(lp.get("Caption") or "").replace("\\015\\012", " ").strip()
                if not cap or "modern chart is only available" in cap.lower():
                    continue
                fsize = _parse_twip(lp.get("FontSize"), 11)
                top_tw = _parse_twip(lp.get("Top"), 0)
                lname = str(lp.get("Name") or "").strip().lower()
                cand_hdr_labels.append((fsize, top_tw, lname, cap))
            if cand_hdr_labels and not header_title:
                title_cands = [x for x in cand_hdr_labels if x[0] >= 14]
                if title_cands:
                    best_title = sorted(title_cands, key=lambda x: (-x[0], x[1]))[0]
                    header_title = best_title[3]
            if cand_hdr_labels and not header_subtitle:
                for _fs, _tw, lname, cap in sorted(cand_hdr_labels, key=lambda x: x[1]):
                    if cap == header_title:
                        continue
                    if any(k in lname for k in ("criteria", "subtitle", "date", "filter")):
                        header_subtitle = cap
                        break
            fh_charts: list[dict[str, Any]] = []
            _collect_nodes_by_type(fh, {"ModernChart"}, fh_charts)
            for ch in fh_charts:
                chp = ch["props"]
                if not _report_ctrl_visible(chp):
                    continue
                c_axis_raw = str(chp.get("ChartAxis") or "").strip()
                c_vals_raw = str(chp.get("ChartValues") or "").strip()
                if not c_axis_raw or not c_vals_raw:
                    continue
                ax_bare = c_axis_raw.strip("[]").split(".")[-1].strip("[]")
                vl_bare = c_vals_raw.strip("[]").split(".")[-1].strip("[]")
                mc_ax = col_lookup.get(ax_bare.lower())
                mc_vl = col_lookup.get(vl_bare.lower())
                ctype_id = _parse_twip(chp.get("ChartType"), 0)
                report_charts.append(
                    {
                        "name": str(chp.get("Name") or "chart").strip(),
                        "chart_type": _CHART_TYPE_MAP.get(ctype_id, "column"),
                        "title": str(chp.get("ChartTitle") or "").strip(),
                        "axis_attr": mc_ax["attr_name"] if mc_ax else to_slug(ax_bare),
                        "value_attr": mc_vl["attr_name"] if mc_vl else to_slug(vl_bare),
                        "format": _classify_report_format(chp.get("PrimaryValuesAxisFormat"), "Decimal"),
                    }
                )

        # Extract BreakHeader metadata (lookup ComboBoxes, prefix expressions, label captions, visibility)
        break_headers: list[dict[str, Any]] = []
        _collect_nodes_by_type(rnode, {"BreakHeader"}, break_headers)
        bh_lookups: dict[str, dict[str, Any]] = {}
        bh_labels: dict[str, str] = {}
        bh_prefix_upper: set[str] = set()
        has_visible_break_header = False
        for bh in break_headers:
            bh_height = _parse_twip(bh["props"].get("Height"), 0)
            bh_ctrls: list[dict[str, Any]] = []
            _collect_nodes_by_type(bh, {"TextBox", "ComboBox", "CheckBox"}, bh_ctrls)
            bh_standalone_labels: list[str] = []
            bh_lbl_nodes: list[dict[str, Any]] = []
            _collect_nodes_by_type(bh, {"Label"}, bh_lbl_nodes)
            for lbn in bh_lbl_nodes:
                if _report_ctrl_visible(lbn["props"]):
                    lcap = str(lbn["props"].get("Caption") or "").strip().rstrip(":")
                    if lcap:
                        bh_standalone_labels.append(lcap)
            if bh_height > 0 and (
                any(_report_ctrl_visible(bc["props"]) for bc in bh_ctrls) or bool(bh_standalone_labels)
            ):
                has_visible_break_header = True
            for bc in bh_ctrls:
                bcp = bc["props"]
                bcs = str(bcp.get("ControlSource") or "").strip()
                if not bcs:
                    continue
                if bcs.startswith("="):
                    m_pref = re.search(r"(?i)Left\s*\(\s*(?:Nz\s*\(\s*)?\[([^\]]+)\]", bcs)
                    if m_pref:
                        bh_prefix_upper.add(m_pref.group(1).strip().lower())
                    continue
                bkey = bcs.strip("[]").lower()
                if bc["type"] == "ComboBox":
                    lkp = _parse_combobox_lookup(bcp.get("RowSource"), qry_by_legacy, tbl_by_legacy)
                    if lkp:
                        bh_lookups[bkey] = lkp
                child_cap = (_find_child_label_caption(bc) or "").strip().rstrip(":")
                if child_cap:
                    bh_labels[bkey] = child_cap
                elif len(bh_standalone_labels) == 1:
                    bh_labels[bkey] = bh_standalone_labels[0]

        # Extract BreakLevels (grouping & sort hierarchy)
        bl_nodes: list[dict[str, Any]] = []
        _collect_nodes_by_type(rnode, {"BreakLevel"}, bl_nodes)
        break_levels: list[dict[str, Any]] = []
        for bl in bl_nodes:
            bp = bl["props"]
            cs = str(bp.get("ControlSource") or "").strip()
            if not cs:
                continue
            # Skip Access dummy constant BreakLevels (=1, =2, ="...") used for cover pages / page breaks (FIND-069)
            if re.fullmatch(r'=\s*(?:\d+|"[^"]*"|\'[^\']*\')', cs):
                continue
            cs_bare = cs.split(".")[-1].strip("[]") if "." in cs else cs.strip("[]")
            cs_key = cs_bare.lower()
            mc = col_lookup.get(cs_key) or col_lookup.get(cs.strip("[]").lower())
            group_on = _parse_twip(bp.get("GroupOn"), 0)
            group_interval = max(1, _parse_twip(bp.get("GroupInterval"), 1))
            break_levels.append(
                {
                    "control_source": cs,
                    "attr_name": mc["attr_name"] if mc else to_slug(cs_bare),
                    "label": bh_labels.get(cs_key) or (mc["label"] if mc else cs_bare),
                    "group_header": "GroupHeader" in bp,
                    "group_footer": "GroupFooter" in bp,
                    "sort_desc": "SortOrder" in bp,
                    "group_on": group_on,
                    "group_interval": group_interval,
                    "prefix_upper": group_on == 1 or ("GroupHeader" in bp and cs_key in bh_prefix_upper),
                    "lookup": bh_lookups.get(cs_key),
                }
            )

        # Extract visible bound detail columns from Section (Detail) nodes, preserving visual order & geometry
        sections: list[dict[str, Any]] = []
        _collect_nodes_by_type(rnode, {"Section"}, sections)
        detail_height = max((_parse_twip(sec["props"].get("Height"), 0) for sec in sections), default=450)
        raw_detail_cols: list[dict[str, Any]] = []
        seen_attrs: set[str] = set()
        for sec in sections:
            ctrls: list[dict[str, Any]] = []
            _collect_nodes_by_type(sec, {"TextBox", "ComboBox", "CheckBox"}, ctrls)
            for ctrl in ctrls:
                cp = ctrl["props"]
                if not _report_ctrl_visible(cp):
                    continue
                cs = str(cp.get("ControlSource") or "").strip()
                if not cs:
                    continue
                is_multiline = False
                if cs.startswith("="):
                    # Recognize Access =ColumnHistory([RecordSource],"Comments",...) -> bind to migrated column
                    m_ch = re.search(r'(?i)ColumnHistory\s*\([^,]+,\s*"([^"]+)"', cs)
                    if m_ch:
                        cs = m_ch.group(1).strip()
                        is_multiline = True
                    else:
                        continue
                cs_bare = cs.split(".")[-1].strip("[]") if "." in cs else cs.strip("[]")
                mc = col_lookup.get(cs_bare.lower()) or col_lookup.get(cs.strip("[]").lower())
                if not mc:
                    # Allow query output column even if not declared via explicit AS alias (strip table qualifier, FIND-076)
                    if resolved_qry:
                        mc = {
                            "legacy_name": cs_bare,
                            "attr_name": to_slug(cs_bare),
                            "label": cs_bare,
                            "py_type": "str",
                        }
                    else:
                        continue
                if mc["attr_name"] in seen_attrs:
                    continue
                seen_attrs.add(mc["attr_name"])
                left_twip = _parse_twip(cp.get("Left"), 0)
                top_twip = _parse_twip(cp.get("Top"), 0)
                width_twip = _parse_twip(cp.get("Width"), 1440)
                height_twip = _parse_twip(cp.get("Height"), 270)
                ctrl_name = str(cp.get("Name") or cs).strip()
                lbl = (
                    _find_child_label_caption(ctrl)
                    or _match_page_header_label(ctrl_name, cs.strip("[]"), left_twip)
                    or mc["label"]
                )
                rsum_raw = str(cp.get("RunningSum") or "0")
                lkp = (
                    _parse_combobox_lookup(cp.get("RowSource"), qry_by_legacy, tbl_by_legacy)
                    if ctrl["type"] == "ComboBox"
                    else None
                )
                # Detect report drill-down hyperlinks from Tag (FIND-051)
                drilldown: dict[str, str] | None = None
                tag_str = str(cp.get("Tag") or "")
                m_tag_form = re.search(r"FormName=([^~]+)", tag_str)
                if m_tag_form:
                    dd_form_slug = to_slug(m_tag_form.group(1).strip())
                    m_src_id = re.search(r"SourceID=([^~]+)", tag_str)
                    if m_src_id:
                        src_col = col_lookup.get(m_src_id.group(1).strip().lower())
                        dd_id_attr = src_col["attr_name"] if src_col else to_slug(m_src_id.group(1).strip())
                    else:
                        dd_id_attr = mc["attr_name"]
                    drilldown = {"form_slug": dd_form_slug, "id_attr": dd_id_attr}
                raw_detail_cols.append(
                    {
                        "control_source": cs,
                        "attr_name": mc["attr_name"],
                        "label": lbl,
                        "py_type": mc["py_type"],
                        "format": _classify_report_format(cp.get("Format"), mc["py_type"]),
                        "decimal_places": _parse_decimal_places(cp.get("DecimalPlaces")),
                        "text_align": (
                            "right"
                            if str(cp.get("TextAlign") or "").strip() == "3"
                            else ("center" if str(cp.get("TextAlign") or "").strip() == "2" else "left")
                        ),
                        "lookup": lkp,
                        "drilldown": drilldown,
                        "running_sum": "over_group" if rsum_raw == "1" else ("over_all" if rsum_raw == "2" else None),
                        "hide_duplicates": "HideDuplicates" in cp,
                        "left_twip": left_twip,
                        "top_twip": top_twip,
                        "width_twip": width_twip,
                        "height_twip": height_twip,
                        "is_wide": width_twip >= int(report_width_twip * 0.55),
                        "is_multiline": is_multiline or height_twip >= 420,
                    }
                )

        # Determine card vs tabular layout from PageHeader height & Detail vertical row count
        distinct_top_bands = len({c["top_twip"] // 250 for c in raw_detail_cols})
        layout_mode = "card" if (page_header_height == 0 and detail_height >= 1200 and distinct_top_bands >= 3) else "tabular"
        if layout_mode == "card":
            detail_cols = sorted(raw_detail_cols, key=lambda c: (c["top_twip"] // 250, c["left_twip"]))
        else:
            detail_cols = sorted(raw_detail_cols, key=lambda c: (c["left_twip"], c["top_twip"]))

        # Fallback: if report bound controls were expressions/queries, show first 8 table columns
        if not detail_cols and resolved_tbl:
            for idx, c in enumerate(resolved_tbl["columns"][:8]):
                detail_cols.append(
                    {
                        "control_source": c["legacy_name"],
                        "attr_name": c["attr_name"],
                        "label": c["label"],
                        "py_type": c["py_type"],
                        "format": _classify_report_format(None, c["py_type"]),
                        "lookup": None,
                        "running_sum": None,
                        "hide_duplicates": False,
                        "left_twip": idx * 1440,
                        "top_twip": 90,
                        "width_twip": 1440,
                        "height_twip": 270,
                        "is_wide": False,
                        "is_multiline": False,
                    }
                )

        # Extract BreakFooter & FormFooter (ReportFooter) aggregate expressions (incl. standalone labels, FIND-077)
        def _extract_footer_aggregates(node_type: str) -> list[dict[str, Any]]:
            aggs: list[dict[str, Any]] = []
            f_secs: list[dict[str, Any]] = []
            _collect_nodes_by_type(rnode, {node_type}, f_secs)
            default_lbl = "Grand Total" if node_type == "FormFooter" else "Subtotal"
            for fsec in f_secs:
                if _parse_twip(fsec["props"].get("Height"), 0) == 0:
                    continue
                flbls: list[dict[str, Any]] = []
                _collect_nodes_by_type(fsec, {"Label"}, flbls)
                standalone_lbls = [
                    (_parse_twip(lb["props"].get("Left"), 0), str(lb["props"].get("Caption") or "").strip().rstrip(":"))
                    for lb in flbls
                    if _report_ctrl_visible(lb["props"]) and str(lb["props"].get("Caption") or "").strip()
                ]
                standalone_lbls.sort(key=lambda x: x[0])
                fallback_sec_lbl = standalone_lbls[0][1] if standalone_lbls else default_lbl
                fctrls: list[dict[str, Any]] = []
                _collect_nodes_by_type(fsec, {"TextBox"}, fctrls)
                for fc in fctrls:
                    fcp = fc["props"]
                    if not _report_ctrl_visible(fcp):
                        continue
                    fcs = str(fcp.get("ControlSource") or "").strip()
                    agg = _parse_report_aggregate_expr(
                        fcs,
                        col_lookup,
                        detail_cols,
                        _parse_twip(fcp.get("Left"), 0),
                        _find_child_label_caption(fc) or fallback_sec_lbl,
                        fcp.get("Format"),
                        _parse_decimal_places(fcp.get("DecimalPlaces")),
                    )
                    if agg:
                        aggs.append(agg)
            return aggs

        group_aggregates = _extract_footer_aggregates("BreakFooter")
        report_aggregates = _extract_footer_aggregates("FormFooter")

        is_banded = bool(break_levels) or bool(BANDED_REPORT_RE.search(text))
        show_group_header = has_visible_break_header if break_headers else True
        reports_out.append(
            {
                "legacy_name": rf.stem,
                "slug": to_slug(rf.stem),
                "label": str(props.get("Caption") or rf.stem).strip() or rf.stem,
                "header_logo_uri": header_logo_uri,
                "header_title": header_title,
                "header_subtitle": header_subtitle,
                "charts": report_charts,
                "record_source": record_source,
                "resolved_query_slug": resolved_qry["slug"] if resolved_qry else None,
                "resolved_table_slug": resolved_tbl["slug"] if resolved_tbl else None,
                "report_filter": raw_filter,
                "filter_on_load": filter_on_load,
                "filter_spec": filter_spec,
                "layout_mode": layout_mode,
                "page_orientation": page_orientation,
                "page_setup": page_setup,
                "is_banded": is_banded,
                "show_group_header": show_group_header,
                "pdf_track": "weasyprint",
                "break_levels": break_levels,
                "columns": detail_cols,
                "group_aggregates": group_aggregates,
                "report_aggregates": report_aggregates,
                "min_role": "viewer",
                "source_file": rf.relative_to(exports_dir).as_posix(),
            }
        )
    return reports_out


def _split_top_level_commas(text: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_sq = False
    in_dq = False
    in_br = False
    for ch in text:
        if ch == "'" and not in_dq and not in_br:
            in_sq = not in_sq
        elif ch == '"' and not in_sq and not in_br:
            in_dq = not in_dq
        elif ch == "[" and not in_sq and not in_dq:
            in_br = True
        elif ch == "]" and in_br:
            in_br = False
        elif not in_sq and not in_dq and not in_br:
            if ch == "(":
                depth += 1
            elif ch == ")" and depth > 0:
                depth -= 1
            elif ch == "," and depth == 0:
                item = "".join(buf).strip()
                if item:
                    parts.append(item)
                buf = []
                continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_query_design_ir(
    raw_sql: str,
    local_tables: list[dict[str, Any]],
    saved_query_names: list[str],
    *,
    is_action: bool,
    is_crosstab: bool,
) -> dict[str, Any]:
    """Deterministically parse MS Access SQL into a read-only QBE Design Grid IR (tables, joins, columns, sort, criteria)."""
    sql = raw_sql.strip().rstrip(";").strip()
    tbl_slug_by_low = {t["legacy_name"].lower(): (t["legacy_name"], t["slug"]) for t in local_tables}
    qry_slug_by_low = {q.lower(): (q, to_slug(q)) for q in saved_query_names}

    # 1. PARAMETERS [...] Type;
    parameters: list[dict[str, str]] = []
    m_param = re.match(r"(?is)^\s*PARAMETERS\s+(.+?);\s*(.*)$", sql)
    if m_param:
        for pitem in _split_top_level_commas(m_param.group(1)):
            mp = re.match(r"^\s*\[?([^\]\s][^\]]*?)\]?\s+([A-Za-z0-9_ ()]+)$", pitem.strip())
            if mp:
                parameters.append({"name": mp.group(1).strip(), "type": mp.group(2).strip()})
            elif pitem.strip():
                parameters.append({"name": pitem.strip("[] "), "type": "Text"})
        sql = m_param.group(2).strip()

    is_union = bool(re.search(r"(?i)\bUNION\b", sql))
    qbe_fallback = is_action or is_crosstab or is_union

    # 2. Extract top-level SELECT / FROM / WHERE / GROUP BY / HAVING / ORDER BY sections
    is_distinct = bool(re.match(r"(?is)^\s*SELECT\s+DISTINCT(?:ROW)?\b", sql))
    m_top = re.match(r"(?is)^\s*SELECT\s+(?:DISTINCT(?:ROW)?\s+)?TOP\s+(\d+(?:\s+PERCENT)?)\b", sql)
    top_clause = m_top.group(1).strip() if m_top else None

    def _find_top_level_kw(s: str, kw_pat: str, start: int = 0) -> re.Match[str] | None:
        depth = 0
        in_sq = False
        in_dq = False
        in_br = False
        i = start
        n = len(s)
        cre = re.compile(kw_pat, re.I)
        while i < n:
            ch = s[i]
            if ch == "'" and not in_dq and not in_br:
                in_sq = not in_sq
            elif ch == '"' and not in_sq and not in_br:
                in_dq = not in_dq
            elif ch == "[" and not in_sq and not in_dq:
                in_br = True
            elif ch == "]" and in_br:
                in_br = False
            elif not in_sq and not in_dq and not in_br:
                if ch == "(":
                    depth += 1
                elif ch == ")" and depth > 0:
                    depth -= 1
                elif depth == 0:
                    m = cre.match(s, i)
                    if m:
                        return m
            i += 1
        return None

    select_str = ""
    from_str = ""
    where_str = ""
    group_str = ""
    having_str = ""
    order_str = ""

    if not qbe_fallback and re.match(r"(?is)^\s*SELECT\b", sql):
        m_from = _find_top_level_kw(sql, r"\bFROM\b")
        if m_from:
            sel_head = sql[: m_from.start()].strip()
            sel_head = re.sub(r"(?is)^\s*SELECT\s+", "", sel_head)
            sel_head = re.sub(r"(?is)^DISTINCT(?:ROW)?\s+", "", sel_head)
            sel_head = re.sub(r"(?is)^TOP\s+\d+(?:\s+PERCENT)?\s+", "", sel_head)
            select_str = sel_head.strip()

            rest = sql[m_from.end() :]
            clause_matches: list[tuple[int, int, str]] = []
            for cname, pat in (
                ("WHERE", r"\bWHERE\b"),
                ("GROUP", r"\bGROUP\s+BY\b"),
                ("HAVING", r"\bHAVING\b"),
                ("ORDER", r"\bORDER\s+BY\b"),
            ):
                cm = _find_top_level_kw(rest, pat)
                if cm:
                    clause_matches.append((cm.start(), cm.end(), cname))
            clause_matches.sort(key=lambda x: x[0])

            from_str = rest[: clause_matches[0][0]].strip() if clause_matches else rest.strip()
            for idx, (_st, en, cname) in enumerate(clause_matches):
                nxt = clause_matches[idx + 1][0] if idx + 1 < len(clause_matches) else len(rest)
                body = rest[en:nxt].strip()
                if cname == "WHERE":
                    where_str = body
                elif cname == "GROUP":
                    group_str = body
                elif cname == "HAVING":
                    having_str = body
                elif cname == "ORDER":
                    order_str = body
        else:
            qbe_fallback = True

    # 3. Parse FROM / JOIN sources and join edges
    sources: list[dict[str, Any]] = []
    seen_sources: set[str] = set()
    alias_to_name: dict[str, str] = {}

    def _register_source(raw_name: str, alias: str | None = None) -> str:
        clean = raw_name.strip().strip("[]").strip()
        low = clean.lower()
        if low in tbl_slug_by_low:
            disp, slug = tbl_slug_by_low[low]
            kind = "table"
        elif low in qry_slug_by_low:
            disp, slug = qry_slug_by_low[low]
            kind = "query"
        else:
            disp = clean
            slug = to_slug(clean)
            kind = "table"
        if alias:
            alias_to_name[alias.strip().strip("[]").lower()] = disp
        alias_to_name[disp.lower()] = disp
        if disp.lower() not in seen_sources:
            seen_sources.add(disp.lower())
            sources.append(
                {
                    "name": disp,
                    "alias": alias.strip().strip("[]") if alias else disp,
                    "kind": kind,
                    "slug": slug,
                }
            )
        return disp

    joins: list[dict[str, str]] = []
    if from_str:
        # Strip Access outer parentheses around nested joins for linear scan
        from_flat = re.sub(r"[()]", " ", from_str)
        from_flat = re.sub(r"\s+", " ", from_flat).strip()
        join_split_re = re.compile(
            r"\b(INNER\s+JOIN|LEFT\s+(?:OUTER\s+)?JOIN|RIGHT\s+(?:OUTER\s+)?JOIN|FULL\s+(?:OUTER\s+)?JOIN|CROSS\s+JOIN)\b",
            re.I,
        )
        tokens = join_split_re.split(from_flat)
        if len(tokens) == 1:
            # Comma-separated FROM sources
            for src_tok in _split_top_level_commas(tokens[0]):
                m_s = re.match(r"^\s*(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))(?:\s+(?:AS\s+)?(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*)))?\s*$", src_tok, re.I)
                if m_s:
                    _register_source(m_s.group(1) or m_s.group(2), m_s.group(3) or m_s.group(4))
        else:
            m_first = re.match(r"^\s*(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))(?:\s+(?:AS\s+)?(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*)))?", tokens[0], re.I)
            prev_src = _register_source(m_first.group(1) or m_first.group(2), m_first.group(3) or m_first.group(4)) if m_first else ""
            idx = 1
            while idx + 1 < len(tokens):
                jkw = tokens[idx].upper()
                jbody = tokens[idx + 1].strip()
                jtype = "LEFT" if "LEFT" in jkw else ("RIGHT" if "RIGHT" in jkw else ("FULL" if "FULL" in jkw else ("CROSS" if "CROSS" in jkw else "INNER")))
                m_on = re.split(r"\bON\b", jbody, maxsplit=1, flags=re.I)
                rhs_part = m_on[0].strip()
                on_expr = m_on[1].strip() if len(m_on) > 1 else ""
                m_rhs = re.match(r"^\s*(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))(?:\s+(?:AS\s+)?(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*)))?", rhs_part, re.I)
                right_src = _register_source(m_rhs.group(1) or m_rhs.group(2), m_rhs.group(3) or m_rhs.group(4)) if m_rhs else rhs_part
                # Infer exact left source from ON expression if multiple tables already joined
                left_src = prev_src
                m_lref = re.search(r"(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\s*\.", on_expr)
                if m_lref:
                    cand = (m_lref.group(1) or m_lref.group(2) or "").lower()
                    if cand in alias_to_name and alias_to_name[cand] != right_src:
                        left_src = alias_to_name[cand]
                joins.append(
                    {
                        "left_source": left_src,
                        "right_source": right_src,
                        "join_type": jtype,
                        "on_expr": on_expr,
                    }
                )
                prev_src = right_src
                idx += 2

    # 4. Parse ORDER BY and GROUP BY
    order_by: list[dict[str, str]] = []
    order_lookup: dict[str, tuple[str, int]] = {}
    if order_str:
        for oidx, oitem in enumerate(_split_top_level_commas(order_str), start=1):
            m_o = re.match(r"^(.*?)\s+(ASC|DESC)\s*$", oitem.strip(), re.I)
            o_expr = m_o.group(1).strip() if m_o else oitem.strip()
            o_dir = m_o.group(2).upper() if m_o else "ASC"
            order_by.append({"expr": o_expr, "dir": o_dir})
            norm_k = re.sub(r"[\[\]\s]+", "", o_expr).lower()
            order_lookup[norm_k] = (o_dir, oidx)
            if "." in o_expr:
                order_lookup[re.sub(r"[\[\]\s]+", "", o_expr.rsplit(".", 1)[-1]).lower()] = (o_dir, oidx)

    group_by = [g.strip() for g in _split_top_level_commas(group_str)] if group_str else []
    group_norm_set = {re.sub(r"[\[\]\s]+", "", g).lower() for g in group_by}

    # 5. Parse SELECT projection columns for QBE grid
    agg_re = re.compile(r"^\s*(SUM|COUNT|AVG|MIN|MAX|FIRST|LAST)\s*\((.*)\)\s*$", re.I | re.S)
    qbe_cols: list[dict[str, Any]] = []
    if select_str:
        for col_item in _split_top_level_commas(select_str):
            m_as = re.match(r"^(.*)\s+AS\s+(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\s*$", col_item, re.I | re.S)
            if m_as:
                expr = m_as.group(1).strip()
                alias = (m_as.group(2) or m_as.group(3) or "").strip()
            else:
                expr = col_item.strip()
                alias = ""

            src_tbl = ""
            m_qual = re.match(r"^(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\.(\*|\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)$", expr)
            if m_qual:
                raw_t = (m_qual.group(1) or m_qual.group(2) or "").strip()
                src_tbl = alias_to_name.get(raw_t.lower(), raw_t)
                field_part = m_qual.group(3).strip("[]")
                if not alias:
                    alias = field_part
            else:
                if not alias:
                    alias = expr.strip("[]") if re.match(r"^\[[^\]]+\]$", expr) else expr[:48]
                if len(sources) == 1 and re.match(r"^(\*|\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)$", expr):
                    src_tbl = sources[0]["name"]

            total_fn: str | None = None
            m_agg = agg_re.match(expr)
            if m_agg:
                total_fn = m_agg.group(1).capitalize()
            elif group_by:
                expr_norm = re.sub(r"[\[\]\s]+", "", expr).lower()
                if expr_norm in group_norm_set:
                    total_fn = "Group By"
                else:
                    total_fn = "Expression"

            sort_dir: str | None = None
            sort_ord: int | None = None
            for cand_k in (
                re.sub(r"[\[\]\s]+", "", expr).lower(),
                re.sub(r"[\[\]\s]+", "", alias).lower(),
            ):
                if cand_k in order_lookup:
                    sort_dir, sort_ord = order_lookup[cand_k]
                    break

            qbe_cols.append(
                {
                    "field": alias or expr,
                    "expr": expr,
                    "source_table": src_tbl or ("(Calculated)" if not m_qual else ""),
                    "total": total_fn,
                    "sort": sort_dir,
                    "sort_order": sort_ord,
                    "show": True,
                    "criteria": None,
                }
            )

    # Attach simple WHERE criteria onto matching QBE column (or add hidden criteria column)
    if where_str and not qbe_fallback:
        where_clauses = re.split(r"\bAND\b", where_str, flags=re.I)
        for wc in where_clauses:
            wc_clean = wc.strip().strip("()")
            m_wc = re.match(
                r"^(?:(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\.)?(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\s*(.+)$",
                wc_clean,
                re.S,
            )
            if not m_wc:
                continue
            w_tbl_raw = (m_wc.group(1) or m_wc.group(2) or "").strip()
            w_col = (m_wc.group(3) or m_wc.group(4) or "").strip()
            w_pred = m_wc.group(5).strip()
            matched = next(
                (c for c in qbe_cols if c["field"].lower() == w_col.lower() or c["expr"].strip("[]").lower().endswith(f".{w_col.lower()}")),
                None,
            )
            if matched:
                matched["criteria"] = f"{matched['criteria']} AND {w_pred}" if matched["criteria"] else w_pred
            elif w_col.lower() not in ("not", "exists", "true", "false"):
                qbe_cols.append(
                    {
                        "field": w_col,
                        "expr": f"{w_tbl_raw}.{w_col}" if w_tbl_raw else w_col,
                        "source_table": alias_to_name.get(w_tbl_raw.lower(), w_tbl_raw) if w_tbl_raw else (sources[0]["name"] if len(sources) == 1 else ""),
                        "total": "Where" if group_by else None,
                        "sort": None,
                        "sort_order": None,
                        "show": False,
                        "criteria": w_pred,
                    }
                )

    return {
        "qbe_parse_fallback": qbe_fallback,
        "is_distinct": is_distinct,
        "top_clause": top_clause,
        "parameters": parameters,
        "sources": sources,
        "joins": joins,
        "columns": qbe_cols,
        "where_clause": where_str or None,
        "group_by": group_by,
        "having_clause": having_str or None,
        "order_by": order_by,
    }


def _build_where_used_map(
    local_tables: list[dict[str, Any]],
    catalog: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[str, list[dict[str, str]]]]:
    """Compute reverse dependency ('Where Used') map for every table and saved query."""
    tbl_by_low = {t["legacy_name"].lower(): t["slug"] for t in local_tables}
    tbl_by_slug = {t["slug"]: t["slug"] for t in local_tables}
    qry_by_low = {q["legacy_name"].lower(): q["slug"] for q in catalog.get("queries", [])}

    table_usage: dict[str, list[dict[str, str]]] = {t["slug"]: [] for t in local_tables}
    query_usage: dict[str, list[dict[str, str]]] = {q["slug"]: [] for q in catalog.get("queries", [])}

    def _add(bucket: dict[str, list[dict[str, str]]], key: str, item: dict[str, str]) -> None:
        if key not in bucket:
            return
        if not any(x["kind"] == item["kind"] and x["slug"] == item["slug"] for x in bucket[key]):
            bucket[key].append(item)

    # Queries referencing tables or other queries
    for q in catalog.get("queries", []):
        q_item = {"kind": "query", "slug": q["slug"], "label": q["label"]}
        for rt in q.get("referenced_tables", []):
            tslug = tbl_by_low.get(rt.lower())
            if tslug:
                _add(table_usage, tslug, q_item)
        raw_sql = str(q.get("raw_sql") or "")
        for other_low, other_slug in qry_by_low.items():
            if other_slug == q["slug"]:
                continue
            if re.search(rf"(?i)\b(?:FROM|JOIN)\s+(?:\[)?{re.escape(other_low)}(?:\])?\b", raw_sql):
                _add(query_usage, other_slug, q_item)

    # Forms referencing tables or queries
    for f in catalog.get("forms", []):
        f_item = {"kind": "form", "slug": f["slug"], "label": f["label"]}
        rs = str(f.get("record_source") or "").strip().strip("[]").lower()
        if rs in tbl_by_low:
            _add(table_usage, tbl_by_low[rs], f_item)
        elif rs in qry_by_low:
            _add(query_usage, qry_by_low[rs], f_item)
        elif f.get("resolved_table_slug") in tbl_by_slug:
            _add(table_usage, f["resolved_table_slug"], f_item)

    # Reports referencing tables or queries
    for r in catalog.get("reports", []):
        r_item = {"kind": "report", "slug": r["slug"], "label": r["label"]}
        rs = str(r.get("record_source") or "").strip().strip("[]").lower()
        if rs in tbl_by_low:
            _add(table_usage, tbl_by_low[rs], r_item)
        elif rs in qry_by_low:
            _add(query_usage, qry_by_low[rs], r_item)
        elif r.get("resolved_table_slug") in tbl_by_slug:
            _add(table_usage, r["resolved_table_slug"], r_item)

    return {"tables": table_usage, "queries": query_usage}


def parse_queries_ir(exports_dir: Path, local_tables: list[dict[str, Any]]) -> list[dict[str, Any]]:
    qdir = exports_dir / "queries"
    if not qdir.is_dir():
        return []

    tbl_map = {t["legacy_name"]: t["target_table"] for t in local_tables}
    tbl_col_map: dict[str, dict[str, str]] = {}
    col_map: dict[str, str] = {}
    for t in local_tables:
        tcols: dict[str, str] = {}
        for c in t["columns"]:
            col_map[c["legacy_name"]] = c["target_col"]
            tcols[c["legacy_name"]] = c["target_col"]
        tbl_col_map[t["target_table"]] = tcols

    sql_files = sorted(qdir.glob("*.sql"))
    saved_query_names = [qf.stem for qf in sql_files]

    queries_out: list[dict[str, Any]] = []
    for qf in sql_files:
        raw_sql = qf.read_text(encoding="utf-8-sig", errors="replace").strip()
        is_action = bool(re.search(r"(?i)^\s*(INSERT|UPDATE|DELETE)\b|\bINTO\b", raw_sql))
        is_crosstab = bool(re.search(r"(?i)\bTRANSFORM\b[\s\S]*\bPIVOT\b", raw_sql))
        lane = 4 if is_action else (3 if is_crosstab else 1)

        detected_traps = [name for name, pat in QUERY_TRAPS if pat.search(raw_sql)]
        # Flag Access-only scalar functions that require Stage 4a Oracle dialect tuning (FIND-075)
        if re.search(r"(?i)\b(?:Format|PlainText|DateValue|DateAdd|Year|Month|Day)\s*\(", raw_sql):
            if "ACCESS_SCALAR_FUNC" not in detected_traps:
                detected_traps.append("ACCESS_SCALAR_FUNC")
        # Flag saved queries referencing other saved queries as FROM/JOIN sources (FIND-075)
        for other_q in saved_query_names:
            if other_q.lower() == qf.stem.lower():
                continue
            if re.search(
                rf"(?i)\b(?:FROM|JOIN)\s+(?:\[)?{re.escape(other_q)}(?:\])?\b",
                raw_sql,
            ):
                if "SAVED_QUERY_DEP" not in detected_traps:
                    detected_traps.append("SAVED_QUERY_DEP")
                break

        # Deterministic Access -> portable SQL rewrite
        sql = raw_sql.rstrip(";").strip()
        for legacy_t, target_t in sorted(tbl_map.items(), key=lambda kv: -len(kv[0])):
            sql = re.sub(rf"\[{re.escape(legacy_t)}\]", target_t, sql, flags=re.IGNORECASE)
            sql = re.sub(rf"\b{re.escape(legacy_t)}\b", target_t, sql, flags=re.IGNORECASE)
        for legacy_c, target_c in sorted(col_map.items(), key=lambda kv: -len(kv[0])):
            sql = re.sub(rf"\[{re.escape(legacy_c)}\]", target_c, sql, flags=re.IGNORECASE)
        # Rewrite unbracketed qualified CamelCase column references (e.g. ORDERS.CustomerID -> ORDERS.CUSTOMER_ID, FIND-075)
        for target_t, tcols in tbl_col_map.items():
            for legacy_c, target_c in sorted(tcols.items(), key=lambda kv: -len(kv[0])):
                if legacy_c.upper() != target_c.upper():
                    sql = re.sub(
                        rf"\b{re.escape(target_t)}\.{re.escape(legacy_c)}\b",
                        f"{target_t}.{target_c}",
                        sql,
                        flags=re.IGNORECASE,
                    )
        for legacy_c, target_c in sorted(col_map.items(), key=lambda kv: -len(kv[0])):
            if legacy_c.upper() != target_c.upper():
                sql = re.sub(
                    rf"\.{re.escape(legacy_c)}\b",
                    f".{target_c}",
                    sql,
                    flags=re.IGNORECASE,
                )
        sql = re.sub(r"(?i)\bDate\s*\(\s*\)", "CURRENT_DATE", sql)
        sql = re.sub(r"(?i)\bNow\s*\(\s*\)", "CURRENT_TIMESTAMP", sql)
        sql = re.sub(r"(?i)\bNz\s*\(", "COALESCE(", sql)
        sql = re.sub(r"(?i)\bIsNull\s*\(\s*([^)]+)\)", r"(\1 IS NULL)", sql)
        sql = re.sub(r"#(\d{4}-\d{2}-\d{2})#", r"DATE '\1'", sql)
        sql = re.sub(r"(?i)(=\s*)-1\b", r"\g<1>1", sql)
        sql = re.sub(r"(?i)(=\s*)True\b", r"\g<1>1", sql)
        sql = re.sub(r"(?i)(=\s*)False\b", r"\g<1>0", sql)

        ref_tables = [
            t["legacy_name"]
            for t in local_tables
            if re.search(rf"(?i)\bFROM\s+(?:\[)?{re.escape(t['legacy_name'])}(?:\])?\b|\bJOIN\s+(?:\[)?{re.escape(t['legacy_name'])}(?:\])?\b", raw_sql)
        ]

        q_meta_type: int | None = None
        q_hidden = False
        q_desc: str | None = None
        q_passthrough_connect: str | None = None
        q_json_path = qf.with_suffix(".json")
        if q_json_path.is_file():
            try:
                qj_items = (json.loads(q_json_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
                if isinstance(qj_items, dict):
                    if isinstance(qj_items.get("QueryType"), int):
                        q_meta_type = qj_items["QueryType"]
                    q_hidden = bool(qj_items.get("Hidden", False))
                    q_desc = str(qj_items.get("Description") or "").strip() or None
                    if qj_items.get("Connect"):
                        q_passthrough_connect = str(qj_items["Connect"])
            except (ValueError, TypeError):
                pass
        if q_passthrough_connect and lane == 1:
            lane = 2

        needs_ai = is_action or is_crosstab or bool(detected_traps) or bool(q_passthrough_connect)
        design_ir = _parse_query_design_ir(
            raw_sql,
            local_tables,
            saved_query_names,
            is_action=is_action,
            is_crosstab=is_crosstab,
        )
        queries_out.append(
            {
                "legacy_name": qf.stem,
                "slug": to_slug(qf.stem),
                "label": qf.stem,
                "lane": lane,
                "kind": "action_query" if is_action else "select_query",
                "query_type_code": q_meta_type,
                "hidden": q_hidden,
                "description": q_desc,
                "is_passthrough": bool(q_passthrough_connect),
                "referenced_tables": ref_tables,
                "detected_traps": detected_traps,
                "needs_ai_review": needs_ai,
                "raw_sql": raw_sql,
                "transpiled_sql": sql,
                "design": design_ir,
                "min_role": "editor" if is_action else "viewer",
                "source_file": qf.relative_to(exports_dir).as_posix(),
            }
        )
    return queries_out


def parse_macros_ir(exports_dir: Path) -> list[dict[str, Any]]:
    mdir = exports_dir / "macros"
    if not mdir.is_dir():
        return []

    macros_out: list[dict[str, Any]] = []
    for mf in sorted(mdir.glob("*.macro")):
        text = mf.read_text(encoding="utf-8-sig", errors="replace")
        tree = parse_access_tree(text)
        steps: list[dict[str, Any]] = []
        current_sub = "Main"
        action_names: set[str] = set()

        for block in tree["children"]:
            bp = block["props"]
            if "MacroName" in bp:
                current_sub = str(bp["MacroName"])
            act = bp.get("Action")
            if act:
                act_str = str(act).strip()
                action_names.add(act_str)
                steps.append(
                    {
                        "sub_macro": current_sub,
                        "action": act_str,
                        "condition": bp.get("Condition") or None,
                        "argument": bp.get("Argument") or None,
                        "comment": bp.get("Comment") or None,
                    }
                )

        lower_actions = {a.lower() for a in action_names}
        is_startup = mf.stem.lower() == "autoexec"
        has_asm05 = bool(lower_actions & ASM05_MACRO_ACTIONS)
        com_traps = sorted(a for a in action_names if a.lower() in COM_MACRO_ACTIONS)
        if is_startup:
            classification = "startup"
        elif has_asm05:
            classification = "asm05_prohibited"
        elif lower_actions and lower_actions.issubset(UI_ONLY_MACRO_ACTIONS):
            classification = "ui_only"
        else:
            classification = "business_workflow"

        macros_out.append(
            {
                "legacy_name": mf.stem,
                "slug": to_slug(mf.stem),
                "label": mf.stem,
                "is_startup_macro": is_startup,
                "classification": classification,
                "actions": sorted(action_names),
                "com_traps": com_traps,
                "steps": steps,
                "min_role": "editor",
                "source_file": mf.relative_to(exports_dir).as_posix(),
            }
        )
    return macros_out


def _parse_vba_params(raw_params: str) -> list[dict[str, Any]]:
    if not raw_params.strip():
        return []
    params: list[dict[str, Any]] = []
    for part in raw_params.split(","):
        tok = part.strip()
        if not tok:
            continue
        is_optional = bool(re.match(r"(?i)^Optional\b", tok))
        tok = re.sub(r"(?i)^Optional\s+", "", tok)
        passing = "ByRef"
        if re.match(r"(?i)^ByVal\b", tok):
            passing = "ByVal"
            tok = re.sub(r"(?i)^ByVal\s+", "", tok)
        elif re.match(r"(?i)^ByRef\b", tok):
            passing = "ByRef"
            tok = re.sub(r"(?i)^ByRef\s+", "", tok)
        tok = re.sub(r"(?i)^ParamArray\s+", "", tok)
        default_val = None
        if "=" in tok:
            tok, default_val = tok.split("=", 1)
            default_val = default_val.strip()
        vba_type = "Variant"
        m_as = re.search(r"(?i)\s+As\s+([A-Za-z0-9_.()]+)\s*$", tok)
        if m_as:
            vba_type = m_as.group(1).strip()
            tok = tok[: m_as.start()].strip()
        pname = re.sub(r"[^A-Za-z0-9_]", "", tok.rstrip("()"))
        if not pname:
            continue
        py_name = to_slug(pname)
        py_type = VBA_TYPE_MAP.get(vba_type.lower().rstrip("()"), "Any")
        params.append(
            {
                "legacy_name": pname,
                "py_name": py_name,
                "vba_type": vba_type,
                "py_type": py_type,
                "passing": passing,
                "optional": is_optional or default_val is not None,
                "default": default_val,
            }
        )
    return params


def parse_vba_ir(exports_dir: Path) -> list[dict[str, Any]]:
    """Deterministically parse .bas modules and form/report .cls code-behind into VBA procedure IR."""
    sources: list[tuple[str, Path]] = []
    for kind, sub, patterns in (
        ("bas", "modules", ("*.bas", "*.cls")),
        ("form_cls", "forms", ("*.cls",)),
        ("report_cls", "reports", ("*.cls",)),
    ):
        d = exports_dir / sub
        if d.is_dir():
            for pat in patterns:
                for f in sorted(d.glob(pat)):
                    sources.append((kind, f))

    procedures: list[dict[str, Any]] = []
    seen_py_func_names: set[str] = set()
    for mod_kind, fpath in sources:
        raw_text = fpath.read_text(encoding="utf-8-sig", errors="replace")
        # Join VBA line continuations (" _\n") while tracking approximate line numbers
        raw_lines = raw_text.splitlines()
        option_base_1 = bool(re.search(r"(?im)^\s*Option\s+Base\s+1\b", raw_text))
        option_compare_text = bool(re.search(r"(?im)^\s*Option\s+Compare\s+Text\b", raw_text))

        i = 0
        while i < len(raw_lines):
            line = raw_lines[i]
            start_line = i + 1
            joined = line
            while joined.rstrip().endswith(" _") and i + 1 < len(raw_lines):
                i += 1
                joined = joined.rstrip()[:-1] + raw_lines[i].strip()
            m = VBA_PROC_START_RE.match(joined)
            if not m:
                i += 1
                continue
            visibility = (m.group(1) or "Public").capitalize()
            proc_kind = m.group(2).strip()
            proc_name = m.group(3).strip()
            params = _parse_vba_params(m.group(4) or "")
            ret_vba = (m.group(5) or ("Variant" if proc_kind.lower().startswith("function") else "None")).strip()
            ret_py = "None" if ret_vba == "None" else VBA_TYPE_MAP.get(ret_vba.lower(), "Any")

            body_lines: list[str] = []
            i += 1
            while i < len(raw_lines):
                bl = raw_lines[i]
                if VBA_PROC_END_RE.match(bl):
                    break
                body_lines.append(bl)
                i += 1
            end_line = i + 1
            body_text = "\n".join(body_lines)

            traps = [tname for tname, pat in VBA_TRAPS if pat.search(body_text)]
            if option_base_1:
                traps.append("OPTION_BASE_1")
            # Detect ByRef parameter reassignment inside body
            mutated_byref: list[str] = []
            for p in params:
                if p["passing"] == "ByRef":
                    if re.search(rf"(?im)^\s*(?:Set\s+)?{re.escape(p['legacy_name'])}\s*=", body_text):
                        mutated_byref.append(p["py_name"])
            if mutated_byref:
                traps.append("BYREF_MUTATION")

            is_ui_event = (
                mod_kind in ("form_cls", "report_cls")
                and bool(VBA_UI_ONLY_RE.search(body_text))
                and not bool(VBA_BACKEND_HINT_RE.search(body_text))
            )
            classification = "ui_event" if is_ui_event else "backend_service"

            base_fn = to_slug(f"{fpath.stem}_{proc_name}")
            fn_name = base_fn
            suffix_idx = 2
            while fn_name in seen_py_func_names:
                sfx = f"_{suffix_idx}"
                fn_name = f"{base_fn[: max(1, 40 - len(sfx))]}{sfx}"
                suffix_idx += 1
            seen_py_func_names.add(fn_name)

            procedures.append(
                {
                    "module_name": fpath.stem,
                    "module_kind": mod_kind,
                    "proc_name": proc_name,
                    "py_func_name": fn_name,
                    "proc_kind": proc_kind,
                    "visibility": visibility,
                    "classification": classification,
                    "params": params,
                    "mutated_byref_params": mutated_byref,
                    "return_vba_type": ret_vba,
                    "return_py_type": ret_py,
                    "option_base_1": option_base_1,
                    "option_compare_text": option_compare_text,
                    "detected_traps": sorted(set(traps)),
                    "start_line": start_line,
                    "end_line": end_line,
                    "loc": sum(1 for ln in body_lines if ln.strip() and not ln.strip().startswith("'")),
                    "source_file": fpath.relative_to(exports_dir).as_posix(),
                }
            )
            i += 1

    return procedures


def scan_object_catalog(
    exports_dir: Path,
    local_tables: list[dict[str, Any]],
    overrides: dict[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    excl_queries = {x.lower() for x in overrides.get("exclude_queries", [])}
    excl_forms = {x.lower() for x in overrides.get("exclude_forms", [])}
    excl_reports = {x.lower() for x in overrides.get("exclude_reports", [])}
    pdf_tracks: dict[str, str] = {k.lower(): v for k, v in overrides.get("pdf_tracks", {}).items()}

    queries_ir = [
        q for q in parse_queries_ir(exports_dir, local_tables)
        if q["legacy_name"].lower() not in excl_queries and q["slug"] not in excl_queries
    ]
    forms_ir = [
        f for f in parse_forms_ir(exports_dir, local_tables, queries_ir, overrides=overrides)
        if f["legacy_name"].lower() not in excl_forms and f["slug"] not in excl_forms
    ]
    reports_ir = []
    for r in parse_reports_ir(exports_dir, local_tables, queries_ir):
        if r["legacy_name"].lower() in excl_reports or r["slug"] in excl_reports:
            continue
        track_override = pdf_tracks.get(r["slug"]) or pdf_tracks.get(r["legacy_name"].lower())
        if track_override in ("weasyprint", "typst"):
            r["pdf_track"] = track_override
        reports_ir.append(r)

    macros_ir = parse_macros_ir(exports_dir)
    vba_procs = parse_vba_ir(exports_dir)

    modules: list[dict[str, Any]] = []
    mod_dir = exports_dir / "modules"
    if mod_dir.is_dir():
        for bf in sorted(list(mod_dir.glob("*.bas")) + list(mod_dir.glob("*.cls"))):
            lines = [ln for ln in bf.read_text(encoding="utf-8-sig", errors="replace").splitlines() if ln.strip()]
            modules.append(
                {
                    "legacy_name": bf.stem,
                    "kind": bf.suffix.lstrip("."),
                    "loc": len(lines),
                    "source_file": bf.relative_to(exports_dir).as_posix(),
                }
            )

    return {
        "tables": [
            {
                "legacy_name": tbl["legacy_name"],
                "slug": tbl["slug"],
                "target_table": tbl["target_table"],
                "label": tbl["legacy_name"],
                "readonly": tbl["readonly"],
                "min_role": "viewer",
            }
            for tbl in local_tables
        ],
        "queries": queries_ir,
        "forms": forms_ir,
        "reports": reports_ir,
        "macros": macros_ir,
        "modules": modules,
        "vba_procedures": vba_procs,
    }


def build_ir(
    exports_dir: Path,
    *,
    app_slug: str,
    domain: str,
    tenant: str,
    exclude_attachments: bool,
    overrides: dict[str, Any],
) -> dict[str, Any]:
    tbldefs_dir = exports_dir / "tbldefs"
    if not tbldefs_dir.is_dir():
        raise FileNotFoundError(f"tbldefs/ directory not found under {exports_dir}")

    excluded_tables = {t.lower() for t in overrides.get("exclude_tables", [])}
    excluded_col_pairs = {c.lower() for c in overrides.get("exclude_columns", [])}
    readonly_tables = {t.lower() for t in overrides.get("readonly_tables", [])}
    table_renames: dict[str, str] = overrides.get("table_renames", {})

    # Collect local tables (XML preferred, SQL fallback) and linked-table JSONs
    xml_by_stem = {p.stem: p for p in sorted(tbldefs_dir.glob("*.xml"))}
    sql_by_stem = {p.stem: p for p in sorted(tbldefs_dir.glob("*.sql"))}
    json_by_stem = {p.stem: p for p in sorted(tbldefs_dir.glob("*.json"))}

    external_odbc_links: list[dict[str, Any]] = []
    split_access_links: list[dict[str, Any]] = []
    local_tables: list[dict[str, Any]] = []
    used_target_tables: set[str] = set()

    all_stems = sorted(set(xml_by_stem) | set(sql_by_stem) | set(json_by_stem))
    for stem in all_stems:
        if stem.lower().startswith(("msys", "~tmp", "usys")):
            continue
        if stem.lower() in excluded_tables:
            continue

        # Check linked-table metadata JSON first if no XML/SQL exists
        if stem in json_by_stem and stem not in xml_by_stem and stem not in sql_by_stem:
            try:
                jobj = json.loads(json_by_stem[stem].read_text(encoding="utf-8-sig", errors="replace"))
                items = jobj.get("Items", jobj)
                conn = str(items.get("Connect", ""))
                if conn.upper().startswith("ODBC;"):
                    external_odbc_links.append(
                        {
                            "legacy_table": items.get("Name", stem),
                            "source_dsn": "<REDACTED_DSN_NAME>",
                            "sync_method": "dblink_or_oms",
                            "target_oceanbase_schema": "REF_EXTERNAL",
                            "target_oceanbase_table": to_oracle_ident(stem, suffix="TBL"),
                        }
                    )
                    continue
                if ";DATABASE=" in conn.upper():
                    db_match = re.search(r"(?i);DATABASE=([^;]+)", conn)
                    backend_path = db_match.group(1).strip() if db_match else ""
                    backend_clean = backend_path[4:] if backend_path.lower().startswith("rel:") else backend_path
                    backend_basename = re.split(r"[\\/]", backend_clean)[-1] if backend_clean else ""
                    backend_stem = re.sub(r"(?i)\.(accdb|mdb|accde|mde)$", "", backend_basename)
                    backend_norm = re.sub(r"[^A-Za-z0-9]+", "_", backend_stem).strip("_").upper()
                    linked_overrides = overrides.get("linked_backend_schemas") or {}
                    target_backend_schema = (
                        linked_overrides.get(backend_path)
                        or linked_overrides.get(backend_basename)
                        or (f"ACCESS_{backend_norm}"[:60].rstrip("_") if backend_norm else "ACCESS_LINKED_BACKEND")
                    )
                    src_tbl_name = str(items.get("SourceTableName", stem))
                    split_access_links.append(
                        {
                            "legacy_table": items.get("Name", stem),
                            "source_table_name": src_tbl_name,
                            "backend_db_path": backend_path,
                            "backend_db_name": backend_basename,
                            "target_oceanbase_schema": target_backend_schema,
                            "target_oceanbase_table": to_oracle_ident(src_tbl_name, suffix="TBL"),
                        }
                    )
                    continue
            except json.JSONDecodeError:
                pass

        parsed = (
            parse_table_xml(xml_by_stem[stem], exclude_attachments=exclude_attachments)
            if stem in xml_by_stem
            else parse_table_sql(sql_by_stem[stem], exclude_attachments=exclude_attachments)
        )

        # Apply user column exclusions from overrides
        if excluded_col_pairs:
            kept_cols = []
            for col in parsed["columns"]:
                key = f"{parsed['legacy_name']}.{col['legacy_name']}".lower()
                if key in excluded_col_pairs:
                    parsed["excluded_columns"].append(
                        {"legacy_column": col["legacy_name"], "reason": "Excluded via ir_overrides.json"}
                    )
                else:
                    kept_cols.append(col)
            parsed["columns"] = kept_cols

        target_tbl = (
            to_oracle_ident(table_renames[parsed["legacy_name"]], suffix="TBL")
            if parsed["legacy_name"] in table_renames
            else to_oracle_ident(parsed["legacy_name"], suffix="TBL")
        )
        base_tt = target_tbl
        idx_num = 2
        while target_tbl in used_target_tables:
            target_tbl = f"{base_tt}_{idx_num}"
            idx_num += 1
        used_target_tables.add(target_tbl)

        # Ensure every table has a primary key (SPEC-01 Sec. 4)
        pk_cols = [c["target_col"] for c in parsed["columns"] if c["is_pk"]]
        synthetic_pk = False
        if not pk_cols:
            synthetic_pk = True
            syn_col = {
                "legacy_name": "ID",
                "target_col": "ID",
                "attr_name": "id",
                "label": "ID",
                "jet_type": "autonumber",
                "access_type": "AutoNumber (Synthetic PK)",
                "oracle_type": "NUMBER(19) GENERATED BY DEFAULT AS IDENTITY",
                "sa_type": "BigInteger",
                "py_type": "int",
                "max_length": None,
                "nullable": False,
                "is_pk": True,
                "is_identity": True,
                "boolean_neg1_to_1": False,
                "is_free_text": False,
                "append_only": False,
                "default_value": None,
                "validation_rule": None,
                "validation_text": None,
                "row_source_type": None,
                "row_source": None,
                "value_list": [],
                "column_width_twips": None,
                "width_px": 90,
                "min_width_px": 85,
                "column_order": 0,
                "column_hidden": False,
                "ordinal_position": -1,
            }
            parsed["columns"].insert(0, syn_col)
            pk_cols = ["ID"]

        # Determine rtrim_columns (short text VARCHAR2 <= 128 CHAR)
        rtrim_cols = [
            c["target_col"]
            for c in parsed["columns"]
            if c["is_free_text"] and c["max_length"] is not None and c["max_length"] <= 128
        ]

        # Build clean non-PK secondary indexes (deduplicated by target columns)
        legacy_to_target = {c["legacy_name"]: c["target_col"] for c in parsed["columns"]}
        clean_indexes: list[dict[str, Any]] = []
        # Oracle/OceanBase forbids duplicate indexes on the exact same column list (ORA-01408),
        # including secondary Access indexes duplicating the Primary Key column list (e.g. Filters.ID).
        seen_idx_col_tuples: set[tuple[str, ...]] = {tuple(pk_cols)} if pk_cols else set()
        for idx in parsed["indexes"]:
            if idx["primary"]:
                continue
            tcols = [legacy_to_target[lc] for lc in idx["legacy_columns"] if lc in legacy_to_target]
            if not tcols:
                continue
            col_tuple = tuple(tcols)
            if col_tuple in seen_idx_col_tuples:
                continue
            seen_idx_col_tuples.add(col_tuple)
            idx_name = f"IX_{target_tbl[:20]}_{'_'.join(tcols)[:24]}".upper()[:48]
            clean_indexes.append(
                {
                    "name": idx_name,
                    "columns": tcols,
                    "unique": bool(idx["unique"]),
                }
            )

        local_tables.append(
            {
                "legacy_name": parsed["legacy_name"],
                "slug": to_slug(parsed["legacy_name"]),
                "target_table": target_tbl,
                "model_name": to_pascal_case(target_tbl),
                "source_type": 1,
                "synthetic_pk": synthetic_pk,
                "pk_columns": pk_cols,
                "has_version_column": True,
                "columnstore_enabled": False,
                "readonly": parsed["legacy_name"].lower() in readonly_tables,
                "rtrim_columns": rtrim_cols,
                "columns": parsed["columns"],
                "excluded_columns": parsed["excluded_columns"],
                "mvf_columns": parsed["mvf_columns"],
                "indexes": clean_indexes,
                "foreign_keys": [],
                "table_validation_rule": parsed["table_validation_rule"],
                "table_validation_text": parsed["table_validation_text"],
            }
        )

    # Resolve relations/*.json into table foreign_keys & widen FK types to NUMBER(19) when referencing NUMBER(19) PKs
    tbl_by_legacy = {t["legacy_name"].lower(): t for t in local_tables}
    relations = parse_relations(exports_dir)
    for rel in relations:
        parent = tbl_by_legacy.get(rel["parent_legacy_table"].lower())
        child = tbl_by_legacy.get(rel["child_legacy_table"].lower())
        if not parent or not child:
            continue
        parent_cols = {c["legacy_name"].lower(): c for c in parent["columns"]}
        child_cols = {c["legacy_name"].lower(): c for c in child["columns"]}
        fk_pairs = []
        for f in rel["fields"]:
            pc = parent_cols.get(f["parent_col"].lower())
            cc = child_cols.get(f["child_col"].lower())
            if pc and cc:
                # SPEC-01: Widen Long Integer FK referencing NUMBER(19) PK to NUMBER(19)
                if "NUMBER(19)" in pc["oracle_type"] and cc["sa_type"] == "Integer":
                    nn = "" if cc["nullable"] else " NOT NULL"
                    cc["oracle_type"] = f"NUMBER(19){nn}"
                    cc["sa_type"] = "BigInteger"
                fk_pairs.append(
                    {
                        "child_col": cc["target_col"],
                        "parent_table": parent["target_table"],
                        "parent_col": pc["target_col"],
                    }
                )
        if fk_pairs:
            child["foreign_keys"].append(
                {
                    "name": f"FK_{child['target_table'][:18]}_{fk_pairs[0]['child_col'][:18]}".upper()[:48],
                    "parent_table": parent["target_table"],
                    "parent_legacy_table": parent["legacy_name"],
                    "columns": fk_pairs,
                    "on_delete": "CASCADE" if rel["cascade_delete"] else "SET NULL",
                }
            )

    # Build multi_value_fields list
    mvf_entries: list[dict[str, Any]] = []
    for tbl in local_tables:
        pk0 = tbl["pk_columns"][0]
        for mc in tbl["mvf_columns"]:
            col_ident = to_oracle_ident(mc["legacy_column"], suffix="VAL")
            mvf_entries.append(
                {
                    "legacy_table": tbl["legacy_name"],
                    "legacy_column": mc["legacy_column"],
                    "junction_table": f"{tbl['target_table']}_{col_ident}_MAP"[:56],
                    "parent_fk": f"{tbl['target_table']}_{pk0}"[:56],
                    "value_fk": f"{col_ident}_VALUE"[:56],
                }
            )

    default_schema = f"ACCESS_{re.sub(r'[^A-Za-z0-9]+', '_', app_slug).strip('_').upper()}"[:60].rstrip("_")
    schema_name = str(overrides.get("schema_name") or default_schema)
    catalog = scan_object_catalog(exports_dir, local_tables, overrides)
    display_name = str(overrides.get("display_name") or " ".join(w.capitalize() for w in app_slug.split("_")))

    default_ext_funcs = {
        "import_excel": True,
        "import_csv": True,
        "import_xml": False,
        "import_html": False,
        "export_excel": True,
        "export_csv": True,
        "export_pdf": True,
        "export_xml": False,
        "export_word": False,
        "export_html": False,
        "export_email": False,
        "saved_imports": True,
        "saved_exports": True,
    }
    ext_ov = overrides.get("external_data") if isinstance(overrides.get("external_data"), dict) else {}
    ext_funcs = dict(default_ext_funcs)
    if isinstance(ext_ov.get("functions"), dict):
        for fk, fv in ext_ov["functions"].items():
            if fk in ext_funcs:
                ext_funcs[fk] = bool(fv)
    external_data_cfg = {
        "enabled": bool(ext_ov.get("enabled", True)),
        "spec_storage_mode": str(ext_ov.get("spec_storage_mode") or "hybrid"),
        "server_spec_dir": str(ext_ov.get("server_spec_dir") or "./local_specs"),
        "max_import_rows": int(ext_ov.get("max_import_rows", 10000)),
        "max_export_rows": int(ext_ov.get("max_export_rows", 50000)),
        "functions": ext_funcs,
        "import_allowed_tables": list(ext_ov.get("import_allowed_tables") or ["*"]),
        "export_allowed_objects": list(ext_ov.get("export_allowed_objects") or ["*"]),
    }

    default_di_features = {
        "table_design": True,
        "query_design": True,
        "query_active_sql": True,
        "query_legacy_sql": True,
        "where_used": True,
        "live_data_health": True,
    }
    di_ov = overrides.get("design_inspector") if isinstance(overrides.get("design_inspector"), dict) else {}
    di_feats = dict(default_di_features)
    if isinstance(di_ov.get("features"), dict):
        for fk, fv in di_ov["features"].items():
            if fk in di_feats:
                di_feats[fk] = bool(fv)
    design_inspector_cfg = {
        "enabled": bool(di_ov.get("enabled", True)),
        "min_role": str(di_ov.get("min_role") or "viewer").lower(),
        "features": di_feats,
        "live_health_min_role": str(di_ov.get("live_health_min_role") or "editor").lower(),
        "max_health_scan_rows": int(di_ov.get("max_health_scan_rows", 100000)),
        "health_timeout_seconds": int(di_ov.get("health_timeout_seconds", 5)),
        "hide_tables": list(di_ov.get("hide_tables") or []),
        "hide_queries": list(di_ov.get("hide_queries") or []),
        "hide_min_max_columns": list(di_ov.get("hide_min_max_columns") or []),
    }
    where_used = _build_where_used_map(local_tables, catalog)

    document_tabs_enabled = _extract_document_tabs_enabled(exports_dir, overrides)
    nav_pane_cfg = _parse_nav_pane_categories(exports_dir, local_tables, catalog, overrides)

    # Extract vbe-references.json, tdmacros/ (and legacy tmacros/), imexspecs/, dbs-properties.json metadata, and append-only fields (FIND-051, FIND-066)
    vbe_references: list[dict[str, Any]] = []
    vbe_refs_path = exports_dir / "vbe-references.json"
    if vbe_refs_path.is_file():
        try:
            vr_items = (json.loads(vbe_refs_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
            if isinstance(vr_items, dict):
                for rname, rmeta in vr_items.items():
                    if isinstance(rmeta, dict):
                        vbe_references.append(
                            {
                                "name": str(rname),
                                "guid": str(rmeta.get("GUID") or ""),
                                "version": str(rmeta.get("Version") or ""),
                                "is_external_com": str(rname).lower() not in {"vba", "access", "stdole", "dao", "adodb"},
                            }
                        )
        except (ValueError, TypeError):
            pass

    data_macros: list[dict[str, Any]] = []
    seen_data_macro_tables: set[str] = set()
    for tmacros_dir in (exports_dir / "tdmacros", exports_dir / "tmacros"):
        if not tmacros_dir.is_dir():
            continue
        for f in sorted(tmacros_dir.iterdir()):
            if not f.is_file() or f.stem in seen_data_macro_tables:
                continue
            seen_data_macro_tables.add(f.stem)
            events: list[str] = []
            try:
                dm_text = f.read_text(encoding="utf-8-sig", errors="replace")
                events = sorted(set(re.findall(r'Event="([^"]+)"', dm_text)))
            except OSError:
                pass
            entry: dict[str, Any] = {
                "table": f.stem,
                "source_file": f.relative_to(exports_dir).as_posix(),
            }
            if events:
                entry["events"] = events
            data_macros.append(entry)
    imex_dir = exports_dir / "imexspecs"
    imex_specs: list[dict[str, str]] = (
        [
            {"name": f.stem, "source_file": f.relative_to(exports_dir).as_posix()}
            for f in sorted(imex_dir.iterdir())
            if f.is_file()
        ]
        if imex_dir.is_dir()
        else []
    )
    dbs_meta: dict[str, Any] = {}
    dbs_props_path = exports_dir / "dbs-properties.json"
    if dbs_props_path.is_file():
        try:
            d_items = (json.loads(dbs_props_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
            if isinstance(d_items, dict):
                for pk, ok in (
                    ("AppTitle", "app_title"),
                    ("ANSI Query Mode", "ansi_query_mode"),
                    ("Default Zoom Level", "default_zoom_level"),
                    ("QueryTimeout", "query_timeout"),
                ):
                    ent = d_items.get(pk)
                    if isinstance(ent, dict) and ent.get("Value") not in (None, ""):
                        dbs_meta[ok] = ent.get("Value")
        except (ValueError, TypeError):
            pass

    append_only_columns: list[dict[str, str]] = [
        {
            "table_slug": tbl["slug"],
            "legacy_table": tbl["legacy_name"],
            "attr_name": col["attr_name"],
            "legacy_column": col["legacy_name"],
        }
        for tbl in local_tables
        for col in tbl["columns"]
        if col.get("append_only")
    ]

    if not overrides.get("display_name") and dbs_meta.get("app_title"):
        display_name = str(dbs_meta["app_title"])

    return {
        "ir_version": "3.1",
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "app": {
            "slug": app_slug,
            "display_name": display_name,
            "domain": domain,
            "mount_prefix": f"/apps/{domain}/{app_slug}",
            "wire_protocol_mode": "oracle",
            "oceanbase_tenant": tenant,
            "oceanbase_schema": schema_name,
            "document_tabs": document_tabs_enabled,
            "startup_form": str(overrides.get("startup_form") or "").strip() or None,
            "startup_preference": (
                overrides.get("startup_preference")
                if isinstance(overrides.get("startup_preference"), dict)
                else None
            ),
            "dbs_properties": dbs_meta,
        },
        "nav_pane": nav_pane_cfg,
        "external_data": external_data_cfg,
        "design_inspector": design_inspector_cfg,
        "where_used": where_used,
        "tables": local_tables,
        "append_only_columns": append_only_columns,
        "multi_value_fields": mvf_entries,
        "external_odbc_links": external_odbc_links,
        "split_access_links": split_access_links,
        "vbe_references": vbe_references,
        "data_macros": data_macros,
        "imex_specs": imex_specs,
        "objects": catalog,
    }


def emit_schema_mapping(ir: dict[str, Any]) -> dict[str, Any]:
    """Convert APP_IR.json into a valid TMPL-02 SCHEMA_MAPPING.json."""
    tables_map: dict[str, Any] = {}
    for tbl in ir["tables"]:
        cols_map: dict[str, Any] = {}
        for col in tbl["columns"]:
            if tbl["synthetic_pk"] and col["target_col"] == "ID" and col["ordinal_position"] == -1:
                continue
            cols_map[col["legacy_name"]] = {
                "target_col": col["target_col"],
                "access_type": col["access_type"],
                "oracle_type": col["oracle_type"],
                "boolean_neg1_to_1": col["boolean_neg1_to_1"],
                "date_truncation_notes": None,
            }
        tables_map[tbl["legacy_name"]] = {
            "target_table": tbl["target_table"],
            "source_type": tbl["source_type"],
            "synthetic_pk": tbl["synthetic_pk"],
            "pk_columns": tbl["pk_columns"],
            "has_version_column": tbl["has_version_column"],
            "columnstore_enabled": tbl["columnstore_enabled"],
            "rtrim_columns": tbl["rtrim_columns"],
            "auto_increment_next": None,
            "columns": cols_map,
        }
    return {
        "schema_version": "2.0",
        "app_slug": ir["app"]["slug"],
        "domain": ir["app"]["domain"],
        "wire_protocol_mode": ir["app"]["wire_protocol_mode"],
        "oceanbase_tenant": ir["app"]["oceanbase_tenant"],
        "oceanbase_schema": ir["app"]["oceanbase_schema"],
        "generated_at": ir["generated_at"],
        "tables": tables_map,
        "multi_value_fields": ir["multi_value_fields"],
        "split_access_links": ir["split_access_links"],
        "external_odbc_links": ir["external_odbc_links"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Deterministically parse msaccess-vcs-addin v5.1 exports into APP_IR.json (+ SCHEMA_MAPPING.json)."
    )
    parser.add_argument("--exports-dir", type=Path, default=Path("legacy_exports"), help="Path to legacy_exports/")
    parser.add_argument("--slug", type=str, help="App slug (defaults to normalized current folder name)")
    parser.add_argument("--domain", type=str, default="general_services", help="Business domain (default: general_services)")
    parser.add_argument("--tenant", type=str, default="ob_tenant_01", help="OceanBase tenant (default: ob_tenant_01)")
    parser.add_argument(
        "--fail-on-attachments",
        action="store_true",
        help="Fail instead of excluding ASM-01 Attachment/OLE columns",
    )
    parser.add_argument("--overrides", type=Path, help="Optional ir_overrides.json path")
    parser.add_argument("--out", type=Path, help="Output APP_IR.json path")
    parser.add_argument("--emit-schema-mapping", type=Path, help="Optional output SCHEMA_MAPPING.json path")
    args = parser.parse_args()

    slug = args.slug or to_slug(Path.cwd().name)
    overrides: dict[str, Any] = {}
    if args.overrides and args.overrides.exists():
        overrides = json.loads(args.overrides.read_text(encoding="utf-8"))

    ir = build_ir(
        args.exports_dir.resolve(),
        app_slug=slug,
        domain=args.domain,
        tenant=args.tenant,
        exclude_attachments=not args.fail_on_attachments,
        overrides=overrides,
    )

    out_path = args.out or (Path("app") / "domains" / args.domain / slug / "APP_IR.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ir, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote APP_IR.json (v{ir['ir_version']}): {out_path} "
        f"({len(ir['tables'])} tables, {len(ir['objects']['queries'])} queries, "
        f"{len(ir['objects']['forms'])} forms, {len(ir['objects']['reports'])} reports, "
        f"{len(ir['objects']['macros'])} macros, {len(ir['objects']['vba_procedures'])} VBA procs)"
    )

    if args.emit_schema_mapping:
        sm = emit_schema_mapping(ir)
        args.emit_schema_mapping.parent.mkdir(parents=True, exist_ok=True)
        args.emit_schema_mapping.write_text(json.dumps(sm, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote SCHEMA_MAPPING.json: {args.emit_schema_mapping}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
