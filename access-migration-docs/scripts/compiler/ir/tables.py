"""Parsers for msaccess-vcs-addin tbldefs/*.xml, tbldefs/*.sql, and relations/*.json."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .naming import (
    FACTORY_AUDIT_COLS,
    OD_NS,
    SQL_COL_RE,
    XSD_NS,
    compute_column_widths,
    decode_access_xml_name,
    map_jet_type,
    parse_value_list,
    to_oracle_ident,
)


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

