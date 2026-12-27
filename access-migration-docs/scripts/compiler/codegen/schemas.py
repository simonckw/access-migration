"""Pydantic v2 schema and MS Access ValidationRule/DefaultValue codegen."""

from __future__ import annotations

import re
from typing import Any

from .common import GEN_HEADER
from .models import py_type_annotation


def _parse_access_default_literal(raw: Any, py_type: str, boolean_neg1_to_1: bool) -> Any:
    """Decode literal MS Access DefaultValue strings into JSON-safe Python defaults (FIND-051)."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    if s.startswith("="):
        s = s[1:].strip()
    if boolean_neg1_to_1:
        low = s.lower().strip('"').strip("'")
        if low in ("yes", "true", "1", "-1"):
            return 1
        if low in ("no", "false", "0"):
            return 0
        return None
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    if py_type == "int":
        try:
            return int(s)
        except ValueError:
            return None
    if py_type in ("Decimal", "float"):
        try:
            float(s)
            return int(s) if s.lstrip("-").isdigit() else float(s)
        except ValueError:
            return None
    return None


def _compile_table_validation_lines(tbl: dict[str, Any]) -> tuple[list[str], list[str], bool]:
    """Translate deterministic Access table/column ValidationRules into Pydantic validators (FIND-051).

    Returns (field_validator_lines, model_validator_lines, uses_model_validator).
    """
    field_lines: list[str] = []
    model_lines: list[str] = []
    col_by_legacy = {c["legacy_name"].lower(): c for c in tbl["columns"]}

    # 1. Column-level ValidationRules (e.g. >=#1/1/1900#, >=0, >0)
    for col in tbl["columns"]:
        if col["is_identity"]:
            continue
        raw_rule = str(col.get("validation_rule") or "").strip()
        if not raw_rule:
            continue
        vmsg = str(col.get("validation_text") or f"{col['label']} failed validation rule: {raw_rule}").strip()
        attr = col["attr_name"]
        m_dt = re.fullmatch(r"(>=|<=|>|<)\s*#(\d{1,4})[/-](\d{1,2})[/-](\d{1,4})#", raw_rule)
        if m_dt and col["py_type"] in ("datetime", "date"):
            op, p1, p2, p3 = m_dt.group(1), int(m_dt.group(2)), int(m_dt.group(3)), int(m_dt.group(4))
            yr, mo, dy = (p1, p2, p3) if p1 >= 1000 else (p3, p1, p2)
            field_lines.extend(
                [
                    f'    @field_validator("{attr}")',
                    "    @classmethod",
                    f"    def _validate_{attr}_rule(cls, v: Any) -> Any:",
                    "        if v is not None:",
                    f"            bound = datetime({yr}, {mo}, {dy})",
                    "            cmp_v = v.replace(tzinfo=None) if hasattr(v, 'tzinfo') and v.tzinfo else v",
                    f"            if not (cmp_v {op} bound):",
                    f"                raise ValueError({vmsg!r})",
                    "        return v",
                ]
            )
            continue
        m_num = re.fullmatch(r"(>=|<=|>|<)\s*(-?\d+(?:\.\d+)?)", raw_rule)
        if m_num and col["py_type"] in ("int", "Decimal", "float") and not col["boolean_neg1_to_1"]:
            op, num_s = m_num.group(1), m_num.group(2)
            bound_expr = f"Decimal({num_s!r})" if col["py_type"] == "Decimal" else num_s
            field_lines.extend(
                [
                    f'    @field_validator("{attr}")',
                    "    @classmethod",
                    f"    def _validate_{attr}_rule(cls, v: Any) -> Any:",
                    f"        if v is not None and not (v {op} {bound_expr}):",
                    f"            raise ValueError({vmsg!r})",
                    "        return v",
                ]
            )

    # 2. Table-level cross-field ValidationRule (e.g. [Retired Date]>=[Acquired Date])
    raw_trule = str(tbl.get("table_validation_rule") or "").strip()
    if raw_trule:
        tmsg = str(tbl.get("table_validation_text") or f"Record failed table validation rule: {raw_trule}").strip()
        m_cmp = re.fullmatch(r"\[([^\]]+)\]\s*(>=|<=|>|<|=|<>)\s*\[([^\]]+)\]", raw_trule)
        if m_cmp:
            c_left = col_by_legacy.get(m_cmp.group(1).strip().lower())
            c_right = col_by_legacy.get(m_cmp.group(3).strip().lower())
            py_op = {"=": "==", "<>": "!="}.get(m_cmp.group(2), m_cmp.group(2))
            if c_left and c_right:
                la, ra = c_left["attr_name"], c_right["attr_name"]
                model_lines.extend(
                    [
                        '    @model_validator(mode="after")',
                        "    def _validate_table_rule(self) -> Any:",
                        f"        lv, rv = self.{la}, self.{ra}",
                        "        if lv is not None and rv is not None:",
                        "            lv_c = lv.replace(tzinfo=None) if hasattr(lv, 'tzinfo') and lv.tzinfo else lv",
                        "            rv_c = rv.replace(tzinfo=None) if hasattr(rv, 'tzinfo') and rv.tzinfo else rv",
                        f"            if not (lv_c {py_op} rv_c):",
                        f"                raise ValueError({tmsg!r})",
                        "        return self",
                    ]
                )

    return field_lines, model_lines, bool(model_lines)


def generate_schemas(ir: dict[str, Any]) -> str:
    compiled_rules: dict[str, tuple[list[str], list[str], bool]] = {
        tbl["slug"]: _compile_table_validation_lines(tbl) for tbl in ir["tables"]
    }
    uses_model_validator = any(v[2] for v in compiled_rules.values())
    pyd_imports = (
        "from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator\n\n"
        if uses_model_validator
        else "from pydantic import BaseModel, ConfigDict, Field, field_validator\n\n"
    )
    lines = [
        GEN_HEADER,
        "from __future__ import annotations\n",
        "from datetime import datetime",
        "from decimal import Decimal",
        "from typing import Any\n",
        pyd_imports,
        "class BulkUpdateItem(BaseModel):",
        "    id: Any",
        "    version: int\n\n",
        "class BulkUpdateRequest(BaseModel):",
        "    items: list[BulkUpdateItem]",
        "    patch: dict[str, Any]\n\n",
        "class BulkDeleteRequest(BaseModel):",
        "    items: list[BulkUpdateItem]\n\n",
        "class BulkPasteItem(BaseModel):",
        "    id: Any",
        "    version: int",
        "    value: Any = None\n\n",
        "class BulkPasteRequest(BaseModel):",
        "    field: str",
        "    items: list[BulkPasteItem]\n\n",
    ]

    for tbl in ir["tables"]:
        mn = tbl["model_name"]
        rtrim_attrs = [c["attr_name"] for c in tbl["columns"] if c["target_col"] in set(tbl["rtrim_columns"])]
        bool_attrs = [c["attr_name"] for c in tbl["columns"] if c["boolean_neg1_to_1"]]
        f_val_lines, m_val_lines, _ = compiled_rules[tbl["slug"]]

        # Create DTO
        lines.append(f"class {mn}Create(BaseModel):")
        create_cols = [c for c in tbl["columns"] if not c["is_identity"]]
        if not create_cols:
            lines.append("    pass")
        for col in create_cols:
            ann = py_type_annotation(col, optional=col["nullable"] or col["boolean_neg1_to_1"])
            if col["boolean_neg1_to_1"]:
                lines.append(f"    {col['attr_name']}: int = 0")
            elif col["nullable"]:
                lines.append(f"    {col['attr_name']}: {ann} = None")
            else:
                lines.append(f"    {col['attr_name']}: {ann}")
        if rtrim_attrs:
            quoted = ", ".join(f'"{a}"' for a in rtrim_attrs)
            lines.append(f'    @field_validator({quoted}, mode="before")')
            lines.append("    @classmethod")
            lines.append("    def _rtrim_and_null_empty(cls, v: Any) -> Any:")
            lines.append("        if isinstance(v, str):")
            lines.append("            s = v.rstrip()")
            lines.append('            return None if s == "" else s')
            lines.append("        return v")
        if bool_attrs:
            quoted = ", ".join(f'"{a}"' for a in bool_attrs)
            lines.append(f'    @field_validator({quoted}, mode="before")')
            lines.append("    @classmethod")
            lines.append("    def _normalize_bool(cls, v: Any) -> int:")
            lines.append("        if isinstance(v, bool):")
            lines.append("            return 1 if v else 0")
            lines.append("        if v in (-1, 1, '1', '-1', 'true', 'True', 'yes', 'Yes'):")
            lines.append("            return 1")
            lines.append("        return 0")
        lines.extend(f_val_lines)
        lines.extend(m_val_lines)
        lines.append("\n")

        # Update DTO (requires version for HTTP 409 optimistic locking)
        lines.append(f"class {mn}Update(BaseModel):")
        lines.append("    version: int = Field(..., ge=1)")
        for col in create_cols:
            ann = py_type_annotation(col, optional=True)
            lines.append(f"    {col['attr_name']}: {ann} = None")
        if rtrim_attrs:
            quoted = ", ".join(f'"{a}"' for a in rtrim_attrs)
            lines.append(f'    @field_validator({quoted}, mode="before")')
            lines.append("    @classmethod")
            lines.append("    def _rtrim_and_null_empty(cls, v: Any) -> Any:")
            lines.append("        if isinstance(v, str):")
            lines.append("            s = v.rstrip()")
            lines.append('            return None if s == "" else s')
            lines.append("        return v")
        lines.extend(f_val_lines)
        lines.extend(m_val_lines)
        lines.append("\n")

        # Output DTO
        lines.append(f"class {mn}Out(BaseModel):")
        lines.append("    model_config = ConfigDict(from_attributes=True)\n")
        for col in tbl["columns"]:
            ann = py_type_annotation(col, optional=col["nullable"] and not col["is_pk"])
            lines.append(f"    {col['attr_name']}: {ann}")
        lines.append("    version: int")
        lines.append("    created_at: datetime | None = None")
        lines.append("    created_by: str | None = None")
        lines.append("    updated_at: datetime | None = None")
        lines.append("    updated_by: str | None = None\n\n")

    lines.append("SCHEMA_REGISTRY: dict[str, dict[str, type[BaseModel]]] = {")
    for tbl in ir["tables"]:
        mn = tbl["model_name"]
        lines.append(f'    "{tbl["slug"]}": {{"create": {mn}Create, "update": {mn}Update, "out": {mn}Out}},')
    lines.append("}\n")
    return "\n".join(lines)

