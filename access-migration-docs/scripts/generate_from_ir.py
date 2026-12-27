#!/usr/bin/env python3
"""Phase 1 Deterministic Code Generator: APP_IR.json -> Idiomatic FastAPI + SQLAlchemy + ui_shell Artifacts.

Deterministically generates (~55-60% of total migration surface with zero LLM drift):
  - models_gen.py          (SQLAlchemy 2.0 ORM models + AUDIT_FIELD_LOG + FKs + Oracle/OceanBase types)
  - alembic_initial_gen.py (Alembic upgrade/downgrade migration script)
  - schemas_gen.py         (Pydantic v2 Create/Update/Out DTOs with automatic RTRIM & version)
  - nav_registry.py    (5-group MS Access Navigation Pane registry)
  - queries_gen.py         (Remote Tabulator pagination/sort/headerFilter with FIND-019 escaped LIKE)
  - crud_service_gen.py    (Transactional CRUD + 409 Conflict optimistic locking + AUDIT_FIELD_LOG + openpyxl)
  - router_gen.py          (Deployment-Neutral APIRouter + ASM-06 fail-closed AUTH_MODE + ui_shell SPEC-07)
  - templates/<slug>/tables/<table_slug>.html (Tabulator grid + toolbar + modal form extending ui_shell/base.html)
  - tests/test_generated_phase1.py (Automated TestClient suite verifying SPEC-07, FIND-018, FIND-019, CRUD, 409, Excel)

Regeneration-safe: generated modules use *_gen.py suffixes; non-generated facade files (models.py, schemas.py,
queries.py, nav_registry.py, router.py) are updated only when they are scaffold stubs or --overwrite-shims is passed.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import pprint
import re
from pathlib import Path
from typing import Any

GEN_HEADER = "# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.\n\n"


def sa_column_expr(col: dict[str, Any], *, is_single_pk: bool, fk_target: str | None) -> str:
    sa_type = col["sa_type"]
    if col["is_identity"] and is_single_pk:
        type_expr = "BigInteger().with_variant(Integer(), 'sqlite')"
    elif sa_type == "DateTime":
        type_expr = 'DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle")'
    else:
        type_expr = sa_type if "(" in sa_type else f"{sa_type}()"

    args: list[str] = [type_expr]
    if fk_target:
        args.append(f'ForeignKey("{fk_target}")')
    if col["is_identity"] and is_single_pk:
        args.append("Identity(always=False)")
    if col["is_pk"]:
        args.append("primary_key=True")
    if col["boolean_neg1_to_1"]:
        args.append("nullable=False")
        args.append("default=0")
        args.append("server_default=text('0')")
    else:
        args.append(f"nullable={col['nullable']}")

    return f'mapped_column("{col["target_col"]}", ' + ", ".join(args) + ")"


def py_type_annotation(col: dict[str, Any], *, optional: bool) -> str:
    base = col["py_type"]
    if optional:
        return f"{base} | None"
    return base


def generate_models(ir: dict[str, Any]) -> str:
    schema = ir["app"]["oceanbase_schema"]
    used_sa = {"BigInteger", "DateTime", "Identity", "Integer", "String", "Text", "text"}
    uses_decimal = False
    for tbl in ir["tables"]:
        if tbl.get("foreign_keys"):
            used_sa.add("ForeignKey")
        if tbl.get("indexes"):
            used_sa.add("Index")
        for col in tbl["columns"]:
            if col["boolean_neg1_to_1"]:
                used_sa.add("CheckConstraint")
                used_sa.add("SmallInteger")
            if col["py_type"] == "Decimal":
                uses_decimal = True
                used_sa.add("Numeric")
            base_sa = col["sa_type"].split("(")[0]
            used_sa.add(base_sa)

    sa_import_lines = ["from sqlalchemy import ("] + [f"    {name}," for name in sorted(used_sa)] + [")"]
    std_imports = ["from datetime import UTC, datetime"]
    if uses_decimal:
        std_imports.append("from decimal import Decimal")
    std_imports.append("from typing import Any, ClassVar")

    lines = [
        GEN_HEADER,
        "from __future__ import annotations\n",
        *std_imports,
        "",
        *sa_import_lines,
        "from sqlalchemy.dialects import oracle as oracle_dialect",
        "from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column\n",
        f'SCHEMA_NAME = "{schema}"\n\n',
        "def _utc_now() -> datetime:",
        "    return datetime.now(UTC).replace(tzinfo=None)\n\n",
        "class Base(DeclarativeBase):",
        "    pass\n\n",
        "class AuditFieldLog(Base):",
        '    __tablename__ = "AUDIT_FIELD_LOG"',
        '    __table_args__: ClassVar[Any] = {"schema": SCHEMA_NAME}  # type: ignore[misc]\n',
        '    id: Mapped[int] = mapped_column("ID", BigInteger().with_variant(Integer(), "sqlite"), Identity(always=False), primary_key=True)',
        '    actor_username: Mapped[str] = mapped_column("ACTOR_USERNAME", String(128), nullable=False)',
        '    app_slug: Mapped[str] = mapped_column("APP_SLUG", String(64), nullable=False)',
        '    entity_type: Mapped[str] = mapped_column("ENTITY_TYPE", String(64), nullable=False)',
        '    entity_id: Mapped[str] = mapped_column("ENTITY_ID", String(128), nullable=False)',
        '    action: Mapped[str] = mapped_column("ACTION", String(32), nullable=False)',
        '    changed_fields_json: Mapped[str] = mapped_column("CHANGED_FIELDS_JSON", Text(), nullable=False)',
        '    request_id: Mapped[str | None] = mapped_column("REQUEST_ID", String(64), nullable=True)',
        '    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)\n\n',
    ]

    for tbl in ir["tables"]:
        fk_lookup: dict[str, str] = {}
        for fk in tbl.get("foreign_keys", []):
            for pair in fk.get("columns", []):
                fk_lookup[pair["child_col"]] = f"{schema}.{pair['parent_table']}.{pair['parent_col']}"

        lines.append(f"class {tbl['model_name']}(Base):")
        lines.append(f'    __tablename__ = "{tbl["target_table"]}"')

        table_args: list[str] = []
        for col in tbl["columns"]:
            if col["boolean_neg1_to_1"]:
                chk = f"CK_{tbl['target_table'][:16]}_{col['target_col'][:16]}_BOOL".upper()[:48]
                table_args.append(f'CheckConstraint("{col["target_col"]} IN (0, 1)", name="{chk}")')
        for idx in tbl.get("indexes", []):
            cols_quoted = ", ".join(f'"{c}"' for c in idx["columns"])
            uniq = ", unique=True" if idx.get("unique") else ""
            table_args.append(f'Index("{idx["name"]}", {cols_quoted}{uniq})')

        if table_args:
            lines.append("    __table_args__: ClassVar[Any] = (  # type: ignore[misc]")
            for ta in table_args:
                lines.append(f"        {ta},")
            lines.append('        {"schema": SCHEMA_NAME},')
            lines.append("    )\n")
        else:
            lines.append('    __table_args__: ClassVar[Any] = {"schema": SCHEMA_NAME}  # type: ignore[misc]\n')

        is_single_pk = len(tbl["pk_columns"]) == 1
        for col in tbl["columns"]:
            ann = py_type_annotation(col, optional=col["nullable"] and not col["is_pk"])
            expr = sa_column_expr(col, is_single_pk=is_single_pk, fk_target=fk_lookup.get(col["target_col"]))
            lines.append(f"    {col['attr_name']}: Mapped[{ann}] = {expr}")

        # Factory standard optimistic locking & audit columns (SPEC-01 Sec. 4)
        lines.append(
            '    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))'
        )
        lines.append(
            '    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)'
        )
        lines.append(
            '    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")'
        )
        lines.append(
            '    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)'
        )
        lines.append(
            '    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")'
        )
        lines.append("\n")

    lines.append("MODEL_REGISTRY: dict[str, type[Base]] = {")
    for tbl in ir["tables"]:
        lines.append(f'    "{tbl["slug"]}": {tbl["model_name"]},')
    lines.append("}\n")
    return "\n".join(lines)


def generate_alembic_initial(ir: dict[str, Any]) -> str:
    schema = ir["app"]["oceanbase_schema"]
    lines = [
        GEN_HEADER,
        '"""Initial deterministic schema migration (SPEC-01 Oracle Dev / OceanBase Oracle Mode)."""\n',
        "from __future__ import annotations\n",
        "import sqlalchemy as sa",
        "from sqlalchemy.dialects import oracle as oracle_dialect\n",
        "from alembic import op\n",
        'revision = "0001_initial_schema"',
        "down_revision = None",
        "branch_labels = None",
        "depends_on = None",
        f'SCHEMA_NAME = "{schema}"\n\n',
        "def upgrade() -> None:",
        "    op.create_table(",
        '        "AUDIT_FIELD_LOG",',
        '        sa.Column("ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True),',
        '        sa.Column("ACTOR_USERNAME", sa.String(128), nullable=False),',
        '        sa.Column("APP_SLUG", sa.String(64), nullable=False),',
        '        sa.Column("ENTITY_TYPE", sa.String(64), nullable=False),',
        '        sa.Column("ENTITY_ID", sa.String(128), nullable=False),',
        '        sa.Column("ACTION", sa.String(32), nullable=False),',
        '        sa.Column("CHANGED_FIELDS_JSON", sa.Text(), nullable=False),',
        '        sa.Column("REQUEST_ID", sa.String(64), nullable=True),',
        '        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),',
        "        schema=SCHEMA_NAME,",
        "    )",
    ]

    for tbl in ir["tables"]:
        lines.append("    op.create_table(")
        lines.append(f'        "{tbl["target_table"]}",')
        is_single_pk = len(tbl["pk_columns"]) == 1
        for col in tbl["columns"]:
            if col["sa_type"] == "DateTime":
                sa_t = 'sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle")'
            else:
                sa_t = f"sa.{col['sa_type']}" if "(" in col["sa_type"] else f"sa.{col['sa_type']}()"
            parts = [f'"{col["target_col"]}"', sa_t]
            if col["is_identity"] and is_single_pk:
                parts.append("sa.Identity(always=False)")
            if col["is_pk"]:
                parts.append("primary_key=True")
            if col["boolean_neg1_to_1"]:
                parts.append("nullable=False")
                parts.append('server_default=sa.text("0")')
            else:
                parts.append(f"nullable={col['nullable']}")
            lines.append("        sa.Column(" + ", ".join(parts) + "),")
        lines.append('        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),')
        lines.append('        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),')
        lines.append('        sa.Column("CREATED_BY", sa.String(128), nullable=False),')
        lines.append('        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),')
        lines.append('        sa.Column("UPDATED_BY", sa.String(128), nullable=False),')
        for col in tbl["columns"]:
            if col["boolean_neg1_to_1"]:
                chk = f"CK_{tbl['target_table'][:16]}_{col['target_col'][:16]}_BOOL".upper()[:48]
                lines.append(f'        sa.CheckConstraint("{col["target_col"]} IN (0, 1)", name="{chk}"),')
        lines.append("        schema=SCHEMA_NAME,")
        lines.append("    )")
        for idx in tbl.get("indexes", []):
            cols_list = ", ".join(f'"{c}"' for c in idx["columns"])
            lines.append(
                f'    op.create_index("{idx["name"]}", "{tbl["target_table"]}", [{cols_list}], '
                f'unique={bool(idx.get("unique"))}, schema=SCHEMA_NAME)'
            )

    for tbl in ir["tables"]:
        for fk in tbl.get("foreign_keys", []):
            local_cols = ", ".join(f'"{p["child_col"]}"' for p in fk["columns"])
            ref_cols = ", ".join(f'"{p["parent_col"]}"' for p in fk["columns"])
            lines.append(
                f'    op.create_foreign_key("{fk["name"]}", "{tbl["target_table"]}", "{fk["parent_table"]}", '
                f'[{local_cols}], [{ref_cols}], source_schema=SCHEMA_NAME, referent_schema=SCHEMA_NAME)'
            )

    lines.append("\n\ndef downgrade() -> None:")
    for tbl in reversed(ir["tables"]):
        lines.append(f'    op.drop_table("{tbl["target_table"]}", schema=SCHEMA_NAME)')
    lines.append('    op.drop_table("AUDIT_FIELD_LOG", schema=SCHEMA_NAME)\n')
    return "\n".join(lines)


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


def generate_nav_registry(ir: dict[str, Any]) -> str:
    prefix = ir["app"]["mount_prefix"]
    objs = ir["objects"]
    lines = [
        GEN_HEADER,
        "from __future__ import annotations\n",
        "from dataclasses import dataclass\nfrom typing import Any\n\n",
        "@dataclass(frozen=True)",
        "class NavItem:",
        "    slug: str",
        "    label: str",
        "    url: str",
        '    min_role: str = "viewer"  # viewer | editor | admin',
        '    kind: str = "view"  # table | select_query | action_query | form | report | macro\n\n',
        'ROLE_RANK: dict[str, int] = {"viewer": 1, "editor": 2, "admin": 3}\n\n',
        "NAV_REGISTRY: dict[str, list[NavItem]] = {",
    ]

    groups = [
        ("tables", "tables", "table"),
        ("queries", "queries", None),
        ("forms", "forms", "form"),
        ("reports", "reports", "report"),
        ("macros", "macros", "macro"),
    ]
    for gkey, url_seg, fixed_kind in groups:
        lines.append(f'    "{gkey}": [')
        for item in objs.get(gkey, []):
            if gkey == "macros" and item.get("is_startup_macro"):
                continue
            kind = fixed_kind or item.get("kind", "view")
            min_role = item.get("min_role", "viewer")
            label = str(item["label"]).replace('"', '\\"')
            slug = item["slug"]
            lines.append(
                f'        NavItem(slug="{slug}", label="{label}", '
                f'url="{prefix}/{url_seg}/{slug}", min_role="{min_role}", kind="{kind}"),'
            )
        lines.append("    ],")

    lines.append("}\n\n")
    nav_pane = ir.get("nav_pane") or {}
    default_cat = str(nav_pane.get("default_category") or "object_type")
    custom_cats = nav_pane.get("categories") or []
    lines.append(f"DEFAULT_NAV_CATEGORY: str = {json.dumps(default_cat)}\n")
    lines.append(f"NAV_CUSTOM_CATEGORIES: list[dict[str, Any]] = {pprint.pformat(custom_cats, width=100)}\n\n")
    lines.append("def filter_nav_for_role(role: str) -> dict[str, list[NavItem]]:")
    lines.append("    rank = ROLE_RANK.get(role.lower(), 1)")
    lines.append("    return {")
    lines.append("        group: [item for item in items if ROLE_RANK.get(item.min_role, 1) <= rank]")
    lines.append("        for group, items in NAV_REGISTRY.items()")
    lines.append("    }\n\n")
    lines.append("def filter_nav_categories_for_role(role: str) -> dict[str, object]:")
    lines.append("    \"\"\"Return MS Access custom Navigation Pane categories + standard Object Type view (FIND-048).\"\"\"")
    lines.append("    by_type = filter_nav_for_role(role)")
    lines.append("    lookup = {(g, it.slug): it for g, items in by_type.items() for it in items}")
    lines.append("    categories: list[dict[str, object]] = []")
    lines.append("    for cat in NAV_CUSTOM_CATEGORIES:")
    lines.append("        cat_groups: list[dict[str, object]] = []")
    lines.append("        for grp in cat.get('groups', []):")
    lines.append("            grp_items: list[dict[str, object]] = []")
    lines.append("            for ref in grp.get('items', []):")
    lines.append("                gkey = str(ref.get('group_key', ''))")
    lines.append("                slug = str(ref.get('slug', ''))")
    lines.append("                nav_item = lookup.get((gkey, slug))")
    lines.append("                if nav_item is not None:")
    lines.append("                    grp_items.append({")
    lines.append("                        'slug': nav_item.slug,")
    lines.append("                        'label': nav_item.label,")
    lines.append("                        'url': nav_item.url,")
    lines.append("                        'kind': nav_item.kind,")
    lines.append("                        'tab_group': gkey,")
    lines.append("                    })")
    lines.append("            if grp_items:")
    lines.append("                cat_groups.append({'key': str(grp.get('key', '')), 'label': str(grp.get('label', '')), 'items': grp_items})")
    lines.append("        if cat_groups:")
    lines.append("            categories.append({'id': str(cat.get('id', '')), 'label': str(cat.get('label', '')), 'is_custom': True, 'groups': cat_groups})")
    lines.append("    obj_type_defs = [('tables', 'Tables'), ('queries', 'Queries'), ('forms', 'Forms'), ('reports', 'Reports'), ('macros', 'Macros')]")
    lines.append("    obj_groups: list[dict[str, object]] = []")
    lines.append("    for gkey, glabel in obj_type_defs:")
    lines.append("        gitems = by_type.get(gkey, [])")
    lines.append("        if gitems:")
    lines.append("            obj_groups.append({")
    lines.append("                'key': gkey,")
    lines.append("                'label': glabel,")
    lines.append("                'items': [{'slug': it.slug, 'label': it.label, 'url': it.url, 'kind': it.kind, 'tab_group': gkey} for it in gitems],")
    lines.append("            })")
    lines.append("    categories.append({'id': 'object_type', 'label': 'Object Type', 'is_custom': False, 'groups': obj_groups})")
    lines.append("    valid_ids = {str(c['id']) for c in categories}")
    lines.append("    active_default = DEFAULT_NAV_CATEGORY if DEFAULT_NAV_CATEGORY in valid_ids else 'object_type'")
    lines.append("    return {'default_category': active_default, 'categories': categories}\n")
    return "\n".join(lines)


def generate_queries(ir: dict[str, Any]) -> str:
    saved_queries_meta = {
        q["slug"]: {
            "slug": q["slug"],
            "legacy_name": q["legacy_name"],
            "label": q["label"],
            "lane": q["lane"],
            "kind": q["kind"],
            "detected_traps": q.get("detected_traps", []),
            "needs_ai_review": bool(q.get("needs_ai_review", False)),
            "transpiled_sql": q.get("transpiled_sql", ""),
        }
        for q in ir.get("objects", {}).get("queries", [])
    }

    lines = [
        GEN_HEADER,
        '"""Deterministic remote Tabulator query builders (FIND-019) & saved Access query runners (Phase 2)."""\n',
        "from __future__ import annotations\n",
        "import json",
        "from datetime import date, datetime",
        "from decimal import Decimal, InvalidOperation",
        "from typing import Any\n",
        "from sqlalchemy import (",
        "    Date,",
        "    DateTime,",
        "    String,",
        "    Text,",
        "    asc,",
        "    cast,",
        "    desc,",
        "    func,",
        "    or_,",
        "    select,",
        "    text,",
        ")",
        "from sqlalchemy.exc import SQLAlchemyError",
        "from sqlalchemy.orm import Session\n",
        "from . import models_gen\n\n",
        "def escape_like(value: str) -> str:",
        '    """Escape SQL LIKE metacharacters so user input is treated literally (SPEC-03 / FIND-019)."""',
        '    return value.replace("\\\\", "\\\\\\\\").replace("%", "\\\\%").replace("_", "\\\\_")\n\n',
        f"SAVED_QUERY_META: dict[str, dict[str, Any]] = {pprint.pformat(saved_queries_meta, width=100, sort_dicts=False)}\n\n",
    ]

    # Emit per-table metadata dict so query building is 100% allowlisted & type-aware
    lines.append("TABLE_QUERY_CONFIG: dict[str, dict[str, Any]] = {")
    for tbl in ir["tables"]:
        free_text_attrs = [c["attr_name"] for c in tbl["columns"] if c["is_free_text"]]
        exact_attrs = [c["attr_name"] for c in tbl["columns"] if not c["is_free_text"]]
        pk_attr = tbl["pk_columns"][0].lower()
        lines.append(f'    "{tbl["slug"]}": {{')
        lines.append(f'        "model": models_gen.{tbl["model_name"]},')
        lines.append(f'        "pk_attr": "{pk_attr}",')
        lines.append(f'        "free_text_cols": {free_text_attrs!r},')
        lines.append(f'        "exact_cols": {exact_attrs!r},')
        lines.append("    },")
    lines.append("}\n\n")

    lines.extend(
        [
            "def _comparable_col(col: Any) -> Any:",
            '    """Cast CLOB/Text columns to VARCHAR2(4000) for equality/order comparisons to avoid Oracle ORA-22848."""',
            '    return cast(col, String(4000)) if isinstance(getattr(col, "type", None), Text) else col\n\n',
            "def _coerce_exact_value(col: Any, raw: str) -> Any:",
            '    """Coerce filter literals to native date/datetime/int/Decimal/str so Oracle/OceanBase bind types match (FIND-044)."""',
            "    s = raw.strip()",
            '    col_type = getattr(col, "type", None)',
            "    if isinstance(col_type, String):",
            "        return s",
            "    if isinstance(col_type, DateTime):",
            '        norm = s.replace("Z", "+00:00")',
            '        if len(norm) == 10 and norm[4:5] == "-" and norm[7:8] == "-":',
            '            return datetime.fromisoformat(norm + "T00:00:00")',
            "        return datetime.fromisoformat(norm)",
            "    if isinstance(col_type, Date):",
            "        return date.fromisoformat(s[:10]) if len(s) >= 10 else date.fromisoformat(s)",
            '    return int(s) if s.lstrip("-").isdigit() else Decimal(s)\n\n',
            "def _apply_filter_predicate(stmt: Any, col: Any, op: str, raw_val: Any, *, is_free_text: bool) -> Any:",
            '    op_low = (op or "like").strip().lower()',
            '    if op_low == "is_null":',
            '        return stmt.where(col.is_(None) | (func.length(col) == 0)) if is_free_text else stmt.where(col.is_(None))',
            '    if op_low == "not_null":',
            '        return stmt.where(col.is_not(None) & (func.length(col) > 0)) if is_free_text else stmt.where(col.is_not(None))',
            '    if op_low == "in_list":',
            "        try:",
            "            parsed_raw = json.loads(str(raw_val)) if raw_val not in (None, '') else []",
            "            items_list = parsed_raw if isinstance(parsed_raw, list) else [parsed_raw]",
            "        except (json.JSONDecodeError, TypeError, ValueError):",
            "            items_list = [str(raw_val)] if raw_val not in (None, '') else []",
            '        want_blank = "__NULL__" in items_list',
            '        non_blanks = [x for x in items_list if x != "__NULL__"]',
            "        preds: list[Any] = []",
            "        if want_blank:",
            "            preds.append(col.is_(None) | (func.length(col) == 0)) if is_free_text else preds.append(col.is_(None))",
            "        if non_blanks:",
            "            if is_free_text:",
            "                preds.append(_comparable_col(col).in_([str(x) for x in non_blanks]))",
            "            else:",
            "                typed_vals: list[Any] = []",
            "                for nv in non_blanks:",
            "                    try:",
            "                        typed_vals.append(_coerce_exact_value(col, str(nv)))",
            "                    except (InvalidOperation, ValueError):",
            "                        continue",
            "                if typed_vals:",
            "                    preds.append(col.in_(typed_vals))",
            "        if not preds:",
            "            return stmt.where(col.is_(None) & col.is_not(None))",
            "        return stmt.where(or_(*preds))",
            "    if raw_val is None or str(raw_val).strip() == '':",
            "        return stmt",
            "    val = str(raw_val).strip()",
            "    if is_free_text:",
            '        esc = escape_like(val).upper()',
            "        cmp_col = _comparable_col(col)",
            '        if op_low == "=":',
            "            return stmt.where(func.upper(cmp_col) == val.upper())",
            '        if op_low == "!=":',
            "            return stmt.where(col.is_(None) | (func.upper(cmp_col) != val.upper()))",
            '        if op_low == "not_like":',
            '            return stmt.where(col.is_(None) | (~func.upper(col).like(f"%{esc}%", escape="\\\\")))',
            '        if op_low == "starts":',
            '            return stmt.where(func.upper(col).like(f"{esc}%", escape="\\\\"))',
            '        if op_low == "ends":',
            '            return stmt.where(func.upper(col).like(f"%{esc}", escape="\\\\"))',
            '        if op_low == ">":',
            "            return stmt.where(func.upper(cmp_col) > val.upper())",
            '        if op_low == "<":',
            "            return stmt.where(func.upper(cmp_col) < val.upper())",
            '        return stmt.where(func.upper(col).like(f"%{esc}%", escape="\\\\"))',
            "    try:",
            "        typed_val: Any = _coerce_exact_value(col, val)",
            '        if op_low == "!=":',
            "            return stmt.where(col.is_(None) | (col != typed_val))",
            '        if op_low == ">":',
            "            return stmt.where(col > typed_val)",
            '        if op_low == "<":',
            "            return stmt.where(col < typed_val)",
            '        if op_low == ">=":',
            "            return stmt.where(col >= typed_val)",
            '        if op_low == "<=":',
            "            return stmt.where(col <= typed_val)",
            "        return stmt.where(col == typed_val)",
            "    except (InvalidOperation, ValueError):",
            "        return stmt.where(col.is_(None) & col.is_not(None))\n\n",
            "def query_table_page(",
            "    db: Session,",
            "    table_slug: str,",
            "    *,",
            "    page: int = 1,",
            "    size: int = 50,",
            "    sort_field: str | None = None,",
            '    sort_dir: str = "asc",',
            "    filters: dict[str, str] | None = None,",
            "    filter_specs: list[tuple[str, str, str]] | None = None,",
            "    quick_search: str | None = None,",
            ") -> tuple[list[Any], int]:",
            "    cfg = TABLE_QUERY_CONFIG[table_slug]",
            '    model = cfg["model"]',
            '    pk_attr: str = cfg["pk_attr"]',
            '    free_text_cols: list[str] = cfg["free_text_cols"]',
            '    exact_cols: list[str] = cfg["exact_cols"]',
            "    allowed_cols = set(free_text_cols) | set(exact_cols)",
            "",
            "    stmt = select(model)",
            "    # Apply remote headerFilter & Ribbon Selection predicates (FIND-019 / FIND-040)",
            "    specs: list[tuple[str, str, str]] = list(filter_specs or [])",
            "    for field, raw_val in (filters or {}).items():",
            '        specs.append((field, "like" if field.strip().lower() in free_text_cols else "=", str(raw_val) if raw_val is not None else ""))',
            "    for field, op, raw_val in specs:",
            "        attr = field.strip().lower()",
            "        if attr not in allowed_cols:",
            "            continue",
            "        stmt = _apply_filter_predicate(stmt, getattr(model, attr), op, raw_val, is_free_text=(attr in free_text_cols))",
            "",
            "    if quick_search and quick_search.strip() and free_text_cols:",
            '        qpat = f"%{escape_like(quick_search.strip()).upper()}%"',
            '        stmt = stmt.where(or_(*(func.upper(getattr(model, c)).like(qpat, escape="\\\\") for c in free_text_cols)))',
            "",
            "    count_stmt = select(func.count()).select_from(stmt.subquery())",
            "    total = int(db.execute(count_stmt).scalar_one())",
            "",
            "    order_attr = sort_field.strip().lower() if sort_field and sort_field.strip().lower() in allowed_cols else pk_attr",
            "    order_col = _comparable_col(getattr(model, order_attr))",
            '    stmt = stmt.order_by(desc(order_col) if sort_dir.lower() == "desc" else asc(order_col))',
            "",
            "    safe_page = max(1, page)",
            "    safe_size = max(1, min(size, 500))",
            "    rows = list(db.execute(stmt.offset((safe_page - 1) * safe_size).limit(safe_size)).scalars().all())",
            "    return rows, total\n\n",
            "def query_distinct_values(db: Session, table_slug: str, field: str, *, limit: int = 200) -> dict[str, Any]:",
            '    """Return sorted distinct non-null values and blank flag for MS Access column filter checklist (FIND-043)."""',
            "    cfg = TABLE_QUERY_CONFIG[table_slug]",
            '    model = cfg["model"]',
            '    allowed_cols = set(cfg["free_text_cols"]) | set(cfg["exact_cols"])',
            "    attr = field.strip().lower()",
            "    if attr not in allowed_cols or not hasattr(model, attr):",
            '        raise ValueError(f"Unknown column: {field}")',
            "    raw_col = getattr(model, attr)",
            "    cmp_col = _comparable_col(raw_col)",
            "    safe_limit = max(1, min(limit, 500))",
            "    raw_vals = list(db.execute(select(cmp_col).distinct().order_by(asc(cmp_col)).limit(safe_limit + 1)).scalars().all())",
            "    has_blank = False",
            "    values: list[str] = []",
            "    for v in raw_vals:",
            "        if v is None or (isinstance(v, str) and v == ''):",
            "            has_blank = True",
            "        else:",
            "            values.append(str(v))",
            "    truncated = len(raw_vals) > safe_limit",
            "    return {",
            '        "field": attr,',
            '        "values": values[:safe_limit],',
            '        "has_blank": has_blank,',
            '        "truncated": truncated,',
            "    }\n\n",
            "def execute_saved_query(db: Session, query_slug: str, *, limit: int = 500) -> tuple[list[str], list[dict[str, Any]], str | None]:",
            '    """Execute clean read-only saved queries deterministically; return review note for AI-TODO queries."""',
            "    meta = SAVED_QUERY_META[query_slug]",
            '    if meta["kind"] == "action_query":',
            '        return [], [], "Lane 4 Action Query requires governed transactional service implementation (AI-TODO)."',
            '    if meta["needs_ai_review"]:',
            '        traps = ", ".join(meta["detected_traps"]) or "COMPLEX_SQL"',
            '        return [], [], f"Pending Stage 4a SQL review for traps: {traps} (AI-TODO)."',
            '    sql = meta["transpiled_sql"]',
            "    if not sql:",
            '        return [], [], "Empty SQL statement."',
            "    try:",
            "        res = db.execute(text(sql))",
            "        cols = list(res.keys())",
            "        rows = [dict(zip(cols, r, strict=False)) for r in res.fetchmany(limit)]",
            "        return cols, rows, None",
            "    except SQLAlchemyError as exc:",
            '        return [], [], f"SQL execution requires Stage 4a dialect tuning: {exc}"\n',
        ]
    )
    return "\n".join(lines)


def generate_crud_service(ir: dict[str, Any]) -> str:
    app_slug = ir["app"]["slug"]
    lines = [
        GEN_HEADER,
        '"""Deterministic transactional CRUD service with HTTP 409 optimistic locking, AUDIT_FIELD_LOG, and openpyxl export."""\n',
        "from __future__ import annotations\n",
        "import io",
        "import json",
        "from datetime import UTC, datetime",
        "from decimal import Decimal",
        "from typing import Any\n",
        "from sqlalchemy import select",
        "from sqlalchemy.orm import Session\n",
        "from . import models_gen, schemas_gen",
        "",
        f'APP_SLUG = "{app_slug}"\n\n',
        "def _utc_now() -> datetime:",
        "    return datetime.now(UTC).replace(tzinfo=None)\n\n",
        "class NotFoundError(Exception):",
        "    pass\n\n",
        "class ConflictError(Exception):",
        "    pass\n\n",
        "def _json_safe(val: Any) -> Any:",
        "    if isinstance(val, (datetime, Decimal)):",
        "        return str(val)",
        "    return val\n\n",
        "def _write_audit(",
        "    db: Session,",
        "    *,",
        "    actor: str,",
        "    entity_type: str,",
        "    entity_id: Any,",
        "    action: str,",
        "    diff: dict[str, Any],",
        "    request_id: str | None = None,",
        ") -> None:",
        "    db.add(",
        "        models_gen.AuditFieldLog(",
        "            actor_username=actor,",
        "            app_slug=APP_SLUG,",
        "            entity_type=entity_type,",
        "            entity_id=str(entity_id),",
        "            action=action,",
        "            changed_fields_json=json.dumps(diff, default=_json_safe),",
        "            request_id=request_id,",
        "            created_at=_utc_now(),",
        "        )",
        "    )\n\n",
        "TABLE_PK_MAP: dict[str, str] = {",
    ]
    for tbl in ir["tables"]:
        lines.append(f'    "{tbl["slug"]}": "{tbl["pk_columns"][0].lower()}",')
    lines.append("}\n\n")

    lines.extend(
        [
            "def create_record(db: Session, table_slug: str, payload: dict[str, Any], *, actor: str, request_id: str | None = None) -> Any:",
            "    model = models_gen.MODEL_REGISTRY[table_slug]",
            '    create_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["create"]',
            "    validated = create_schema.model_validate(payload)",
            "    data = validated.model_dump()",
            "    now = _utc_now()",
            "    obj = model(**data, version=1, created_at=now, created_by=actor, updated_at=now, updated_by=actor)",
            "    db.add(obj)",
            "    db.flush()",
            "    pk_val = getattr(obj, TABLE_PK_MAP[table_slug])",
            '    _write_audit(db, actor=actor, entity_type=table_slug, entity_id=pk_val, action="CREATE", diff={"after": data}, request_id=request_id)',
            "    db.commit()",
            "    db.refresh(obj)",
            "    return obj\n\n",
            "def update_record(db: Session, table_slug: str, pk_value: Any, payload: dict[str, Any], *, actor: str, request_id: str | None = None) -> Any:",
            "    model = models_gen.MODEL_REGISTRY[table_slug]",
            '    update_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["update"]',
            "    validated: Any = update_schema.model_validate(payload)",
            "    pk_attr = TABLE_PK_MAP[table_slug]",
            "    obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == pk_value)).scalar_one_or_none()",
            "    if obj is None:",
            '        raise NotFoundError(f"{table_slug} record {pk_value!r} not found")',
            "    if int(obj.version) != int(validated.version):",
            '        raise ConflictError(f"Stale version for {table_slug}({pk_value}): expected {obj.version}, got {validated.version}")',
            "    patch = validated.model_dump(exclude_unset=True, exclude={'version'})",
            "    diff: dict[str, dict[str, Any]] = {}",
            "    for k, new_v in patch.items():",
            "        old_v = getattr(obj, k)",
            "        if old_v != new_v:",
            '            diff[k] = {"before": old_v, "after": new_v}',
            "            setattr(obj, k, new_v)",
            "    obj.version = int(obj.version) + 1",
            "    obj.updated_at = _utc_now()",
            "    obj.updated_by = actor",
            '    _write_audit(db, actor=actor, entity_type=table_slug, entity_id=pk_value, action="UPDATE", diff=diff, request_id=request_id)',
            "    db.commit()",
            "    db.refresh(obj)",
            "    return obj\n\n",
            "def delete_record(db: Session, table_slug: str, pk_value: Any, *, expected_version: int, actor: str, request_id: str | None = None) -> None:",
            "    model = models_gen.MODEL_REGISTRY[table_slug]",
            "    pk_attr = TABLE_PK_MAP[table_slug]",
            "    obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == pk_value)).scalar_one_or_none()",
            "    if obj is None:",
            '        raise NotFoundError(f"{table_slug} record {pk_value!r} not found")',
            "    if int(obj.version) != int(expected_version):",
            '        raise ConflictError(f"Stale version for {table_slug}({pk_value}): expected {obj.version}, got {expected_version}")',
            '    _write_audit(db, actor=actor, entity_type=table_slug, entity_id=pk_value, action="DELETE", diff={"deleted_id": pk_value}, request_id=request_id)',
            "    db.delete(obj)",
            "    db.commit()\n\n",
            "def bulk_update_records(db: Session, table_slug: str, req: schemas_gen.BulkUpdateRequest, *, actor: str, request_id: str | None = None) -> int:",
            "    model = models_gen.MODEL_REGISTRY[table_slug]",
            '    update_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["update"]',
            "    pk_attr = TABLE_PK_MAP[table_slug]",
            "    stale: list[Any] = []",
            "    objs: list[Any] = []",
            "    for item in req.items:",
            "        obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == item.id)).scalar_one_or_none()",
            "        if obj is None or int(obj.version) != int(item.version):",
            "            stale.append(item.id)",
            "        else:",
            "            objs.append(obj)",
            "    if stale:",
            '        raise ConflictError(f"Stale or missing record IDs: {stale}")',
            "    for obj in objs:",
            "        validated = update_schema.model_validate({**req.patch, 'version': obj.version})",
            "        patch = validated.model_dump(exclude_unset=True, exclude={'version'})",
            "        diff: dict[str, Any] = {}",
            "        for k, new_v in patch.items():",
            "            old_v = getattr(obj, k)",
            "            if old_v != new_v:",
            '                diff[k] = {"before": old_v, "after": new_v}',
            "                setattr(obj, k, new_v)",
            "        obj.version = int(obj.version) + 1",
            "        obj.updated_at = _utc_now()",
            "        obj.updated_by = actor",
            '        _write_audit(db, actor=actor, entity_type=table_slug, entity_id=getattr(obj, pk_attr), action="BULK_UPDATE", diff=diff, request_id=request_id)',
            "    db.commit()",
            "    return len(objs)\n\n",
            "def bulk_delete_records(db: Session, table_slug: str, req: schemas_gen.BulkDeleteRequest, *, actor: str, request_id: str | None = None) -> int:",
            '    """Atomically delete selected records with per-row VERSION optimistic locking and AUDIT_FIELD_LOG (FIND-042)."""',
            "    model = models_gen.MODEL_REGISTRY[table_slug]",
            "    pk_attr = TABLE_PK_MAP[table_slug]",
            "    stale: list[Any] = []",
            "    objs: list[Any] = []",
            "    for item in req.items:",
            "        obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == item.id)).scalar_one_or_none()",
            "        if obj is None or int(obj.version) != int(item.version):",
            "            stale.append(item.id)",
            "        else:",
            "            objs.append(obj)",
            "    if stale:",
            '        raise ConflictError(f"Stale or missing record IDs: {stale}")',
            "    for obj in objs:",
            "        pk_val = getattr(obj, pk_attr)",
            "        before = {c.name.lower(): getattr(obj, c.name.lower(), None) for c in model.__table__.columns}",
            '        _write_audit(db, actor=actor, entity_type=table_slug, entity_id=pk_val, action="BULK_DELETE", diff={"deleted": before}, request_id=request_id)',
            "        db.delete(obj)",
            "    db.commit()",
            "    return len(objs)\n\n",
            "def bulk_paste_column(db: Session, table_slug: str, req: schemas_gen.BulkPasteRequest, *, actor: str, request_id: str | None = None) -> int:",
            '    """Atomically paste per-row values into one editable column with VERSION locking and AUDIT_FIELD_LOG (FIND-043)."""',
            "    model = models_gen.MODEL_REGISTRY[table_slug]",
            '    update_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["update"]',
            "    pk_attr = TABLE_PK_MAP[table_slug]",
            "    field = req.field.strip().lower()",
            "    stale: list[Any] = []",
            "    pairs: list[tuple[Any, Any]] = []",
            "    for item in req.items:",
            "        obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == item.id)).scalar_one_or_none()",
            "        if obj is None or int(obj.version) != int(item.version):",
            "            stale.append(item.id)",
            "        else:",
            "            pairs.append((obj, item.value))",
            "    if stale:",
            '        raise ConflictError(f"Stale or missing record IDs: {stale}")',
            "    validated_pairs: list[tuple[Any, dict[str, Any]]] = []",
            "    for obj, raw_val in pairs:",
            '        validated = update_schema.model_validate({field: raw_val, "version": obj.version})',
            '        patch = validated.model_dump(exclude_unset=True, exclude={"version"})',
            "        validated_pairs.append((obj, patch))",
            "    now = _utc_now()",
            "    for obj, patch in validated_pairs:",
            "        diff: dict[str, Any] = {}",
            "        for k, new_v in patch.items():",
            "            old_v = getattr(obj, k)",
            "            if old_v != new_v:",
            '                diff[k] = {"before": old_v, "after": new_v}',
            "                setattr(obj, k, new_v)",
            "        obj.version = int(obj.version) + 1",
            "        obj.updated_at = now",
            "        obj.updated_by = actor",
            '        _write_audit(db, actor=actor, entity_type=table_slug, entity_id=getattr(obj, pk_attr), action="BULK_PASTE", diff=diff, request_id=request_id)',
            "    db.commit()",
            "    return len(validated_pairs)\n\n",
            "def _compute_replaced_str(val: str, find_text: str, replace_text: str, *, match_mode: str, match_case: bool) -> str | None:",
            "    import re as _re",
            "    if not find_text:",
            "        return None",
            "    flags = 0 if match_case else _re.IGNORECASE",
            '    if match_mode == "whole":',
            "        matched = (val == find_text) if match_case else (val.lower() == find_text.lower())",
            "        return replace_text if matched and replace_text != val else None",
            '    if match_mode == "start":',
            "        matched = val.startswith(find_text) if match_case else val.lower().startswith(find_text.lower())",
            "        if not matched:",
            "            return None",
            "        new_v = replace_text + val[len(find_text):]",
            "        return new_v if new_v != val else None",
            "    new_v = _re.sub(_re.escape(find_text), lambda _m: replace_text, val, flags=flags)",
            "    return new_v if new_v != val else None\n\n",
            "def preview_replace_field(",
            "    db: Session,",
            "    table_slug: str,",
            "    *,",
            "    field: str,",
            "    find_text: str,",
            "    replace_text: str,",
            '    match_mode: str = "any",',
            "    match_case: bool = False,",
            "    max_rows: int = 5000,",
            ") -> dict[str, Any]:",
            "    model = models_gen.MODEL_REGISTRY[table_slug]",
            "    pk_attr = TABLE_PK_MAP[table_slug]",
            "    rows: list[Any] = list(db.execute(select(model).limit(max_rows)).scalars().all())",
            "    samples: list[dict[str, Any]] = []",
            "    match_count = 0",
            "    for obj in rows:",
            "        cur = getattr(obj, field, None)",
            "        if not isinstance(cur, str):",
            "            continue",
            "        nxt = _compute_replaced_str(cur, find_text, replace_text, match_mode=match_mode, match_case=match_case)",
            "        if nxt is not None:",
            "            match_count += 1",
            "            if len(samples) < 10:",
            '                samples.append({"id": getattr(obj, pk_attr), "before": cur, "after": nxt})',
            '    return {"match_count": match_count, "samples": samples}\n\n',
            "def commit_replace_field(",
            "    db: Session,",
            "    table_slug: str,",
            "    *,",
            "    field: str,",
            "    find_text: str,",
            "    replace_text: str,",
            '    match_mode: str = "any",',
            "    match_case: bool = False,",
            "    actor: str,",
            "    request_id: str | None = None,",
            "    max_rows: int = 5000,",
            ") -> int:",
            "    model = models_gen.MODEL_REGISTRY[table_slug]",
            "    pk_attr = TABLE_PK_MAP[table_slug]",
            "    rows: list[Any] = list(db.execute(select(model).limit(max_rows)).scalars().all())",
            "    updated = 0",
            "    now = _utc_now()",
            "    for obj in rows:",
            "        cur = getattr(obj, field, None)",
            "        if not isinstance(cur, str):",
            "            continue",
            "        nxt = _compute_replaced_str(cur, find_text, replace_text, match_mode=match_mode, match_case=match_case)",
            "        if nxt is None:",
            "            continue",
            "        setattr(obj, field, nxt)",
            "        obj.version = int(obj.version) + 1",
            "        obj.updated_at = now",
            "        obj.updated_by = actor",
            "        _write_audit(",
            "            db,",
            "            actor=actor,",
            "            entity_type=table_slug,",
            "            entity_id=getattr(obj, pk_attr),",
            '            action="BULK_REPLACE",',
            '            diff={field: {"before": cur, "after": nxt}},',
            "            request_id=request_id,",
            "        )",
            "        updated += 1",
            "    db.commit()",
            "    return updated\n\n",
            "def export_table_xlsx(rows: list[Any], columns: list[dict[str, Any]], *, table_title: str) -> bytes:",
            '    """Export rows to protected openpyxl .xlsx locking PK & VERSION columns (SPEC-04 Workflow B)."""',
            "    import openpyxl",
            "    from openpyxl.styles import Font, PatternFill, Protection",
            "",
            "    wb = openpyxl.Workbook()",
            "    ws = wb.active",
            "    ws.title = table_title[:31]",
            "    headers = [c['label'] for c in columns] + ['Version']",
            "    ws.append(headers)",
            "    hdr_fill = PatternFill(start_color='F1F5F9', end_color='F1F5F9', fill_type='solid')",
            "    for cell in ws[1]:",
            "        cell.font = Font(bold=True)",
            "        cell.fill = hdr_fill",
            "    for r in rows:",
            "        vals = [_json_safe(getattr(r, c['attr_name'], None)) for c in columns] + [getattr(r, 'version', 1)]",
            "        ws.append(vals)",
            "    # Lock PK & Version columns, unlock editable data cells",
            "    locked_idx = {i + 1 for i, c in enumerate(columns) if c.get('is_pk')} | {len(columns) + 1}",
            "    for row_cells in ws.iter_rows(min_row=2):",
            "        for idx, cell in enumerate(row_cells, start=1):",
            "            cell.protection = Protection(locked=(idx in locked_idx))",
            "    ws.protection.sheet = True",
            "    meta = wb.create_sheet('_migration_meta')",
            "    meta.sheet_state = 'hidden'",
            "    meta.append(['app_slug', APP_SLUG])",
            "    meta.append(['exported_at_utc', _utc_now().isoformat()])",
            "    buf = io.BytesIO()",
            "    wb.save(buf)",
            "    return buf.getvalue()\n",
        ]
    )
    return "\n".join(lines)


def generate_router(ir: dict[str, Any]) -> str:
    app_info = ir["app"]
    slug = app_info["slug"]
    domain = app_info["domain"]
    prefix = app_info["mount_prefix"]
    display_name = app_info["display_name"]
    first_table_slug = ir["tables"][0]["slug"] if ir["tables"] else ""
    startup_form_slug = str(app_info.get("startup_form") or "").strip()
    startup_preference = (
        app_info.get("startup_preference")
        if isinstance(app_info.get("startup_preference"), dict)
        else None
    )

    table_meta_py: dict[str, Any] = {}
    for tbl in ir["tables"]:
        table_meta_py[tbl["slug"]] = {
            "slug": tbl["slug"],
            "title": tbl["legacy_name"],
            "pk_attr": tbl["pk_columns"][0].lower(),
            "readonly": tbl["readonly"],
            "columns": [
                {
                    "attr_name": c["attr_name"],
                    "label": c["label"],
                    "py_type": c["py_type"],
                    "is_pk": c["is_pk"],
                    "is_identity": c["is_identity"],
                    "is_free_text": c["is_free_text"],
                    "boolean_neg1_to_1": c["boolean_neg1_to_1"],
                    "nullable": c["nullable"],
                    "value_list": c["value_list"],
                    "default_value": _parse_access_default_literal(
                        c.get("default_value"), c["py_type"], c["boolean_neg1_to_1"]
                    ),
                }
                for c in tbl["columns"]
            ],
        }

    form_meta_py: dict[str, Any] = {}
    for f in ir.get("objects", {}).get("forms", []):
        lookups: dict[str, dict[str, str]] = {}
        for c in f.get("controls", []):
            if c.get("attr_name") and c.get("lookup_source"):
                lookups[c["attr_name"]] = c["lookup_source"]
        form_meta_py[f["slug"]] = {
            "slug": f["slug"],
            "legacy_name": f["legacy_name"],
            "label": f["label"],
            "resolved_table_slug": f.get("resolved_table_slug"),
            "resolved_query_slug": f.get("resolved_query_slug"),
            "is_continuous": f.get("is_continuous", False),
            "layout_mode": f.get("layout_mode", "grid"),
            "default_view": f.get("default_view", 0),
            "split_form_orientation": f.get("split_form_orientation", 1),
            "allow_edits": f.get("allow_edits", True),
            "allow_additions": f.get("allow_additions", True),
            "allow_deletions": f.get("allow_deletions", True),
            "tabs": f.get("tabs", []),
            "lookup_sources": lookups,
            "option_group_modes": f.get("option_group_modes"),
        }

    tbl_slug_by_target = {t["target_table"].upper(): t["slug"] for t in ir["tables"]}
    tbl_legacy_by_target = {t["target_table"].upper(): t["legacy_name"] for t in ir["tables"]}
    relations_meta_py: list[dict[str, Any]] = []
    for tbl in ir["tables"]:
        for fk in tbl.get("foreign_keys", []):
            p_upper = str(fk.get("parent_table") or "").upper()
            p_slug = tbl_slug_by_target.get(p_upper)
            if not p_slug:
                continue
            for fc in fk.get("columns", []):
                relations_meta_py.append(
                    {
                        "name": fk.get("name") or f"FK_{tbl['slug']}_{p_slug}",
                        "parent_table": fk.get("parent_legacy_table") or tbl_legacy_by_target.get(p_upper, p_slug),
                        "parent_table_slug": p_slug,
                        "parent_col": str(fc.get("parent_col") or "id").lower(),
                        "child_table": tbl["legacy_name"],
                        "child_table_slug": tbl["slug"],
                        "child_col": str(fc.get("child_col") or "").lower(),
                        "on_delete": fk.get("on_delete") or "",
                    }
                )

    table_design_meta_py: dict[str, Any] = {}
    for tbl in ir["tables"]:
        fk_child_cols = {
            str(fc.get("child_col") or "").lower()
            for fk in tbl.get("foreign_keys", [])
            for fc in fk.get("columns", [])
        }
        rtrim_set = {str(x).upper() for x in tbl.get("rtrim_columns", [])}
        table_design_meta_py[tbl["slug"]] = {
            "slug": tbl["slug"],
            "title": tbl["legacy_name"],
            "target_table": tbl["target_table"],
            "readonly": tbl["readonly"],
            "synthetic_pk": tbl.get("synthetic_pk", False),
            "table_validation_rule": tbl.get("table_validation_rule"),
            "table_validation_text": tbl.get("table_validation_text"),
            "excluded_columns": tbl.get("excluded_columns", []),
            "rtrim_columns": tbl.get("rtrim_columns", []),
            "indexes": tbl.get("indexes", []),
            "foreign_keys": [
                {
                    **fk,
                    "parent_slug": tbl_slug_by_target.get(str(fk.get("parent_table") or "").upper()),
                }
                for fk in tbl.get("foreign_keys", [])
            ],
            "columns": [
                {
                    "legacy_name": c["legacy_name"],
                    "target_col": c["target_col"],
                    "attr_name": c["attr_name"],
                    "label": c["label"],
                    "jet_type": c["jet_type"],
                    "access_type": c["access_type"],
                    "oracle_type": c["oracle_type"],
                    "py_type": c["py_type"],
                    "max_length": c.get("max_length"),
                    "nullable": c["nullable"],
                    "is_pk": c["is_pk"],
                    "is_fk": c["target_col"].lower() in fk_child_cols or c["attr_name"].lower() in fk_child_cols,
                    "is_identity": c["is_identity"],
                    "is_free_text": c.get("is_free_text", False),
                    "is_rtrim": c["target_col"].upper() in rtrim_set,
                    "boolean_neg1_to_1": c.get("boolean_neg1_to_1", False),
                    "is_hyperlink": c.get("is_hyperlink", False),
                    "append_only": c.get("append_only", False),
                    "default_value": c.get("default_value"),
                    "validation_rule": c.get("validation_rule"),
                    "validation_text": c.get("validation_text"),
                    "input_mask": c.get("input_mask"),
                    "format": c.get("format"),
                    "decimal_places": c.get("decimal_places"),
                    "limit_to_list": c.get("limit_to_list", False),
                    "allow_zero_length": c.get("allow_zero_length", False),
                    "description": c.get("description"),
                    "row_source_type": c.get("row_source_type"),
                    "row_source": c.get("row_source"),
                    "value_list": c.get("value_list", []),
                    "column_widths_twips": c.get("column_widths_twips", []),
                    "column_hidden": c.get("column_hidden", False),
                }
                for c in tbl["columns"]
            ],
        }

    query_design_meta_py: dict[str, Any] = {}
    for q in ir.get("objects", {}).get("queries", []):
        query_design_meta_py[q["slug"]] = {
            "slug": q["slug"],
            "label": q["label"],
            "lane": q["lane"],
            "kind": q["kind"],
            "description": q.get("description"),
            "is_passthrough": q.get("is_passthrough", False),
            "referenced_tables": q.get("referenced_tables", []),
            "detected_traps": q.get("detected_traps", []),
            "raw_sql": q.get("raw_sql", ""),
            "transpiled_sql": q.get("transpiled_sql", ""),
            "design": q.get("design") or {},
        }

    return (
        GEN_HEADER
        + f'''"""Deployment-Neutral FastAPI APIRouter for {slug} ({prefix}) wired to ui_shell (SPEC-04 / SPEC-07 / ASM-06)."""

from __future__ import annotations

import math
import os
import re
import secrets
import sys
from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader
from pydantic import ValidationError
from sqlalchemy.orm import Session

from . import (
    crud_service_gen,
    models_gen,
    nav_registry,
    queries,
    queries_gen,
    schemas_gen,
)
from .services import report_service_gen

APP_SLUG = "{slug}"
APP_TITLE = "{display_name}"
MOUNT_PREFIX = "{prefix}"
FIRST_TABLE_SLUG = "{first_table_slug}"
STARTUP_FORM_SLUG = "{startup_form_slug}"
STARTUP_PREFERENCE: dict[str, Any] | None = {startup_preference!r}
SHOW_DOCUMENT_TABS = {bool(app_info.get("document_tabs", True))!r}
APP_DIR = Path(__file__).resolve().parent

TABLE_META: dict[str, dict[str, Any]] = {pprint.pformat(table_meta_py, width=100, sort_dicts=False)}
RELATIONS_META: list[dict[str, Any]] = {pprint.pformat(relations_meta_py, width=100, sort_dicts=False)}
FORM_META: dict[str, dict[str, Any]] = {pprint.pformat(form_meta_py, width=100, sort_dicts=False)}
MACRO_META: dict[str, dict[str, Any]] = {pprint.pformat({m["slug"]: m for m in ir.get("objects", {}).get("macros", [])}, width=100, sort_dicts=False)}
EXTERNAL_DATA_CONFIG: dict[str, Any] = {pprint.pformat(ir.get("external_data", {}), width=100, sort_dicts=False)}
DESIGN_INSPECTOR_CONFIG: dict[str, Any] = {pprint.pformat(ir.get("design_inspector", {}), width=100, sort_dicts=False)}
TABLE_DESIGN_META: dict[str, dict[str, Any]] = {pprint.pformat(table_design_meta_py, width=100, sort_dicts=False)}
QUERY_DESIGN_META: dict[str, dict[str, Any]] = {pprint.pformat(query_design_meta_py, width=100, sort_dicts=False)}
WHERE_USED_META: dict[str, dict[str, list[dict[str, str]]]] = {pprint.pformat(ir.get("where_used", {}), width=100, sort_dicts=False)}

FILTER_KEY_RE = re.compile(r"^filter\\[(\\d+)\\]\\[(field|type|value)\\]$")
SORT_KEY_RE = re.compile(r"^sort\\[(\\d+)\\]\\[(field|dir)\\]$")


@dataclass(frozen=True)
class CurrentUser:
    username: str
    role: str  # viewer | editor | admin


def get_db() -> Generator[Session, None, None]:
    """Dependency placeholder overridden by the host FastAPI container (TOOL-03 Sec. 2a)."""
    raise RuntimeError("get_db dependency must be overridden by the host application container.")


def get_current_user(request: Request) -> CurrentUser:
    """Fail-closed ASM-06 authentication dependency (dev_bypass allowed strictly in dev/test)."""
    app_env = os.environ.get("APP_ENV", "dev").lower()
    auth_mode = os.environ.get("AUTH_MODE", "dev_bypass" if app_env in ("dev", "test") else "oidc_prod").lower()
    if app_env == "prod" and auth_mode == "dev_bypass":
        raise RuntimeError("SECURITY FATAL: AUTH_MODE=dev_bypass is forbidden when APP_ENV=prod (ASM-06).")
    if auth_mode == "dev_bypass":
        user = request.headers.get("X-Dev-User", "dev_admin")
        roles_hdr = request.headers.get("X-Dev-Roles", "admin")
        role = roles_hdr.split(",")[0].strip().lower() or "admin"
        return CurrentUser(username=user, role=role)
    session_user = getattr(request.state, "user", None)
    if session_user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return CurrentUser(username=str(session_user.username), role=str(session_user.role))


def require_role(min_role: str):
    rank_map = nav_registry.ROLE_RANK

    def _checker(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if rank_map.get(user.role.lower(), 0) < rank_map.get(min_role.lower(), 1):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Requires role >= {{min_role}}")
        return user

    return _checker


DbSession = Annotated[Session, Depends(get_db)]
ViewerUser = Annotated[CurrentUser, Depends(require_role("viewer"))]
EditorUser = Annotated[CurrentUser, Depends(require_role("editor"))]

CSRF_COOKIE_NAME = "mig_csrf"

_FORM_CONTEXT_HOOKS: list[Any] = []


def register_form_context_hook(fn: Any) -> Any:
    """Register a custom (db, form_slug, user, request, record) -> dict hook from router.py (CUSTOM_EXTENSIONS)."""
    if fn not in _FORM_CONTEXT_HOOKS:
        _FORM_CONTEXT_HOOKS.append(fn)
    return fn


def _ensure_csrf_token(request: Request) -> str:
    return request.cookies.get(CSRF_COOKIE_NAME) or secrets.token_urlsafe(24)


def _attach_csrf_cookie(response: Response, token: str) -> Response:
    response.set_cookie(CSRF_COOKIE_NAME, token, httponly=False, samesite="lax", path="/")
    return response


async def verify_csrf(request: Request) -> None:
    """Double-submit cookie CSRF guard (SPEC-04 Sec. 2): always enforced in prod and whenever cookie is set."""
    cookie_tok = request.cookies.get(CSRF_COOKIE_NAME)
    app_env = os.environ.get("APP_ENV", "dev").lower()
    if not cookie_tok and app_env != "prod":
        return
    submitted = request.headers.get("X-CSRF-Token")
    ctype = request.headers.get("content-type", "")
    if not submitted and ("application/x-www-form-urlencoded" in ctype or "multipart/form-data" in ctype):
        form = await request.form()
        raw = form.get("csrf_token")
        submitted = str(raw) if raw is not None else None
    if not cookie_tok or not submitted or not secrets.compare_digest(cookie_tok, submitted):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF token validation failed.")


CsrfGuard = Annotated[None, Depends(verify_csrf)]


def _build_templates() -> Jinja2Templates:
    app_tpl_dir = Path(__file__).resolve().parent / "templates"
    loaders = [FileSystemLoader(str(app_tpl_dir))]
    # Discover central ui_shell/templates via ui-shell-ref symlink or installed package
    for candidate in (
        Path.cwd() / "ui-shell-ref" / "templates",
        Path(__file__).resolve().parents[4] / "ui-shell-ref" / "templates",
    ):
        if candidate.is_dir():
            loaders.append(FileSystemLoader(str(candidate)))
            break
    else:
        try:
            import ui_shell  # type: ignore

            loaders.append(FileSystemLoader(str(ui_shell.TEMPLATES_DIR)))
        except ImportError:
            pass
    templates = Jinja2Templates(directory=str(app_tpl_dir))
    templates.env.loader = ChoiceLoader(loaders)
    return templates


templates = _build_templates()
router = APIRouter(prefix=MOUNT_PREFIX, tags=["{domain}:{slug}"])


def _load_external_data_module() -> Any | None:
    try:
        from ui_shell import external_data as ext_mod  # type: ignore[import-not-found]
        return ext_mod
    except ImportError:
        for cand in (Path.cwd() / "ui-shell-ref", Path(__file__).resolve().parents[4] / "ui-shell-ref"):
            if cand.is_dir():
                parent = str(cand.resolve().parent)
                if parent not in sys.path:
                    sys.path.insert(0, parent)
                try:
                    from ui_shell import external_data as ext_mod  # type: ignore[import-not-found]
                    return ext_mod
                except ImportError:
                    pass
    return None


_EXT_MOD = _load_external_data_module()
_GET_EXT_CFG = (
    _EXT_MOD.attach_external_data_routes(
        router,
        app_slug=APP_SLUG,
        app_title=APP_TITLE,
        mount_prefix=MOUNT_PREFIX,
        app_dir=APP_DIR,
        compiled_config=EXTERNAL_DATA_CONFIG,
        templates=templates,
        table_meta=TABLE_META,
        query_meta=queries_gen.SAVED_QUERY_META,
        report_meta=report_service_gen.REPORT_META,
        get_db=get_db,
        require_viewer=require_role("viewer"),
        require_editor=require_role("editor"),
        verify_csrf=verify_csrf,
        queries_mod=queries_gen,
        crud_mod=crud_service_gen,
        schemas_mod=schemas_gen,
        models_mod=models_gen,
        report_mod=report_service_gen,
        nav_filter_fn=nav_registry.filter_nav_for_role,
        nav_categories_fn=nav_registry.filter_nav_categories_for_role,
        ensure_csrf_fn=_ensure_csrf_token,
        attach_csrf_fn=_attach_csrf_cookie,
    )
    if _EXT_MOD is not None
    else None
)


def _get_external_data_menu(user_role: str) -> list[dict[str, Any]]:
    if _EXT_MOD is None or _GET_EXT_CFG is None:
        return []
    return list(_EXT_MOD.build_external_data_menu(_GET_EXT_CFG(), mount_prefix=MOUNT_PREFIX, user_role=user_role))


def _load_relationships_module() -> Any | None:
    try:
        from ui_shell import relationships as rel_mod  # type: ignore[import-not-found]
        return rel_mod
    except ImportError:
        for cand in (Path.cwd() / "ui-shell-ref", Path(__file__).resolve().parents[4] / "ui-shell-ref"):
            if cand.is_dir():
                parent = str(cand.resolve().parent)
                if parent not in sys.path:
                    sys.path.insert(0, parent)
                try:
                    from ui_shell import relationships as rel_mod  # type: ignore[import-not-found]
                    return rel_mod
                except ImportError:
                    pass
    return None


_REL_MOD = _load_relationships_module()
if _REL_MOD is not None:
    _REL_MOD.attach_relationships_route(
        router,
        app_slug=APP_SLUG,
        app_title=APP_TITLE,
        mount_prefix=MOUNT_PREFIX,
        templates=templates,
        table_meta=TABLE_META,
        relations_meta=RELATIONS_META,
        require_viewer=require_role("viewer"),
        nav_groups_fn=nav_registry.filter_nav_for_role,
        nav_categories_fn=nav_registry.filter_nav_categories_for_role,
        external_data_menu_fn=_get_external_data_menu,
        show_document_tabs=SHOW_DOCUMENT_TABS,
    )


def _load_design_inspector_module() -> Any | None:
    try:
        from ui_shell import design_inspector as di_mod  # type: ignore[import-not-found]
        return di_mod
    except ImportError:
        for cand in (Path.cwd() / "ui-shell-ref", Path(__file__).resolve().parents[4] / "ui-shell-ref"):
            if cand.is_dir():
                parent = str(cand.resolve().parent)
                if parent not in sys.path:
                    sys.path.insert(0, parent)
                try:
                    from ui_shell import design_inspector as di_mod  # type: ignore[import-not-found]
                    return di_mod
                except ImportError:
                    pass
    return None


_DI_MOD = _load_design_inspector_module()
_GET_DI_CFG = (
    _DI_MOD.attach_design_inspector_routes(
        router,
        app_slug=APP_SLUG,
        app_title=APP_TITLE,
        mount_prefix=MOUNT_PREFIX,
        app_dir=APP_DIR,
        compiled_config=DESIGN_INSPECTOR_CONFIG,
        templates=templates,
        table_design_meta=TABLE_DESIGN_META,
        query_design_meta=QUERY_DESIGN_META,
        where_used_meta=WHERE_USED_META,
        models_registry=models_gen.MODEL_REGISTRY,
        get_db=get_db,
        require_viewer=require_role("viewer"),
        nav_groups_fn=nav_registry.filter_nav_for_role,
        nav_categories_fn=nav_registry.filter_nav_categories_for_role,
        external_data_menu_fn=_get_external_data_menu,
        show_document_tabs=SHOW_DOCUMENT_TABS,
    )
    if _DI_MOD is not None
    else None
)


def _get_design_inspector_caps(user_role: str) -> dict[str, Any]:
    if _DI_MOD is None or _GET_DI_CFG is None:
        return {{"enabled": False}}
    return dict(_DI_MOD.build_design_capabilities(_GET_DI_CFG(), user_role))


@router.get("/healthz")
def healthz() -> dict[str, str]:
    return {{"status": "ok", "app": APP_SLUG, "domain": "{domain}"}}


@router.get("/", response_class=HTMLResponse)
def app_index() -> RedirectResponse:
    if STARTUP_FORM_SLUG and STARTUP_FORM_SLUG in FORM_META:
        return RedirectResponse(url=f"{{MOUNT_PREFIX}}/forms/{{STARTUP_FORM_SLUG}}", status_code=302)
    if FIRST_TABLE_SLUG:
        return RedirectResponse(url=f"{{MOUNT_PREFIX}}/tables/{{FIRST_TABLE_SLUG}}", status_code=302)
    raise HTTPException(status_code=404, detail="No tables configured.")


@router.get("/tables/{{table_slug}}", response_class=HTMLResponse)
def table_view(
    table_slug: str,
    request: Request,
    user: ViewerUser,
) -> Response:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    csrf_tok = _ensure_csrf_token(request)
    ctx = {{
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{{MOUNT_PREFIX}}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "design_inspector_caps": _get_design_inspector_caps(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": table_slug,
        "table_meta": meta,
        "csrf_token": csrf_tok,
        "is_htmx_partial": is_htmx,
        "can_edit": (not meta["readonly"]) and nav_registry.ROLE_RANK.get(user.role.lower(), 0) >= 2,
    }}
    resp = templates.TemplateResponse(request, f"{slug}/tables/{{table_slug}}.html", ctx)
    return _attach_csrf_cookie(resp, csrf_tok)


def _extract_tabulator_params(request: Request) -> tuple[list[tuple[str, str, str]], str | None, str]:
    raw_filters: dict[str, dict[str, str]] = {{}}
    raw_sorts: dict[str, dict[str, str]] = {{}}
    for k, v in request.query_params.items():
        mf = FILTER_KEY_RE.match(k)
        if mf:
            raw_filters.setdefault(mf.group(1), {{}})[mf.group(2)] = v
            continue
        ms = SORT_KEY_RE.match(k)
        if ms:
            raw_sorts.setdefault(ms.group(1), {{}})[ms.group(2)] = v

    filter_specs: list[tuple[str, str, str]] = []
    for key in sorted(raw_filters.keys(), key=int):
        item = raw_filters[key]
        if "field" in item and ("value" in item or item.get("type") in ("is_null", "not_null")):
            filter_specs.append((item["field"], item.get("type") or "like", item.get("value", "")))

    sort_field: str | None = None
    sort_dir = "asc"
    if raw_sorts:
        first_sort = raw_sorts[min(raw_sorts.keys(), key=int)]
        sort_field = first_sort.get("field")
        sort_dir = first_sort.get("dir", "asc")
    return filter_specs, sort_field, sort_dir


@router.get("/api/tables/{{table_slug}}")
def api_list_table(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: ViewerUser,
    page: int = 1,
    size: int = 50,
    q: str | None = None,
) -> dict[str, Any]:
    if table_slug not in TABLE_META:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    filter_specs, sort_field, sort_dir = _extract_tabulator_params(request)
    rows, total = queries_gen.query_table_page(
        db,
        table_slug,
        page=page,
        size=size,
        sort_field=sort_field,
        sort_dir=sort_dir,
        filter_specs=filter_specs,
        quick_search=q,
    )
    out_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["out"]
    data = [out_schema.model_validate(r).model_dump(mode="json") for r in rows]
    last_page = max(1, math.ceil(total / max(1, size)))
    return {{"last_page": last_page, "last_row": total, "data": data}}


@router.post("/api/tables/{{table_slug}}/replace-preview")
async def api_replace_preview(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> dict[str, Any]:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    body = await request.json()
    field = str(body.get("field") or "").strip().lower()
    find_text = str(body.get("find_text") or "")
    replace_text = str(body.get("replace_text") or "")
    match_mode = str(body.get("match_mode") or "any").lower()
    match_case = bool(body.get("match_case", False))
    editable_str_cols = {{c["attr_name"] for c in meta["columns"] if c["py_type"] == "str" and not c["is_pk"] and not c["is_identity"]}}
    if field not in editable_str_cols:
        raise HTTPException(status_code=422, detail=f"Column '{{field}}' does not support text replace.")
    if not find_text:
        raise HTTPException(status_code=422, detail="find_text is required.")
    return crud_service_gen.preview_replace_field(
        db,
        table_slug,
        field=field,
        find_text=find_text,
        replace_text=replace_text,
        match_mode=match_mode,
        match_case=match_case,
    )


@router.post("/api/tables/{{table_slug}}/replace-commit")
async def api_replace_commit(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> dict[str, Any]:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    body = await request.json()
    field = str(body.get("field") or "").strip().lower()
    find_text = str(body.get("find_text") or "")
    replace_text = str(body.get("replace_text") or "")
    match_mode = str(body.get("match_mode") or "any").lower()
    match_case = bool(body.get("match_case", False))
    editable_str_cols = {{c["attr_name"] for c in meta["columns"] if c["py_type"] == "str" and not c["is_pk"] and not c["is_identity"]}}
    if field not in editable_str_cols:
        raise HTTPException(status_code=422, detail=f"Column '{{field}}' does not support text replace.")
    if not find_text:
        raise HTTPException(status_code=422, detail="find_text is required.")
    updated_count = crud_service_gen.commit_replace_field(
        db,
        table_slug,
        field=field,
        find_text=find_text,
        replace_text=replace_text,
        match_mode=match_mode,
        match_case=match_case,
        actor=user.username,
        request_id=request.headers.get("X-Request-ID"),
    )
    return {{"updated_count": updated_count}}


@router.post("/api/tables/{{table_slug}}", status_code=status.HTTP_201_CREATED)
async def api_create_record(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    payload = await request.json()
    try:
        obj = crud_service_gen.create_record(
            db, table_slug, payload, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        return JSONResponse(status_code=422, content={{"detail": exc.errors()}})
    out_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["out"]
    return JSONResponse(
        status_code=201,
        content=out_schema.model_validate(obj).model_dump(mode="json"),
        headers={{"HX-Trigger": '{{"toast": "Record created"}}'}},
    )


@router.patch("/api/tables/{{table_slug}}/{{pk_value}}")
async def api_update_record(
    table_slug: str,
    pk_value: str,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    payload = await request.json()
    typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
    try:
        obj = crud_service_gen.update_record(
            db, table_slug, typed_pk, payload, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        return JSONResponse(status_code=422, content={{"detail": exc.errors()}})
    except crud_service_gen.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    out_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["out"]
    return JSONResponse(
        status_code=200,
        content=out_schema.model_validate(obj).model_dump(mode="json"),
        headers={{"HX-Trigger": '{{"toast": "Record updated"}}'}},
    )


@router.delete("/api/tables/{{table_slug}}/{{pk_value}}")
def api_delete_record(
    table_slug: str,
    pk_value: str,
    version: int,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
    try:
        crud_service_gen.delete_record(
            db,
            table_slug,
            typed_pk,
            expected_version=version,
            actor=user.username,
            request_id=request.headers.get("X-Request-ID"),
        )
    except crud_service_gen.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(
        status_code=200,
        content={{"deleted": True, "id": typed_pk}},
        headers={{"HX-Trigger": '{{"toast": "Record deleted"}}'}},
    )


@router.post("/api/tables/{{table_slug}}/bulk-update")
def api_bulk_update(
    table_slug: str,
    body: schemas_gen.BulkUpdateRequest,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    try:
        updated = crud_service_gen.bulk_update_records(
            db, table_slug, body, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        detail_msg = "; ".join(
            f"{{'.'.join(str(p) for p in e.get('loc', ()))}}: {{e.get('msg', '')}}" for e in exc.errors()
        )
        return JSONResponse(status_code=422, content={{"detail": detail_msg}})
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(
        status_code=200,
        content={{"updated": updated}},
        headers={{"HX-Trigger": f'{{{{"toast": "Updated {{updated}} record(s)"}}}}'}},
    )


@router.post("/api/tables/{{table_slug}}/bulk-delete")
def api_bulk_delete(
    table_slug: str,
    body: schemas_gen.BulkDeleteRequest,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    if not body.items:
        raise HTTPException(status_code=422, detail="At least one record must be selected.")
    try:
        deleted = crud_service_gen.bulk_delete_records(
            db, table_slug, body, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(
        status_code=200,
        content={{"deleted": deleted}},
        headers={{"HX-Trigger": f'{{{{"toast": "Deleted {{deleted}} record(s)"}}}}'}},
    )


@router.get("/api/tables/{{table_slug}}/distinct/{{field}}")
def api_table_distinct_values(
    table_slug: str,
    field: str,
    db: DbSession,
    user: ViewerUser,
    limit: int = 200,
) -> dict[str, Any]:
    _ = user
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    try:
        return queries_gen.query_distinct_values(db, table_slug, field, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/tables/{{table_slug}}/bulk-paste")
def api_bulk_paste(
    table_slug: str,
    body: schemas_gen.BulkPasteRequest,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    if not body.items:
        raise HTTPException(status_code=422, detail="At least one row is required for column paste.")
    editable_cols = {{c["attr_name"] for c in meta["columns"] if not c["is_pk"] and not c["is_identity"]}}
    target_field = body.field.strip().lower()
    if target_field not in editable_cols:
        raise HTTPException(status_code=422, detail=f"Column '{{target_field}}' is read-only or unknown.")
    try:
        updated = crud_service_gen.bulk_paste_column(
            db, table_slug, body, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        detail_msg = "; ".join(
            f"{{'.'.join(str(p) for p in e.get('loc', ()))}}: {{e.get('msg', '')}}" for e in exc.errors()
        )
        return JSONResponse(status_code=422, content={{"detail": detail_msg}})
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(
        status_code=200,
        content={{"updated": updated}},
        headers={{"HX-Trigger": f'{{{{"toast": "Pasted {{updated}} value(s)"}}}}'}},
    )


@router.get("/tables/{{table_slug}}/export.xlsx")
def export_table_excel(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: ViewerUser,
) -> Response:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {{table_slug}}")
    filter_specs, sort_field, sort_dir = _extract_tabulator_params(request)
    rows, _ = queries_gen.query_table_page(
        db, table_slug, page=1, size=10000, sort_field=sort_field, sort_dir=sort_dir, filter_specs=filter_specs
    )
    xlsx_bytes = crud_service_gen.export_table_xlsx(rows, meta["columns"], table_title=meta["title"])
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={{"Content-Disposition": f'attachment; filename="{{table_slug}}.xlsx"'}},
    )


def _extract_form_view_params(request: Request) -> tuple[str, str, str, str, str]:
    search_q = (request.query_params.get("q") or "").strip()
    sort_spec = (request.query_params.get("sort") or "").strip()
    filter_field = (request.query_params.get("filter_field") or "").strip().lower()
    filter_op = (request.query_params.get("filter_op") or "=").strip().lower()
    filter_val = request.query_params.get("filter_val")
    if filter_val is None:
        filter_val = request.query_params.get("filter_value") or ""
    return search_q, sort_spec, filter_field, filter_op, str(filter_val)


def _apply_form_search_filter(
    stmt: Any,
    model: Any,
    tmeta: dict[str, Any],
    search_q: str,
    *,
    filter_field: str = "",
    filter_op: str = "=",
    filter_val: str = "",
) -> Any:
    if filter_field:
        col_map = {{c["attr_name"]: c for c in tmeta["columns"]}}
        col_meta = col_map.get(filter_field)
        if col_meta and hasattr(model, filter_field):
            stmt = queries_gen._apply_filter_predicate(
                stmt,
                getattr(model, filter_field),
                filter_op,
                filter_val,
                is_free_text=bool(col_meta.get("is_free_text") or col_meta.get("py_type") == "str"),
            )
    if not search_q:
        return stmt
    from sqlalchemy import func as sa_func
    from sqlalchemy import or_ as sa_or

    esc = search_q.strip().replace("\\\\", "\\\\\\\\").replace("%", "\\\\%").replace("_", "\\\\_")
    pat = f"%{{esc.upper()}}%"
    preds = []
    for col_meta in tmeta["columns"]:
        if col_meta["py_type"] == "str" and hasattr(model, col_meta["attr_name"]):
            preds.append(sa_func.upper(getattr(model, col_meta["attr_name"])).like(pat, escape="\\\\"))
    return stmt.where(sa_or(*preds)) if preds else stmt


def _resolve_form_order_cols(model: Any, tmeta: dict[str, Any], sort_spec: str) -> tuple[list[Any], bool]:
    pk_attr = tmeta["pk_attr"]
    pk_col = getattr(model, pk_attr)
    if not sort_spec:
        return [pk_col.asc()], False
    parts = sort_spec.split(":", 1)
    fld = parts[0].strip().lower()
    direction = parts[1].strip().lower() if len(parts) > 1 else "asc"
    valid_attrs = {{c["attr_name"] for c in tmeta["columns"]}}
    if fld not in valid_attrs or not hasattr(model, fld):
        return [pk_col.asc()], False
    col = queries_gen._comparable_col(getattr(model, fld))
    primary = col.desc() if direction == "desc" else col.asc()
    if fld == pk_attr:
        return [primary], True
    return [primary, pk_col.asc()], True


def _load_form_nav_and_lookups(
    db: Session,
    fmeta: dict[str, Any],
    current_pk: Any = None,
    search_q: str = "",
    *,
    sort_spec: str = "",
    filter_field: str = "",
    filter_op: str = "=",
    filter_val: str = "",
) -> tuple[dict[str, Any], dict[str, list[tuple[str, str]]]]:
    from sqlalchemy import func as sa_func
    from sqlalchemy import select as sa_select

    is_filtered = bool(search_q or filter_field)
    record_nav: dict[str, Any] = {{
        "total": 0,
        "pos": 0,
        "first_pk": None,
        "prev_pk": None,
        "next_pk": None,
        "last_pk": None,
        "options": [],
        "search_q": search_q,
        "is_filtered": is_filtered,
    }}
    tslug = fmeta.get("resolved_table_slug")
    if tslug and tslug in TABLE_META and tslug in models_gen.MODEL_REGISTRY:
        model = models_gen.MODEL_REGISTRY[tslug]
        tmeta = TABLE_META[tslug]
        pk_attr = tmeta["pk_attr"]
        lbl_attr = next((c["attr_name"] for c in tmeta["columns"] if c["py_type"] == "str"), pk_attr)
        pk_col = getattr(model, pk_attr)
        fkwargs = {{"filter_field": filter_field, "filter_op": filter_op, "filter_val": filter_val}}

        cnt_stmt = _apply_form_search_filter(
            sa_select(sa_func.count()).select_from(model), model, tmeta, search_q, **fkwargs
        )
        total = int(db.execute(cnt_stmt).scalar_one() or 0)
        order_cols, has_custom_sort = _resolve_form_order_cols(model, tmeta, sort_spec)

        pos = 0
        first_pk = None
        prev_pk = None
        next_pk = None
        last_pk = None

        if has_custom_sort and total > 0:
            pk_list = list(
                db.execute(
                    _apply_form_search_filter(
                        sa_select(pk_col).order_by(*order_cols).limit(5000),
                        model,
                        tmeta,
                        search_q,
                        **fkwargs,
                    )
                ).scalars().all()
            )
            if pk_list:
                first_pk = pk_list[0]
                last_pk = pk_list[-1]
                if current_pk is not None:
                    typed_cur: Any = int(current_pk) if str(current_pk).lstrip("-").isdigit() else current_pk
                    if typed_cur in pk_list:
                        idx = pk_list.index(typed_cur)
                        pos = idx + 1
                        prev_pk = pk_list[idx - 1] if idx > 0 else None
                        next_pk = pk_list[idx + 1] if idx + 1 < len(pk_list) else None
        else:
            first_pk = db.execute(
                _apply_form_search_filter(
                    sa_select(pk_col).order_by(pk_col.asc()).limit(1), model, tmeta, search_q, **fkwargs
                )
            ).scalar_one_or_none()
            last_pk = db.execute(
                _apply_form_search_filter(
                    sa_select(pk_col).order_by(pk_col.desc()).limit(1), model, tmeta, search_q, **fkwargs
                )
            ).scalar_one_or_none()
            if current_pk is not None and total > 0:
                typed_cur = int(current_pk) if str(current_pk).lstrip("-").isdigit() else current_pk
                pos = int(
                    db.execute(
                        _apply_form_search_filter(
                            sa_select(sa_func.count()).select_from(model).where(pk_col <= typed_cur),
                            model,
                            tmeta,
                            search_q,
                            **fkwargs,
                        )
                    ).scalar_one()
                    or 0
                )
                prev_pk = db.execute(
                    _apply_form_search_filter(
                        sa_select(pk_col).where(pk_col < typed_cur).order_by(pk_col.desc()).limit(1),
                        model,
                        tmeta,
                        search_q,
                        **fkwargs,
                    )
                ).scalar_one_or_none()
                next_pk = db.execute(
                    _apply_form_search_filter(
                        sa_select(pk_col).where(pk_col > typed_cur).order_by(pk_col.asc()).limit(1),
                        model,
                        tmeta,
                        search_q,
                        **fkwargs,
                    )
                ).scalar_one_or_none()

        rows = db.execute(sa_select(model).order_by(*order_cols).limit(100)).scalars().all()
        opts: list[tuple[str, str]] = []
        for r in rows:
            pk_v = getattr(r, pk_attr)
            lbl_v = getattr(r, lbl_attr, None)
            disp = f"{{lbl_v}} (#{{pk_v}})" if lbl_v not in (None, "") and lbl_attr != pk_attr else f"#{{pk_v}}"
            opts.append((str(pk_v), disp))

        record_nav = {{
            "total": total,
            "pos": pos,
            "first_pk": first_pk,
            "prev_pk": prev_pk,
            "next_pk": next_pk,
            "last_pk": last_pk,
            "options": opts,
            "search_q": search_q,
            "is_filtered": is_filtered,
        }}

    lookup_options: dict[str, list[tuple[str, str]]] = {{}}
    for attr_name, lk in (fmeta.get("lookup_sources") or {{}}).items():
        val_attr = str(lk.get("value_attr", "id"))
        lbl_attr = str(lk.get("label_attr", val_attr))
        lk_qslug = lk.get("query_slug")
        if lk_qslug:
            if hasattr(queries, "execute_saved_query_ext"):
                _qcols, _qrows, _qerr = queries.execute_saved_query_ext(db, str(lk_qslug), limit=200)
            else:
                _qcols, _qrows, _qerr = queries.execute_saved_query(db, str(lk_qslug), limit=200)
            if not _qerr and _qrows:
                lk_opts_q: list[tuple[str, str]] = []
                for qr in _qrows:
                    low_map = {{str(k).lower(): v for k, v in qr.items()}}
                    v = low_map.get(val_attr.lower())
                    if v is None and _qcols:
                        v = qr.get(_qcols[0])
                    if v is None:
                        continue
                    lv = low_map.get(lbl_attr.lower())
                    if lv is None and len(_qcols) >= 2:
                        lv = qr.get(_qcols[1])
                    lk_opts_q.append((str(v), str(lv) if lv not in (None, "") else str(v)))
                if lk_opts_q:
                    lookup_options[attr_name] = lk_opts_q
                    continue
        lk_tbl = lk.get("table_slug")
        if not lk_tbl or lk_tbl not in models_gen.MODEL_REGISTRY:
            continue
        lk_model = models_gen.MODEL_REGISTRY[lk_tbl]
        if not hasattr(lk_model, val_attr):
            continue
        lk_rows = db.execute(sa_select(lk_model).limit(200)).scalars().all()
        lk_opts: list[tuple[str, str]] = []
        lk_tmeta = TABLE_META.get(lk_tbl, {{}})
        fallback_str_attr = next(
            (c["attr_name"] for c in lk_tmeta.get("columns", []) if c["py_type"] == "str"),
            val_attr,
        )
        for lr in lk_rows:
            v = getattr(lr, val_attr, None)
            if v is None:
                continue
            l_val = getattr(lr, lbl_attr, None) if hasattr(lk_model, lbl_attr) else None
            if lbl_attr == val_attr:
                fn = str(getattr(lr, "first_name", "") or "").strip() if hasattr(lk_model, "first_name") else ""
                ln = str(getattr(lr, "last_name", "") or "").strip() if hasattr(lk_model, "last_name") else ""
                comp = str(getattr(lr, "company", "") or "").strip() if hasattr(lk_model, "company") else ""
                if fn and ln:
                    l_val = f"{{fn}} {{ln}}"
                elif ln or fn or comp:
                    l_val = ln or fn or comp
                elif fallback_str_attr != val_attr:
                    l_val = getattr(lr, fallback_str_attr, None)
            lk_opts.append((str(v), str(l_val) if l_val not in (None, "") else str(v)))
        lookup_options[attr_name] = lk_opts

    return record_nav, lookup_options


def _json_safe_cell(v: Any) -> Any:
    from datetime import date, datetime
    from decimal import Decimal
    if isinstance(v, datetime):
        return v.isoformat(sep=" ", timespec="seconds")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    if hasattr(v, "read"):
        return str(v.read())
    return v


def _collect_form_extra_context(
    db: Session,
    form_slug: str,
    user: CurrentUser,
    request: Request,
    record: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Invoke optional domain_service.get_form_context and registered hooks; returns (form_extra, rec_defaults)."""
    extra: dict[str, Any] = {{}}
    rec_defaults: dict[str, Any] = {{}}
    hooks: list[Any] = list(_FORM_CONTEXT_HOOKS)
    try:
        from .services import domain_service as _ds

        ds_hook = getattr(_ds, "get_form_context", None)
    except ImportError:
        ds_hook = None
    if callable(ds_hook) and ds_hook not in hooks:
        hooks.insert(0, ds_hook)
    for hook in hooks:
        res = hook(db, form_slug, user, request, record)
        if isinstance(res, dict):
            if isinstance(res.get("extra"), dict):
                extra.update(res["extra"])
            if isinstance(res.get("record_defaults"), dict):
                rec_defaults.update(res["record_defaults"])
            for k, v in res.items():
                if k not in ("extra", "record_defaults"):
                    extra[k] = v
    return extra, rec_defaults


def _render_form_response(
    request: Request,
    form_slug: str,
    user: CurrentUser,
    *,
    db: Session | None = None,
    record: dict[str, Any] | None = None,
    errors: dict[str, str] | None = None,
    banner: tuple[str, str, str] | None = None,
    status_code: int = 200,
    search_q: str = "",
) -> Response:
    fmeta = FORM_META[form_slug]
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    embedded = request.query_params.get("embedded") == "1"
    q_param, sort_spec, filter_field, filter_op, filter_value = _extract_form_view_params(request)
    eff_q = search_q or q_param
    csrf_tok = _ensure_csrf_token(request)
    tmeta = TABLE_META.get(fmeta.get("resolved_table_slug") or "")
    rec = record or {{}}
    if tmeta:
        pk_attr = tmeta["pk_attr"]
    else:
        pk_attr = next((k for k in rec if str(k).endswith("_id")), None) or "id"
    record_nav: dict[str, Any] = {{
        "total": 0,
        "pos": 0,
        "first_pk": None,
        "prev_pk": None,
        "next_pk": None,
        "last_pk": None,
        "options": [],
        "search_q": eff_q,
        "is_filtered": bool(eff_q or filter_field),
    }}
    lookup_options: dict[str, list[tuple[str, str]]] = {{}}
    if db is not None:
        record_nav, lookup_options = _load_form_nav_and_lookups(
            db,
            fmeta,
            current_pk=rec.get(pk_attr),
            search_q=eff_q,
            sort_spec=sort_spec,
            filter_field=filter_field,
            filter_op=filter_op,
            filter_val=filter_value,
        )
    if (
        isinstance(STARTUP_PREFERENCE, dict)
        and db is not None
        and form_slug == str(STARTUP_PREFERENCE.get("form_slug") or STARTUP_FORM_SLUG)
    ):
        _sp_tbl = str(STARTUP_PREFERENCE.get("table_slug") or "")
        _sp_pk = STARTUP_PREFERENCE.get("pk_value")
        _sp_val_attr = str(STARTUP_PREFERENCE.get("value_attr") or "")
        _sp_chk_attr = str(STARTUP_PREFERENCE.get("checkbox_attr") or "show_welcome")
        _sp_model = models_gen.MODEL_REGISTRY.get(_sp_tbl)
        if _sp_model is not None and _sp_pk is not None and _sp_val_attr:
            _sp_row = db.get(_sp_model, _sp_pk)
            if _sp_row is not None:
                _sw_raw = getattr(_sp_row, _sp_val_attr, None)
                rec = {{
                    **rec,
                    _sp_chk_attr: (
                        bool(_sw_raw)
                        if isinstance(_sw_raw, bool)
                        else str(_sw_raw or "").strip().lower() in ("-1", "1", "true", "yes")
                    ),
                }}
    form_extra: dict[str, Any] = {{}}
    form_grid_rows: list[dict[str, Any]] = []
    form_grid_rows_alt: dict[str, Any] = {{}}
    if db is not None:
        form_extra, _rec_defaults = _collect_form_extra_context(db, form_slug, user, request, rec)
        for _dk, _dv in _rec_defaults.items():
            if not rec.get(_dk):
                rec = {{**rec, _dk: _dv}}
        if fmeta.get("is_continuous"):
            from sqlalchemy import select as sa_select
            _rows_q: list[dict[str, Any]] | None = None
            _qslug = fmeta.get("resolved_query_slug")
            if _qslug:
                if hasattr(queries, "execute_saved_query_ext"):
                    _qc, _qr, _qn = queries.execute_saved_query_ext(db, _qslug, limit=1000)
                else:
                    _qc, _qr, _qn = queries_gen.execute_saved_query(db, _qslug, limit=1000)
                if _qn is None:
                    _rows_q = _qr
            _tslug_c = fmeta.get("resolved_table_slug")
            if _rows_q is None and _tslug_c and _tslug_c in models_gen.MODEL_REGISTRY:
                _cmodel = models_gen.MODEL_REGISTRY[_tslug_c]
                _objs = list(db.execute(sa_select(_cmodel).limit(1000)).scalars().all())
                _rows_q = [
                    {{prop.key: getattr(_obj, prop.key, None) for prop in _obj.__mapper__.column_attrs}}
                    for _obj in _objs
                ]
            form_grid_rows = [
                {{str(k): _json_safe_cell(v) for k, v in _r.items()}}
                for _r in (_rows_q or [])
            ]
            _ogm = fmeta.get("option_group_modes")
            if isinstance(_ogm, dict) and _ogm.get("mode") == "query" and isinstance(_ogm.get("options"), dict):
                for _opt_val, _opt_cfg in _ogm["options"].items():
                    _aqslug = (
                        str(_opt_cfg.get("query_slug") or "").strip()
                        if isinstance(_opt_cfg, dict)
                        else ""
                    )
                    if not _aqslug:
                        continue
                    if hasattr(queries, "execute_saved_query_ext"):
                        _ac, _ar, _an = queries.execute_saved_query_ext(db, _aqslug, limit=1000)
                    else:
                        _ac, _ar, _an = queries_gen.execute_saved_query(db, _aqslug, limit=1000)
                    if _an is None:
                        form_grid_rows_alt[str(_opt_val)] = [
                            {{str(k): _json_safe_cell(v) for k, v in _r.items()}}
                            for _r in _ar
                        ]
    ctx = {{
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{{MOUNT_PREFIX}}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "design_inspector_caps": _get_design_inspector_caps(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": form_slug,
        "form_meta": fmeta,
        "table_meta": tmeta,
        "pk_attr": pk_attr,
        "form_extra": form_extra,
        "form_grid_rows": form_grid_rows,
        "form_grid_rows_alt": form_grid_rows_alt,
        "record": rec,
        "record_nav": record_nav,
        "lookup_options": lookup_options,
        "errors": errors or {{}},
        "banner": banner,
        "csrf_token": csrf_tok,
        "is_htmx_partial": is_htmx or embedded,
        "embedded": embedded,
        "filter_field": filter_field,
        "filter_value": filter_value,
        "can_edit": bool(
            tmeta
            and not tmeta["readonly"]
            and fmeta.get("allow_edits", True)
            and nav_registry.ROLE_RANK.get(user.role.lower(), 0) >= 2
        ),
    }}
    _custom_tpl = APP_DIR / "templates" / APP_SLUG / "custom" / f"{{form_slug}}.html"
    _tpl_name = f"{slug}/custom/{{form_slug}}.html" if _custom_tpl.is_file() else f"{slug}/forms/{{form_slug}}.html"
    resp = templates.TemplateResponse(request, _tpl_name, ctx, status_code=status_code)
    return _attach_csrf_cookie(resp, csrf_tok)


@router.get("/forms/{{form_slug}}", response_class=HTMLResponse)
def form_new_view(form_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    if form_slug not in FORM_META:
        raise HTTPException(status_code=404, detail=f"Unknown form: {{form_slug}}")
    fmeta = FORM_META[form_slug]
    rec: dict[str, Any] | None = None
    mode = (request.query_params.get("mode") or "").lower()
    embedded = request.query_params.get("embedded") == "1"
    search_q, sort_spec, filter_field, filter_op, filter_val = _extract_form_view_params(request)
    pos_raw = (request.query_params.get("pos") or "").strip()
    pos_idx = int(pos_raw) if pos_raw.isdigit() and int(pos_raw) >= 1 else 1
    tslug = fmeta.get("resolved_table_slug")
    qslug = fmeta.get("resolved_query_slug")
    _qloaded = False
    if (
        not embedded
        and mode != "new"
        and fmeta.get("default_view", 0) in (0, 5)
        and qslug
    ):
        _qcols, qrows, qnote = (
            queries.execute_saved_query_ext(db, qslug, limit=max(1, pos_idx + 50))
            if hasattr(queries, "execute_saved_query_ext")
            else queries_gen.execute_saved_query(db, qslug, limit=max(1, pos_idx + 50))
        )
        if qnote is None and qrows:
            _idx = min(max(0, pos_idx - 1), len(qrows) - 1)
            _raw_qrow = dict(qrows[_idx])
            rec = dict(_raw_qrow)
            for _qk, _qv in _raw_qrow.items():
                _snk = re.sub(r"[^a-z0-9]+", "_", str(_qk).strip().lower()).strip("_")
                if _snk and _snk not in rec:
                    rec[_snk] = _qv
            if tslug and tslug in TABLE_META:
                _pk_a = TABLE_META[tslug]["pk_attr"]
                _qpk = rec.get(_pk_a)
                if _qpk is not None:
                    _orm_obj = db.get(models_gen.MODEL_REGISTRY[tslug], _qpk)
                    if _orm_obj is not None:
                        _out_s = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
                        rec = {{**rec, **_out_s.model_validate(_orm_obj).model_dump(mode="json")}}
            _qloaded = True
    if (
        not _qloaded
        and not embedded
        and mode != "new"
        and fmeta.get("default_view", 0) in (0, 5)
        and tslug
        and tslug in TABLE_META
    ):
        from sqlalchemy import select as sa_select

        model = models_gen.MODEL_REGISTRY[tslug]
        tmeta = TABLE_META[tslug]
        order_cols, _ = _resolve_form_order_cols(model, tmeta, sort_spec)
        fkwargs = {{"filter_field": filter_field, "filter_op": filter_op, "filter_val": filter_val}}
        stmt = _apply_form_search_filter(
            sa_select(model).order_by(*order_cols),
            model,
            tmeta,
            search_q,
            **fkwargs,
        )
        target_obj = db.execute(stmt.offset(pos_idx - 1).limit(1)).scalar_one_or_none()
        if target_obj is None and pos_idx > 1:
            pk_col = getattr(model, tmeta["pk_attr"])
            target_obj = db.execute(
                _apply_form_search_filter(
                    sa_select(model).order_by(pk_col.desc()).limit(1),
                    model,
                    tmeta,
                    search_q,
                    **fkwargs,
                )
            ).scalar_one_or_none()
        if target_obj is not None:
            out_schema = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
            rec = out_schema.model_validate(target_obj).model_dump(mode="json")
    if rec is None and tslug and tslug in TABLE_META and (mode == "new" or fmeta.get("default_view", 0) == 0):
        defaults = {{
            c["attr_name"]: c["default_value"]
            for c in TABLE_META[tslug]["columns"]
            if c.get("default_value") is not None
        }}
        if defaults:
            rec = defaults
    return _render_form_response(request, form_slug, user, db=db, record=rec, search_q=search_q)


@router.get("/forms/{{form_slug}}/{{pk_value}}", response_class=HTMLResponse)
def form_edit_view(form_slug: str, pk_value: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    fmeta = FORM_META.get(form_slug)
    if not fmeta:
        raise HTTPException(status_code=404, detail=f"Unknown form: {{form_slug}}")
    search_q = (request.query_params.get("q") or "").strip()
    tslug = fmeta.get("resolved_table_slug")
    qslug = fmeta.get("resolved_query_slug")
    rec: dict[str, Any] | None = None
    if tslug and tslug in TABLE_META:
        from sqlalchemy import select as sa_select

        model = models_gen.MODEL_REGISTRY[tslug]
        pk_attr = TABLE_META[tslug]["pk_attr"]
        typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
        obj = db.execute(sa_select(model).where(getattr(model, pk_attr) == typed_pk)).scalar_one_or_none()
        if obj is None:
            raise HTTPException(status_code=404, detail=f"Record {{pk_value}} not found")
        out_schema = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
        rec = out_schema.model_validate(obj).model_dump(mode="json")
    elif qslug:
        # Query-only forms (e.g. a detail form backed by a saved query) resolve the
        # requested PK against normalized saved-query rows (FIND-071).
        _qcols, qrows, qnote = (
            queries.execute_saved_query_ext(db, qslug, limit=1000)
            if hasattr(queries, "execute_saved_query_ext")
            else queries_gen.execute_saved_query(db, qslug, limit=1000)
        )
        if qnote is None:
            def _norm_query_row(raw: dict[str, Any]) -> dict[str, Any]:
                out = dict(raw)
                for _qk, _qv in raw.items():
                    _sn = re.sub(r"[^a-z0-9]+", "_", str(_qk).strip().lower()).strip("_")
                    if _sn and _sn not in out:
                        out[_sn] = _qv
                return out

            _pk_ctrl = next(
                (
                    str(c.get("attr_name"))
                    for c in (fmeta.get("controls") or [])
                    if c.get("attr_name")
                    and (
                        str(c.get("attr_name")).endswith("_id")
                        or str(c.get("attr_name")) == "id"
                    )
                ),
                None,
            )
            for _r in qrows:
                _nr = _norm_query_row(_r)
                _pk_attr = _pk_ctrl or next(
                    (
                        str(k)
                        for k in _nr
                        if str(k).endswith("_id") or str(k) == "id"
                    ),
                    None,
                )
                if _pk_attr and str(_nr.get(_pk_attr)) == str(pk_value):
                    rec = _nr
                    break
            if rec is None:
                raise HTTPException(status_code=404, detail=f"Record {{pk_value}} not found")
    if rec is None:
        return _render_form_response(request, form_slug, user, db=db, search_q=search_q)
    return _render_form_response(request, form_slug, user, db=db, record=rec, search_q=search_q)


def _save_startup_pref(db: Session, form_slug: str, form_data: dict[str, Any]) -> str | None:
    """Persist generic STARTUP_PREFERENCE checkbox if configured in ir_overrides.json; returns consumed field name."""
    if not isinstance(STARTUP_PREFERENCE, dict):
        return None
    if form_slug != str(STARTUP_PREFERENCE.get("form_slug") or STARTUP_FORM_SLUG):
        return None
    chk_attr = str(STARTUP_PREFERENCE.get("checkbox_attr") or "show_welcome")
    if chk_attr not in form_data:
        return None
    tbl_slug = str(STARTUP_PREFERENCE.get("table_slug") or "")
    pk_val = STARTUP_PREFERENCE.get("pk_value")
    val_attr = str(STARTUP_PREFERENCE.get("value_attr") or "")
    model = models_gen.MODEL_REGISTRY.get(tbl_slug)
    if model is not None and pk_val is not None and val_attr:
        row = db.get(model, pk_val)
        if row is not None:
            raw = str(form_data.get(chk_attr) or "").strip().lower()
            is_true = raw in ("1", "-1", "true", "on")
            true_v = STARTUP_PREFERENCE.get("true_value", "-1")
            false_v = STARTUP_PREFERENCE.get("false_value", "0")
            setattr(row, val_attr, true_v if is_true else false_v)
            db.commit()
    return chk_attr


@router.post("/forms/{{form_slug}}", response_class=HTMLResponse)
async def form_create_submit(form_slug: str, request: Request, db: DbSession, user: EditorUser, _csrf: CsrfGuard) -> Response:
    fmeta = FORM_META.get(form_slug)
    if not fmeta:
        raise HTTPException(status_code=404, detail=f"Unknown form: {{form_slug}}")
    tslug = fmeta.get("resolved_table_slug")
    if not tslug or tslug not in TABLE_META:
        raise HTTPException(status_code=400, detail="Unbound form cannot persist records.")
    form_data = dict(await request.form())
    _consumed_pref = _save_startup_pref(db, form_slug, form_data)
    action_flag = str(form_data.get("_action") or "")
    _skip_keys = {{"version", "csrf_token", "_action"}}
    if _consumed_pref:
        _skip_keys.add(_consumed_pref)
    cleaned = {{
        k: v
        for k, v in form_data.items()
        if str(v).strip() != "" and k not in _skip_keys
    }}
    try:
        obj = crud_service_gen.create_record(
            db, tslug, cleaned, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        field_errs = {{str(e["loc"][0]): str(e["msg"]) for e in exc.errors() if e.get("loc")}}
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            errors=field_errs,
            banner=("error", "Validation Error", "Please correct the highlighted fields."),
            status_code=422,
        )
    out_schema = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
    rec = {{}} if action_flag == "save_and_new" else out_schema.model_validate(obj).model_dump(mode="json")
    msg = "Record created. Ready for next entry." if action_flag == "save_and_new" else "Record created successfully."
    resp = _render_form_response(
        request, form_slug, user, db=db, record=rec, banner=("success", "Saved", msg)
    )
    resp.headers["HX-Trigger"] = '{{"toast": "Saved"}}'
    return resp


@router.post("/forms/{{form_slug}}/{{pk_value}}", response_class=HTMLResponse)
async def form_update_submit(
    form_slug: str, pk_value: str, request: Request, db: DbSession, user: EditorUser, _csrf: CsrfGuard
) -> Response:
    fmeta = FORM_META.get(form_slug)
    if not fmeta:
        raise HTTPException(status_code=404, detail=f"Unknown form: {{form_slug}}")
    tslug = fmeta.get("resolved_table_slug")
    if not tslug or tslug not in TABLE_META:
        raise HTTPException(status_code=400, detail="Unbound form cannot persist records.")
    form_data = dict(await request.form())
    _consumed_pref = _save_startup_pref(db, form_slug, form_data)
    action_flag = str(form_data.get("_action") or "")
    _skip_keys = {{"csrf_token", "_action"}}
    if _consumed_pref:
        _skip_keys.add(_consumed_pref)
    req_missing = {{
        c["attr_name"]: f"{{c['label']}} is required."
        for c in TABLE_META[tslug]["columns"]
        if (
            not c["nullable"]
            and not c["is_pk"]
            and not c["is_identity"]
            and not c["boolean_neg1_to_1"]
            and c["attr_name"] in form_data
            and str(form_data[c["attr_name"]]).strip() == ""
        )
    }}
    if req_missing:
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            errors=req_missing,
            banner=("error", "Validation Error", "Please correct the highlighted fields."),
            status_code=422,
        )
    cleaned: dict[str, Any] = {{
        k: v
        for k, v in form_data.items()
        if str(v).strip() != "" and k not in _skip_keys
    }}
    typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
    try:
        obj = crud_service_gen.update_record(
            db, tslug, typed_pk, cleaned, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        field_errs = {{str(e["loc"][0]): str(e["msg"]) for e in exc.errors() if e.get("loc")}}
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            errors=field_errs,
            banner=("error", "Validation Error", "Please correct the highlighted fields."),
            status_code=422,
        )
    except crud_service_gen.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except crud_service_gen.ConflictError as exc:
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            banner=("conflict", "Concurrency Conflict (HTTP 409)", str(exc)),
            status_code=409,
        )
    out_schema = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
    rec = {{}} if action_flag == "save_and_new" else out_schema.model_validate(obj).model_dump(mode="json")
    msg = "Changes saved. Ready for next entry." if action_flag == "save_and_new" else "Changes saved."
    resp = _render_form_response(
        request, form_slug, user, db=db, record=rec, banner=("success", "Updated", msg)
    )
    resp.headers["HX-Trigger"] = '{{"toast": "Updated"}}'
    return resp


@router.post("/forms/{{form_slug}}/{{pk_value}}/delete", response_class=HTMLResponse)
async def form_delete_submit(
    form_slug: str, pk_value: str, request: Request, db: DbSession, user: EditorUser, _csrf: CsrfGuard
) -> Response:
    fmeta = FORM_META.get(form_slug)
    if not fmeta:
        raise HTTPException(status_code=404, detail=f"Unknown form: {{form_slug}}")
    tslug = fmeta.get("resolved_table_slug")
    if not tslug or tslug not in TABLE_META:
        raise HTTPException(status_code=400, detail="Unbound form cannot delete records.")
    form_data = dict(await request.form())
    typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
    raw_ver = str(form_data.get("version") or "").strip()
    if raw_ver.lstrip("-").isdigit():
        expected_version = int(raw_ver)
    else:
        from sqlalchemy import select as sa_select

        model = models_gen.MODEL_REGISTRY[tslug]
        pk_attr = TABLE_META[tslug]["pk_attr"]
        existing = db.execute(sa_select(model).where(getattr(model, pk_attr) == typed_pk)).scalar_one_or_none()
        if existing is None:
            raise HTTPException(status_code=404, detail=f"Record {{pk_value}} not found")
        expected_version = int(getattr(existing, "version", 1))
    try:
        crud_service_gen.delete_record(
            db,
            tslug,
            typed_pk,
            expected_version=expected_version,
            actor=user.username,
            request_id=request.headers.get("X-Request-ID"),
        )
    except crud_service_gen.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except crud_service_gen.ConflictError as exc:
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            banner=("conflict", "Concurrency Conflict (HTTP 409)", str(exc)),
            status_code=409,
        )
    resp = _render_form_response(
        request, form_slug, user, db=db, record={{}}, banner=("success", "Deleted", "Record deleted.")
    )
    resp.headers["HX-Trigger"] = '{{"toast": "Record deleted"}}'
    return resp


@router.get("/queries/{{query_slug}}", response_class=HTMLResponse)
def query_view(query_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    qmeta = queries_gen.SAVED_QUERY_META.get(query_slug)
    if not qmeta:
        raise HTTPException(status_code=404, detail=f"Unknown query: {{query_slug}}")
    if hasattr(queries, "execute_saved_query_ext"):
        query_params = dict(request.query_params)
        try:
            cols, rows, review_note = queries.execute_saved_query_ext(db, query_slug, params=query_params)
        except TypeError:
            cols, rows, review_note = queries.execute_saved_query_ext(db, query_slug)
    else:
        cols, rows, review_note = queries_gen.execute_saved_query(db, query_slug)
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    ctx = {{
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{{MOUNT_PREFIX}}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "design_inspector_caps": _get_design_inspector_caps(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": query_slug,
        "query_meta": qmeta,
        "columns": cols,
        "rows": rows,
        "review_note": review_note,
        "is_htmx_partial": is_htmx,
    }}
    return templates.TemplateResponse(request, f"{slug}/queries/{{query_slug}}.html", ctx)


@router.get("/reports/{{report_slug}}", response_class=HTMLResponse)
def report_view(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    if report_slug not in report_service_gen.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {{report_slug}}")
    qparams = dict(request.query_params) or None
    rctx = report_service_gen.build_report_context(db, report_slug, query_params=qparams)
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    ctx = {{
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{{MOUNT_PREFIX}}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "design_inspector_caps": _get_design_inspector_caps(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": report_slug,
        "report": rctx,
        "is_htmx_partial": is_htmx,
    }}
    return templates.TemplateResponse(request, f"{slug}/reports/{{report_slug}}.html", ctx)


@router.get("/reports/{{report_slug}}/print", response_class=HTMLResponse)
def report_print_view(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    if report_slug not in report_service_gen.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {{report_slug}}")
    qparams = dict(request.query_params) or None
    rctx = report_service_gen.build_report_context(db, report_slug, query_params=qparams)
    return templates.TemplateResponse(
        request,
        f"{slug}/reports_print/{{report_slug}}.html",
        {{"request": request, "report": rctx, "app_title": APP_TITLE}},
    )


@router.get("/reports/{{report_slug}}/pdf")
def report_download_pdf(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    _ = user
    if report_slug not in report_service_gen.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {{report_slug}}")
    qparams = dict(request.query_params) or None
    pdf_bytes = report_service_gen.render_report_pdf_bytes(
        db, report_slug, app_title=APP_TITLE, query_params=qparams
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={{"Content-Disposition": f'inline; filename="{{report_slug}}.pdf"'}},
    )


@router.get("/reports/{{report_slug}}/export.xlsx")
def report_export_excel(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    if report_slug not in report_service_gen.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {{report_slug}}")
    qparams = dict(request.query_params) or None
    rctx = report_service_gen.build_report_context(db, report_slug, query_params=qparams)
    xlsx_bytes = report_service_gen.export_report_xlsx(rctx)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={{"Content-Disposition": f'attachment; filename="{{report_slug}}.xlsx"'}},
    )


@router.get("/macros/{{macro_slug}}", response_class=HTMLResponse)
def macro_view(macro_slug: str, request: Request, user: EditorUser) -> Response:
    mmeta = MACRO_META.get(macro_slug)
    if not mmeta:
        raise HTTPException(status_code=404, detail=f"Unknown macro: {{macro_slug}}")
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    ctx = {{
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{{MOUNT_PREFIX}}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "design_inspector_caps": _get_design_inspector_caps(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": macro_slug,
        "macro_meta": mmeta,
        "is_htmx_partial": is_htmx,
    }}
    return templates.TemplateResponse(request, f"{slug}/macros/{{macro_slug}}.html", ctx)
'''
    )


def _build_tabulator_columns(tbl: dict[str, Any], *, editable: bool = True) -> list[dict[str, Any]]:
    ordered_cols = sorted(
        tbl["columns"],
        key=lambda c: (
            0 if (c.get("column_order") or 0) > 0 else 1,
            c.get("column_order") or 0,
            c.get("ordinal_position", 0),
        ),
    )
    tabulator_cols: list[dict[str, Any]] = []
    for col in ordered_cols:
        label = str(col["label"])
        min_w = int(col.get("min_width_px") or max(85, len(label.strip()) * 8 + 42))
        col_w = int(col.get("width_px") or min_w)
        cdef: dict[str, Any] = {
            "title": label,
            "field": col["attr_name"],
            "width": col_w,
            "minWidth": min_w,
            "headerFilter": "input",
            "headerTooltip": True,
        }
        if col.get("column_hidden"):
            cdef["visible"] = False
        if col["py_type"] in ("Decimal", "float", "int") and not col["boolean_neg1_to_1"]:
            cdef["hozAlign"] = "right"
            cdef["cssClass"] = "mig-num"
        if col["boolean_neg1_to_1"]:
            cdef["formatter"] = "tickCross"
            cdef["hozAlign"] = "center"
            cdef["headerHozAlign"] = "center"
        elif col["py_type"] == "Decimal" and str(col.get("access_type") or "").lower() == "currency":
            cdef["formatter"] = "money"
            cdef["formatterParams"] = {"decimal": ".", "thousand": ",", "symbol": "$", "precision": 2}
            cdef["minWidth"] = max(min_w, 130)
            cdef["width"] = max(col_w, 138)
        elif col["py_type"] in ("date", "datetime"):
            cdef["formatter"] = "migDate"
        elif col.get("is_free_text"):
            cdef["formatter"] = "migRichText"
        if editable and not col["is_pk"] and not col["is_identity"] and not tbl["readonly"]:
            if col["boolean_neg1_to_1"]:
                cdef["editor"] = "tickCross"
            elif col["py_type"] in ("date", "datetime"):
                cdef["editor"] = "date"
            elif col["py_type"] == "str" and col.get("value_list"):
                cdef["editor"] = "list"
                cdef["editorParams"] = {
                    "values": list(col["value_list"]),
                    "clearable": bool(col.get("nullable", True)),
                }
            elif col["py_type"] in ("Decimal", "float") and not col["boolean_neg1_to_1"]:
                cdef["editor"] = "number"
                cdef["editorParams"] = {"step": "any"}
            elif col["py_type"] == "int" and not col["boolean_neg1_to_1"]:
                cdef["editor"] = "number"
                cdef["editorParams"] = {"step": 1}
            else:
                cdef["editor"] = "input"
        tabulator_cols.append(cdef)
    return tabulator_cols


def _build_modal_field_defs(tbl: dict[str, Any]) -> list[dict[str, Any]]:
    """Build ordered type-aware field descriptors for table `+ New Record` modal inputs (FIND-034)."""
    ordered_cols = sorted(
        tbl["columns"],
        key=lambda c: (
            0 if (c.get("column_order") or 0) > 0 else 1,
            c.get("column_order") or 0,
            c.get("ordinal_position", 0),
        ),
    )
    defs: list[dict[str, Any]] = []
    for col in ordered_cols:
        if col["is_pk"] or col["is_identity"]:
            continue
        defs.append(
            {
                "field": col["attr_name"],
                "title": str(col["label"]),
                "py_type": col["py_type"],
                "nullable": bool(col.get("nullable", True)),
                "boolean_neg1_to_1": bool(col.get("boolean_neg1_to_1", False)),
                "value_list": list(col.get("value_list") or []) if col["py_type"] == "str" else [],
                "default_value": _parse_access_default_literal(
                    col.get("default_value"), col["py_type"], bool(col.get("boolean_neg1_to_1", False))
                ),
            }
        )
    return defs


def generate_table_template(ir: dict[str, Any], tbl: dict[str, Any]) -> str:
    prefix = ir["app"]["mount_prefix"]
    tslug = tbl["slug"]
    pk_attr = tbl["pk_columns"][0].lower()
    tabulator_cols = _build_tabulator_columns(tbl, editable=True)
    modal_fields = _build_modal_field_defs(tbl)

    cols_json = json.dumps(tabulator_cols, indent=2)
    modal_fields_json = json.dumps(modal_fields, indent=2)

    return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ table_meta.title }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
<span class="mig-page-title" hidden>{{{{ table_meta.title }}}}</span>
<div class="mig-acc-form-frame is-full-width mig-grid-access-nav">
  <div id="grid-{tslug}" class="tabulator"></div>
  {{{{ record_navigation_bar(
    mode="grid",
    caption="Record",
    nav_id="nav-table-{tslug}",
    can_add=can_edit,
    new_onclick="openCreateModal_{tslug}()",
    grid_selector="#grid-{tslug}",
    api_url="{prefix}/api/tables/{tslug}",
  ) }}}}
</div>

<script>
(function () {{
  const apiUrl = "{prefix}/api/tables/{tslug}";
  const pkField = "{pk_attr}";
  const csrfToken = "{{{{ csrf_token | default('') }}}}";
  const columns = {cols_json};
  const modalFields = {modal_fields_json};
  columns.forEach(function (c) {{
    if (c.editor === "date" && window.MigShell && window.MigShell.dateEditor) {{
      c.editor = window.MigShell.dateEditor;
    }}
  }});

  let grid = null;
  const gridOpts = {{
    ajaxURL: apiUrl,
    ajaxResponse: function (_url, _params, resp) {{
      if (grid && grid._migRecordNavUpdateMeta) grid._migRecordNavUpdateMeta(resp);
      return resp;
    }},
    layout: "fitDataFill",
    resizableColumns: true,
    headerTooltip: true,
    height: "calc(100vh - 235px)",
    pagination: true,
    paginationMode: "remote",
    paginationSize: 100,
    filterMode: "remote",
    sortMode: "remote",
    headerFilterLiveFilterDelay: 250,
    placeholder: "No matching records found.",
    columns: columns,
  }};
  grid = (window.MigShell && window.MigShell.mountTabulator)
    ? window.MigShell.mountTabulator("#grid-{tslug}", gridOpts)
    : new Tabulator("#grid-{tslug}", gridOpts);
  grid._migEditableFields = modalFields;
  grid._migPkField = pkField;
  grid._migReadOnly = {str(bool(tbl["readonly"])).lower()};

  if (window.MigShell && window.MigShell.attachGridRecordNav) {{
    window.MigShell.attachGridRecordNav(grid, "#nav-table-{tslug}", {{apiUrl: apiUrl, pageSize: 100}});
  }}

  grid.on("cellEdited", async function (cell) {{
    const row = cell.getRow().getData();
    const field = cell.getField();
    const rawVal = cell.getValue();
    const sendVal = rawVal === "" ? null : rawVal;
    const res = await fetch(apiUrl + "/" + encodeURIComponent(row[pkField]), {{
      method: "PATCH",
      headers: {{"Content-Type": "application/json", "X-CSRF-Token": csrfToken}},
      body: JSON.stringify({{[field]: sendVal, version: row.version}}),
    }});
    if (res.ok) {{
      const updated = await res.json();
      cell.getRow().update(updated);
      if (window.MigShell) window.MigShell.showToast({{message: "Saved", level: "success"}});
    }} else if (res.status === 409) {{
      if (window.MigShell) window.MigShell.showToast({{message: "Conflict: record modified by another user. Reloading...", level: "warning"}});
      grid.replaceData();
    }} else {{
      cell.restoreOldValue();
      if (window.MigShell) window.MigShell.showToast({{message: "Validation failed (" + res.status + ")", level: "error"}});
    }}
  }});

  window.openCreateModal_{tslug} = function () {{
    const modal = document.getElementById("modal-container");
    if (!modal) return;
    const fieldsHtml = (window.MigShell && window.MigShell.renderCreateModalFields)
      ? window.MigShell.renderCreateModalFields(modalFields)
      : modalFields.map(function (f) {{
          const t = (f.py_type === "date" || f.py_type === "datetime") ? "date" : "text";
          return '<div class="mig-field"><label>' + f.title + '</label><input type="' + t + '" name="' + f.field + '"></div>';
        }}).join("");
    modal.innerHTML =
      '<div class="mig-modal-backdrop" onclick="if(event.target===this)this.parentElement.innerHTML=\\'\\'">' +
      '<div class="mig-modal-card"><h2 class="mig-page-title" style="margin-bottom:0.75rem;">New ' + {json.dumps(tbl["legacy_name"])} + '</h2>' +
      '<form id="create-form-{tslug}" class="mig-form-grid">' + fieldsHtml +
      '<div class="mig-field-full mig-form-footer">' +
      '<button type="button" class="mig-btn mig-btn-secondary" onclick="document.getElementById(\\'modal-container\\').innerHTML=\\'\\'">Cancel</button>' +
      '<button type="submit" class="mig-btn mig-btn-primary">Save</button>' +
      '</div></form></div></div>';
    const form = document.getElementById("create-form-{tslug}");
    form.addEventListener("submit", async function (ev) {{
      ev.preventDefault();
      const payload = {{}};
      new FormData(form).forEach(function (v, k) {{ if (String(v).trim() !== "") payload[k] = v; }});
      const res = await fetch(apiUrl, {{
        method: "POST",
        headers: {{"Content-Type": "application/json", "X-CSRF-Token": csrfToken}},
        body: JSON.stringify(payload),
      }});
      if (res.ok) {{
        modal.innerHTML = "";
        grid.replaceData();
        if (window.MigShell) window.MigShell.showToast({{message: "Record created", level: "success"}});
      }} else {{
        if (window.MigShell) window.MigShell.showToast({{message: "Save failed (" + res.status + ")", level: "error"}});
      }}
    }});
  }};
}})();
</script>
{{% endblock %}}
"""


def generate_phase1_tests(ir: dict[str, Any]) -> str:
    app_info = ir["app"]
    slug = app_info["slug"]
    domain = app_info["domain"]
    prefix = app_info["mount_prefix"]

    # Build deterministic sample payloads per table
    sample_tables = []
    for tbl in ir["tables"]:
        sample_create: dict[str, Any] = {}
        free_text_probes: list[tuple[str, str]] = []
        for col in tbl["columns"]:
            if col["is_identity"]:
                continue
            attr = col["attr_name"]
            if col["boolean_neg1_to_1"]:
                sample_create[attr] = 1
            elif col["py_type"] == "int":
                sample_create[attr] = 1
            elif col["py_type"] == "Decimal":
                sample_create[attr] = "123.45"
            elif col["py_type"] == "float":
                sample_create[attr] = 12.5
            elif col["py_type"] == "datetime":
                sample_create[attr] = "2026-01-15T10:30:00"
            else:
                val = f"AlphaBeta_{attr[:10]}"
                if col["max_length"] and len(val) > col["max_length"]:
                    val = val[: col["max_length"]]
                # Append trailing space for rtrim_columns to verify RTRIM normalization
                sample_create[attr] = val + ("   " if col["target_col"] in set(tbl["rtrim_columns"]) else "")
                if col["is_free_text"] and len(val) >= 6:
                    free_text_probes.append((attr, val))
        pk_attr_name = tbl["pk_columns"][0].lower()
        single_unique_cols = {
            idx["columns"][0].lower()
            for idx in tbl.get("indexes", [])
            if idx.get("unique") and len(idx.get("columns", [])) == 1
        }
        non_pk_free_text_probes = [(attr, val) for attr, val in free_text_probes if attr != pk_attr_name]
        patch_probe_attr = non_pk_free_text_probes[0][0] if non_pk_free_text_probes else None
        non_unique_probe = next(
            (attr for attr, _ in non_pk_free_text_probes if attr not in single_unique_cols),
            None,
        )
        sample_create_2: dict[str, Any] = {}
        for col in tbl["columns"]:
            attr = col["attr_name"]
            if attr not in sample_create:
                continue
            v = sample_create[attr]
            if col["py_type"] == "int" and not col["boolean_neg1_to_1"] and isinstance(v, int):
                sample_create_2[attr] = v + 1
            elif isinstance(v, str) and col["py_type"] not in ("Decimal", "datetime"):
                trimmed = v.rstrip()
                max_len = col["max_length"] or 0
                if max_len and max_len <= 2:
                    alt = ("B" + trimmed[1:]) if not trimmed.startswith("B") else ("C" + trimmed[1:])
                    alt = alt[:max_len]
                elif max_len and len(trimmed) + 2 > max_len:
                    alt = f"{trimmed[: max(1, max_len - 2)]}_2"
                else:
                    alt = f"{trimmed}_2"
                sample_create_2[attr] = alt + ("   " if col["target_col"] in set(tbl["rtrim_columns"]) else "")
            else:
                sample_create_2[attr] = v
        sample_tables.append(
            {
                "slug": tbl["slug"],
                "pk_attr": pk_attr_name,
                "readonly": tbl["readonly"],
                "sample_create": sample_create,
                "sample_create_2": sample_create_2,
                "free_text_probes": free_text_probes,
                "patch_probe_attr": patch_probe_attr,
                "bulk_probe_attr": non_unique_probe,
                "date_attrs": [c["attr_name"] for c in tbl["columns"] if c["py_type"] == "datetime" and not c["is_identity"]],
                "numeric_attrs": [
                    c["attr_name"]
                    for c in tbl["columns"]
                    if c["py_type"] in ("Decimal", "float", "int") and not c["is_pk"] and not c["is_identity"] and not c["boolean_neg1_to_1"]
                ],
                "rtrim_attrs": [c["attr_name"] for c in tbl["columns"] if c["target_col"] in set(tbl["rtrim_columns"])],
            }
        )

    return (
        GEN_HEADER
        + f'''"""Automated Phase 1 Contract Tests verifying SPEC-01, SPEC-04, SPEC-07, FIND-018, and FIND-019."""

from __future__ import annotations

import os
from collections.abc import Generator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.{domain}.{slug} import (
    models_gen,
    router_gen,
)

MOUNT_PREFIX = "{prefix}"
TABLE_FIXTURES: list[dict[str, Any]] = {pprint.pformat(sample_tables, width=100, sort_dicts=False)}


@pytest.fixture()
def client_and_session() -> Generator[tuple[TestClient, sessionmaker], None, None]:
    os.environ["APP_ENV"] = "test"
    os.environ["AUTH_MODE"] = "dev_bypass"

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={{"check_same_thread": False}},
        poolclass=StaticPool,
        execution_options={{"schema_translate_map": {{models_gen.SCHEMA_NAME: None}}}},
    )
    models_gen.Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    app = FastAPI()
    app.include_router(router_gen.router)

    def _override_db() -> Generator[Session, None, None]:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[router_gen.get_db] = _override_db
    yield TestClient(app), SessionLocal


@pytest.mark.parametrize("tbl", TABLE_FIXTURES, ids=[t["slug"] for t in TABLE_FIXTURES])
def test_table_ui_style_and_find018_guardrails(client_and_session, tbl) -> None:
    client, _ = client_and_session
    resp = client.get(f"{{MOUNT_PREFIX}}/tables/{{tbl['slug']}}")
    assert resp.status_code == 200
    html = resp.text
    # SPEC-07, FIND-018 & high-fidelity column-width checks (no fitColumns squeezing)
    assert 'data-theme="light"' in html
    assert "factory-theme.css" in html
    assert "factory-shell.js" in html
    assert "tabulator_simple" in html
    assert 'layout: "fitDataFill"' in html
    assert 'layout: "fitColumns"' not in html
    assert '"minWidth":' in html
    assert 'type="search"' not in html
    # FIND-033 / FIND-034 / FIND-035 / FIND-037 / FIND-039 / FIND-040 guardrails
    tslug = tbl["slug"]
    assert "Export Excel" not in html
    assert "+ New Record" not in html
    assert "mig-page-header" not in html
    assert "paginationSizeSelector" not in html
    assert "data-mig-record-nav-bar" in html
    assert "data-mig-ribbon" in html
    assert 'data-ribbon-tab="home"' in html
    assert 'data-ribbon-tab="database_tools"' in html
    assert "data-mig-zoom-select" in html
    assert "openZoomBox()" not in html
    assert "data-mig-totals-btn" not in html
    qat_start = html.index('class="mig-qat"')
    qat_end = html.index("</div>", qat_start)
    qat_html = html[qat_start:qat_end]
    assert "data-mig-zoom-select" in qat_html
    assert "/relationships" not in qat_html
    assert "MigShell.renderCreateModalFields(modalFields)" in html
    assert f'id="grid-{{tslug}}" class="tabulator"' in html
    assert "data-mig-doc-workspace" in html
    assert "data-mig-doc-tab-trigger" in html
    if {bool(app_info.get("document_tabs", True))!r}:
        assert "data-mig-doc-tabbar" in html

    # Prevent stray vertical scrollbar in .mig-doc-tabs-list & FIND-041 UI shell contract guards
    import ui_shell as _ui_shell  # type: ignore[import-not-found]
    _theme_css = (_ui_shell.STATIC_DIR / "factory-theme.css").read_text(encoding="utf-8")
    _tabs_css_start = _theme_css.index(".mig-doc-tabs-list {{")
    _tabs_css_block = _theme_css[_tabs_css_start : _theme_css.index("}}", _tabs_css_start)]
    assert "overflow-y: hidden;" in _tabs_css_block
    _canvas_inp_start = _theme_css.index(".mig-canvas-input {{")
    _canvas_inp_block = _theme_css[_canvas_inp_start : _theme_css.index("}}", _canvas_inp_start)]
    assert "width: 100% !important;" not in _canvas_inp_block
    assert "height: 100% !important;" not in _canvas_inp_block
    assert "select {{" in _theme_css and "background-image: none !important;" in _theme_css
    _shell_js = (_ui_shell.STATIC_DIR / "factory-shell.js").read_text(encoding="utf-8")
    assert "ensureTabulatorCustomFilters" in _shell_js
    assert "not_like:" in _shell_js and "is_null:" in _shell_js and "not_null:" in _shell_js and "in_list:" in _shell_js
    assert "openBulkUpdateModal" in _shell_js and "rowSelection" in _shell_js
    assert "openColumnContextMenu" in _shell_js and "openColumnFilterChecklist" in _shell_js and "openColumnPasteModal" in _shell_js
    assert "_reorderFrozenColumnsLeft" in _shell_js and "ev.stopPropagation();" in _shell_js
    assert '"Find / Replace in " : "Find in "' in _shell_js
    assert "openBulkUpdateModal()" in html
    assert "ribbonHideShowFields(this)" in html and "ribbonToggleFreezeField()" in html
    assert "More &#9662;" not in html
    assert "data-nav-sel-wrap" in html
    _rel_tpl = (_ui_shell.TEMPLATES_DIR / "ui_shell" / "relationships.html").read_text(encoding="utf-8")
    assert "ondblclick=" not in _rel_tpl and "data-rel-open-url=" in _rel_tpl
    _macros_tpl = (_ui_shell.TEMPLATES_DIR / "ui_shell" / "macros.html").read_text(encoding="utf-8")
    assert "jumpFormRecord({{{{" not in _macros_tpl and "searchFormRecords({{{{" not in _macros_tpl

    # FIND-040: Read-only visual Relationships endpoint
    rel_resp = client.get(f"{{MOUNT_PREFIX}}/relationships")
    assert rel_resp.status_code == 200
    assert "data-mig-relationships-canvas" in rel_resp.text

    # HTMX partial swap should NOT re-render full HTML shell or leak page title
    partial = client.get(f"{{MOUNT_PREFIX}}/tables/{{tbl['slug']}}", headers={{"HX-Request": "true"}})
    assert partial.status_code == 200
    assert "<!DOCTYPE html>" not in partial.text
    assert "— " not in partial.text.splitlines()[0] if partial.text.splitlines() else True


@pytest.mark.parametrize("tbl", TABLE_FIXTURES, ids=[t["slug"] for t in TABLE_FIXTURES])
def test_table_crud_optimistic_lock_audit_excel_and_find019_filters(client_and_session, tbl) -> None:
    if tbl["readonly"]:
        pytest.skip("Read-only table")
    client, SessionLocal = client_and_session
    slug = tbl["slug"]
    pk_attr = tbl["pk_attr"]

    # 1. Create record & verify RTRIM + AUDIT_FIELD_LOG
    create_resp = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}", json=tbl["sample_create"])
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    pk_val = created[pk_attr]
    assert created["version"] == 1
    for ra in tbl["rtrim_attrs"]:
        if isinstance(created.get(ra), str):
            assert created[ra] == created[ra].rstrip()

    # 2. FIND-019: Prefix & inner substring case-insensitive headerFilter across EVERY free-text column
    for attr, full_val in tbl["free_text_probes"]:
        prefix_probe = full_val[:4].lower()
        sub_probe = full_val[2:6].upper()
        for probe in (prefix_probe, sub_probe):
            fresp = client.get(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
                params={{"filter[0][field]": attr, "filter[0][value]": probe}},
            )
            assert fresp.status_code == 200
            payload = fresp.json()
            assert payload["last_row"] >= 1, f"FIND-019 failure on {{slug}}.{{attr}} with probe {{probe!r}}"

    # 3. Update (version 1 -> 2) & verify HTTP 409 Conflict on stale version
    patch_body: dict[str, Any] = {{"version": 1}}
    patch_attr = tbl.get("patch_probe_attr")
    if patch_attr:
        patch_body[patch_attr] = "UpdatedVal"
    elif tbl.get("numeric_attrs"):
        patch_body[tbl["numeric_attrs"][0]] = 2
    upd_resp = client.patch(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/{{pk_val}}", json=patch_body)
    assert upd_resp.status_code == 200, upd_resp.text
    assert upd_resp.json()["version"] == 2
    expected_ver = 2

    stale_resp = client.patch(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/{{pk_val}}", json=patch_body)
    assert stale_resp.status_code == 409

    # 3b. FIND-040 / FIND-041: Extended filter operators (!=, not_like, is_null, not_null) & Replace Preview/Commit
    if patch_attr:
        r_field = patch_attr
        neq_resp = client.get(
            f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
            params={{"filter[0][field]": r_field, "filter[0][type]": "!=", "filter[0][value]": "UpdatedVal"}},
        )
        assert neq_resp.status_code == 200
        assert neq_resp.json()["last_row"] == 0

        nlike_resp = client.get(
            f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
            params={{"filter[0][field]": r_field, "filter[0][type]": "not_like", "filter[0][value]": "Updated"}},
        )
        assert nlike_resp.status_code == 200
        assert nlike_resp.json()["last_row"] == 0

        nn_resp = client.get(
            f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
            params={{"filter[0][field]": r_field, "filter[0][type]": "not_null", "filter[0][value]": "1"}},
        )
        assert nn_resp.status_code == 200
        assert nn_resp.json()["last_row"] >= 1

        null_resp = client.get(
            f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
            params={{"filter[0][field]": r_field, "filter[0][type]": "is_null", "filter[0][value]": "1"}},
        )
        assert null_resp.status_code == 200
        assert null_resp.json()["last_row"] == 0

        rp_body = {{"field": r_field, "find_text": "UpdatedVal", "replace_text": "ReplacedVal", "match_mode": "whole"}}
        prev_resp = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/replace-preview", json=rp_body)
        assert prev_resp.status_code == 200, prev_resp.text
        assert prev_resp.json()["match_count"] == 1

        comm_resp = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/replace-commit", json=rp_body)
        assert comm_resp.status_code == 200, comm_resp.text
        assert comm_resp.json()["updated_count"] == 1
        expected_ver = 3

    # 4. Export Excel (.xlsx)
    xlsx_resp = client.get(f"{{MOUNT_PREFIX}}/tables/{{slug}}/export.xlsx")
    assert xlsx_resp.status_code == 200
    assert "spreadsheetml" in xlsx_resp.headers["content-type"]
    assert xlsx_resp.content[:2] == b"PK"

    # 5. Delete & verify AUDIT_FIELD_LOG captured CREATE, UPDATE, DELETE
    del_resp = client.delete(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/{{pk_val}}", params={{"version": expected_ver}})
    assert del_resp.status_code == 200

    # 5b. FIND-042: Governed Bulk Update & Bulk Delete (with HTTP 409 stale-version check)
    b1 = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}", json=tbl["sample_create"])
    b2 = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}", json=tbl["sample_create_2"])
    if b1.status_code == 201 and b2.status_code == 201:
        r1, r2 = b1.json(), b2.json()
        bf = tbl.get("bulk_probe_attr")
        if bf:
            bu = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-update",
                json={{
                    "items": [{{"id": r1[pk_attr], "version": r1["version"]}}, {{"id": r2[pk_attr], "version": r2["version"]}}],
                    "patch": {{bf: "BulkUpdatedVal"}},
                }},
            )
            assert bu.status_code == 200, bu.text
            assert bu.json()["updated"] == 2
            # FIND-043: Distinct values & in_list filter & governed bulk-paste
            dist_resp = client.get(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/distinct/{{bf}}")
            assert dist_resp.status_code == 200, dist_resp.text
            assert "BulkUpdatedVal" in dist_resp.json()["values"]
            in_resp = client.get(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
                params={{"filter[0][field]": bf, "filter[0][type]": "in_list", "filter[0][value]": '["BulkUpdatedVal"]'}},
            )
            assert in_resp.status_code == 200
            assert in_resp.json()["last_row"] == 2
            bp = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-paste",
                json={{
                    "field": bf,
                    "items": [
                        {{"id": r1[pk_attr], "version": 2, "value": "PastedOne"}},
                        {{"id": r2[pk_attr], "version": 2, "value": "PastedTwo"}},
                    ],
                }},
            )
            assert bp.status_code == 200, bp.text
            assert bp.json()["updated"] == 2
            # FIND-044: Date in_list & exact filter coercion + invalid-type bulk-paste HTTP 422 guard
            for df in tbl.get("date_attrs", [])[:1]:
                d_dist = client.get(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/distinct/{{df}}")
                assert d_dist.status_code == 200, d_dist.text
                d_vals = d_dist.json()["values"]
                assert d_vals
                d_in = client.get(
                    f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
                    params={{"filter[0][field]": df, "filter[0][type]": "in_list", "filter[0][value]": f'["{{d_vals[0]}}"]'}},
                )
                assert d_in.status_code == 200, d_in.text
                assert d_in.json()["last_row"] == 2
                d_eq = client.get(
                    f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
                    params={{"filter[0][field]": df, "filter[0][type]": "=", "filter[0][value]": d_vals[0]}},
                )
                assert d_eq.status_code == 200, d_eq.text
                assert d_eq.json()["last_row"] == 2
            for nf in tbl.get("numeric_attrs", [])[:1]:
                bad_bp = client.post(
                    f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-paste",
                    json={{"field": nf, "items": [{{"id": r1[pk_attr], "version": 3, "value": "not-a-number"}}]}},
                )
                assert bad_bp.status_code == 422, bad_bp.text
            stale_bp = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-paste",
                json={{"field": bf, "items": [{{"id": r1[pk_attr], "version": 1, "value": "StaleShouldFail"}}]}},
            )
            assert stale_bp.status_code == 409, stale_bp.text
            # Stale version must fail closed with HTTP 409
            stale_bd = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-delete",
                json={{"items": [{{"id": r1[pk_attr], "version": 2}}]}},
            )
            assert stale_bd.status_code == 409
            bd = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-delete",
                json={{"items": [{{"id": r1[pk_attr], "version": 3}}, {{"id": r2[pk_attr], "version": 3}}]}},
            )
            assert bd.status_code == 200, bd.text
            assert bd.json()["deleted"] == 2
        else:
            bd = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-delete",
                json={{"items": [{{"id": r1[pk_attr], "version": r1["version"]}}, {{"id": r2[pk_attr], "version": r2["version"]}}]}},
            )
            assert bd.status_code == 200, bd.text
            assert bd.json()["deleted"] == 2

    with SessionLocal() as db:
        actions = [
            row.action
            for row in db.execute(
                select(models_gen.AuditFieldLog).where(models_gen.AuditFieldLog.entity_type == slug)
            ).scalars().all()
        ]
        assert set(actions) >= {{"CREATE", "UPDATE", "DELETE"}}

    # 6. Verify CSRF guard rejects mismatched double-submit cookie vs header
    client.cookies.set("mig_csrf", "valid-token")
    csrf_bad = client.post(
        f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
        json=tbl["sample_create"],
        headers={{"X-CSRF-Token": "wrong-token"}},
    )
    assert csrf_bad.status_code == 403
    client.cookies.clear()
'''
    )


def generate_report_service(ir: dict[str, Any]) -> str:
    app_slug = ir["app"]["slug"]
    app_title = ir["app"].get("display_title") or ir["app"].get("title") or app_slug.replace("_", " ").title()
    reports_meta = {r["slug"]: r for r in ir.get("objects", {}).get("reports", [])}
    return (
        GEN_HEADER
        + f'''"""Deterministic ReportContext (query-backed, lookup-resolved, banded/card, aggregates), WeasyPrint PDF & openpyxl exporter (SPEC-05 / FIND-045)."""

from __future__ import annotations

import html
import io
import math
import re
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from weasyprint import HTML
from weasyprint.urls import FatalURLFetchingError, URLFetcher

from .. import models_gen, queries_gen

REPORT_META: dict[str, dict[str, Any]] = {pprint.pformat(reports_meta, width=100, sort_dicts=False)}
_APP_DIR = Path(__file__).resolve().parents[1]
_PRINT_TEMPLATES_DIR = _APP_DIR / "templates" / "{app_slug}" / "reports_print"


def _resolve_ui_shell_static_dir() -> Path:
    for candidate in (
        Path.cwd() / "ui-shell-ref" / "static",
        _APP_DIR.parents[3] / "ui-shell-ref" / "static",
    ):
        if candidate.is_dir():
            return candidate.resolve()
    import ui_shell as _ui_shell_pkg  # type: ignore[import-not-found]

    return Path(_ui_shell_pkg.STATIC_DIR).resolve()


_UI_SHELL_STATIC_DIR = _resolve_ui_shell_static_dir()
_PRINT_JINJA = Environment(
    loader=FileSystemLoader(str(_PRINT_TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)


@dataclass
class ReportBand:
    group_key: str
    rows: list[dict[str, Any]] = field(default_factory=list)
    subtotals: dict[str, Any] = field(default_factory=dict)
    subtotal_label: str = "Subtotal"


@dataclass
class ReportContext:
    slug: str
    title: str
    generated_at_utc: str
    is_banded: bool
    group_by_label: str | None
    columns: list[dict[str, Any]]
    bands: list[ReportBand]
    grand_totals: dict[str, Any]
    total_rows: int
    layout_mode: str = "tabular"
    page_orientation: str = "portrait"
    page_setup: dict[str, Any] = field(default_factory=dict)
    group_prefix_mode: bool = False
    grand_total_label: str = "Total"
    header_logo_uri: str | None = None
    header_title: str | None = None
    header_subtitle: str | None = None
    show_group_header: bool = True
    chart_svgs: list[str] = field(default_factory=list)


class SecurityError(FatalURLFetchingError):
    """Raised when a WeasyPrint template attempts to fetch a blocked external or unauthorized URI (FIND-021)."""


class SafeStaticURLFetcher(URLFetcher):
    """Strict WeasyPrint 70.x URLFetcher blocking all network URIs and unauthorized filesystem paths."""

    def __init__(self, allowed_roots: Sequence[Path]) -> None:
        super().__init__(fail_on_errors=True)
        self._allowed_roots = tuple(root.resolve() for root in allowed_roots)

    def fetch(self, url: str, headers: dict[str, str] | None = None) -> Any:
        parsed = urlparse(url)
        scheme = (parsed.scheme or "").lower()
        if scheme == "data":
            return super().fetch(url, headers=headers)
        if scheme == "file":
            target = Path(unquote(parsed.path)).resolve()
            if any(target == root or root in target.parents for root in self._allowed_roots):
                return super().fetch(url, headers=headers)
            raise SecurityError(f"Blocked unauthorized local file URI in WeasyPrint: {{url!r}}")
        raise SecurityError(f"Blocked external or disallowed URI scheme ({{scheme!r}}) in WeasyPrint: {{url!r}}")


def _norm_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(key).strip().lower()).strip("_")


def _norm_row(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {{}}
    for k, v in row.items():
        nk = _norm_key(k)
        if nk and nk not in out:
            out[nk] = v
    return out


def _to_decimal(val: Any) -> Decimal | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError):
        return None


def _to_date_val(val: Any) -> date | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def _format_report_value(val: Any, fmt: str | None, decimal_places: int | None = None) -> str:
    if val is None:
        return ""
    if fmt == "currency":
        d = _to_decimal(val)
        if d is not None:
            dp = 2 if decimal_places is None else max(0, int(decimal_places))
            quant = Decimal(1) if dp == 0 else Decimal(f"1.{{'0' * dp}}")
            dq = d.quantize(quant, rounding=ROUND_HALF_EVEN)
            return f"(${{abs(dq):,.{{dp}}f}})" if dq < 0 else f"${{dq:,.{{dp}}f}}"
    if fmt == "percent":
        d = _to_decimal(val)
        if d is not None:
            dp = 1 if decimal_places is None else max(0, int(decimal_places))
            return f"{{d * Decimal(100):.{{dp}}f}}%"
    if decimal_places is not None and not isinstance(val, (bool, date, datetime)):
        d = _to_decimal(val)
        if d is not None:
            dp = max(0, int(decimal_places))
            quant = Decimal(1) if dp == 0 else Decimal(f"1.{{'0' * dp}}")
            dq = d.quantize(quant, rounding=ROUND_HALF_EVEN)
            return f"{{dq:,.{{dp}}f}}"
    if fmt == "date":
        dv = _to_date_val(val)
        if dv is not None:
            return dv.isoformat()
    if isinstance(val, datetime):
        return val.date().isoformat() if (val.hour == 0 and val.minute == 0 and val.second == 0) else val.strftime("%Y-%m-%d %H:%M")
    if isinstance(val, date):
        return val.isoformat()
    return str(val)


def _load_source_rows(
    db: Session,
    *,
    query_slug: str | None,
    table_slug: str | None,
    filter_spec: dict[str, Any] | None = None,
    query_params: dict[str, Any] | None = None,
    limit: int = 5000,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] | None = None
    if query_slug:
        try:
            from .. import queries as _qmod

            if hasattr(_qmod, "execute_saved_query_ext"):
                _, qrows, qnote = _qmod.execute_saved_query_ext(
                    db, query_slug, limit=limit, params=query_params
                )
                if qnote is None:
                    rows = [_norm_row(r) for r in qrows]
        except (ImportError, AttributeError, SQLAlchemyError):
            rows = None
        if rows is None and query_slug in queries_gen.SAVED_QUERY_META:
            _, qrows, qnote = queries_gen.execute_saved_query(db, query_slug, limit=limit)
            if qnote is None:
                rows = [_norm_row(r) for r in qrows]

    if rows is None and table_slug and table_slug in models_gen.MODEL_REGISTRY:
        model = models_gen.MODEL_REGISTRY[table_slug]
        objs = list(db.execute(select(model).limit(limit)).scalars().all())
        col_names = [c.name.lower() for c in model.__table__.columns]
        rows = [{{cn: getattr(obj, cn, None) for cn in col_names}} for obj in objs]

    rows = rows or []
    if filter_spec:
        kind = filter_spec.get("kind")
        attr = filter_spec.get("attr")
        today = datetime.now(UTC).date()
        filtered: list[dict[str, Any]] = []
        for r in rows:
            v = r.get(attr) if attr else None
            dv = _to_date_val(v)
            if kind == "null_or_after_today":
                keep = v is None or (dv is not None and (dv >= today if filter_spec.get("inclusive") else dv > today))
            elif kind == "on_or_before_today":
                keep = dv is not None and (dv <= today if filter_spec.get("inclusive") else dv < today)
            elif kind == "is_null":
                keep = v is None or str(v).strip() == ""
            elif kind == "is_not_null":
                keep = v is not None and str(v).strip() != ""
            else:
                keep = True
            if keep:
                filtered.append(r)
        rows = filtered
    return rows


_CHART_PALETTE: tuple[str, ...] = (
    "#4472C4",
    "#ED7D31",
    "#A5A5A5",
    "#FFC000",
    "#5B9BD5",
    "#70AD47",
    "#264478",
    "#9E480E",
    "#636363",
    "#997300",
    "#255E91",
    "#43682B",
)


def _build_report_chart_svg(
    chart_spec: dict[str, Any],
    raw_rows: list[dict[str, Any]],
    col_lkp_maps: dict[str, dict[str, str]],
) -> str | None:
    """Render a zero-dependency print-safe inline SVG chart from Access ModernChart IR (FIND-077)."""
    axis_attr = str(chart_spec.get("axis_attr") or "").strip()
    val_attr = str(chart_spec.get("value_attr") or "").strip()
    if not axis_attr or not val_attr or not raw_rows:
        return None
    lmap = col_lkp_maps.get(axis_attr, {{}})
    totals: dict[str, Decimal] = {{}}
    for r in raw_rows:
        rv = r.get(axis_attr)
        lbl = lmap.get(str(rv), str(rv)) if rv is not None else "(Unspecified)"
        lbl = lbl.strip() or "(Unspecified)"
        dv = _to_decimal(r.get(val_attr))
        if dv is None:
            continue
        totals[lbl] = totals.get(lbl, Decimal(0)) + dv
    items = [(k, v) for k, v in sorted(totals.items(), key=lambda kv: kv[0].lower()) if v > 0]
    if not items:
        return None

    ctype = str(chart_spec.get("chart_type") or "column").lower()
    title = html.escape(str(chart_spec.get("title") or "").strip())
    fmt = chart_spec.get("format")

    if ctype in ("pie", "doughnut"):
        if len(items) > 12:
            top = sorted(items, key=lambda kv: kv[1], reverse=True)
            other_sum = sum((v for _, v in top[11:]), Decimal(0))
            items = sorted(top[:11], key=lambda kv: kv[0].lower()) + [("Other", other_sum)]
        grand = float(sum((v for _, v in items), Decimal(0)))
        if grand <= 0:
            return None
        cols_per_row = min(4, max(1, len(items)))
        legend_rows = (len(items) + cols_per_row - 1) // cols_per_row
        title_y = 22 if title else 6
        legend_y0 = (title_y + 18) if title else 14
        row_h = 18
        legend_h = legend_rows * row_h
        radius = 88.0
        cx = 320.0
        cy = float(legend_y0 + legend_h + 16) + radius
        svg_h = int(cy + radius + 16)
        parts: list[str] = [
            (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {{svg_h}}" '
                f'role="img" aria-label="{{title or "Report Chart"}}" '
                f'style="width:100%;max-width:640px;height:auto;display:block;margin:0 auto;">'
            )
        ]
        if title:
            parts.append(
                f'<text x="320" y="{{title_y}}" text-anchor="middle" '
                f'font-family="Calibri,system-ui,Arial,sans-serif" font-size="14" '
                f'font-weight="600" fill="#595959">{{title}}</text>'
            )
        col_w = 560.0 / float(cols_per_row)
        for idx, (lbl, _val) in enumerate(items):
            col_c = _CHART_PALETTE[idx % len(_CHART_PALETTE)]
            row_i = idx // cols_per_row
            col_i = idx % cols_per_row
            lx = 48.0 + col_i * col_w
            ly = float(legend_y0 + row_i * row_h)
            short_lbl = html.escape(lbl if len(lbl) <= 20 else lbl[:19] + "…")
            parts.append(
                f'<rect x="{{lx:.1f}}" y="{{ly - 8:.1f}}" width="9" height="9" fill="{{col_c}}"/>'
                f'<text x="{{lx + 14:.1f}}" y="{{ly:.1f}}" font-family="Calibri,system-ui,Arial,sans-serif" '
                f'font-size="10.5" fill="#595959">{{short_lbl}}</text>'
            )
        if len(items) == 1:
            col_c = _CHART_PALETTE[0]
            tip = html.escape(f"{{items[0][0]}}: {{_format_report_value(items[0][1], fmt)}}")
            parts.append(
                f'<circle cx="{{cx:.1f}}" cy="{{cy:.1f}}" r="{{radius:.1f}}" '
                f'fill="{{col_c}}" stroke="#ffffff" stroke-width="1"><title>{{tip}}</title></circle>'
            )
        else:
            angle = -math.pi / 2.0
            for idx, (lbl, val) in enumerate(items):
                col_c = _CHART_PALETTE[idx % len(_CHART_PALETTE)]
                sweep = (float(val) / grand) * 2.0 * math.pi
                end_a = angle + sweep
                x1 = cx + radius * math.cos(angle)
                y1 = cy + radius * math.sin(angle)
                x2 = cx + radius * math.cos(end_a)
                y2 = cy + radius * math.sin(end_a)
                large_arc = 1 if sweep > math.pi else 0
                pct = (float(val) / grand) * 100.0
                tip = html.escape(f"{{lbl}}: {{_format_report_value(val, fmt)}} ({{pct:.1f}}%)")
                parts.append(
                    f'<path d="M {{cx:.2f}} {{cy:.2f}} L {{x1:.2f}} {{y1:.2f}} '
                    f'A {{radius:.2f}} {{radius:.2f}} 0 {{large_arc}} 1 {{x2:.2f}} {{y2:.2f}} Z" '
                    f'fill="{{col_c}}" stroke="#ffffff" stroke-width="1"><title>{{tip}}</title></path>'
                )
                angle = end_a
        if ctype == "doughnut":
            parts.append(f'<circle cx="{{cx:.1f}}" cy="{{cy:.1f}}" r="44" fill="#ffffff"/>')
        parts.append("</svg>")
        return "".join(parts)

    # Bar / Column / Line fallback: clean horizontal bar chart
    top_items = sorted(items, key=lambda kv: kv[1], reverse=True)[:12]
    max_v = float(max(v for _, v in top_items))
    if max_v <= 0:
        return None
    bar_h = 22
    top_pad = 32 if title else 12
    svg_h = top_pad + len(top_items) * bar_h + 12
    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {{svg_h}}" '
            f'role="img" aria-label="{{title or "Report Chart"}}" '
            f'style="width:100%;max-width:640px;height:auto;display:block;margin:0 auto;">'
        )
    ]
    if title:
        parts.append(
            f'<text x="320" y="20" text-anchor="middle" font-family="Calibri,system-ui,Arial,sans-serif" '
            f'font-size="14" font-weight="600" fill="#595959">{{title}}</text>'
        )
    for idx, (lbl, val) in enumerate(top_items):
        y = top_pad + idx * bar_h
        bw = max(2.0, (float(val) / max_v) * 350.0)
        short_lbl = html.escape(lbl if len(lbl) <= 22 else lbl[:21] + "…")
        val_txt = html.escape(_format_report_value(val, fmt))
        col_c = _CHART_PALETTE[idx % len(_CHART_PALETTE)]
        parts.append(
            f'<text x="155" y="{{y + 13}}" text-anchor="end" font-family="Calibri,system-ui,Arial,sans-serif" '
            f'font-size="10.5" fill="#475569">{{short_lbl}}</text>'
            f'<rect x="165" y="{{y + 2}}" width="{{bw:.1f}}" height="14" rx="2" fill="{{col_c}}"/>'
            f'<text x="{{172 + bw:.1f}}" y="{{y + 13}}" font-family="Calibri,system-ui,Arial,sans-serif" '
            f'font-size="10.5" fill="#334155">{{val_txt}}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _resolve_report_subtitle(
    raw_subtitle: str | None,
    query_params: dict[str, Any] | None,
) -> str | None:
    if not raw_subtitle:
        return None
    qp = query_params or {{}}
    sd = str(qp.get("start_date") or qp.get("txtStartDate") or "").strip()
    ed = str(qp.get("end_date") or qp.get("txtEndDate") or "").strip()
    if sd and ed and re.search(r"(?i)between\\s+\\S+\\s+and\\s+\\S+", raw_subtitle):
        return re.sub(r"(?i)between\\s+\\S+\\s+and\\s+\\S+", f"between {{sd}} and {{ed}}", raw_subtitle)
    if re.search(r"(?i)between\\s+\\d+[./-]\\d+[./-]\\d+\\s+and\\s+\\d+[./-]\\d+[./-]\\d+", raw_subtitle):
        return None
    return raw_subtitle


def _eval_aggregate_list(rows: list[dict[str, Any]], aggs: list[dict[str, Any]]) -> tuple[dict[str, str], str]:
    out: dict[str, str] = {{}}
    lbl = "Subtotal"
    for agg in aggs:
        align_attr = agg.get("align_attr")
        if not align_attr:
            continue
        lbl = agg.get("label") or lbl
        kind = agg.get("kind")
        src = agg.get("source_attr")
        fmt = agg.get("format")
        dp = agg.get("decimal_places")
        if kind == "count":
            cnt = len(rows) if not src else sum(1 for r in rows if r.get(src) is not None and str(r.get(src)).strip() != "")
            out[align_attr] = str(cnt)
        else:
            vals = [d for r in rows if src and (d := _to_decimal(r.get(src))) is not None]
            if kind == "sum":
                res = sum(vals, Decimal(0))
                out[align_attr] = _format_report_value(res, fmt, decimal_places=dp)
            elif kind == "avg" and vals:
                res = sum(vals, Decimal(0)) / Decimal(len(vals))
                out[align_attr] = _format_report_value(res, fmt, decimal_places=dp)
            elif kind == "min" and vals:
                out[align_attr] = _format_report_value(min(vals), fmt, decimal_places=dp)
            elif kind == "max" and vals:
                out[align_attr] = _format_report_value(max(vals), fmt, decimal_places=dp)
    return out, lbl


def build_report_context(
    db: Session,
    report_slug: str,
    query_params: dict[str, Any] | None = None,
) -> ReportContext:
    meta = REPORT_META[report_slug]
    cols: list[dict[str, Any]] = list(meta.get("columns", []))
    break_levels: list[dict[str, Any]] = list(meta.get("break_levels", []))

    raw_rows = _load_source_rows(
        db,
        query_slug=meta.get("resolved_query_slug"),
        table_slug=meta.get("resolved_table_slug"),
        filter_spec=meta.get("filter_spec"),
        query_params=query_params,
    )

    # Resolve ComboBox lookups once per source so IDs render as human-readable names
    lkp_cache: dict[tuple[str | None, str | None, str, str], dict[str, str]] = {{}}

    def _get_lkp_map(lkp: dict[str, Any]) -> dict[str, str]:
        key = (lkp.get("source_query_slug"), lkp.get("source_table_slug"), str(lkp["key_attr"]), str(lkp["display_attr"]))
        if key not in lkp_cache:
            lrows = _load_source_rows(db, query_slug=key[0], table_slug=key[1])
            lkp_cache[key] = {{
                str(lr[key[2]]): str(lr[key[3]])
                for lr in lrows
                if lr.get(key[2]) is not None and lr.get(key[3]) is not None
            }}
        return lkp_cache[key]

    col_lkp_maps: dict[str, dict[str, str]] = {{
        c["attr_name"]: _get_lkp_map(c["lookup"]) for c in cols if c.get("lookup")
    }}
    bl_lkp_maps: dict[str, dict[str, str]] = {{
        bl["attr_name"]: _get_lkp_map(bl["lookup"]) for bl in break_levels if bl.get("lookup") and bl.get("attr_name")
    }}

    # Attach resolved lookup labels for sorting & grouping
    for r in raw_rows:
        for attr, lmap in bl_lkp_maps.items():
            rv = r.get(attr)
            if rv is not None:
                r[f"{{attr}}__group_disp"] = lmap.get(str(rv), str(rv))

    # Sort deterministically by break_levels (stable multi-key)
    for bl in reversed(break_levels):
        ba = bl.get("attr_name")
        if ba:
            use_key = f"{{ba}}__group_disp" if ba in bl_lkp_maps else ba
            raw_rows.sort(
                key=lambda r, attr=use_key: (r.get(attr) is None, str(r.get(attr) or "").lower()),  # type: ignore[misc]
                reverse=bool(bl.get("sort_desc")),
            )

    primary_group = next((bl for bl in break_levels if bl.get("group_header") and bl.get("attr_name")), None)
    group_prefix_mode = bool(primary_group and primary_group.get("prefix_upper"))
    grouped: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
    if primary_group:
        gattr = primary_group["attr_name"]
        interval = max(1, int(primary_group.get("group_interval") or 1))
        for r in raw_rows:
            raw_g = r.get(f"{{gattr}}__group_disp") if gattr in bl_lkp_maps else r.get(gattr)
            s_g = "" if raw_g is None else str(raw_g).strip()
            if group_prefix_mode:
                gval = s_g[:interval].upper() if s_g else "#"
            else:
                gval = s_g if s_g else "(Unspecified)"
            grouped.setdefault(gval, []).append(r)
    else:
        grouped["All Records"] = raw_rows

    grp_aggs: list[dict[str, Any]] = list(meta.get("group_aggregates") or [])
    rpt_aggs: list[dict[str, Any]] = list(meta.get("report_aggregates") or [])
    numeric_attrs = [c["attr_name"] for c in cols if c.get("py_type") == "Decimal"]
    running_all: dict[str, Decimal] = {{a: Decimal(0) for a in numeric_attrs}}
    bands: list[ReportBand] = []

    for gkey, grows in grouped.items():
        running_group: dict[str, Decimal] = {{a: Decimal(0) for a in numeric_attrs}}
        prev_vals: dict[str, Any] = {{}}
        enriched_rows: list[dict[str, Any]] = []
        for r in grows:
            er = dict(r)
            disp: dict[str, str] = {{}}
            for a in numeric_attrs:
                d = _to_decimal(r.get(a))
                if d is not None:
                    running_group[a] += d
                    running_all[a] += d
            for c in cols:
                attr = c["attr_name"]
                raw_v = r.get(attr)
                if attr in col_lkp_maps and raw_v is not None:
                    shown_v: Any = col_lkp_maps[attr].get(str(raw_v), str(raw_v))
                else:
                    shown_v = raw_v
                if c.get("running_sum") == "over_group" and attr in running_group:
                    er[f"{{attr}}__running"] = running_group[attr]
                    shown_v = running_group[attr]
                elif c.get("running_sum") == "over_all" and attr in running_all:
                    er[f"{{attr}}__running"] = running_all[attr]
                    shown_v = running_all[attr]
                show_flag = True
                if c.get("hide_duplicates"):
                    show_flag = raw_v != prev_vals.get(attr)
                    prev_vals[attr] = raw_v
                er[f"{{attr}}__show"] = show_flag
                disp[attr] = _format_report_value(shown_v, c.get("format"), decimal_places=c.get("decimal_places")) if show_flag else ""
            er["__disp"] = disp
            enriched_rows.append(er)

        subtotals, sub_lbl = _eval_aggregate_list(grows, grp_aggs) if grp_aggs else ({{}}, "Subtotal")
        bands.append(ReportBand(group_key=gkey, rows=enriched_rows, subtotals=subtotals, subtotal_label=sub_lbl))

    grand_totals, grand_lbl = _eval_aggregate_list(raw_rows, rpt_aggs) if rpt_aggs else ({{}}, "Grand Total")
    chart_svgs = [
        svg
        for cspec in (meta.get("charts") or [])
        if (svg := _build_report_chart_svg(cspec, raw_rows, col_lkp_maps)) is not None
    ]
    resolved_subtitle = _resolve_report_subtitle(meta.get("header_subtitle"), query_params)

    return ReportContext(
        slug=report_slug,
        title=meta.get("label") or report_slug,
        generated_at_utc=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        is_banded=bool(primary_group),
        group_by_label=(primary_group.get("label") or primary_group.get("control_source")) if primary_group else None,
        columns=cols,
        bands=bands,
        grand_totals=grand_totals,
        total_rows=len(raw_rows),
        layout_mode=str(meta.get("layout_mode") or "tabular"),
        page_orientation=str(meta.get("page_orientation") or "portrait"),
        page_setup=dict(meta.get("page_setup") or {{}}),
        group_prefix_mode=group_prefix_mode,
        grand_total_label=grand_lbl,
        header_logo_uri=meta.get("header_logo_uri"),
        header_title=meta.get("header_title"),
        header_subtitle=resolved_subtitle,
        show_group_header=bool(meta.get("show_group_header", True)),
        chart_svgs=chart_svgs,
    )


def render_weasyprint_pdf(
    html_content: str,
    *,
    allowed_roots: Sequence[Path] | None = None,
) -> bytes:
    """Render HTML/CSS @page markup to PDF bytes using WeasyPrint 70.x with SSRF/LFI protection."""
    roots = list(allowed_roots) if allowed_roots is not None else [_PRINT_TEMPLATES_DIR, _UI_SHELL_STATIC_DIR]
    fetcher = SafeStaticURLFetcher(allowed_roots=roots)
    doc = HTML(string=html_content, url_fetcher=fetcher)
    pdf_bytes = doc.write_pdf()
    if pdf_bytes is None:
        raise RuntimeError("WeasyPrint returned empty PDF payload.")
    return bytes(pdf_bytes)


def render_report_pdf_bytes(
    db: Session,
    report_slug: str,
    *,
    app_title: str = "{app_title}",
    query_params: dict[str, Any] | None = None,
) -> bytes:
    """Render any generated report via WeasyPrint 70.x using shared ui_shell/static/factory-print.css."""
    rctx = build_report_context(db, report_slug, query_params=query_params)
    tpl = _PRINT_JINJA.get_template(f"{{report_slug}}.html")
    raw_html = tpl.render(report=rctx, app_title=app_title)
    css_uri = (_UI_SHELL_STATIC_DIR / "factory-print.css").as_uri()
    pdf_html = raw_html.replace('href="/static/ui-shell/factory-print.css"', f'href="{{css_uri}}"')
    return render_weasyprint_pdf(pdf_html, allowed_roots=[_PRINT_TEMPLATES_DIR, _UI_SHELL_STATIC_DIR])


def export_report_xlsx(ctx: ReportContext) -> bytes:
    import openpyxl
    from openpyxl.styles import Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = ctx.title[:31]
    ws.append([c["label"] for c in ctx.columns])
    hdr_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = hdr_fill

    for band in ctx.bands:
        if ctx.is_banded and ctx.show_group_header:
            banner = band.group_key if ctx.group_prefix_mode else f"{{ctx.group_by_label}}: {{band.group_key}}"
            ws.append([banner])
            ws[ws.max_row][0].font = Font(bold=True)
        for r in band.rows:
            disp = r.get("__disp") or {{}}
            ws.append([disp.get(c["attr_name"], "") for c in ctx.columns])
        if ctx.is_banded and band.subtotals:
            sub_row = [
                band.subtotal_label if idx == 0 else band.subtotals.get(c["attr_name"], "")
                for idx, c in enumerate(ctx.columns)
            ]
            ws.append(sub_row)
            for cell in ws[ws.max_row]:
                cell.font = Font(bold=True)
    if ctx.grand_totals:
        gt_row = [
            ctx.grand_total_label if idx == 0 else ctx.grand_totals.get(c["attr_name"], "")
            for idx, c in enumerate(ctx.columns)
        ]
        ws.append(gt_row)
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
'''
    )


def generate_ui_macro_notes(ir: dict[str, Any]) -> str:
    app = ir["app"]
    lines = [
        f"# UI Macro Notes — `{app['slug']}` (`TMPL-03`, Auto-Generated from `APP_IR.json`)\n",
        "Deterministic classification of standalone `.macro` files and embedded form button macros (`SPEC-06` / `ASM-05`).\n",
        "## 1. Standalone Macros (`legacy_exports/macros/`)\n",
        "| Macro Name | Classification | Detected Actions | COM / Policy Flags | Target Disposition |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    macros = ir.get("objects", {}).get("macros", [])
    if not macros:
        lines.append("| *(none)* | — | — | — | — |")
    for m in macros:
        cls = m.get("classification", "ui_only")
        acts = ", ".join(m.get("actions", [])) or "none"
        flags = ", ".join(m.get("com_traps", [])) or ("ASM-05 user-saved SQL filter" if cls == "asm05_prohibited" else "None")
        disp = {
            "startup": "Map startup navigation to app landing route (`/apps/<domain>/<slug>/`).",
            "ui_only": "Pure UI navigation/control logic — handled via HTMX / Navigation Pane (no backend endpoint).",
            "asm05_prohibited": "**RETIRED per ASM-05:** Dynamic user-saved SQL filters (`ApplyFilter`) are prohibited; use Tabulator `headerFilter` or IT-authored views.",
            "business_workflow": "Port into typed Python service under `services/domain_service.py` + governed `/macros/<slug>` panel.",
        }.get(cls, "Review in Stage 4b.")
        lines.append(f"| `{m['legacy_name']}` | `{cls}` | `{acts}` | {flags} | {disp} |")

    lines.append("\n## 2. Embedded Form Button Macros (`legacy_exports/forms/*.form`)\n")
    lines.append("| Form | Button Caption | Embedded Actions | COM Traps |")
    lines.append("| :--- | :--- | :--- | :--- |")
    found_btn = False
    for f in ir.get("objects", {}).get("forms", []):
        for b in f.get("buttons", []):
            if b.get("macro_actions") or b.get("com_traps"):
                found_btn = True
                acts = ", ".join(b.get("macro_actions", [])) or "—"
                traps = ", ".join(b.get("com_traps", [])) or "None"
                lines.append(f"| `{f['legacy_name']}` | {b['caption']} | `{acts}` | {traps} |")
    if not found_btn:
        lines.append("| *(none)* | — | — | — |")

    lines.append("\n## 3. Additional `msaccess-vcs-addin` v5.1 Signals (`FIND-051`)\n")
    ao_cols = ir.get("append_only_columns") or []
    if ao_cols:
        lines.append("### Append-Only Columns (`AppendOnly=1` — Implement Timestamped History Table)\n")
        for ao in ao_cols:
            lines.append(f"- `{ao['legacy_table']}.{ao['legacy_column']}` (`{ao['table_slug']}.{ao['attr_name']}`)")
        lines.append("")
    ext_refs = [r for r in (ir.get("vbe_references") or []) if r.get("is_external_com")]
    if ext_refs:
        lines.append("### External COM / ActiveX VBE References (`vbe-references.json`)\n")
        for r in ext_refs:
            lines.append(f"- `{r['name']}` (GUID `{r['guid']}`, v{r['version']})")
        lines.append("")
    dmacros = ir.get("data_macros") or []
    if dmacros:
        lines.append("### Table Data Macros (`tdmacros/` — Port to SQLAlchemy Events / Service Layer)\n")
        for dm in dmacros:
            ev_list = dm.get("events") or []
            ev_suffix = f" — events: {', '.join(ev_list)}" if ev_list else ""
            lines.append(f"- `{dm['table']}` (`{dm['source_file']}`){ev_suffix}")
        lines.append("")
    imex = ir.get("imex_specs") or []
    if imex:
        lines.append("### Saved Import/Export Specifications (`imexspecs/`)\n")
        for sp in imex:
            lines.append(f"- `{sp['name']}` (`{sp['source_file']}`)")
        lines.append("")
    cf_forms = [f for f in ir.get("objects", {}).get("forms", []) if f.get("conditional_formatting")]
    if cf_forms:
        lines.append("### Form Conditional Formatting (`forms/*.json`)\n")
        for f in cf_forms:
            lines.append(f"- `{f['legacy_name']}`: {len(f['conditional_formatting'])} rule group(s)")
        lines.append("")
    if not (ao_cols or ext_refs or dmacros or imex or cf_forms):
        lines.append("*(No additional append-only columns, external COM references, table data macros, IMEX specs, or conditional formatting rules detected.)*\n")
    return "\n".join(lines)


def _safe_dom_id(val: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(val or "").lower()).strip("_") or "item"


def _contrast_text_color(bg_hex: str | None, preferred_fg: str | None) -> str:
    """Guarantee readable text contrast on solid MS Access themed buttons."""
    if not bg_hex:
        return preferred_fg or "#1f2937"
    h = bg_hex.lstrip("#")
    if len(h) != 6:
        return preferred_fg or "#ffffff"
    br, bg, bb = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    bg_lum = (0.299 * br + 0.587 * bg + 0.114 * bb) / 255.0
    if preferred_fg:
        fh = preferred_fg.lstrip("#")
        if len(fh) == 6:
            fr, fg, fb = int(fh[0:2], 16), int(fh[2:4], 16), int(fh[4:6], 16)
            fg_lum = (0.299 * fr + 0.587 * fg + 0.114 * fb) / 255.0
            if abs(bg_lum - fg_lum) >= 0.35:
                return preferred_fg
    return "#ffffff" if bg_lum < 0.5 else "#0f172a"


def _access_pt_to_px(pt: Any, default_pt: int = 10) -> int:
    try:
        v = int(float(str(pt)))
    except (TypeError, ValueError):
        v = default_pt
    if v <= 0:
        v = default_pt
    return max(10, min(42, round(v * 1.333)))


def _access_font_css(font_name: str | None) -> str:
    if not font_name:
        return ""
    clean = str(font_name).replace('"', "").replace("'", "").strip()
    if not clean:
        return ""
    return f"font-family:'{clean}',var(--mig-font-sans);"


def _pos_style(
    item: dict[str, Any],
    fw_px: int,
    *,
    offset_x: int = 0,
    offset_y: int = 0,
    stretch_container: bool = False,
    min_h: int | None = None,
) -> str:
    l = max(0, int(item.get("left_px", 0)) - offset_x)
    t = max(0, int(item.get("top_px", 0)) - offset_y)
    w = int(item.get("width_px", 0))
    h = int(item.get("height_px", 0))
    if min_h is not None:
        h = max(min_h, h)
    anchor = int(item.get("horizontal_anchor", 0)) if stretch_container else 0
    if anchor == 1:
        r_gap = max(0, fw_px - (int(item.get("left_px", 0)) + w))
        return f"right:{r_gap}px;top:{t}px;width:{w}px;height:{h}px;"
    if anchor == 2:
        r_gap = max(0, fw_px - (int(item.get("left_px", 0)) + w))
        return f"left:{l}px;right:{r_gap}px;top:{t}px;height:{h}px;"
    return f"left:{l}px;top:{t}px;width:{w}px;height:{h}px;"


def _render_form_button(
    btn: dict[str, Any],
    *,
    prefix: str,
    fslug: str,
    tslug: str | None,
    close_target_form_slug: str | None = None,
    extra_cls: str = "",
    style_attr: str = "",
    canvas_mode: bool = False,
    grid_selector: str | None = None,
    api_url: str | None = None,
    overlap_icon_px: int = 0,
    save_close_form_id: str | None = None,
) -> str:
    cap = html_lib.escape(str(btn.get("caption") or ""))
    tip_raw = str(btn.get("tooltip") or "").strip()
    act = btn.get("ui_action") or {"kind": "custom"}
    kind = act.get("kind", "custom")

    # Compute button visual class & inline Access style in Canvas mode
    if canvas_mode:
        b_back_style = int(btn.get("back_style", 1))
        b_bg = btn.get("back_color")
        b_fg = btn.get("fore_color")
        b_font = _access_font_css(btn.get("font_name"))
        b_fsize = _access_pt_to_px(btn.get("font_size"), 10)
        b_fw = int(btn.get("font_weight") or 400)
        b_under = "text-decoration:underline;" if btn.get("font_underline") else ""
        pad_left = f"padding-left:{min(overlap_icon_px, 28) + 4}px !important;justify-content:flex-start;" if overlap_icon_px > 0 and cap else ""

        if not cap:
            base_cls = "mig-acc-btn mig-acc-btn-overlay"
            color_css = ""
        elif kind == "hyperlink":
            base_cls = "mig-acc-btn mig-acc-btn-link"
            fg_eff = b_fg or "#0563c1"
            color_css = f"color:{fg_eff};{b_font}font-size:{b_fsize}px;font-weight:{b_fw};{b_under}"
        elif b_back_style == 0 or not b_bg:
            base_cls = "mig-acc-btn mig-acc-btn-transparent"
            fg_eff = b_fg or "#1f2937"
            style_attr = re.sub(r"\bwidth:(\d+)px;", r"min-width:\1px;width:auto;", style_attr)
            color_css = f"color:{fg_eff};{b_font}font-size:{b_fsize}px;font-weight:{b_fw};{b_under}{pad_left}"
        else:
            base_cls = "mig-acc-btn mig-acc-btn-solid"
            fg_eff = _contrast_text_color(b_bg, b_fg)
            color_css = f"background-color:{b_bg};color:{fg_eff};{b_font}font-size:{b_fsize}px;font-weight:{b_fw};{b_under}{pad_left}"
        st_val = f"{style_attr}{color_css}"
        cls_primary = f"{base_cls}{(' ' + extra_cls) if extra_cls else ''}"
        cls_secondary = cls_primary
        cls_danger = cls_primary
        cls_ghost = cls_primary
    else:
        cls_extra = f" {extra_cls}" if extra_cls else ""
        cls_primary = f"mig-btn mig-btn-primary{cls_extra}"
        cls_secondary = f"mig-btn mig-btn-secondary{cls_extra}"
        cls_danger = f"mig-btn mig-btn-danger{cls_extra}"
        cls_ghost = f"mig-btn mig-btn-ghost{cls_extra}"
        st_val = style_attr

    st = f' style="{st_val}"' if st_val else ""
    aria = f' aria-label="{html_lib.escape(tip_raw or str(btn.get("name") or "Action"))}"' if not cap else ""
    title_attr = f' title="{html_lib.escape(tip_raw)}"' if tip_raw else ""

    if kind == "hyperlink" and act.get("href"):
        href = html_lib.escape(str(act["href"]))
        return (
            f'<a class="{cls_secondary}"{st}{aria}{title_attr} '
            f'href="{href}" target="_blank" rel="noopener noreferrer">{cap}</a>'
        )
    if kind == "search_go" and grid_selector and api_url:
        return (
            f'<button type="button" class="{cls_ghost}"{st}{aria}{title_attr} '
            f"onclick='window.MigShell && window.MigShell.applyListHeaderControls({json.dumps(grid_selector)}, {json.dumps(api_url)})'>{cap}</button>"
        )
    if kind == "search_clear" and grid_selector and api_url:
        return (
            f'<button type="button" class="{cls_ghost}"{st}{aria}{title_attr} '
            f"onclick='var ws=document.getElementById(\"mig-workspace\");var s=ws&&ws.querySelector(\"[data-acc-header-role=search_box]\");if(s)s.value=\"\";window.MigShell&&window.MigShell.applyListHeaderControls({json.dumps(grid_selector)}, {json.dumps(api_url)})'>{cap}</button>"
        )
    if kind == "switch_subform" and act.get("target_slug"):
        tgt = html_lib.escape(str(act["target_slug"]))
        return (
            f'<button type="button" class="{cls_secondary}"{st}{aria}{title_attr} '
            f'data-mig-subform-switch data-target-form="{tgt}" '
            f'hx-get="{prefix}/forms/{tgt}?embedded=1" '
            f'hx-target="#subform-host-{fslug}" hx-swap="innerHTML">{cap}</button>'
        )
    if kind == "retired":
        reason = str(act.get("reason") or "Retired per ASM-05 (Access design wizard)")
        return (
            f'<button type="button" class="{cls_ghost}"{st}{aria} '
            f'title="{html_lib.escape(reason)}" disabled>{cap}</button>'
        )
    if kind == "form_action":
        action_name = html_lib.escape(str(act.get("action") or act.get("target_slug") or "action"))
        confirm = str(act.get("confirm") or "")
        confirm_attr = f' hx-confirm="{html_lib.escape(confirm)}"' if confirm else ""
        include_attr = ' hx-include="closest form"'
        banner_target = f"#mig-form-action-banner-{fslug}"
        if act.get("with_pk"):
            return (
                f'{{% if rec_pk %}}<button type="button" class="{cls_primary}"{st}{aria}{title_attr} '
                f'hx-post="{prefix}/forms/{fslug}/{{{{ rec_pk }}}}/actions/{action_name}" '
                f'hx-target="{banner_target}" hx-swap="innerHTML"'
                f'{confirm_attr} hx-push-url="false">{cap}</button>{{% endif %}}'
            )
        return (
            f'<button type="button" class="{cls_primary}"{st}{aria}{title_attr} '
            f'hx-post="{prefix}/forms/{fslug}/actions/{action_name}" '
            f'hx-target="{banner_target}" hx-swap="innerHTML"'
            f'{include_attr}{confirm_attr} hx-push-url="false">{cap}</button>'
        )
    if kind == "show_hide_columns" and grid_selector:
        bid = f"btn-col-chooser-{fslug}-{_safe_dom_id(str(btn.get('name') or 'cols'))}"
        return (
            f'<button type="button" id="{bid}" data-mig-col-chooser-trigger class="{cls_secondary}"{st}{aria}{title_attr} '
            f"onclick='window.MigShell && window.MigShell.toggleColumnChooser(this, {json.dumps(grid_selector)})'>{cap}</button>"
        )
    if kind == "open_form" and act.get("target_slug"):
        tgt = act["target_slug"]
        qs = "?mode=new" if act.get("data_mode") == "add" else ""
        force_attr = ' data-tab-force-reload="true"' if act.get("data_mode") == "add" else ""
        return (
            f'<a class="{cls_secondary}"{st}{aria}{title_attr} '
            f'data-mig-doc-tab-trigger data-tab-key="forms:{tgt}" data-tab-kind="forms"{force_attr} '
            f'href="{prefix}/forms/{tgt}{qs}" hx-get="{prefix}/forms/{tgt}{qs}" '
            f'hx-target="#mig-workspace" hx-push-url="true">{cap}</a>'
        )
    if kind == "open_report" and act.get("target_slug"):
        tgt = act["target_slug"]
        return (
            f'<a class="{cls_secondary}"{st}{aria}{title_attr} '
            f'href="{prefix}/reports/{tgt}/print" target="_blank">{cap}</a>'
        )
    if kind == "print":
        return f'<button type="button" class="{cls_secondary}"{st}{aria}{title_attr} onclick="window.print()">{cap}</button>'
    if kind == "save_and_new":
        return (
            f'{{% if can_edit %}}<button type="submit" form="bound-form-{fslug}" name="_action" '
            f'value="save_and_new" class="{cls_primary}"{st}{aria}{title_attr}>{cap}</button>{{% endif %}}'
        )
    if kind == "new_record":
        return (
            f'<a class="{cls_primary}"{st}{aria}{title_attr} '
            f'href="{prefix}/forms/{fslug}?mode=new" hx-get="{prefix}/forms/{fslug}?mode=new" '
            f'hx-target="#mig-workspace">{cap}</a>'
        )
    if kind == "delete_record":
        return (
            f'{{% if can_edit and rec_pk %}}'
            f'<button type="submit" form="bound-form-{fslug}" '
            f'formaction="{prefix}/forms/{fslug}/{{{{ rec_pk }}}}/delete" '
            f'class="{cls_danger}"{st}{aria}{title_attr} '
            f'onclick="return window.confirm(\'Delete this record?\')">{cap}</button>{{% endif %}}'
        )
    if kind == "close":
        if close_target_form_slug:
            close_href = f"{prefix}/forms/{close_target_form_slug}"
            close_key_attr = f' data-close-target-key="forms:{close_target_form_slug}" data-close-target-kind="forms"'
        elif tslug:
            close_href = f"{prefix}/tables/{tslug}"
            close_key_attr = f' data-close-target-key="tables:{tslug}" data-close-target-kind="tables"'
        else:
            close_href = f"{prefix}/"
            close_key_attr = ""
        save_attr = f' data-mig-save-close-form="{save_close_form_id}"' if save_close_form_id else ""
        return (
            f'<a class="{cls_secondary}"{st}{aria}{title_attr} '
            f'data-mig-doc-close-tab="true"{close_key_attr}{save_attr} '
            f'href="{close_href}" hx-get="{close_href}" '
            f'hx-target="#mig-workspace" hx-push-url="true">{cap}</a>'
        )
    traps = ", ".join(btn.get("com_traps") or [])
    tip = f"Legacy macro action ({traps}) — see UI_MACRO_NOTES.md" if traps else (tip_raw or "See UI_MACRO_NOTES.md for custom macro wiring")
    toast_msg = json.dumps(f"{btn.get('caption') or btn.get('name')}: {tip}")
    return (
        f'<button type="button" class="{cls_ghost}"{st}{aria} '
        f'title="{html_lib.escape(tip)}" '
        f"onclick='if(window.MigShell) window.MigShell.showToast({{message: {toast_msg}, level: \"info\"}});'>{cap}</button>"
    )


def _render_grid_control(ctrl: dict[str, Any]) -> str:
    attr = ctrl.get("attr_name")
    label = html_lib.escape(str(ctrl["caption"]))
    req = not ctrl.get("nullable", True)
    req_html = '<span class="mig-required">*</span>' if req else ""
    wtype = ctrl.get("widget_type", "text")
    cs = ctrl.get("grid_col_start", 1)
    ce = ctrl.get("grid_col_end", 7)
    rs = ctrl.get("grid_row_start", 1)
    re_ = ctrl.get("grid_row_end", rs + 1)
    grid_style = f"grid-column: {cs} / {ce}; grid-row: {rs} / {re_};"

    if wtype == "readonly" or not attr:
        expr_hint = html_lib.escape(str(ctrl.get("control_source") or ""))
        val_expr = f'{{{{ record.get("{attr}", "") }}}}' if attr else "&mdash;"
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f"<label>{label}</label>"
            f'<div class="mig-readonly-box" title="{expr_hint}">{val_expr}</div></div>'
        )

    err_html = f'{{% if errors.get("{attr}") %}}<span class="mig-field-error">{{{{ errors.get("{attr}") }}}}</span>{{% endif %}}'

    if wtype == "checkbox":
        return (
            f'<div class="mig-field mig-field-checkbox" style="{grid_style}">'
            f'<input type="hidden" name="{attr}" value="0">'
            f'<input id="field-{attr}" type="checkbox" name="{attr}" value="1" '
            f'{{% if record.get("{attr}") in (1, True, "1", "true", "True") %}}checked{{% endif %}}>'
            f'<label for="field-{attr}">{label}{req_html}</label>{err_html}</div>'
        )

    if wtype == "radio" and ctrl.get("option_buttons"):
        radios = "".join(
            f'<label class="mig-field-radio-item">'
            f'<input type="radio" name="{attr}" value="{html_lib.escape(str(ob["value"]))}" '
            f'{{% if record.get("{attr}")|string == "{html_lib.escape(str(ob["value"]))}" %}}checked{{% endif %}}>'
            f'{html_lib.escape(str(ob["label"]))}</label>'
            for ob in ctrl["option_buttons"]
        )
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f"<label>{label}{req_html}</label>"
            f'<div class="mig-field-radio-group">{radios}</div>{err_html}</div>'
        )

    if wtype == "select":
        if ctrl.get("value_list"):
            opts = "".join(
                f'<option value="{html_lib.escape(str(v))}" '
                f'{{% if record.get("{attr}")|string == "{html_lib.escape(str(v))}" %}}selected{{% endif %}}>'
                f"{html_lib.escape(str(v))}</option>"
                for v in ctrl["value_list"]
            )
            return (
                f'<div class="mig-field" style="{grid_style}">'
                f'<label for="field-{attr}">{label}{req_html}</label>'
                f'<select id="field-{attr}" name="{attr}"><option value="">-- Select --</option>{opts}</select>'
                f"{err_html}</div>"
            )
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f'<label for="field-{attr}">{label}{req_html}</label>'
            f'<select id="field-{attr}" name="{attr}"><option value="">-- Select --</option>'
            f'{{% for lv, ll in lookup_options.get("{attr}", []) %}}'
            f'<option value="{{{{ lv }}}}" {{% if record.get("{attr}")|string == lv|string %}}selected{{% endif %}}>{{{{ ll }}}}</option>'
            f"{{% endfor %}}</select>{err_html}</div>"
        )

    if wtype == "textarea":
        rows = int(ctrl.get("textarea_rows") or 4)
        req_attr = " required" if req else ""
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f'<label for="field-{attr}">{label}{req_html}</label>'
            f'<textarea id="field-{attr}" name="{attr}" rows="{rows}"{req_attr}>'
            f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}'
            f"</textarea>{err_html}</div>"
        )

    if wtype == "date":
        req_attr = " required" if req else ""
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f'<label for="field-{attr}">{label}{req_html}</label>'
            f'<input id="field-{attr}" type="date" name="{attr}" '
            f'value="{{{{ (record.get("{attr}")|string)[:10] if record.get("{attr}") else "" }}}}"{req_attr}>'
            f"{err_html}</div>"
        )

    itype = "number" if wtype == "number" else "text"
    step_attr = ' step="any"' if itype == "number" else ""
    req_attr = " required" if req else ""
    return (
        f'<div class="mig-field" style="{grid_style}">'
        f'<label for="field-{attr}">{label}{req_html}</label>'
        f'<input id="field-{attr}" type="{itype}" name="{attr}"{step_attr}{req_attr} '
        f'value="{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}">'
        f"{err_html}</div>"
    )


def _render_grid_items(
    *,
    controls: list[dict[str, Any]],
    labels: list[dict[str, Any]],
    subforms: list[dict[str, Any]],
    prefix: str,
) -> str:
    blocks: list[str] = []
    for ctrl in controls:
        blocks.append(_render_grid_control(ctrl))
    for lbl in labels:
        cs = lbl.get("grid_col_start", 1)
        ce = lbl.get("grid_col_end", 13)
        rs = lbl.get("grid_row_start", 1)
        re_ = lbl.get("grid_row_end", rs + 1)
        cls = "mig-static-label is-heading" if (lbl.get("font_weight", 400) >= 600 or lbl.get("font_size", 10) >= 12) else "mig-static-label"
        blocks.append(
            f'<div class="{cls}" style="grid-column: {cs} / {ce}; grid-row: {rs} / {re_};">'
            f"{html_lib.escape(str(lbl['caption']))}</div>"
        )
    for sf in subforms:
        cs = sf.get("grid_col_start", 1)
        ce = sf.get("grid_col_end", 13)
        rs = sf.get("grid_row_start", 1)
        re_ = sf.get("grid_row_end", rs + 1)
        sf_slug = sf["source_slug"]
        sf_title = html_lib.escape(str(sf["source_object"]))
        master_attr = sf.get("master_attr") or "id"
        child_fk = sf.get("child_fk_attr") or ""
        if child_fk:
            hx_url = f'{prefix}/forms/{sf_slug}?embedded=1&filter_field={child_fk}&filter_value={{{{ record.get("{master_attr}", "") }}}}'
            blocks.append(
                f'<div class="mig-subform-frame" style="grid-column: {cs} / {ce}; grid-row: {rs} / {re_};">'
                f'<div class="mig-subform-title"><span>{sf_title}</span>'
                f'<a class="mig-btn mig-btn-ghost" href="{prefix}/forms/{sf_slug}">Open Full</a></div>'
                f'{{% if record.get("{master_attr}") is not none %}}'
                f'<div hx-get="{hx_url}" hx-target="this" hx-trigger="load" hx-swap="innerHTML">'
                f'<p class="mig-page-subtitle">Loading related {sf_title}...</p></div>'
                f"{{% else %}}"
                f'<p class="mig-page-subtitle">Save or select a parent record to view linked {sf_title} rows.</p>'
                f"{{% endif %}}</div>"
            )
        else:
            blocks.append(
                f'<div class="mig-subform-frame" style="grid-column: {cs} / {ce}; grid-row: {rs} / {re_};">'
                f'<div class="mig-subform-title"><span>{sf_title}</span>'
                f'<a class="mig-btn mig-btn-ghost" href="{prefix}/forms/{sf_slug}">Open Full</a></div>'
                f'<div hx-get="{prefix}/forms/{sf_slug}?embedded=1" hx-target="this" hx-trigger="load" hx-swap="innerHTML">'
                f'<p class="mig-page-subtitle">Loading {sf_title}...</p></div></div>'
            )
    if not blocks:
        return ""
    return '<div class="mig-spatial-grid">\n    ' + "\n    ".join(blocks) + "\n  </div>"


def _calc_attr_name(name: str) -> str:
    base = str(name or "").strip().strip("[]")
    snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", base).lower()
    return re.sub(r"[^a-z0-9_]+", "_", snake).strip("_")


def _render_calculated_display(expr: str) -> str:
    """Render common Access calculated-control expressions as safe Jinja read-only output."""
    raw = str(expr or "").strip()
    e = raw[1:].strip() if raw.startswith("=") else raw
    if "[AddedBy]" in e:
        return (
            "{% set _ab = record.get('added_by') or '' %}"
            "{% set _ao = record.get('added_on') or '' %}"
            "{% set _mb = record.get('modified_by') or '' %}"
            "{% set _mo = record.get('modified_on') or '' %}"
            "{% if _ab %}Added by {{ _ab }}{% endif %}"
            "{% if _ao %} on {{ _ao }}{% endif %}"
            "{% if _mb %}; Last changed by {{ _mb }}{% endif %}"
            "{% if _mo %} on {{ _mo }}{% endif %}"
        )
    m = re.match(r'^"([^"]*)"\s*&\s*(?:Nz\(\s*)?\[([A-Za-z0-9_]+)\]', e)
    if m:
        prefix = html_lib.escape(m.group(1))
        attr = _calc_attr_name(m.group(2))
        m_def = re.search(r'Nz\(\s*\[[^\]]+\]\s*,\s*"([^"]*)"\s*\)', e)
        default = m_def.group(1) if m_def else ""
        if default:
            return f"{prefix}{{{{ record.get('{attr}') or '{html_lib.escape(default)}' }}}}"
        return f"{prefix}{{{{ record.get('{attr}') or '' }}}}"
    m_mul = re.match(r'^\[([A-Za-z0-9_]+)\]\s*\*\s*\[([A-Za-z0-9_]+)\]$', e)
    if m_mul:
        a1, a2 = _calc_attr_name(m_mul.group(1)), _calc_attr_name(m_mul.group(2))
        return f"{{{{ (record.get('{a1}') or 0) * (record.get('{a2}') or 0) }}}}"
    if re.match(r'^Count\s*\(', e, re.I):
        return '<span data-mig-aggregate="count">&mdash;</span>'
    if re.match(r'^Sum\s*\(', e, re.I):
        m_mul_sum = re.search(r'\[([A-Za-z0-9_]+)\]\s*\*\s*\[([A-Za-z0-9_]+)\]', e)
        if m_mul_sum:
            a1, a2 = _calc_attr_name(m_mul_sum.group(1)), _calc_attr_name(m_mul_sum.group(2))
            return (
                f'<span data-mig-aggregate="sum" data-mig-sum-expr="{a1}*{a2}">&mdash;</span>'
            )
        m_sum = re.search(r'\[([A-Za-z0-9_]+)\]|([A-Za-z_][A-Za-z0-9_]*)\s*\)', e)
        if m_sum:
            fld = _calc_attr_name(m_sum.group(1) or m_sum.group(2) or "")
            if fld:
                return f'<span data-mig-aggregate="sum" data-mig-sum-field="{fld}">&mdash;</span>'
        return '<span data-mig-aggregate="sum">&mdash;</span>'
    return "&mdash;"


def _render_canvas_control(
    ctrl: dict[str, Any],
    *,
    fw_px: int = 800,
    offset_x: int = 0,
    offset_y: int = 0,
    stretch_container: bool = False,
) -> str:
    attr = ctrl.get("attr_name")
    label = html_lib.escape(str(ctrl["caption"]))
    wtype = ctrl.get("widget_type", "text")
    req = not ctrl.get("nullable", True)
    req_attr = " required" if req else ""
    parts: list[str] = []

    lg = ctrl.get("label_geom")
    if lg:
        lg_eff = dict(lg)
        ctrl_h = int(ctrl.get("height_px") or 22)
        lg_h = int(lg_eff.get("height_px") or 20)
        # FIND-041: Guard against corrupted MS Access GroupTable label heights (e.g. Owner_Label 236px on 22px ComboBox)
        if ctrl_h <= 36 and lg_h > max(48, int(ctrl_h * 2.5)):
            lg_eff["top_px"] = int(ctrl.get("top_px") or lg_eff.get("top_px") or 0)
            lg_eff["height_px"] = ctrl_h
        for_attr = f' for="field-{attr}"' if attr else ""
        lg_pos = _pos_style(lg_eff, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=18)
        lg_font = _access_font_css(lg_eff.get("font_name"))
        lg_size = _access_pt_to_px(lg_eff.get("font_size"), 9)
        lg_fw = int(lg_eff.get("font_weight") or 400)
        lg_fg = f"color:{lg_eff['fore_color']};" if lg_eff.get("fore_color") else ""
        lg_align = {1: "flex-start", 2: "center", 3: "flex-end"}.get(int(lg_eff.get("text_align") or 1), "flex-start")
        parts.append(
            f'<label class="mig-acc-field-label"{for_attr} '
            f'style="{lg_pos}{lg_font}font-size:{lg_size}px;font-weight:{lg_fw};{lg_fg}justify-content:{lg_align};">'
            f"{label}</label>"
        )

    pos = _pos_style(ctrl, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=20)
    c_font = _access_font_css(ctrl.get("font_name"))
    c_size = _access_pt_to_px(ctrl.get("font_size"), 10)
    c_fg = f"color:{ctrl['fore_color']} !important;" if ctrl.get("fore_color") else ""
    c_style = f"{pos}{c_font}font-size:{c_size}px !important;{c_fg}"
    err_cls = f'{{% if errors.get("{attr}") %}} mig-acc-input-invalid{{% endif %}}' if attr else ""
    err_tip = f' title="{{{{ errors.get("{attr}", "") }}}}"' if attr else ""

    if wtype == "readonly" or not attr:
        if attr:
            val_expr = f'{{{{ record.get("{attr}", "") }}}}'
        elif ctrl.get("is_calculated"):
            val_expr = _render_calculated_display(str(ctrl.get("control_source") or ""))
            if val_expr == "&mdash;":
                _cname_key = _calc_attr_name(str(ctrl.get("name") or ""))
                if _cname_key:
                    val_expr = f'{{{{ form_extra.get("{_cname_key}") or "&mdash;" | safe }}}}'
        else:
            val_expr = "&mdash;"
        parts.append(f'<div class="mig-acc-readonly" style="{pos}" title="{html_lib.escape(str(ctrl.get("control_source") or ""))}">{val_expr}</div>')
    elif wtype == "checkbox":
        cb_l = max(0, int(ctrl.get("left_px", 0)) - offset_x)
        cb_t = max(0, int(ctrl.get("top_px", 0)) - offset_y)
        if lg:
            parts.append(
                f'<input type="hidden" name="{attr}" value="0">'
                f'<input id="field-{attr}" type="checkbox" name="{attr}" value="1" class="mig-acc-checkbox" '
                f'style="left:{cb_l}px;top:{cb_t}px;" '
                f'{{% if record.get("{attr}") in (1, True, "1", "true", "True") %}}checked{{% endif %}}>'
            )
        else:
            parts.append(
                f'<label class="mig-canvas-item mig-field-checkbox" style="left:{cb_l}px;top:{cb_t}px;padding-top:0;z-index:4;">'
                f'<input type="hidden" name="{attr}" value="0">'
                f'<input id="field-{attr}" type="checkbox" name="{attr}" value="1" '
                f'{{% if record.get("{attr}") in (1, True, "1", "true", "True") %}}checked{{% endif %}}>'
                f"<span>{label}</span></label>"
            )
    elif wtype == "select":
        if ctrl.get("value_list"):
            opts = "".join(
                f'<option value="{html_lib.escape(str(v))}" '
                f'{{% if record.get("{attr}")|string == "{html_lib.escape(str(v))}" %}}selected{{% endif %}}>'
                f"{html_lib.escape(str(v))}</option>"
                for v in ctrl["value_list"]
            )
            parts.append(
                f'<select id="field-{attr}" name="{attr}"{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}"{err_tip}>'
                f'<option value="">--</option>{opts}</select>'
            )
        else:
            parts.append(
                f'<select id="field-{attr}" name="{attr}"{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}"{err_tip}>'
                f'<option value="">--</option>'
                f'{{% for lv, ll in lookup_options.get("{attr}", []) %}}'
                f'<option value="{{{{ lv }}}}" {{% if record.get("{attr}")|string == lv|string %}}selected{{% endif %}}>{{{{ ll }}}}</option>'
                f"{{% endfor %}}</select>"
            )
    elif wtype == "textarea" and ctrl.get("rich_text"):
        is_readonly_rt = bool(ctrl.get("locked") or not ctrl.get("enabled", True))
        if is_readonly_rt:
            parts.append(
                f'<textarea id="field-{attr}" name="{attr}" style="display:none;">'
                f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}</textarea>'
                f'<div class="mig-canvas-item mig-acc-richtext" style="{c_style}resize:none;overflow:auto;background:#ffffff;border:none;">'
                f'{{{{ record.get("{attr}", "") | safe }}}}</div>'
            )
        else:
            parts.append(
                f'{{% if can_edit %}}'
                f'<textarea id="field-{attr}" name="{attr}"{req_attr} style="display:none;">'
                f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}</textarea>'
                f'<div class="mig-canvas-item mig-canvas-input mig-acc-richtext{err_cls}" contenteditable="true" '
                f'data-mig-richtext-for="field-{attr}" '
                f'oninput="var t=document.getElementById(\'field-{attr}\');if(t)t.value=this.innerHTML;" '
                f'style="{c_style}resize:none;overflow:auto;background:#ffffff;"{err_tip}>'
                f'{{{{ record.get("{attr}", "") | safe }}}}</div>'
                f'{{% else %}}'
                f'<textarea id="field-{attr}" name="{attr}" style="display:none;">'
                f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}</textarea>'
                f'<div class="mig-canvas-item mig-acc-richtext" style="{c_style}resize:none;overflow:auto;background:#ffffff;border:none;">'
                f'{{{{ record.get("{attr}", "") | safe }}}}</div>'
                f'{{% endif %}}'
            )
    elif wtype == "textarea":
        parts.append(
            f'<textarea id="field-{attr}" name="{attr}"{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}resize:none;"{err_tip}>'
            f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}</textarea>'
        )
    elif wtype == "date":
        parts.append(
            f'<input id="field-{attr}" type="date" name="{attr}"{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}"{err_tip} '
            f'value="{{{{ (record.get("{attr}")|string)[:10] if record.get("{attr}") else "" }}}}">'
        )
    else:
        itype = "number" if wtype == "number" else "text"
        step_attr = ' step="any"' if itype == "number" else ""
        parts.append(
            f'<input id="field-{attr}" type="{itype}" name="{attr}"{step_attr}{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}"{err_tip} '
            f'value="{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}">'
        )
    return "\n    ".join(parts)


def _build_form_datasheet_columns(
    tbl: dict[str, Any],
    form_obj: dict[str, Any] | None,
    *,
    has_open_target: bool = False,
) -> list[dict[str, Any]]:
    """Build Tabulator columns honoring Access form ColumnOrder, ColumnHidden, ColumnWidth, Open link, and TotalsRow (FIND-050)."""
    base_cols = _build_tabulator_columns(tbl, editable=False)
    if not form_obj:
        return base_cols
    detail_ctrls = [c for c in (form_obj.get("controls") or []) if c.get("section") == "Detail"]
    has_ds_meta = any(
        c.get("column_order") is not None
        or c.get("column_hidden")
        or c.get("is_open_link")
        or c.get("aggregate_type")
        for c in detail_ctrls
    )
    if not detail_ctrls or not has_ds_meta:
        return base_cols

    col_by_field = {c["field"]: dict(c) for c in base_cols}
    ordered_ctrls = sorted(
        enumerate(detail_ctrls),
        key=lambda item: (
            0 if item[1].get("column_order") is not None else 1,
            int(item[1]["column_order"]) if item[1].get("column_order") is not None else 9999,
            item[0],
        ),
    )
    totals_row = bool(form_obj.get("totals_row", False))
    out: list[dict[str, Any]] = []
    seen_fields: set[str] = set()
    for _idx, ctrl in ordered_ctrls:
        if ctrl.get("is_open_link") and has_open_target:
            out.append(
                {
                    "title": "Open",
                    "field": "__mig_open",
                    "width": 66,
                    "minWidth": 60,
                    "hozAlign": "center",
                    "headerSort": False,
                    "headerFilter": False,
                    "formatter": "migOpenLink",
                    "cssClass": "mig-open-link-col",
                }
            )
            continue
        attr = ctrl.get("attr_name")
        if not attr or attr not in col_by_field or attr in seen_fields:
            continue
        seen_fields.add(attr)
        cdef = dict(col_by_field[attr])
        if ctrl.get("column_hidden"):
            cdef["visible"] = False
        else:
            cdef.pop("visible", None)
        if ctrl.get("column_width_px"):
            cdef["width"] = max(int(cdef.get("minWidth") or 85), int(ctrl["column_width_px"]))
            if cdef.get("formatter") == "money":
                cdef["width"] = max(cdef["width"], 138)
        if totals_row and ctrl.get("aggregate_type"):
            cdef["bottomCalc"] = ctrl["aggregate_type"]
            if cdef.get("formatter") == "money" and ctrl["aggregate_type"] in ("sum", "avg", "min", "max"):
                cdef["bottomCalcFormatter"] = "money"
                cdef["bottomCalcFormatterParams"] = dict(cdef.get("formatterParams") or {})
        out.append(cdef)

    # Keep remaining table columns hidden so Show/Hide Fields can still reveal them and filters keep access to rowData
    for c in base_cols:
        if c["field"] not in seen_fields:
            extra = dict(c)
            extra["visible"] = False
            out.append(extra)
    return out


def _generate_datasheet_section(
    *,
    prefix: str,
    fslug: str,
    tslug: str,
    tbl: dict[str, Any],
    height_expr: str,
    form_obj: dict[str, Any] | None = None,
    click_opens_form: bool = False,
    dblclick_opens_form: bool = False,
    click_target_form_slug: str | None = None,
    show_nav_bar: bool = False,
    nav_caption: str = "Record",
    can_add_url: str = "",
    has_show_retired: bool = False,
) -> str:
    cols_json = json.dumps(
        _build_form_datasheet_columns(
            tbl,
            form_obj,
            has_open_target=bool(click_opens_form and (click_target_form_slug or fslug)),
        ),
        indent=2,
    )
    pk_attr = tbl["pk_columns"][0].lower()
    grid_id = f"grid-form-{fslug}"
    nav_id = f"nav-form-{fslug}"
    api_url = f"{prefix}/api/tables/{tslug}"
    row_click_js = ""
    if click_opens_form or dblclick_opens_form:
        target_slug = click_target_form_slug or fslug
        ev_name = "rowClick" if click_opens_form else "rowDblClick"
        row_click_js = f"""
  grid.on({json.dumps(ev_name)}, function (e, row) {{
    if (e && e.target && e.target.closest && e.target.closest(".mig-row-sel-col, .tabulator-row-selection-checkbox")) {{
      return;
    }}
    const pk = row.getData()[{json.dumps(pk_attr)}];
    if (pk !== undefined && pk !== null) {{
      const url = {json.dumps(f"{prefix}/forms/{target_slug}/")} + encodeURIComponent(pk);
      if (window.MigShell && window.MigShell.openDocTab) {{
        window.MigShell.openDocTab({{url: url, key: {json.dumps(f"forms:{target_slug}")}, kind: "forms", forceReload: true}});
      }} else if (window.htmx) {{
        window.htmx.ajax("GET", url, {{target: "#mig-workspace", swap: "innerHTML"}});
        window.history.pushState({{}}, "", url);
      }} else {{
        window.location.href = url;
      }}
    }}
  }});"""

    retired_filter_js = ""
    if has_show_retired:
        retired_filter_js = """
      const hostEl = document.getElementById(gridId);
      const scopeEl = (hostEl && hostEl.closest && hostEl.closest(".mig-doc-pane")) || document.getElementById("mig-workspace") || document;
      const retiredCb = scopeEl.querySelector('[data-acc-header-role="show_retired"]');
      if (retiredCb && !retiredCb.checked && resp && Array.isArray(resp.data)) {
        const now = new Date();
        const beforeLen = resp.data.length;
        resp.data = resp.data.filter(function (row) {
          const rd = row && row.retired_date;
          if (!rd) return true;
          const d = new Date(rd);
          return isNaN(d.getTime()) || d > now;
        });
        if (resp.data.length !== beforeLen && typeof resp.total === "number") {
          resp.total = Math.max(resp.data.length, resp.total - (beforeLen - resp.data.length));
        }
      }"""

    nav_bar_html = ""
    nav_attach_js = ""
    if show_nav_bar:
        nav_bar_html = f"""
  {{{{ record_navigation_bar(
    mode="grid",
    caption={json.dumps(nav_caption)},
    nav_id={json.dumps(nav_id)},
    can_add=can_edit,
    new_url={json.dumps(can_add_url)},
    grid_selector={json.dumps(f"#{grid_id}")},
    api_url={json.dumps(api_url)},
  ) }}}}"""
        nav_attach_js = f"""
  if (window.MigShell && window.MigShell.attachGridRecordNav) {{
    window.MigShell.attachGridRecordNav(grid, {json.dumps(f"#{nav_id}")}, {{apiUrl: apiUrl, pageSize: 100}});
  }}"""

    return f"""<div class="mig-grid-access-nav">
  <div id="{grid_id}" class="tabulator"></div>{nav_bar_html}
</div>
<script>
(function () {{
  const gridId = {json.dumps(grid_id)};
  const apiUrl = {json.dumps(api_url)};
  const columns = {cols_json};
  const lookupOpts = {{{{ lookup_options | default({{}}) | tojson }}}};
  Object.keys(lookupOpts || {{}}).forEach(function (attr) {{
    const map = {{}};
    (lookupOpts[attr] || []).forEach(function (pair) {{
      if (Array.isArray(pair) && pair.length >= 2) map[String(pair[0])] = String(pair[1]);
    }});
    columns.forEach(function (c) {{
      if (c && c.field === attr && Object.keys(map).length > 0) {{
        delete c.hozAlign;
        delete c.cssClass;
        c.formatter = function (cell) {{
          const v = cell.getValue();
          if (v === null || v === undefined || v === "") return "";
          return map[String(v)] || String(v);
        }};
      }}
    }});
  }});
  const filterField = {{{{ filter_field | default('') | tojson }}}};
  const filterValue = {{{{ filter_value | default('') | tojson }}}};
  const initFilters = (filterField && filterValue !== "") ? [{{field: filterField, type: "=", value: filterValue}}] : [];

  let grid = null;
  const gridOpts = {{
    ajaxURL: apiUrl,
    ajaxResponse: function (_url, _params, resp) {{{retired_filter_js}
      if (grid && grid._migRecordNavUpdateMeta) grid._migRecordNavUpdateMeta(resp);
      return resp;
    }},
    layout: "fitDataFill",
    resizableColumns: true,
    headerTooltip: true,
    height: {json.dumps(height_expr)},
    pagination: true,
    paginationMode: "remote",
    paginationSize: 100,
    filterMode: "remote",
    sortMode: "remote",
    initialFilter: initFilters,
    headerFilterLiveFilterDelay: 250,
    columns: columns,
  }};
  grid = (window.MigShell && window.MigShell.mountTabulator)
    ? window.MigShell.mountTabulator("#{grid_id}", gridOpts)
    : new Tabulator("#{grid_id}", gridOpts);{nav_attach_js}{row_click_js}
}})();
</script>"""


def generate_form_template(ir: dict[str, Any], form_obj: dict[str, Any]) -> str:
    prefix = ir["app"]["mount_prefix"]
    fslug = form_obj["slug"]
    tslug = form_obj.get("resolved_table_slug")
    tbl = next((t for t in ir["tables"] if t["slug"] == tslug), None) if tslug else None
    layout_mode = form_obj.get("layout_mode", "grid")
    default_view = int(form_obj.get("default_view", 0))
    split_orient = int(form_obj.get("split_form_orientation", 1))
    tabs: list[str] = form_obj.get("tabs", [])

    vis_controls = [c for c in form_obj.get("controls", []) if c.get("visible", True)]
    vis_header_controls = [c for c in form_obj.get("header_controls", []) if c.get("visible", True)]
    vis_labels = [lb for lb in form_obj.get("labels", []) if lb.get("visible", True)]
    vis_shapes = [sh for sh in form_obj.get("shapes", []) if sh.get("visible", True)]
    vis_images = [im for im in form_obj.get("images", []) if im.get("visible", True)]
    vis_subforms = [sf for sf in form_obj.get("subforms", []) if sf.get("visible", True)]
    vis_buttons = [b for b in form_obj.get("buttons", []) if b.get("visible", True)]

    if not vis_controls and not vis_labels and not vis_subforms and tbl:
        for idx, c in enumerate(col for col in tbl["columns"] if not col["is_identity"]):
            col_slot = idx % 2
            row_slot = (idx // 2) + 1
            vis_controls.append(
                {
                    "control_type": "ComboBox" if c["value_list"] else "TextBox",
                    "widget_type": "checkbox"
                    if c["boolean_neg1_to_1"]
                    else ("select" if c["value_list"] else ("date" if c["py_type"] == "datetime" else ("number" if c["py_type"] in ("int", "Decimal", "float") else "text"))),
                    "textarea_rows": 1,
                    "attr_name": c["attr_name"],
                    "caption": c["label"],
                    "section": "Detail",
                    "tab_name": None,
                    "detail_band": "body",
                    "visible": True,
                    "py_type": c["py_type"],
                    "nullable": c["nullable"],
                    "boolean_neg1_to_1": c["boolean_neg1_to_1"],
                    "value_list": c["value_list"],
                    "lookup_source": None,
                    "option_buttons": [],
                    "left_px": 20 + col_slot * 340,
                    "top_px": 20 + (row_slot - 1) * 44,
                    "width_px": 280,
                    "height_px": 28,
                    "label_geom": None,
                    "grid_col_start": 1 + col_slot * 6,
                    "grid_col_end": 7 + col_slot * 6,
                    "grid_row_start": row_slot,
                    "grid_row_end": row_slot + 1,
                }
            )

    # FIND-036 / FIND-038: Never inject synthetic "Table Grid" links or synthetic form headers/footers.
    back_link = ""
    close_target_form_slug: str | None = form_obj.get("close_target_form_slug")
    show_record_nav = bool(form_obj.get("navigation_buttons", True))
    allow_additions = bool(form_obj.get("allow_additions", True))
    nav_caption = html_lib.escape(str(form_obj.get("navigation_caption") or "Record").rstrip(":"))
    detail_pane_hidden = bool(form_obj.get("detail_pane_hidden", False))
    detail_form_slug = form_obj.get("detail_form_slug")
    fw_px = int(form_obj.get("form_width_px") or 800)
    secs = form_obj.get("sections") or {}
    view_badge = {0: "Single Form", 1: "Continuous Form", 2: "Datasheet Form", 5: "Split Form"}.get(default_view, "Bound Form")

    def _render_canvas_items_in_box(
        *,
        s_shapes: list[dict[str, Any]],
        s_images: list[dict[str, Any]],
        s_labels: list[dict[str, Any]],
        s_hdr_ctrls: list[dict[str, Any]],
        s_ctrls: list[dict[str, Any]],
        s_btns: list[dict[str, Any]],
        s_sfs: list[dict[str, Any]],
        offset_x: int = 0,
        offset_y: int = 0,
        stretch_container: bool = False,
        grid_selector: str | None = None,
        api_url: str | None = None,
        save_close_form_id: str | None = None,
    ) -> list[str]:
        out: list[str] = []
        # 1. Shapes (Rectangles & Lines)
        for sh in s_shapes:
            sh_w = int(sh.get("width_px", 0))
            sh_h = int(sh.get("height_px", 0))
            bw = int(sh.get("border_width", 0))
            bcol = sh.get("border_color") or "#d4d4d8"
            bg = sh.get("back_color")
            if sh_h == 0 or (sh.get("shape_type") == "Line" and sh_h <= 2):
                pos = _pos_style(sh, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=max(1, bw))
                out.append(f'<div class="mig-acc-shape" style="{pos}border-top:{max(1, bw)}px solid {bcol};"></div>')
            elif sh_w == 0 or (sh.get("shape_type") == "Line" and sh_w <= 2):
                pos = _pos_style(
                    {**sh, "width_px": max(1, bw)},
                    fw_px,
                    offset_x=offset_x,
                    offset_y=offset_y,
                    stretch_container=stretch_container,
                    min_h=1,
                )
                out.append(f'<div class="mig-acc-shape" style="{pos}border-left:{max(1, bw)}px solid {bcol};"></div>')
            else:
                pos = _pos_style(sh, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=1)
                bg_css = f"background-color:{bg};" if bg else ""
                bd_css = f"border:{bw}px solid {bcol};" if bw > 0 and sh.get("border_color") else ""
                if bg_css or bd_css:
                    out.append(f'<div class="mig-acc-shape" style="{pos}{bg_css}{bd_css}"></div>')

        # 2. Embedded Images (decoded PNG/BMP data URIs)
        for im in s_images:
            pos = _pos_style(im, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container)
            fit = "fill" if int(im.get("size_mode", 3)) == 1 else "contain"
            out.append(
                f'<img class="mig-acc-image" src="{im["data_uri"]}" alt="" '
                f'style="{pos}object-fit:{fit};">'
            )

        # 3. Standalone Labels (including Auto_Title0)
        for lb in s_labels:
            pos = _pos_style(lb, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=18)
            fsize = _access_pt_to_px(lb.get("font_size"), 10)
            fw = int(lb.get("font_weight") or 400)
            ff_css = _access_font_css(lb.get("font_name"))
            fg_css = f"color:{lb['fore_color']};" if lb.get("fore_color") else ""
            bg_css = f"background-color:{lb['back_color']};" if lb.get("back_color") else ""
            ta = {1: "left", 2: "center", 3: "right"}.get(int(lb.get("text_align") or 1), "left")
            under = "text-decoration:underline;" if lb.get("font_underline") else ""
            lb_name = str(lb.get("name") or "")
            lb_caption_html = html_lib.escape(str(lb["caption"]))
            _dyn_labels = form_obj.get("dynamic_labels") or {}
            if lb_name in _dyn_labels:
                lb_caption_html = str(_dyn_labels[lb_name])
            _ctrl_styles = form_obj.get("control_styles") or {}
            _extra_lbl_css = str(_ctrl_styles.get(lb_name) or "")
            out.append(
                f'<div class="mig-canvas-item mig-canvas-label" '
                f'style="{pos}{ff_css}font-size:{fsize}px;font-weight:{fw};{fg_css}{bg_css}text-align:{ta};{under}{_extra_lbl_css}">'
                f'{lb_caption_html}</div>'
            )

        # 4. Unbound FormHeader Controls (Search Box, Show Retired, Go To Contact)
        for hc in s_hdr_ctrls:
            role = hc.get("role", "unbound")
            lg = hc.get("label_geom")
            hc_id = f"hdr-{fslug}-{_safe_dom_id(str(hc.get('name') or role))}"
            if hc.get("control_type") == "OptionGroup" and hc.get("option_buttons"):
                gpos = _pos_style(hc, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=24)
                gbg = hc.get("back_color") or "#454142"
                gfg = hc.get("fore_color") or "#ffffff"
                opts_html = []
                for idx_o, opt in enumerate(hc.get("option_buttons") or []):
                    oval = html_lib.escape(str(opt.get("value") or idx_o + 1))
                    olbl = html_lib.escape(str(opt.get("label") or oval))
                    checked = " checked" if idx_o == 0 else ""
                    opts_html.append(
                        f'<label class="mig-filter-opt" style="color:{gfg} !important;font-size:13px;display:inline-flex;align-items:center;gap:4px;">'
                        f'<input type="radio" name="filter_grp_{fslug}" value="{oval}"{checked}> {olbl}</label>'
                    )
                out.append(
                    f'<div class="mig-filter-group mig-canvas-item" data-mig-filter-group="{fslug}" '
                    f'style="{gpos}display:flex;align-items:center;gap:14px;background:{gbg};color:{gfg};padding:0 8px;font-size:12px;">'
                    f'<span class="mig-filter-label">{html_lib.escape(str(hc.get("caption") or "Filter by:"))}</span>'
                    + "".join(opts_html)
                    + "</div>"
                )
                continue
            if lg:
                lg_pos = _pos_style(lg, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=18)
                lg_font = _access_font_css(lg.get("font_name"))
                lg_size = _access_pt_to_px(lg.get("font_size"), 10)
                lg_fg = f"color:{lg['fore_color']};" if lg.get("fore_color") else ""
                out.append(
                    f'<label for="{hc_id}" class="mig-acc-field-label" '
                    f'style="{lg_pos}{lg_font}font-size:{lg_size}px;{lg_fg}">'
                    f'{html_lib.escape(str(hc.get("caption") or ""))}</label>'
                )
            if role == "search_box" and grid_selector and api_url:
                pos = _pos_style(hc, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=20)
                ph = html_lib.escape(str(hc.get("placeholder") or "Search"))
                tip = html_lib.escape(str(hc.get("tooltip") or "Search the list"))
                fg = f"color:{hc['fore_color']} !important;" if hc.get("fore_color") else ""
                tr_cls = " is-transparent" if int(hc.get("back_style", 1)) == 0 else ""
                out.append(
                    f'<input id="{hc_id}" type="text" autocomplete="off" data-acc-header-role="search_box" '
                    f'class="mig-canvas-item mig-canvas-input{tr_cls}" style="{pos}{fg}" '
                    f'placeholder="{ph}" title="{tip}" '
                    f"oninput='clearTimeout(this._t);var el=this;this._t=setTimeout(function(){{window.MigShell&&window.MigShell.applyListHeaderControls({json.dumps(grid_selector)},{json.dumps(api_url)});}},250);' "
                    f"onkeydown='if(event.key===\"Enter\"){{event.preventDefault();window.MigShell&&window.MigShell.applyListHeaderControls({json.dumps(grid_selector)},{json.dumps(api_url)});}}'>"
                )
            elif role == "show_retired" and grid_selector and api_url:
                cb_l = max(0, int(hc.get("left_px", 0)) - offset_x)
                cb_t = max(0, int(hc.get("top_px", 0)) - offset_y)
                tip = html_lib.escape(str(hc.get("tooltip") or "Show or hide retired records"))
                out.append(
                    f'<input id="{hc_id}" type="checkbox" data-acc-header-role="show_retired" '
                    f'class="mig-acc-checkbox" style="left:{cb_l}px;top:{cb_t}px;" title="{tip}" '
                    f"onchange='window.MigShell&&window.MigShell.applyListHeaderControls({json.dumps(grid_selector)},{json.dumps(api_url)})'>"
                )
            elif role == "go_to_record":
                pos = _pos_style(hc, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=22)
                out.append(
                    f'<select id="{hc_id}" aria-label="Go to record" class="mig-canvas-item mig-canvas-input" style="{pos}" '
                    f"onchange=\"if(this.value){{var u='{prefix}/forms/{fslug}/'+encodeURIComponent(this.value);if(window.MigShell&&window.MigShell.navigateActiveDocTab){{window.MigShell.navigateActiveDocTab(u);}}else{{window.location.href=u;}}}}\">"
                    f'<option value="">Go to...</option>'
                    f'{{% for pk_v, lbl_v in record_nav.options %}}'
                    f'<option value="{{{{ pk_v }}}}" {{% if rec_pk|string == pk_v|string %}}selected{{% endif %}}>{{{{ lbl_v }}}}</option>'
                    f'{{% endfor %}}</select>'
                )

        # 5. Bound Controls
        for c in s_ctrls:
            out.append(
                _render_canvas_control(
                    c,
                    fw_px=fw_px,
                    offset_x=offset_x,
                    offset_y=offset_y,
                    stretch_container=stretch_container,
                )
            )

        # 6. Embedded Subforms
        for sf in s_sfs:
            spos = _pos_style(sf, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container)
            sf_slug = sf["source_slug"]
            master_attr = sf.get("master_attr") or "id"
            child_fk = sf.get("child_fk_attr") or ""
            if child_fk:
                hx_url = f'{prefix}/forms/{sf_slug}?embedded=1&filter_field={child_fk}&filter_value={{{{ record.get("{master_attr}", "") }}}}'
                out.append(
                    f'<div class="mig-acc-subform" style="{spos}">'
                    f'{{% if record.get("{master_attr}") is not none %}}'
                    f'<div hx-get="{hx_url}" hx-target="this" hx-trigger="load" hx-swap="innerHTML"></div>'
                    f'{{% else %}}<div class="mig-doc-loading">Save or select a record to view {html_lib.escape(str(sf["source_object"]))}.</div>{{% endif %}}</div>'
                )
            else:
                out.append(
                    f'<div id="subform-host-{fslug}" class="mig-acc-subform" style="{spos}" '
                    f'hx-get="{prefix}/forms/{sf_slug}?embedded=1" hx-target="this" hx-trigger="load" hx-swap="innerHTML"></div>'
                )

        # 7. CommandButtons (detecting icon overlap on left edge for transparent Access buttons)
        for b in s_btns:
            bpos = _pos_style(b, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=24)
            overlap_px = 0
            if b.get("caption") and int(b.get("back_style", 1)) == 0:
                bl, bt, bw_px = int(b.get("left_px", 0)), int(b.get("top_px", 0)), int(b.get("width_px", 0))
                for im in s_images:
                    il, it_, iw = int(im.get("left_px", 0)), int(im.get("top_px", 0)), int(im.get("width_px", 0))
                    if abs(it_ - bt) <= 10 and (bl - 6) <= il <= (bl + 12) and iw < (bw_px - 10):
                        overlap_px = max(overlap_px, (il - bl) + iw)
            out.append(
                _render_form_button(
                    b,
                    prefix=prefix,
                    fslug=fslug,
                    tslug=tslug,
                    close_target_form_slug=close_target_form_slug,
                    extra_cls="mig-canvas-item",
                    style_attr=bpos,
                    canvas_mode=True,
                    grid_selector=grid_selector,
                    api_url=api_url,
                    overlap_icon_px=overlap_px,
                    save_close_form_id=save_close_form_id,
                )
            )
        return out

    def _canvas_sec_html(
        sec_key: str,
        *,
        stretch_container: bool = False,
        grid_selector: str | None = None,
        api_url: str | None = None,
        save_close_form_id: str | None = None,
    ) -> str:
        smeta = secs.get(sec_key) or {}
        if not smeta.get("visible", True):
            return ""
        sec_h = int(smeta.get("height_px") or 0)
        s_shapes = [sh for sh in vis_shapes if sh["section"] == sec_key and sh.get("tab_name") is None]
        s_images = [im for im in vis_images if im["section"] == sec_key and im.get("tab_name") is None]
        s_labels = [lb for lb in vis_labels if lb["section"] == sec_key and lb.get("tab_name") is None]
        s_hdr_ctrls = [hc for hc in vis_header_controls if hc["section"] == sec_key]
        s_ctrls = [c for c in vis_controls if c["section"] == sec_key and c.get("tab_name") is None]
        s_btns = [b for b in vis_buttons if b["section"] == sec_key and b.get("tab_name") is None]
        s_sfs = [sf for sf in vis_subforms if sf["section"] == sec_key and sf.get("tab_name") is None]
        has_tabs = sec_key == "Detail" and bool(tabs)
        if not (s_shapes or s_images or s_labels or s_hdr_ctrls or s_ctrls or s_btns or s_sfs or has_tabs):
            return ""
        sec_h = max(sec_h, 24)
        items_out = _render_canvas_items_in_box(
            s_shapes=s_shapes,
            s_images=s_images,
            s_labels=s_labels,
            s_hdr_ctrls=s_hdr_ctrls,
            s_ctrls=s_ctrls,
            s_btns=s_btns,
            s_sfs=s_sfs,
            stretch_container=stretch_container,
            grid_selector=grid_selector,
            api_url=api_url,
            save_close_form_id=save_close_form_id,
        )
        if has_tabs:
            tctl = form_obj.get("tab_ctl") or {
                "left_px": 16,
                "top_px": 48,
                "width_px": fw_px - 32,
                "height_px": max(320, sec_h - 60),
            }
            tx, ty = int(tctl.get("left_px", 0)), int(tctl.get("top_px", 0))
            tw, th = int(tctl.get("width_px", fw_px - 32)), int(tctl.get("height_px", 360))
            tab_btns = "".join(
                f'<button type="button" class="mig-acc-tab-btn{" is-active" if i == 0 else ""}" '
                f'role="tab" aria-selected="{"true" if i == 0 else "false"}" '
                f'data-mig-tab-target="tab-{fslug}-{i}" onclick="window.MigShell && window.MigShell.activateTab(this)">'
                f"{html_lib.escape(t)}</button>"
                for i, t in enumerate(tabs)
            )
            tab_panels: list[str] = []
            for i, tname in enumerate(tabs):
                p_items = _render_canvas_items_in_box(
                    s_shapes=[sh for sh in vis_shapes if sh.get("tab_name") == tname],
                    s_images=[im for im in vis_images if im.get("tab_name") == tname],
                    s_labels=[lb for lb in vis_labels if lb.get("tab_name") == tname],
                    s_hdr_ctrls=[],
                    s_ctrls=[c for c in vis_controls if c.get("tab_name") == tname],
                    s_btns=[b for b in vis_buttons if b.get("tab_name") == tname],
                    s_sfs=[sf for sf in vis_subforms if sf.get("tab_name") == tname],
                    offset_x=tx,
                    offset_y=ty + 30,
                    stretch_container=False,
                    grid_selector=grid_selector,
                    api_url=api_url,
                    save_close_form_id=save_close_form_id,
                )
                hidden_attr = "" if i == 0 else ' hidden style="display:none;"'
                tab_panels.append(
                    f'<div class="mig-acc-tab-body" role="tabpanel" data-mig-tab-panel="tab-{fslug}-{i}"{hidden_attr}>'
                    + "\n      ".join(p_items)
                    + "</div>"
                )
            tpos = f"left:{tx}px;top:{ty}px;width:{tw}px;height:{th}px;"
            items_out.append(
                f'<div class="mig-acc-tabctl" data-mig-tab-group style="{tpos}">'
                f'<div class="mig-acc-tabstrip" role="tablist">{tab_btns}</div>'
                f'{"".join(tab_panels)}</div>'
            )

        bg_css = f"background-color:{smeta['back_color']};" if smeta.get("back_color") else ""
        w_css = f"width:100%;min-width:{fw_px}px;" if stretch_container else f"width:{fw_px}px;"
        hdr_cls = " mig-canvas-section-header" if sec_key == "FormHeader" else ""
        return (
            f'<div class="mig-canvas-section{hdr_cls}" style="{w_css}height:{sec_h}px;{bg_css}">\n    '
            + "\n    ".join(items_out)
            + "\n  </div>"
        )

    # ---- Mode 1a: True MS Access Continuous Subform (short Detail band; keep Mode 2 for table-backed hidden-detail Split Forms) ----
    _ARITH_CALC_RE = re.compile(
        r"^=\s*\[?([A-Za-z_][A-Za-z0-9_ ]*)\]?\s*([*+\-/])\s*\[?([A-Za-z_][A-Za-z0-9_ ]*)\]?\s*$"
    )
    detail_ctrls_c = [
        c
        for c in vis_controls
        if c.get("section") == "Detail"
        and (
            c.get("attr_name")
            or (
                c.get("is_calculated")
                and _ARITH_CALC_RE.match(str(c.get("control_source") or "").strip())
            )
        )
    ]
    if (
        form_obj.get("is_continuous")
        and not (
            default_view == 5
            and detail_pane_hidden
            and tbl is not None
            and not form_obj.get("resolved_query_slug")
        )
        and detail_ctrls_c
        and (form_obj.get("resolved_query_slug") or tbl is not None)
    ):
        grid_id_c = f"grid-form-{fslug}"
        hdr_labels_c = [lb for lb in vis_labels if lb.get("section") == "FormHeader" and not lb.get("is_title")]
        col_defs_c: list[dict[str, Any]] = []
        title_overrides = form_obj.get("column_titles") or {}
        _col_by_attr_c = {c["attr_name"]: c for c in tbl["columns"]} if tbl else {}
        _ctrl_name_to_attr_c: dict[str, str] = {}
        for _c in detail_ctrls_c:
            if _c.get("attr_name") and _c.get("name"):
                _raw_cn = str(_c["name"]).strip()
                _snake_cn = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", _raw_cn).lower().replace(" ", "_")
                _ctrl_name_to_attr_c[_raw_cn.lower()] = str(_c["attr_name"])
                _ctrl_name_to_attr_c[_snake_cn] = str(_c["attr_name"])
        _ctrls_ordered = (
            detail_ctrls_c
            if form_obj.get("detail_pane_hidden")
            else sorted(detail_ctrls_c, key=lambda c: int(c.get("left_px") or 0))
        )
        for ctrl in _ctrls_ordered:
            _calc_match = (
                _ARITH_CALC_RE.match(str(ctrl.get("control_source") or "").strip())
                if (not ctrl.get("attr_name") and ctrl.get("is_calculated"))
                else None
            )
            if _calc_match:
                _cname_base = _calc_attr_name(str(ctrl.get("name") or "")) or "calc_col"
                attr = f"__calc_{_cname_base}"
            else:
                attr = str(ctrl["attr_name"])
            if ctrl.get("column_hidden") and form_obj.get("detail_pane_hidden"):
                is_hidden_col = True
            else:
                is_hidden_col = False
            title = title_overrides.get(attr) if not form_obj.get("detail_pane_hidden") else None
            if not title and form_obj.get("detail_pane_hidden"):
                title = str(ctrl.get("caption") or attr)
            if not title:
                best_lb = None
                best_dx = 9999
                for lb in hdr_labels_c:
                    dx = abs(int(lb.get("left_px") or 0) - int(ctrl.get("left_px") or 0))
                    if dx < best_dx:
                        best_dx = dx
                        best_lb = lb
                if best_lb is not None and best_dx <= 120:
                    title = str(best_lb.get("caption") or attr)
                else:
                    title = str(ctrl.get("caption") or attr)
            w_px = int(ctrl.get("column_width_px") or ctrl.get("width_px") or 100)
            w_px = max(64, w_px)
            _cmeta = _col_by_attr_c.get(attr)
            _cfmt = str(ctrl.get("format") or "").lower()
            is_money = (
                (_cmeta is not None and _cmeta.get("access_type") == "Currency")
                or ("currency" in _cfmt)
                or ("$" in _cfmt)
                or (
                    _calc_match is not None
                    and any(k in title.lower() or k in attr.lower() for k in ("price", "total", "amount", "cost"))
                )
            )
            is_date = (
                (_cmeta is not None and _cmeta.get("py_type") in ("date", "datetime"))
                or ("date" in _cfmt)
                or attr.endswith("_date")
                or attr.endswith("_on")
            )
            is_bool = bool(
                (_cmeta is not None and _cmeta.get("boolean_neg1_to_1"))
                or ctrl.get("boolean_neg1_to_1")
                or ctrl.get("control_type") == "CheckBox"
            )
            is_rich = bool(ctrl.get("rich_text") or (_cmeta is not None and _cmeta.get("is_free_text")))
            cdef: dict[str, Any] = {
                "title": title,
                "field": attr,
                "width": w_px,
                "minWidth": max(48, min(w_px, 120)),
                "headerTooltip": True,
                "migFormat": "bool" if is_bool else ("money" if is_money else ("date" if is_date else ("richtext" if is_rich else ""))),
            }
            if _calc_match:
                _lhs_raw = _calc_match.group(1).strip()
                _rhs_raw = _calc_match.group(3).strip()
                _lhs_snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", _lhs_raw).lower().replace(" ", "_")
                _rhs_snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", _rhs_raw).lower().replace(" ", "_")
                _lhs_attr = _ctrl_name_to_attr_c.get(_lhs_raw.lower()) or _ctrl_name_to_attr_c.get(_lhs_snake) or _lhs_snake
                _rhs_attr = _ctrl_name_to_attr_c.get(_rhs_raw.lower()) or _ctrl_name_to_attr_c.get(_rhs_snake) or _rhs_snake
                cdef["migCalc"] = {"left": _lhs_attr, "op": _calc_match.group(2), "right": _rhs_attr}
                cdef["hozAlign"] = "right"
            else:
                cdef["editor"] = "input"
            if is_bool:
                cdef["hozAlign"] = "center"
                cdef["headerHozAlign"] = "center"
            if is_hidden_col:
                cdef["visible"] = False
            col_defs_c.append(cdef)
        _grid_sel_c = f"#grid-form-{fslug}"
        _api_u_c = f"{prefix}/api/tables/{tslug}" if tslug else ""
        hdr_canvas_c = _canvas_sec_html(
            "FormHeader", stretch_container=True, grid_selector=_grid_sel_c, api_url=_api_u_c
        )
        footer_canvas_c = _canvas_sec_html("FormFooter", stretch_container=True)
        cols_json_c = json.dumps(col_defs_c, indent=2)
        is_split_ds = bool(form_obj.get("detail_pane_hidden"))
        grid_height_c = (
            str(form_obj.get("grid_height"))
            if form_obj.get("grid_height")
            else ("calc(100vh - 310px)" if is_split_ds else "340px")
        )
        if form_obj.get("show_grid_header") is not None:
            _tabulator_header_visible = bool(form_obj["show_grid_header"])
        elif is_split_ds:
            _tabulator_header_visible = True
        else:
            _aligned_hdr_labels = sum(
                1
                for lb in hdr_labels_c
                if any(
                    abs(int(lb.get("left_px") or 0) - int(c.get("left_px") or 0)) <= 60
                    for c in _ctrls_ordered
                )
            )
            _tabulator_header_visible = _aligned_hdr_labels < 2
        _detail_form_c = str(form_obj.get("detail_form_slug") or "")
        _detail_pk_c = (
            str(form_obj.get("detail_pk_attr") or "")
            or (tbl["pk_columns"][0].lower() if tbl else "")
            or next((str(c["attr_name"]) for c in _ctrls_ordered if str(c["attr_name"]).endswith("_id") or str(c["attr_name"]) == "id"), "")
        )
        _ogm_json_c = json.dumps(form_obj.get("option_group_modes"))
        _totals_row_html = (
            '<div class="mig-acc-totals-row" style="padding:4px 10px;font-weight:700;font-size:13px;background:#f3f4f6;border-top:1px solid #d1d5db;">'
            'Total <span data-mig-totals-count>&mdash;</span></div>'
            if bool(form_obj.get("totals_row"))
            else ""
        )
        _record_nav_html = ""
        if show_record_nav:
            _record_nav_html = f"""
  {{{{ record_navigation_bar(
    mode="grid",
    caption={json.dumps(str(form_obj.get('navigation_caption') or 'Record').rstrip(':'))},
    nav_id={json.dumps('nav-form-' + fslug)},
    grid_selector={json.dumps('#' + grid_id_c)},
    can_add=False,
  ) }}}}"""
        return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% if not embedded %}}<span class="mig-page-title" hidden>{{{{ form_meta.label }}}}</span>{{% endif %}}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
<div class="mig-canvas-scroll">
  <div class="mig-acc-form-frame is-full-width" style="min-width:{fw_px}px;">
    {hdr_canvas_c}
    <div class="mig-continuous-grid" style="background:#ffffff;">
      <div id="{grid_id_c}" class="tabulator"></div>
    </div>
    {_totals_row_html}
    {footer_canvas_c}
    {_record_nav_html}
  </div>
</div>
<script>
(function () {{
  const gridId = {json.dumps(grid_id_c)};
  const navId = {json.dumps('nav-form-' + fslug)};
  const isEmbeddedView = {{{{ 'true' if embedded else 'false' }}}};
  const baseGridHeight = {json.dumps(grid_height_c)};
  function resolveGridHeight() {{
    if (!isEmbeddedView) return baseGridHeight;
    const host = document.getElementById(gridId);
    const sub = host ? host.closest(".mig-acc-subform") : null;
    if (!sub) return baseGridHeight;
    const frame = sub.querySelector(".mig-acc-form-frame") || sub;
    const header = frame.querySelector(".mig-canvas-section-header");
    const sections = frame.querySelectorAll(".mig-canvas-section");
    const footer = sections.length > 1 ? sections[sections.length - 1] : null;
    const nav = sub.querySelector("[data-mig-record-nav-bar]");
    const used = (header ? header.offsetHeight : 0) + (footer ? footer.offsetHeight : 0) + (nav ? nav.offsetHeight : 0);
    return Math.max(72, Math.max(0, sub.clientHeight - used - 4));
  }}
  const allRows = {{{{ form_grid_rows | default([]) | tojson }}}};
  const altRows = {{{{ form_grid_rows_alt | default({{}}) | tojson }}}};
  const columns = {cols_json_c};
  const filterField = {{{{ filter_field | default('') | tojson }}}};
  const filterValue = {{{{ filter_value | default('') | tojson }}}};
  const formExtra = {{{{ form_extra | default({{}}) | tojson }}}};
  const optionGroupModes = {_ogm_json_c};
  const detailFormSlug = {json.dumps(_detail_form_c)};
  const detailPkAttr = {json.dumps(_detail_pk_c)};
  const fmtMoney = function (v) {{
    if (v === null || v === undefined || v === "") return "";
    const n = Number(v);
    if (isNaN(n)) return String(v);
    return new Intl.NumberFormat("en-US", {{style: "currency", currency: "USD"}}).format(n);
  }};
  const fmtDate = function (v) {{
    if (!v) return "";
    const s = String(v).slice(0, 10);
    const parts = s.split("-");
    if (parts.length === 3) return parts[2] + "/" + parts[1] + "/" + parts[0];
    return String(v);
  }};
  columns.forEach(function (c) {{
    const mf = c.migFormat;
    delete c.migFormat;
    const mc = c.migCalc;
    delete c.migCalc;
    if (mc && mc.left && mc.right) {{
      c.mutator = function (_val, data) {{
        if (!data) return null;
        const lv = data[mc.left];
        const rv = data[mc.right];
        if ((lv === null || lv === undefined || lv === "") && (rv === null || rv === undefined || rv === "")) return null;
        const a = Number(lv || 0);
        const b = Number(rv || 0);
        if (isNaN(a) || isNaN(b)) return null;
        if (mc.op === "*") return a * b;
        if (mc.op === "+") return a + b;
        if (mc.op === "-") return a - b;
        if (mc.op === "/") return b !== 0 ? a / b : null;
        return null;
      }};
    }}
    if (mf === "bool") c.formatter = "tickCross";
    else if (mf === "money") c.formatter = function (cell) {{ return fmtMoney(cell.getValue()); }};
    else if (mf === "date") c.formatter = function (cell) {{ return fmtDate(cell.getValue()); }};
    else if (mf === "richtext") c.formatter = "migRichText";
  }});
  const lookupOpts = {{{{ lookup_options | default({{}}) | tojson }}}};
  Object.keys(lookupOpts || {{}}).forEach(function (attr) {{
    const map = {{}};
    (lookupOpts[attr] || []).forEach(function (pair) {{
      if (Array.isArray(pair) && pair.length >= 2) map[String(pair[0])] = String(pair[1]);
    }});
    columns.forEach(function (c) {{
      if (c && c.field === attr && Object.keys(map).length > 0) {{
        delete c.hozAlign;
        delete c.cssClass;
        c.formatter = function (cell) {{
          const v = cell.getValue();
          if (v === null || v === undefined || v === "") return "";
          return map[String(v)] || String(v);
        }};
        c.sorter = function (a, b) {{
          const la = map[String(a)] || String(a);
          const lb = map[String(b)] || String(b);
          return la.localeCompare(lb);
        }};
        c.editor = "list";
        c.editorParams = {{ values: map, autocomplete: true, listOnEmpty: true }};
      }}
    }});
  }});
  const baseColumns = columns.map(function (c) {{ return Object.assign({{}}, c); }});
  function selectedGroupValue() {{
    const grp = document.querySelector('[data-mig-filter-group="{fslug}"]');
    const sel = grp ? grp.querySelector('input[type=radio]:checked') : null;
    return sel ? sel.value : "1";
  }}
  function applyOptionFilterRule(rows, rule) {{
    if (!rule || !rule.field) return rows;
    const fld = rule.field;
    const op = String(rule.op || "==");
    const target = rule.extra_key !== undefined ? formExtra[rule.extra_key] : rule.value;
    if (op === "last_n_days") {{
      const days = Number(rule.days || 30);
      const cutoff = Date.now() - days * 24 * 60 * 60 * 1000;
      return rows.filter(function (r) {{
        const t = new Date(r[fld]).getTime();
        return !isNaN(t) && t >= cutoff;
      }});
    }}
    if (rule.extra_key !== undefined && (target === null || target === undefined || target === "")) {{
      return [];
    }}
    return rows.filter(function (r) {{
      const rv = r[fld];
      if (op === "==") return String(rv) === String(target);
      if (op === "!=") return String(rv) !== String(target);
      if (op === ">") return Number(rv) > Number(target);
      if (op === ">=") return Number(rv) >= Number(target);
      if (op === "<") return Number(rv) < Number(target);
      if (op === "<=") return Number(rv) <= Number(target);
      if (op === "in" && Array.isArray(target)) return target.map(String).indexOf(String(rv)) >= 0;
      return true;
    }});
  }}
  function filteredRows() {{
    const fv = selectedGroupValue();
    if (optionGroupModes && optionGroupModes.mode === "query") {{
      if (Array.isArray(altRows[fv])) return altRows[fv].slice();
      return allRows.slice();
    }}
    let rows = allRows.slice();
    if (filterField && filterValue !== "") {{
      rows = rows.filter(function (r) {{ return String(r[filterField]) === String(filterValue); }});
    }}
    if (optionGroupModes && optionGroupModes.mode === "filter" && optionGroupModes.options) {{
      const rule = optionGroupModes.options[fv];
      if (rule) rows = applyOptionFilterRule(rows, rule);
    }}
    return rows;
  }}
  let grid = null;
  function updateAggregates(rows) {{
    const scope = document.getElementById(gridId) ? (document.getElementById(gridId).closest(".mig-acc-form-frame") || document) : document;
    const tcEl = scope.querySelector("[data-mig-totals-count]");
    if (tcEl) tcEl.textContent = String(rows.length);
    scope.querySelectorAll("[data-mig-aggregate]").forEach(function (el) {{
      const kind = el.getAttribute("data-mig-aggregate");
      if (kind === "count") {{
        el.textContent = String(rows.length);
        return;
      }}
      if (kind === "sum") {{
        const expr = el.getAttribute("data-mig-sum-expr");
        const fld = el.getAttribute("data-mig-sum-field");
        let sum = 0;
        rows.forEach(function (r) {{
          let val = 0;
          if (expr) {{
            const fs = expr.split("*");
            val = Number(r[fs[0]] || 0) * Number(r[fs[1]] || 0);
          }} else if (fld) {{
            val = Number(r[fld] || 0);
          }}
          if (!isNaN(val)) sum += val;
        }});
        const money = expr || (fld && (fld.indexOf("total") >= 0 || fld.indexOf("price") >= 0));
        el.textContent = money ? fmtMoney(sum) : String(Math.round(sum * 100) / 100);
      }}
    }});
  }}
  function mountContinuous() {{
    const fv = selectedGroupValue();
    const rowsData = filteredRows();
    updateAggregates(rowsData);
    const activeColumns = baseColumns.map(function (c) {{ return Object.assign({{}}, c); }});
    const optCfg = optionGroupModes && optionGroupModes.options ? optionGroupModes.options[fv] : null;
    if (optCfg && optCfg.column_swaps) {{
      activeColumns.forEach(function (c) {{
        const swap = optCfg.column_swaps[c.field];
        if (swap) {{
          if (swap.field) c.field = swap.field;
          if (swap.title) c.title = swap.title;
        }}
      }});
    }}
    const opts = {{
      data: rowsData,
      layout: "fitDataFill",
      resizableColumns: true,
      headerTooltip: true,
      headerVisible: {json.dumps(_tabulator_header_visible)},
      height: resolveGridHeight(),
      placeholder: "No rows.",
      columns: activeColumns,
    }};
    grid = (window.MigShell && window.MigShell.mountTabulator)
      ? window.MigShell.mountTabulator("#" + gridId, opts)
      : new Tabulator("#" + gridId, opts);
    if (window.MigShell && window.MigShell.attachGridRecordNav) {{
      window.MigShell.attachGridRecordNav(grid, "#" + navId, {{apiUrl: "", pageSize: 100}});
      if (grid._migRecordNavUpdateMeta) {{
        grid._migRecordNavUpdateMeta({{data: rowsData, last_row: rowsData.length, last_page: 1}});
      }}
    }}
    const grp = document.querySelector('[data-mig-filter-group="{fslug}"]');
    if (grp && !grp.dataset.migBound) {{
      grp.dataset.migBound = "1";
      grp.querySelectorAll('input[type=radio]').forEach(function (rb) {{
        rb.addEventListener('change', mountContinuous);
      }});
    }}
    if (detailFormSlug && detailPkAttr) {{
      const _openDetailRow = function (e, row) {{
        if (e && e.target && e.target.closest && e.target.closest(".mig-row-sel-col, .tabulator-row-selection-checkbox")) {{
          return;
        }}
        const d = row.getData() || {{}};
        const pkVal = d[detailPkAttr];
        if (pkVal !== undefined && pkVal !== null && pkVal !== "") {{
          const url = {json.dumps(prefix)} + "/forms/" + encodeURIComponent(detailFormSlug) + "/" + encodeURIComponent(pkVal);
          if (window.MigShell && window.MigShell.openDocTab) window.MigShell.openDocTab({{url: url, key: "forms:" + detailFormSlug, kind: "forms", forceReload: true}});
          else window.location.href = url;
        }}
      }};
      grid.on("rowDblClick", _openDetailRow);
      grid.on("rowClick", _openDetailRow);
    }}
  }}
  mountContinuous();
}})();
</script>
{{% endblock %}}
"""

    # ---- Mode 1: Pure Datasheet / Continuous Form (DefaultView 1 or 2) ----
    if default_view in (1, 2) and tbl is not None:
        grid_sel = f"#grid-form-{fslug}"
        api_u = f"{prefix}/api/tables/{tslug or tbl['slug']}"
        hdr_canvas = _canvas_sec_html("FormHeader", stretch_container=True, grid_selector=grid_sel, api_url=api_u) if layout_mode == "canvas" else ""
        ds_html = _generate_datasheet_section(
            prefix=prefix,
            fslug=fslug,
            tslug=tslug or tbl["slug"],
            tbl=tbl,
            height_expr="320px",
            form_obj=form_obj,
            click_opens_form=False,
            dblclick_opens_form=bool(detail_form_slug),
            click_target_form_slug=detail_form_slug,
            show_nav_bar=show_record_nav,
            nav_caption=str(form_obj.get("navigation_caption") or "Record").rstrip(":"),
        )
        hdr_block = (
            f'{{% if not embedded %}}<span class="mig-page-title" hidden>{{{{ form_meta.label }}}}</span>{{% endif %}}\n<div class="mig-acc-form-frame is-full-width">\n  {hdr_canvas}\n</div>'
            if hdr_canvas
            else f'{{% if not embedded %}}\n{{% call page_header(form_meta.label, "{view_badge}") %}}\n  {back_link}\n{{% endcall %}}\n{{% endif %}}'
        )
        return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{hdr_block}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
<div class="mig-card" style="padding:0.4rem;">
  {ds_html}
</div>
{{% endblock %}}
"""

    # ---- Mode 2: Hidden-Detail Split/List Form (DefaultView 5 + detail_pane_hidden — e.g. Asset List, Contact List) ----
    if default_view == 5 and detail_pane_hidden and tbl is not None:
        grid_sel = f"#grid-form-{fslug}"
        api_u = f"{prefix}/api/tables/{tslug or tbl['slug']}"
        ds_html = _generate_datasheet_section(
            prefix=prefix,
            fslug=fslug,
            tslug=tslug or tbl["slug"],
            tbl=tbl,
            height_expr="calc(100vh - 245px)",
            form_obj=form_obj,
            click_opens_form=bool(detail_form_slug),
            click_target_form_slug=detail_form_slug,
            show_nav_bar=show_record_nav,
            nav_caption=str(form_obj.get("navigation_caption") or "Record").rstrip(":"),
            can_add_url=f"{prefix}/forms/{detail_form_slug}?mode=new" if (detail_form_slug and allow_additions) else "",
            has_show_retired=any(hc.get("role") == "show_retired" for hc in vis_header_controls),
        )
        if layout_mode == "canvas":
            hdr_canvas = _canvas_sec_html("FormHeader", stretch_container=True, grid_selector=grid_sel, api_url=api_u)
            return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% if not embedded %}}<span class="mig-page-title" hidden>{{{{ form_meta.label }}}}</span>{{% endif %}}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
<div class="mig-canvas-scroll">
  <div class="mig-acc-form-frame is-full-width" style="min-width:{fw_px}px;">
    {hdr_canvas}
    <div style="background:#ffffff;">
      {ds_html}
    </div>
  </div>
</div>
{{% endblock %}}
"""
        header_btns_g = [b for b in vis_buttons if b.get("section") == "FormHeader" and b.get("caption")]
        header_btns_html_g = "\n    ".join(
            _render_form_button(b, prefix=prefix, fslug=fslug, tslug=tslug, close_target_form_slug=close_target_form_slug, grid_selector=grid_sel, api_url=api_u)
            for b in header_btns_g
        )
        list_toolbar_html = (
            f'<div class="mig-form-header-bar">\n  <div class="mig-form-toolbar">\n    {header_btns_html_g}\n  </div>\n</div>'
            if header_btns_html_g
            else ""
        )
        return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% if not embedded %}}
{{% call page_header(form_meta.label, "List Datasheet") %}}
  {back_link}
{{% endcall %}}
{{% endif %}}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
{list_toolbar_html}
<div class="mig-card" style="padding:0.45rem;">
  {ds_html}
</div>
{{% endblock %}}
"""

    # ---- Mode 3: High-Fidelity Original MS Access Form Canvas (Default for Single & Visible-Detail Split Forms — FIND-038) ----
    if layout_mode == "canvas":
        form_id = f"bound-form-{fslug}"
        save_close_id = form_id if tbl is not None else None
        autosave_attr = ' data-autosave-on-close="true"' if (tbl is not None and not show_record_nav) else ""

        canvas_hdr = _canvas_sec_html("FormHeader", save_close_form_id=save_close_id)
        canvas_det = _canvas_sec_html("Detail", save_close_form_id=save_close_id)
        canvas_ftr = _canvas_sec_html("FormFooter", save_close_form_id=save_close_id)
        canvas_sections = "\n    ".join(s for s in (canvas_hdr, canvas_det, canvas_ftr) if s)

        fallback_title_hdr = (
            '{% if not embedded %}<span class="mig-page-title" hidden>{{ form_meta.label }}</span>{% endif %}'
            if canvas_hdr
            else f'{{% if not embedded %}}\n{{% call page_header(form_meta.label, "{view_badge}") %}}{{% endcall %}}\n{{% endif %}}'
        )

        bottom_nav_html = ""
        if tbl is not None and show_record_nav:
            raw_cap = str(form_obj.get("navigation_caption") or "Record").rstrip(":")
            can_add_expr = "can_edit" if allow_additions else "False"
            bottom_nav_html = f"""{{{{ record_navigation_bar(
      mode="form",
      caption={json.dumps(raw_cap)},
      nav_id="nav-form-{fslug}",
      form_base_url="{prefix}/forms/{fslug}",
      record_nav=record_nav,
      can_add={can_add_expr},
      new_url="{prefix}/forms/{fslug}?mode=new",
    ) }}}}"""

        if default_view == 5 and not detail_pane_hidden and tbl is not None:
            ds_html = _generate_datasheet_section(
                prefix=prefix,
                fslug=fslug,
                tslug=tslug or tbl["slug"],
                tbl=tbl,
                height_expr="320px",
                form_obj=form_obj,
                click_opens_form=True,
                show_nav_bar=False,
            )
            orient_cls = {0: "mig-split-ds-top", 1: "mig-split-ds-bottom", 2: "mig-split-ds-left", 3: "mig-split-ds-right"}.get(split_orient, "mig-split-ds-bottom")
            form_block = f"""<div class="mig-split-pane-form">
    <div class="mig-acc-form-frame" style="width:{fw_px}px;">
      {canvas_sections}
      {bottom_nav_html}
    </div>
  </div>"""
            ds_block = f'<div class="mig-split-pane-datasheet"><div class="mig-card" style="padding:0.4rem;">{ds_html}</div></div>'
            split_inner = f"{ds_block}\n  {form_block}" if split_orient in (0, 2) else f"{form_block}\n  {ds_block}"
            body_html = f'<div class="mig-split-form {orient_cls}">\n  {split_inner}\n</div>'
        else:
            body_html = f"""<div class="mig-canvas-scroll">
    <div class="mig-acc-form-frame" style="width:{fw_px}px;">
      {canvas_sections}
      {bottom_nav_html}
    </div>
  </div>"""

        return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% set rec_pk = record.get(pk_attr) %}}
{fallback_title_hdr}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
{{% if errors %}}{{{{ alert_banner("error", "Please fix the highlighted fields", errors.values() | join(" · ")) }}}}{{% endif %}}
<form
  id="{form_id}"
  method="post"
  novalidate
  data-can-edit="{{{{ 'true' if can_edit else 'false' }}}}"{autosave_attr}
  action="{prefix}/forms/{fslug}{{% if rec_pk %}}/{{{{ rec_pk }}}}{{% endif %}}"
  hx-post="{prefix}/forms/{fslug}{{% if rec_pk %}}/{{{{ rec_pk }}}}{{% endif %}}"
  hx-target="{{% if embedded %}}closest .mig-acc-subform{{% else %}}#mig-workspace{{% endif %}}"
>
  <input type="hidden" name="csrf_token" value="{{{{ csrf_token | default('') }}}}">
  {{% if record.get("version") %}}<input type="hidden" name="version" value="{{{{ record.get('version') }}}}">{{% endif %}}
  {body_html}
</form>
{{% endblock %}}
"""

    # ---- Mode 4: Spatial 12-Column Grid Mode (Opt-In via ir_overrides.json layout_mode = "grid") ----
    header_btns = [b for b in vis_buttons if b.get("section") == "FormHeader" and b.get("caption")]
    detail_btns = [b for b in vis_buttons if b.get("section") != "FormHeader" and b.get("caption")]
    header_btns_html = "\n    ".join(
        _render_form_button(
            b,
            prefix=prefix,
            fslug=fslug,
            tslug=tslug,
            close_target_form_slug=close_target_form_slug,
        )
        for b in header_btns
    )
    record_nav_html = ""
    if tbl is not None and show_record_nav:
        new_btn_html = (
            f"""
      {{% if can_edit %}}
        <a class="mig-btn mig-btn-secondary" href="{prefix}/forms/{fslug}?mode=new" hx-get="{prefix}/forms/{fslug}?mode=new" hx-target="#mig-workspace">+ New</a>
      {{% endif %}}"""
            if allow_additions
            else ""
        )
        record_nav_html = f"""<div class="mig-record-nav">
      {{% if record_nav.prev_pk is not none %}}
        <a class="mig-btn mig-btn-ghost" href="{prefix}/forms/{fslug}/{{{{ record_nav.prev_pk }}}}" hx-get="{prefix}/forms/{fslug}/{{{{ record_nav.prev_pk }}}}" hx-target="#mig-workspace" hx-push-url="true">&lsaquo; Prev</a>
      {{% endif %}}
      <span>{{% if record_nav.pos %}}Record {{{{ record_nav.pos }}}} of {{{{ record_nav.total }}}}{{% else %}}New ({{{{ record_nav.total }}}} total){{% endif %}}</span>
      {{% if record_nav.next_pk is not none %}}
        <a class="mig-btn mig-btn-ghost" href="{prefix}/forms/{fslug}/{{{{ record_nav.next_pk }}}}" hx-get="{prefix}/forms/{fslug}/{{{{ record_nav.next_pk }}}}" hx-target="#mig-workspace" hx-push-url="true">Next &rsaquo;</a>
      {{% endif %}}
      {{% if record_nav.options %}}
      <select aria-label="Go to record" onchange="if(this.value){{var u='{prefix}/forms/{fslug}/'+encodeURIComponent(this.value);if(window.MigShell&&window.MigShell.navigateActiveDocTab){{window.MigShell.navigateActiveDocTab(u);}}else{{window.location.href=u;}}}}">
        <option value="">Go to record...</option>
        {{% for pk_v, lbl_v in record_nav.options %}}
        <option value="{{{{ pk_v }}}}" {{% if rec_pk|string == pk_v|string %}}selected{{% endif %}}>{{{{ lbl_v }}}}</option>
        {{% endfor %}}
      </select>
      {{% endif %}}{new_btn_html}
    </div>"""

    header_bar_html = ""
    if header_btns_html or record_nav_html:
        header_bar_html = f"""<div class="mig-form-header-bar">
  <div class="mig-form-toolbar">
    {header_btns_html}
  </div>
  {record_nav_html}
</div>"""
    pre_tab_html = _render_grid_items(
        controls=[c for c in vis_controls if c["section"] == "Detail" and c.get("tab_name") is None and c.get("detail_band") in ("pre_tab", "body")],
        labels=[lb for lb in vis_labels if lb["section"] == "Detail" and lb.get("tab_name") is None and not lb.get("is_title") and lb.get("detail_band") in ("pre_tab", "body")],
        subforms=[sf for sf in vis_subforms if sf["section"] == "Detail" and sf.get("tab_name") is None and sf.get("detail_band") in ("pre_tab", "body")],
        prefix=prefix,
    )
    post_tab_html = _render_grid_items(
        controls=[c for c in vis_controls if c["section"] == "Detail" and c.get("tab_name") is None and c.get("detail_band") == "post_tab"],
        labels=[lb for lb in vis_labels if lb["section"] == "Detail" and lb.get("tab_name") is None and not lb.get("is_title") and lb.get("detail_band") == "post_tab"],
        subforms=[sf for sf in vis_subforms if sf["section"] == "Detail" and sf.get("tab_name") is None and sf.get("detail_band") == "post_tab"],
        prefix=prefix,
    )

    tabs_section_html = ""
    if tabs:
        tab_btns = "".join(
            f'<button type="button" class="mig-tab{" is-active" if i == 0 else ""}" '
            f'role="tab" aria-selected="{"true" if i == 0 else "false"}" '
            f'data-mig-tab-target="tab-{fslug}-{i}" onclick="window.MigShell && window.MigShell.activateTab(this)">'
            f"{html_lib.escape(t)}</button>"
            for i, t in enumerate(tabs)
        )
        tab_panels: list[str] = []
        for i, tname in enumerate(tabs):
            panel_inner = _render_grid_items(
                controls=[c for c in vis_controls if c.get("tab_name") == tname],
                labels=[lb for lb in vis_labels if lb.get("tab_name") == tname],
                subforms=[sf for sf in vis_subforms if sf.get("tab_name") == tname],
                prefix=prefix,
            ) or '<p class="mig-page-subtitle">No bound controls on this tab.</p>'
            hidden_attr = "" if i == 0 else ' hidden style="display:none;"'
            tab_panels.append(
                f'<div class="mig-tab-panel" role="tabpanel" data-mig-tab-panel="tab-{fslug}-{i}"{hidden_attr}>\n  {panel_inner}\n</div>'
            )
        tabs_section_html = (
            f'<div data-mig-tab-group style="margin-top:0.65rem;">\n'
            f'  <div class="mig-tabs" role="tablist">{tab_btns}</div>\n  '
            + "\n  ".join(tab_panels)
            + "\n</div>"
        )

    footer_grid_html = _render_grid_items(
        controls=[c for c in vis_controls if c["section"] == "FormFooter"],
        labels=[lb for lb in vis_labels if lb["section"] == "FormFooter"],
        subforms=[sf for sf in vis_subforms if sf["section"] == "FormFooter"],
        prefix=prefix,
    )
    footer_section_html = ""
    if footer_grid_html:
        footer_section_html = (
            '<details class="mig-form-footer-section">\n'
            "  <summary>Additional Details (Form Footer)</summary>\n"
            f'  <div style="margin-top:0.65rem;">{footer_grid_html}</div>\n'
            "</details>"
        )

    detail_btns_html = ""
    if detail_btns:
        rendered_db = "\n      ".join(
            _render_form_button(
                b,
                prefix=prefix,
                fslug=fslug,
                tslug=tslug,
                close_target_form_slug=close_target_form_slug,
            )
            for b in detail_btns
        )
        detail_btns_html = f'<div class="mig-form-toolbar" style="margin-top:0.65rem;">\n      {rendered_db}\n    </div>'

    if not (pre_tab_html or tabs_section_html or post_tab_html or footer_section_html):
        pre_tab_html = '<p class="mig-page-subtitle">Unbound or display-only form (customize in Stage 4c).</p>'

    form_card_html = f"""<div class="mig-card">
  <form
    id="bound-form-{fslug}"
    method="post"
    novalidate
    action="{prefix}/forms/{fslug}{{% if rec_pk %}}/{{{{ rec_pk }}}}{{% endif %}}"
    hx-post="{prefix}/forms/{fslug}{{% if rec_pk %}}/{{{{ rec_pk }}}}{{% endif %}}"
    hx-target="#mig-workspace"
  >
    <input type="hidden" name="csrf_token" value="{{{{ csrf_token | default('') }}}}">
    {{% if record.get("version") %}}
    <input type="hidden" name="version" value="{{{{ record.get('version') }}}}">
    {{% endif %}}
    {pre_tab_html}
    {tabs_section_html}
    {post_tab_html}
    {footer_section_html}
    {detail_btns_html}
    {{% if can_edit %}}
    <div class="mig-form-footer">
      <button type="reset" class="mig-btn mig-btn-secondary">Reset</button>
      <button type="submit" class="mig-btn mig-btn-primary">Save</button>
    </div>
    {{% endif %}}
  </form>
</div>"""

    if default_view == 5 and tbl is not None:
        orient_cls = {
            0: "mig-split-ds-top",
            1: "mig-split-ds-bottom",
            2: "mig-split-ds-left",
            3: "mig-split-ds-right",
        }.get(split_orient, "mig-split-ds-bottom")
        ds_html = _generate_datasheet_section(
            prefix=prefix,
            fslug=fslug,
            tslug=tslug or tbl["slug"],
            tbl=tbl,
            height_expr="360px",
            form_obj=form_obj,
            click_opens_form=True,
        )
        body_html = f"""<div class="mig-split-form {orient_cls}">
  <div class="mig-split-pane-form">
    {form_card_html}
  </div>
  <div class="mig-split-pane-datasheet mig-card" style="padding:0.45rem;">
    {ds_html}
  </div>
</div>"""
    else:
        body_html = form_card_html

    return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, alert_banner %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% set rec_pk = record.get(pk_attr) %}}
{{% if not embedded %}}
{{% call page_header(form_meta.label, "{view_badge}") %}}
  {back_link}
{{% endcall %}}
{{% endif %}}

<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}
  {{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}
{{% endif %}}

{header_bar_html}
{body_html}
{{% endblock %}}
"""


def generate_query_template(ir: dict[str, Any], q_obj: dict[str, Any]) -> str:
    qslug = q_obj["slug"]
    return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ query_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
<span class="mig-page-title" hidden>{{{{ query_meta.label }}}}</span>
{{% if review_note %}}
  {{{{ alert_banner("info", "Stage 4a Review Note", review_note) }}}}
  <div class="mig-card">
    <strong>Transpiled SQL Preview</strong>
    <pre style="margin-top:0.5rem;overflow-x:auto;font-size:0.8rem;">{{{{ query_meta.transpiled_sql }}}}</pre>
  </div>
{{% else %}}
  <div class="mig-acc-form-frame is-full-width mig-grid-access-nav">
    <div id="grid-query-{qslug}" class="tabulator"></div>
    {{{{ record_navigation_bar(
      mode="grid",
      caption="Record",
      nav_id="nav-query-{qslug}",
      can_add=False,
      grid_selector="#grid-query-{qslug}",
    ) }}}}
  </div>
  <script>
  (function () {{
    const cols = {{{{ columns | tojson }}}}.map(function (c) {{
      const label = String(c).replace(/_/g, " ").replace(/\\b\\w/g, function (ch) {{ return ch.toUpperCase(); }});
      const minW = Math.max(95, Math.min(260, label.length * 8 + 38));
      return {{title: label, field: c, minWidth: minW, headerFilter: "input", headerTooltip: true, formatter: "migRichText"}};
    }});
    const rowsData = [
      {{% for r in rows %}}
      {{ {{% for c in columns %}}{{{{ c | tojson }}}}: {{{{ (r.get(c) if r.get(c) is not none else "") | string | tojson }}}}{{% if not loop.last %}}, {{% endif %}}{{% endfor %}} }}{{% if not loop.last %}},{{% endif %}}
      {{% endfor %}}
    ];
    const gridOpts = {{
      data: rowsData,
      layout: "fitDataFill",
      resizableColumns: true,
      headerTooltip: true,
      height: "calc(100vh - 235px)",
      placeholder: "No rows returned.",
      columns: cols,
    }};
    const grid = (window.MigShell && window.MigShell.mountTabulator)
      ? window.MigShell.mountTabulator("#grid-query-{qslug}", gridOpts)
      : new Tabulator("#grid-query-{qslug}", gridOpts);
    if (window.MigShell && window.MigShell.attachGridRecordNav) {{
      window.MigShell.attachGridRecordNav(grid, "#nav-query-{qslug}", {{apiUrl: "", pageSize: 100}});
    }}
  }})();
  </script>
{{% endif %}}
{{% endblock %}}
"""


def generate_report_template(ir: dict[str, Any], r_obj: dict[str, Any]) -> str:
    prefix = ir["app"]["mount_prefix"]
    rslug = r_obj["slug"]
    return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, empty_state %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ report.title }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% call page_header(report.title, "Generated " ~ report.generated_at_utc ~ " · " ~ report.total_rows ~ " record(s)") %}}
  <a class="mig-btn mig-btn-primary" href="{prefix}/reports/{rslug}/pdf" target="_blank">Download PDF</a>
  <a class="mig-btn mig-btn-secondary" href="{prefix}/reports/{rslug}/print" target="_blank">Print View</a>
{{% endcall %}}

{{% if report.total_rows == 0 %}}
  {{{{ empty_state("No records for report", "Load data via load_access_data.py or add records to preview this report.") }}}}
{{% elif report.layout_mode == "card" %}}
  <div class="report-card-list">
    {{% for band in report.bands %}}
      {{% for r in band.rows %}}
      {{% set disp = r.get("__disp", {{}}) %}}
      <article class="mig-card report-detail-card">
        {{% if report.columns and report.columns[0].is_wide %}}
        {{% set c0 = report.columns[0] %}}
        <div class="report-card-header">
          <span class="report-card-header-label">{{{{ c0.label }}}}</span>
          {{% if c0.drilldown and r.get(c0.drilldown.id_attr) is not none %}}
          <strong class="report-card-header-title"><a class="mig-open-link" data-mig-doc-tab-trigger data-tab-key="forms:{{{{ c0.drilldown.form_slug }}}}" data-tab-kind="forms" data-tab-force-reload="true" href="{prefix}/forms/{{{{ c0.drilldown.form_slug }}}}/{{{{ r.get(c0.drilldown.id_attr) }}}}" hx-get="{prefix}/forms/{{{{ c0.drilldown.form_slug }}}}/{{{{ r.get(c0.drilldown.id_attr) }}}}" hx-target="#mig-workspace" hx-push-url="true">{{{{ disp.get(c0.attr_name, "") }}}}</a></strong>
          {{% else %}}
          <strong class="report-card-header-title">{{{{ disp.get(c0.attr_name, "") }}}}</strong>
          {{% endif %}}
        </div>
        {{% endif %}}
        <div class="report-card-grid">
          {{% for c in report.columns %}}
            {{% if not (loop.first and c.is_wide) %}}
            <div class="report-card-field{{% if c.is_wide %}} report-card-wide{{% endif %}}">
              <span class="report-card-label">{{{{ c.label }}}}</span>
              <div class="report-card-val{{% if c.is_multiline %}} report-card-multiline{{% endif %}}{{% if c.format == 'currency' %}} mig-num{{% endif %}}">{{% if c.drilldown and r.get(c.drilldown.id_attr) is not none and disp.get(c.attr_name, "") %}}<a class="mig-open-link" data-mig-doc-tab-trigger data-tab-key="forms:{{{{ c.drilldown.form_slug }}}}" data-tab-kind="forms" data-tab-force-reload="true" href="{prefix}/forms/{{{{ c.drilldown.form_slug }}}}/{{{{ r.get(c.drilldown.id_attr) }}}}" hx-get="{prefix}/forms/{{{{ c.drilldown.form_slug }}}}/{{{{ r.get(c.drilldown.id_attr) }}}}" hx-target="#mig-workspace" hx-push-url="true">{{{{ disp.get(c.attr_name, "") }}}}</a>{{% else %}}{{{{ disp.get(c.attr_name, "") or "—" }}}}{{% endif %}}</div>
            </div>
            {{% endif %}}
          {{% endfor %}}
        </div>
      </article>
      {{% endfor %}}
    {{% endfor %}}
  </div>
{{% else %}}
  <div class="mig-card report-sheet" style="overflow-x:auto;">
    {{% if report.header_logo_uri or report.header_title %}}
    <div class="report-banner">
      {{% if report.header_logo_uri %}}<img class="report-banner-logo" src="{{{{ report.header_logo_uri }}}}" alt="">{{% endif %}}
      <div class="report-banner-text">
        <div class="report-banner-title">{{{{ report.header_title or report.title }}}}</div>
        {{% if report.header_subtitle %}}<div class="report-banner-subtitle">{{{{ report.header_subtitle }}}}</div>{{% endif %}}
      </div>
    </div>
    {{% endif %}}
    {{% for chart_svg in report.chart_svgs %}}
    <div class="report-chart-wrap">{{{{ chart_svg | safe }}}}</div>
    {{% endfor %}}
    <table class="report-table" style="width:100%;border-collapse:collapse;">
      <thead>
        <tr>
          {{% for c in report.columns %}}
          <th{{% if c.get("text_align") == "right" or c.py_type == "Decimal" %}} class="mig-num"{{% endif %}}>{{{{ c.label }}}}</th>
          {{% endfor %}}
        </tr>
      </thead>
      <tbody>
        {{% for band in report.bands %}}
          {{% if report.is_banded and report.show_group_header %}}
          <tr class="{{% if report.group_prefix_mode %}}report-alpha-header{{% else %}}report-group-header{{% endif %}}">
            <td colspan="{{{{ report.columns | length }}}}">
              {{% if report.group_prefix_mode %}}{{{{ band.group_key }}}}{{% else %}}{{{{ report.group_by_label }}}}: {{{{ band.group_key }}}} ({{{{ band.rows | length }}}}){{% endif %}}
            </td>
          </tr>
          {{% endif %}}
          {{% for r in band.rows %}}
          {{% set disp = r.get("__disp", {{}}) %}}
          <tr>
            {{% for c in report.columns %}}
            <td{{% if c.get("text_align") == "right" or c.py_type == "Decimal" %}} class="mig-num"{{% endif %}}>{{% if c.drilldown and r.get(c.drilldown.id_attr) is not none and disp.get(c.attr_name, "") %}}<a class="mig-open-link" data-mig-doc-tab-trigger data-tab-key="forms:{{{{ c.drilldown.form_slug }}}}" data-tab-kind="forms" data-tab-force-reload="true" href="{prefix}/forms/{{{{ c.drilldown.form_slug }}}}/{{{{ r.get(c.drilldown.id_attr) }}}}" hx-get="{prefix}/forms/{{{{ c.drilldown.form_slug }}}}/{{{{ r.get(c.drilldown.id_attr) }}}}" hx-target="#mig-workspace" hx-push-url="true">{{{{ disp.get(c.attr_name, "") }}}}</a>{{% else %}}{{{{ disp.get(c.attr_name, "") }}}}{{% endif %}}</td>
            {{% endfor %}}
          </tr>
          {{% endfor %}}
          {{% if report.is_banded and band.subtotals %}}
          <tr class="report-subtotal">
            {{% for c in report.columns %}}
            <td{{% if c.get("text_align") == "right" or c.py_type == "Decimal" or c.attr_name in band.subtotals %}} class="mig-num"{{% endif %}}>
              {{% if loop.first and c.attr_name not in band.subtotals %}}{{{{ band.subtotal_label }}}}{{% if report.show_group_header %}} ({{{{ band.group_key }}}}){{% endif %}}{{% elif c.attr_name in band.subtotals %}}{{{{ band.subtotals[c.attr_name] }}}}{{% endif %}}
            </td>
            {{% endfor %}}
          </tr>
          {{% endif %}}
        {{% endfor %}}
        {{% if report.grand_totals %}}
        <tr class="report-grand-total">
          {{% for c in report.columns %}}
          <td{{% if c.get("text_align") == "right" or c.py_type == "Decimal" or c.attr_name in report.grand_totals %}} class="mig-num"{{% endif %}}>
            {{% if loop.first and c.attr_name not in report.grand_totals %}}{{{{ report.grand_total_label }}}}{{% elif c.attr_name in report.grand_totals %}}{{{{ report.grand_totals[c.attr_name] }}}}{{% endif %}}
          </td>
          {{% endfor %}}
        </tr>
        {{% endif %}}
      </tbody>
    </table>
  </div>
{{% endif %}}
{{% endblock %}}
"""


def generate_report_print_template(ir: dict[str, Any], r_obj: dict[str, Any]) -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{{ report.title }} — {{ app_title }}</title>
  <link rel="stylesheet" href="/static/ui-shell/factory-print.css">
  {% set ps = report.page_setup or {} %}
  {% if ps %}
  <style>
    @page {
      size: {{ ps.get("paper_size", "Letter") }} {{ ps.get("orientation", report.page_orientation or "portrait") }};
      margin: {{ ps.get("top_in", 0.5) }}in {{ ps.get("right_in", 0.5) }}in {{ ps.get("bottom_in", 0.5) }}in {{ ps.get("left_in", 0.5) }}in;
    }
  </style>
  {% endif %}
</head>
<body{% if report.page_orientation == "landscape" %} class="report-landscape"{% endif %}>
  {% if report.header_logo_uri or report.header_title %}
  <div class="report-banner">
    {% if report.header_logo_uri %}<img class="report-banner-logo" src="{{ report.header_logo_uri }}" alt="">{% endif %}
    <div class="report-banner-text">
      <h1 class="report-title report-banner-title">{{ report.header_title or report.title }}</h1>
      <p class="report-meta report-banner-subtitle">{% if report.header_subtitle %}{{ report.header_subtitle }} &middot; {% endif %}Generated {{ report.generated_at_utc }} &middot; {{ report.total_rows }} record(s)</p>
    </div>
  </div>
  {% else %}
  <div class="report-header">
    <h1 class="report-title">{{ report.title }}</h1>
    <p class="report-meta">{{ app_title }} &middot; Generated {{ report.generated_at_utc }} &middot; {{ report.total_rows }} record(s)</p>
  </div>
  {% endif %}
  {% for chart_svg in report.chart_svgs %}
  <div class="report-chart-wrap">{{ chart_svg | safe }}</div>
  {% endfor %}
  {% if report.layout_mode == "card" %}
    {% for band in report.bands %}
      {% for r in band.rows %}
      {% set disp = r.get("__disp", {}) %}
      <div class="report-detail-card">
        {% if report.columns and report.columns[0].is_wide %}
        <div class="report-card-header">
          <span class="report-card-header-label">{{ report.columns[0].label }}:</span>
          <strong class="report-card-header-title">{{ disp.get(report.columns[0].attr_name, "") }}</strong>
        </div>
        {% endif %}
        <div class="report-card-grid">
          {% for c in report.columns %}
            {% if not (loop.first and c.is_wide) %}
            <div class="report-card-field{% if c.is_wide %} report-card-wide{% endif %}">
              <span class="report-card-label">{{ c.label }}</span>
              <div class="report-card-val{% if c.is_multiline %} report-card-multiline{% endif %}">{{ disp.get(c.attr_name, "") or "—" }}</div>
            </div>
            {% endif %}
          {% endfor %}
        </div>
      </div>
      {% endfor %}
    {% endfor %}
  {% else %}
  <table class="report-table">
    <thead>
      <tr>
        {% for c in report.columns %}
        <th{% if c.get("text_align") == "right" or c.py_type == "Decimal" %} class="mig-num"{% endif %}>{{ c.label }}</th>
        {% endfor %}
      </tr>
    </thead>
    <tbody>
      {% for band in report.bands %}
        {% if report.is_banded and report.show_group_header %}
        <tr class="{% if report.group_prefix_mode %}report-alpha-header{% else %}report-group-header{% endif %}">
          <td colspan="{{ report.columns | length }}">
            {% if report.group_prefix_mode %}{{ band.group_key }}{% else %}{{ report.group_by_label }}: {{ band.group_key }} ({{ band.rows | length }}){% endif %}
          </td>
        </tr>
        {% endif %}
        {% for r in band.rows %}
        {% set disp = r.get("__disp", {}) %}
        <tr>
          {% for c in report.columns %}
          <td{% if c.get("text_align") == "right" or c.py_type == "Decimal" %} class="mig-num"{% endif %}>{{ disp.get(c.attr_name, "") }}</td>
          {% endfor %}
        </tr>
        {% endfor %}
        {% if report.is_banded and band.subtotals %}
        <tr class="report-subtotal">
          {% for c in report.columns %}
          <td{% if c.get("text_align") == "right" or c.py_type == "Decimal" or c.attr_name in band.subtotals %} class="mig-num"{% endif %}>{% if loop.first and c.attr_name not in band.subtotals %}{{ band.subtotal_label }}{% elif c.attr_name in band.subtotals %}{{ band.subtotals[c.attr_name] }}{% endif %}</td>
          {% endfor %}
        </tr>
        {% endif %}
      {% endfor %}
      {% if report.grand_totals %}
      <tr class="report-grand-total">
        {% for c in report.columns %}
        <td{% if c.get("text_align") == "right" or c.py_type == "Decimal" or c.attr_name in report.grand_totals %} class="mig-num"{% endif %}>{% if loop.first and c.attr_name not in report.grand_totals %}{{ report.grand_total_label }}{% elif c.attr_name in report.grand_totals %}{{ report.grand_totals[c.attr_name] }}{% endif %}</td>
        {% endfor %}
      </tr>
      {% endif %}
    </tbody>
  </table>
  {% endif %}
</body>
</html>
"""


def generate_macro_template(ir: dict[str, Any], m_obj: dict[str, Any]) -> str:
    return """{% if not is_htmx_partial %}{% extends "ui_shell/base.html" %}{% endif %}
{% from "ui_shell/macros.html" import page_header, alert_banner %}
{% if not is_htmx_partial %}{% block title %}{{ macro_meta.label }} — {{ app_title }}{% endblock %}{% endif %}
{% block content %}
{% call page_header(macro_meta.label, "Macro Governance Panel") %}
  <span class="mig-badge">{{ macro_meta.classification }}</span>
{% endcall %}

{% if macro_meta.classification == "asm05_prohibited" %}
  {{ alert_banner("conflict", "Retired per ASM-05", "Dynamic user-saved SQL filter macros (ApplyFilter) are retired. Use Tabulator headerFilter or request an IT-authored view.") }}
{% elif macro_meta.classification == "ui_only" %}
  {{ alert_banner("info", "UI-Only Macro", "Documented in UI_MACRO_NOTES.md; navigation and control actions are handled directly by the web shell.") }}
{% else %}
  {{ alert_banner("info", "Business Macro — Stage 4b Implementation Hook", "Port workflow steps into services/domain_service.py with AUDIT_FIELD_LOG before enabling execution.") }}
{% endif %}

<div class="mig-card">
  <strong>Detected Legacy Actions</strong>
  <ul>
    {% for act in macro_meta.actions %}
    <li><code>{{ act }}</code></li>
    {% else %}
    <li>No actions parsed.</li>
    {% endfor %}
  </ul>
</div>
{% endblock %}
"""


def generate_phase2_tests(ir: dict[str, Any]) -> str:
    app_info = ir["app"]
    slug = app_info["slug"]
    domain = app_info["domain"]
    prefix = app_info["mount_prefix"]
    forms = [
        {
            "slug": f["slug"],
            "resolved_table_slug": f.get("resolved_table_slug"),
            "layout_mode": f.get("layout_mode", "grid"),
            "default_view": f.get("default_view", 0),
            "detail_pane_hidden": bool(f.get("detail_pane_hidden", False)),
            "is_continuous": bool(f.get("is_continuous", False)),
            "navigation_buttons": bool(f.get("navigation_buttons", True)),
            "has_tabs": bool(f.get("tabs")),
        }
        for f in ir.get("objects", {}).get("forms", [])
    ]
    queries = [q["slug"] for q in ir.get("objects", {}).get("queries", [])]
    reports = [r["slug"] for r in ir.get("objects", {}).get("reports", [])]
    macros = [
        m["slug"]
        for m in ir.get("objects", {}).get("macros", [])
        if not m.get("is_startup_macro")
    ]

    return (
        GEN_HEADER
        + f'''"""Automated Phase 2 Contract Tests verifying generated forms, queries, reports, macros & UI_MACRO_NOTES."""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.{domain}.{slug} import (
    models_gen,
    router_gen,
)

MOUNT_PREFIX = "{prefix}"
FORM_SLUGS: list[dict[str, Any]] = {pprint.pformat(forms, width=100, sort_dicts=False)}
QUERY_SLUGS: list[str] = {pprint.pformat(queries, width=100, sort_dicts=False)}
REPORT_SLUGS: list[str] = {pprint.pformat(reports, width=100, sort_dicts=False)}
MACRO_SLUGS: list[str] = {pprint.pformat(macros, width=100, sort_dicts=False)}


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    os.environ["APP_ENV"] = "test"
    os.environ["AUTH_MODE"] = "dev_bypass"

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={{"check_same_thread": False}},
        poolclass=StaticPool,
        execution_options={{"schema_translate_map": {{models_gen.SCHEMA_NAME: None}}}},
    )
    models_gen.Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    app = FastAPI()
    app.include_router(router_gen.router)

    def _override_db() -> Generator[Session, None, None]:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[router_gen.get_db] = _override_db
    yield TestClient(app)


@pytest.mark.parametrize("finfo", FORM_SLUGS, ids=[f["slug"] for f in FORM_SLUGS])
def test_generated_form_views(client: TestClient, finfo: dict[str, Any]) -> None:
    resp = client.get(f"{{MOUNT_PREFIX}}/forms/{{finfo['slug']}}")
    assert resp.status_code == 200
    html = resp.text
    assert 'data-theme="light"' in html
    assert "factory-theme.css" in html
    assert "Table Grid" not in html
    if not finfo.get("navigation_buttons", True):
        assert "mig-record-nav" not in html
    # High-fidelity original MS Access form layout assertions (FIND-030 / FIND-031 / FIND-036 / FIND-038)
    fslug = finfo["slug"]
    if finfo.get("is_continuous") or (finfo["default_view"] in (1, 2) and finfo["resolved_table_slug"]):
        assert 'layout: "fitDataFill"' in html
        assert f'id="grid-form-{{fslug}}" class="tabulator"' in html
    elif finfo["default_view"] == 5 and finfo["resolved_table_slug"]:
        if finfo.get("detail_pane_hidden"):
            assert "mig-split-pane-form" not in html
        else:
            assert "mig-split-form" in html
        assert 'layout: "fitDataFill"' in html
        assert f'id="grid-form-{{fslug}}" class="tabulator"' in html
        if finfo["layout_mode"] == "canvas":
            assert "mig-canvas-section" in html
    elif finfo["layout_mode"] == "canvas":
        assert "mig-canvas-section" in html
        assert ">Reset<" not in html
    else:
        assert "mig-spatial-grid" in html or "Unbound or display-only form" in html
    if finfo["has_tabs"]:
        assert "data-mig-tab-group" in html
        assert "data-mig-tab-panel" in html

    partial = client.get(f"{{MOUNT_PREFIX}}/forms/{{finfo['slug']}}", headers={{"HX-Request": "true"}})
    assert partial.status_code == 200
    assert "<!DOCTYPE html>" not in partial.text

    # FIND-041: Verify bound form POST /forms/<slug>/<pk>/delete passes expected_version (no HTTP 500)
    if finfo["default_view"] == 0 and finfo["resolved_table_slug"] and finfo.get("allow_edits", True):
        tslug = finfo["resolved_table_slug"]
        tmeta = router_gen.TABLE_META.get(tslug)
        if tmeta and not tmeta["readonly"]:
            sample_payload: dict[str, Any] = {{}}
            for c in tmeta["columns"]:
                if c["is_pk"] or c["is_identity"] or c["nullable"]:
                    continue
                if c["py_type"] == "str":
                    sample_payload[c["attr_name"]] = "FormDeleteProbe"
                elif c["py_type"] == "int":
                    sample_payload[c["attr_name"]] = 1
                else:
                    sample_payload[c["attr_name"]] = "1"
            cr = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{tslug}}", json=sample_payload)
            if cr.status_code == 201:
                pk_val = cr.json()[tmeta["pk_attr"]]
                ver_val = cr.json().get("version", 1)
                dr = client.post(
                    f"{{MOUNT_PREFIX}}/forms/{{fslug}}/{{pk_val}}/delete",
                    data={{"version": str(ver_val)}},
                )
                assert dr.status_code == 200, dr.text
                assert "Record deleted." in dr.text


@pytest.mark.parametrize("qslug", QUERY_SLUGS)
def test_generated_query_views(client: TestClient, qslug: str) -> None:
    resp = client.get(f"{{MOUNT_PREFIX}}/queries/{{qslug}}")
    assert resp.status_code == 200
    assert "factory-theme.css" in resp.text
    assert "mig-page-header" not in resp.text


@pytest.mark.parametrize("rslug", REPORT_SLUGS)
def test_generated_report_web_print_and_excel(client: TestClient, rslug: str) -> None:
    resp = client.get(f"{{MOUNT_PREFIX}}/reports/{{rslug}}")
    assert resp.status_code == 200
    assert "factory-theme.css" in resp.text
    assert "Export Excel" not in resp.text

    print_resp = client.get(f"{{MOUNT_PREFIX}}/reports/{{rslug}}/print")
    assert print_resp.status_code == 200
    assert "factory-print.css" in print_resp.text

    pdf_resp = client.get(f"{{MOUNT_PREFIX}}/reports/{{rslug}}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:5] == b"%PDF-"

    xlsx_resp = client.get(f"{{MOUNT_PREFIX}}/reports/{{rslug}}/export.xlsx")
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.content[:2] == b"PK"


@pytest.mark.parametrize("mslug", MACRO_SLUGS)
def test_generated_macro_rbac_and_view(client: TestClient, mslug: str) -> None:
    denied = client.get(f"{{MOUNT_PREFIX}}/macros/{{mslug}}", headers={{"X-Dev-Roles": "viewer"}})
    assert denied.status_code == 403
    allowed = client.get(f"{{MOUNT_PREFIX}}/macros/{{mslug}}", headers={{"X-Dev-Roles": "editor"}})
    assert allowed.status_code == 200
    assert "factory-theme.css" in allowed.text


def test_ui_macro_notes_generated() -> None:
    notes = Path(__file__).resolve().parents[1] / "UI_MACRO_NOTES.md"
    assert notes.is_file()
    assert "UI Macro Notes" in notes.read_text(encoding="utf-8")


def test_external_data_feature_gates_and_local_folder_specs(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Isolate host local folder spec storage into tmp_path (zero DB tables)
    monkeypatch.setenv("EXTERNAL_DATA_SPEC_DIR", str(tmp_path))

    cfg_resp = client.get(f"{{MOUNT_PREFIX}}/external-data/config")
    assert cfg_resp.status_code == 200
    cfg_body = cfg_resp.json()["config"]
    assert cfg_body["enabled"] is True

    # Default-enabled Export & Saved Exports pages render cleanly
    exp_page = client.get(f"{{MOUNT_PREFIX}}/external-data/export?format=csv")
    assert exp_page.status_code == 200
    assert "External Data" in exp_page.text

    # Default-disabled opt-in function (export_xml) fails closed with HTTP 403
    if not cfg_body["functions"].get("export_xml"):
        xml_denied = client.get(f"{{MOUNT_PREFIX}}/external-data/export?format=xml")
        assert xml_denied.status_code == 403

    # Save an Export Spec to local folder, download it, run it, and delete it (with double-submit CSRF)
    csrf_hdrs = {{"X-CSRF-Token": exp_page.cookies.get("mig_csrf", "")}}
    first_tbl = next(iter(router_gen.TABLE_META.keys()), None)
    if first_tbl:
        save_resp = client.post(
            f"{{MOUNT_PREFIX}}/external-data/saved/exports/save",
            data={{"name": "CI Test Export", "object_type": "table", "object_slug": first_tbl, "format": "csv"}},
            headers=csrf_hdrs,
        )
        assert save_resp.status_code == 200
        assert (tmp_path / router_gen.APP_SLUG / "saved_exports" / "ci_test_export.export.json").is_file()

        dl_resp = client.get(f"{{MOUNT_PREFIX}}/external-data/saved/exports/ci_test_export/download")
        assert dl_resp.status_code == 200
        assert dl_resp.json()["slug"] == "ci_test_export"

        run_resp = client.post(f"{{MOUNT_PREFIX}}/external-data/saved/exports/ci_test_export/run", headers=csrf_hdrs)
        assert run_resp.status_code == 200
        assert "text/csv" in run_resp.headers["content-type"]

        del_resp = client.post(f"{{MOUNT_PREFIX}}/external-data/saved/exports/ci_test_export/delete", headers=csrf_hdrs)
        assert del_resp.status_code == 200
        assert not (tmp_path / router_gen.APP_SLUG / "saved_exports" / "ci_test_export.export.json").exists()


def test_design_inspector_table_query_health_and_feature_gates(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_resp = client.get(f"{{MOUNT_PREFIX}}/design/config")
    assert cfg_resp.status_code == 200
    cfg_body = cfg_resp.json()["config"]
    assert cfg_body["enabled"] is True
    assert cfg_body["features"]["live_data_health"] is True

    first_tbl = next(iter(router_gen.TABLE_META.keys()), None)
    if first_tbl:
        td = client.get(f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}")
        assert td.status_code == 200
        assert "Read-Only (ASM-05)" in td.text
        assert "mig-design-field-table" in td.text
        td_part = client.get(f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}", headers={{"HX-Request": "true"}})
        assert td_part.status_code == 200
        assert "<!DOCTYPE html>" not in td_part.text

        # Live Data Health defaults ON for editor+, blocked (403) for viewer
        h_viewer = client.get(
            f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}/health", headers={{"X-Dev-Roles": "viewer"}}
        )
        assert h_viewer.status_code == 403
        h_editor = client.get(
            f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}/health", headers={{"X-Dev-Roles": "editor"}}
        )
        assert h_editor.status_code == 200
        assert "Total Rows:" in h_editor.text

    first_qry = next(iter(router_gen.QUERY_DESIGN_META.keys()), None)
    if first_qry:
        qd = client.get(f"{{MOUNT_PREFIX}}/design/queries/{{first_qry}}")
        assert qd.status_code == 200
        assert "Design Grid (QBE)" in qd.text
        assert "SQL View (Read-Only)" in qd.text

    # Runtime JSON kill-switch via DESIGN_INSPECTOR_CONFIG_PATH fails closed with HTTP 403
    override_file = tmp_path / "di_off.json"
    override_file.write_text('{{"enabled": false}}', encoding="utf-8")
    monkeypatch.setenv("DESIGN_INSPECTOR_CONFIG_PATH", str(override_file))
    if first_tbl:
        assert client.get(f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}").status_code == 403
'''
    )


def generate_vba_stubs(ir: dict[str, Any]) -> str:
    procs = ir.get("objects", {}).get("vba_procedures", [])
    backend_procs = [p for p in procs if p.get("classification") == "backend_service"]
    ui_procs = [p for p in procs if p.get("classification") == "ui_event"]

    uses_decimal = any(
        p.get("return_py_type") == "Decimal" or any(pr.get("py_type") == "Decimal" for pr in p.get("params", []))
        for p in backend_procs
    )
    uses_dt = any(
        p.get("return_py_type") == "datetime" or any(pr.get("py_type") == "datetime" for pr in p.get("params", []))
        for p in backend_procs
    )

    std_imports: list[str] = []
    if uses_dt:
        std_imports.append("from datetime import datetime")
    if uses_decimal:
        std_imports.append("from decimal import Decimal")
    std_imports.append("from typing import Any")

    inv_summary = [
        {
            "py_func_name": p["py_func_name"],
            "module": p["module_name"],
            "proc": p["proc_name"],
            "classification": p["classification"],
            "traps": p["detected_traps"],
            "source": f"{p['source_file']}:{p['start_line']}-{p['end_line']}",
        }
        for p in procs
    ]

    lines = [
        GEN_HEADER,
        '"""Deterministic typed Python stubs for legacy VBA backend procedures (SPEC-06 / Phase 3)."""\n',
        "from __future__ import annotations\n",
        *std_imports,
        "",
        f"VBA_PROC_INVENTORY: list[dict[str, Any]] = {pprint.pformat(inv_summary, width=100, sort_dicts=False)}\n",
    ]

    if ui_procs:
        lines.append("# UI-only form/report code-behind procedures (handled via HTMX/ui_shell, not backend services):")
        for up in ui_procs:
            lines.append(f"#   - {up['module_name']}.{up['proc_name']} ({up['source_file']}:{up['start_line']}-{up['end_line']})")
        lines.append("")

    for proc in backend_procs:
        sig_params: list[str] = []
        for pr in proc.get("params", []):
            ann = pr["py_type"]
            if pr.get("optional"):
                sig_params.append(f"{pr['py_name']}: {ann} | None = None")
            else:
                sig_params.append(f"{pr['py_name']}: {ann}")

        mutated = proc.get("mutated_byref_params", [])
        ret_t = proc.get("return_py_type", "Any")
        if mutated:
            byref_types = [
                next((pr["py_type"] for pr in proc["params"] if pr["py_name"] == m), "Any") for m in mutated
            ]
            ret_ann = f"tuple[{ret_t}, {', '.join(byref_types)}]" if ret_t != "None" else f"tuple[{', '.join(byref_types)}]"
        else:
            ret_ann = ret_t

        traps_str = ", ".join(proc.get("detected_traps", [])) or "None"
        lines.append(f"def {proc['py_func_name']}({', '.join(sig_params)}) -> {ret_ann}:")
        lines.append(
            f'    """Port of VBA {proc["module_name"]}.{proc["proc_name"]} '
            f'({proc["source_file"]}:{proc["start_line"]}-{proc["end_line"]}).'
        )
        lines.append(f"    Detected SPEC-06 traps: {traps_str}")
        if mutated:
            lines.append(f"    ByRef mutated parameters returned in tuple: {', '.join(mutated)}")
        lines.append('    """')
        lines.append(f"    # AI-TODO(VBA-PORT): Implement in services/domain_service.py and add golden tests.")
        lines.append(f'    msg = "VBA procedure {proc["module_name"]}.{proc["proc_name"]} not yet ported (Stage 4b)."\n    raise NotImplementedError(msg)\n')

    return "\n".join(lines) + "\n"


def generate_vba_stub_tests(ir: dict[str, Any]) -> str:
    app_info = ir["app"]
    slug = app_info["slug"]
    domain = app_info["domain"]
    backend_procs = [
        p["py_func_name"]
        for p in ir.get("objects", {}).get("vba_procedures", [])
        if p.get("classification") == "backend_service"
    ]
    lines = [
        GEN_HEADER,
        '"""Automated Phase 3 VBA Stub Contract & Golden Test Skeletons (SPEC-06)."""\n',
        "from __future__ import annotations\n",
        "import pytest\n",
        f"from app.domains.{domain}.{slug}.services import (\n    vba_stubs_gen,\n)\n",
        f"BACKEND_VBA_FUNCS = {pprint.pformat(backend_procs, width=100, sort_dicts=False)}\n\n",
        "def test_vba_stubs_registry_and_exports() -> None:",
        "    assert isinstance(vba_stubs_gen.VBA_PROC_INVENTORY, list)",
        "    for fn_name in BACKEND_VBA_FUNCS:",
        "        assert callable(getattr(vba_stubs_gen, fn_name, None)), f'Missing VBA stub: {fn_name}'\n",
    ]
    for fn_name in backend_procs:
        lines.extend(
            [
                "",
                '@pytest.mark.skip(reason="AI-TODO(VBA-PORT): implement body in services/domain_service.py and enable golden test")',
                f"def test_golden_{fn_name}() -> None:",
                f"    assert callable(vba_stubs_gen.{fn_name})",
            ]
        )
    return "\n".join(lines) + "\n"


def generate_ir_overrides_template(ir: dict[str, Any]) -> str:
    starter = {
        "_comment": "Optional human/Stage-2 overrides honored by scripts-ref/parse_access_ir.py and scripts-ref/regenerate_app.py. Never overwritten automatically.",
        "display_name": ir["app"]["display_name"],
        "exclude_tables": [],
        "exclude_columns": [],
        "readonly_tables": [],
        "table_renames": {},
        "exclude_queries": [],
        "exclude_forms": [],
        "exclude_reports": [],
        "pdf_tracks": {},
        "form_layouts": {},
        "external_data": {
            "enabled": True,
            "spec_storage_mode": "hybrid",
            "server_spec_dir": "./local_specs",
            "max_import_rows": 10000,
            "max_export_rows": 50000,
            "functions": {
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
            },
            "import_allowed_tables": ["*"],
            "export_allowed_objects": ["*"],
        },
        "design_inspector": {
            "enabled": True,
            "min_role": "viewer",
            "features": {
                "table_design": True,
                "query_design": True,
                "query_active_sql": True,
                "query_legacy_sql": True,
                "where_used": True,
                "live_data_health": True,
            },
            "live_health_min_role": "editor",
            "max_health_scan_rows": 100000,
            "health_timeout_seconds": 5,
            "hide_tables": [],
            "hide_queries": [],
            "hide_min_max_columns": [],
        },
    }
    return json.dumps(starter, indent=2) + "\n"


def generate_standalone_main(ir: dict[str, Any]) -> str:
    app_info = ir["app"]
    domain = app_info["domain"]
    slug = app_info["slug"]
    prefix = app_info["mount_prefix"]
    display_name = app_info["display_name"]
    return f'''"""Standalone FastAPI dev/single-app host entrypoint for {slug} (booted by scripts-ref/run_dev_server.sh).

Keeps app/domains/{domain}/{slug}/ 100% deployment-neutral (APIRouter-only per TOOL-03 Sec. 2a):
this thin host creates the shared SQLAlchemy Engine/QueuePool, mounts ui-shell-ref/static, and includes router.
"""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.{domain}.{slug} import (
    models,
    router_gen,
)
from app.domains.{domain}.{slug} import (
    router as app_router,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./dev_local.db")

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={{"check_same_thread": False}},
        poolclass=StaticPool if ":memory:" in DATABASE_URL else None,
        execution_options={{"schema_translate_map": {{models.SCHEMA_NAME: None}}}},
    )
    models.Base.metadata.create_all(bind=engine)
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=10, max_overflow=20)
    if DATABASE_URL.startswith("oracle"):
        from sqlalchemy import event

        @event.listens_for(engine, "connect")
        def _set_oracle_current_schema(dbapi_connection, _connection_record) -> None:
            cur = dbapi_connection.cursor()
            try:
                cur.execute(f"ALTER SESSION SET CURRENT_SCHEMA = {{models.SCHEMA_NAME}}")
            finally:
                cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(title="{display_name}")

ui_static = PROJECT_ROOT / "ui-shell-ref" / "static"
if ui_static.is_dir():
    app.mount("/static/ui-shell", StaticFiles(directory=str(ui_static)), name="ui_shell_static")

app.dependency_overrides[router_gen.get_db] = _get_db
app.include_router(app_router.router)


@app.get("/")
def root_redirect() -> RedirectResponse:
    return RedirectResponse(url="{prefix}/", status_code=302)
'''


def generate_alembic_ini(ir: dict[str, Any]) -> str:
    domain = ir["app"]["domain"]
    slug = ir["app"]["slug"]
    schema = ir["app"]["oceanbase_schema"]
    return f"""[alembic]
script_location = alembic
version_locations = app/domains/{domain}/{slug}/migrations/versions
prepend_sys_path = .
sqlalchemy.url = oracle+oracledb://{schema}:DevUser123@127.0.0.1:1521/?service_name=FREEPDB1

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
"""


def generate_alembic_env(ir: dict[str, Any]) -> str:
    domain = ir["app"]["domain"]
    slug = ir["app"]["slug"]
    return f'''"""Isolated per-schema Alembic environment (TOOL-03 Sec. 2a Rule #5)."""

from __future__ import annotations

import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app.domains.{domain}.{slug}.models import (
    SCHEMA_NAME,
    Base,
)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_url() -> str:
    return (
        os.environ.get("ALEMBIC_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
        or config.get_main_option("sqlalchemy.url")
        or ""
    )


def run_migrations_offline() -> None:
    context.configure(
        url=_get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        include_schemas=True,
        version_table_schema=SCHEMA_NAME,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {{}})
    section["sqlalchemy.url"] = _get_url()
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
            version_table_schema=SCHEMA_NAME,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
'''


def maybe_write_shim(path: Path, content: str, *, overwrite: bool) -> bool:
    if not path.exists() or overwrite:
        path.write_text(content, encoding="utf-8")
        return True
    existing = path.read_text(encoding="utf-8", errors="ignore")
    # Never clobber any file marked with CUSTOM_EXTENSIONS / CUSTOM_CODE or edited beyond a tiny stub
    if "CUSTOM_EXTENSIONS" in existing or "CUSTOM_CODE" in existing:
        return False
    if len(existing.splitlines()) <= 20:
        path.write_text(content, encoding="utf-8")
        return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Deterministically generate Phase 1 + Phase 2 FastAPI/SQLAlchemy/ui_shell artifacts from APP_IR.json."
    )
    parser.add_argument("--ir", type=Path, required=True, help="Path to APP_IR.json produced by parse_access_ir.py")
    parser.add_argument(
        "--app-dir",
        type=Path,
        help="Target app sub-package dir (defaults to <ir_dir>)",
    )
    parser.add_argument(
        "--overwrite-shims",
        action="store_true",
        help="Force overwrite facade files (models.py, schemas.py, queries.py, nav_registry.py, router.py)",
    )
    args = parser.parse_args()

    ir = json.loads(args.ir.read_text(encoding="utf-8"))
    app_dir = (args.app_dir or args.ir.parent).resolve()
    slug = ir["app"]["slug"]

    for sub in (
        f"templates/{slug}/tables",
        f"templates/{slug}/forms",
        f"templates/{slug}/queries",
        f"templates/{slug}/reports",
        f"templates/{slug}/reports_print",
        f"templates/{slug}/macros",
        "reports/weasyprint",
        "services",
        "migrations/versions",
        "tests",
    ):
        (app_dir / sub).mkdir(parents=True, exist_ok=True)
    if not (app_dir / "services" / "__init__.py").exists():
        (app_dir / "services" / "__init__.py").write_text("", encoding="utf-8")

    written: list[Path] = []

    outputs = {
        app_dir / "models_gen.py": generate_models(ir),
        app_dir / "migrations" / "versions" / "0001_initial_schema_gen.py": generate_alembic_initial(ir),
        app_dir / "schemas_gen.py": generate_schemas(ir),
        app_dir / "nav_registry_gen.py": generate_nav_registry(ir),
        app_dir / "queries_gen.py": generate_queries(ir),
        app_dir / "crud_service_gen.py": generate_crud_service(ir),
        app_dir / "services" / "report_service_gen.py": generate_report_service(ir),
        app_dir / "services" / "vba_stubs_gen.py": generate_vba_stubs(ir),
        app_dir / "router_gen.py": generate_router(ir),
        app_dir / "UI_MACRO_NOTES.md": generate_ui_macro_notes(ir),
        app_dir / "tests" / "test_generated_phase1.py": generate_phase1_tests(ir),
        app_dir / "tests" / "test_generated_phase2.py": generate_phase2_tests(ir),
        app_dir / "tests" / "test_vba_stubs_gen.py": generate_vba_stub_tests(ir),
    }

    for out_path, content in outputs.items():
        out_path.write_text(content, encoding="utf-8")
        written.append(out_path)

    overrides_path = app_dir / "ir_overrides.json"
    if not overrides_path.exists():
        overrides_path.write_text(generate_ir_overrides_template(ir), encoding="utf-8")
        written.append(overrides_path)

    for tbl in ir["tables"]:
        tpl_path = app_dir / "templates" / slug / "tables" / f"{tbl['slug']}.html"
        tpl_path.write_text(generate_table_template(ir, tbl), encoding="utf-8")
        written.append(tpl_path)

    for form_obj in ir.get("objects", {}).get("forms", []):
        fpath = app_dir / "templates" / slug / "forms" / f"{form_obj['slug']}.html"
        fpath.write_text(generate_form_template(ir, form_obj), encoding="utf-8")
        written.append(fpath)

    for q_obj in ir.get("objects", {}).get("queries", []):
        qpath = app_dir / "templates" / slug / "queries" / f"{q_obj['slug']}.html"
        qpath.write_text(generate_query_template(ir, q_obj), encoding="utf-8")
        written.append(qpath)

    for r_obj in ir.get("objects", {}).get("reports", []):
        rpath = app_dir / "templates" / slug / "reports" / f"{r_obj['slug']}.html"
        rpath.write_text(generate_report_template(ir, r_obj), encoding="utf-8")
        written.append(rpath)
        print_html = generate_report_print_template(ir, r_obj)
        ppath = app_dir / "templates" / slug / "reports_print" / f"{r_obj['slug']}.html"
        ppath.write_text(print_html, encoding="utf-8")
        written.append(ppath)
        wpath = app_dir / "reports" / "weasyprint" / f"{r_obj['slug']}.html"
        wpath.write_text(print_html, encoding="utf-8")
        written.append(wpath)

    for m_obj in ir.get("objects", {}).get("macros", []):
        mpath = app_dir / "templates" / slug / "macros" / f"{m_obj['slug']}.html"
        mpath.write_text(generate_macro_template(ir, m_obj), encoding="utf-8")
        written.append(mpath)

    shims = {
        app_dir / "models.py": '"""Facade over deterministic models_gen (place custom extensions below CUSTOM_EXTENSIONS)."""\nfrom .models_gen import *\n\n# === CUSTOM_EXTENSIONS ===\n',
        app_dir / "schemas.py": '"""Facade over deterministic schemas_gen (place custom DTOs below CUSTOM_EXTENSIONS)."""\nfrom .schemas_gen import *\n\n# === CUSTOM_EXTENSIONS ===\n',
        app_dir / "queries.py": '"""Facade over deterministic queries_gen (place custom Stage 4a queries below CUSTOM_EXTENSIONS)."""\nfrom .queries_gen import *\n\n# === CUSTOM_EXTENSIONS ===\n',
        app_dir / "nav_registry.py": '"""Facade over deterministic nav_registry_gen (place custom nav items below CUSTOM_EXTENSIONS)."""\nfrom .nav_registry_gen import *\n\n# === CUSTOM_EXTENSIONS ===\n',
        app_dir / "services" / "report_service.py": '"""Facade over deterministic report_service_gen (place custom report builders below CUSTOM_EXTENSIONS)."""\nfrom .report_service_gen import *\n\n# === CUSTOM_EXTENSIONS ===\n',
        app_dir / "services" / "domain_service.py": '"""Domain business services & ported VBA logic (never overwritten by regeneration)."""\nfrom .vba_stubs_gen import *\n\n# === CUSTOM_EXTENSIONS ===\n',
        app_dir / "router.py": '"""Facade over deterministic router_gen (mount custom routes below CUSTOM_EXTENSIONS)."""\nfrom .router_gen import *\n\n# === CUSTOM_EXTENSIONS ===\n',
    }
    for shim_path, shim_content in shims.items():
        if maybe_write_shim(shim_path, shim_content, overwrite=args.overwrite_shims):
            written.append(shim_path)

    # Generate thin standalone dev host + Alembic files at workspace root if absent (enables run_dev_server.sh)
    if len(app_dir.parents) >= 4 and app_dir.parents[2].name == "app" and app_dir.parents[1].name == "domains":
        project_root = app_dir.parents[3]
        (project_root / "alembic").mkdir(parents=True, exist_ok=True)
        host_files = {
            project_root / "app" / "main.py": generate_standalone_main(ir),
            project_root / "alembic.ini": generate_alembic_ini(ir),
            project_root / "alembic" / "env.py": generate_alembic_env(ir),
        }
        for hpath, hcontent in host_files.items():
            if not hpath.exists():
                hpath.write_text(hcontent, encoding="utf-8")
                written.append(hpath)

    ai_queries = [q["legacy_name"] for q in ir.get("objects", {}).get("queries", []) if q.get("needs_ai_review")]
    ai_vba = [
        f"{p['module_name']}.{p['proc_name']}"
        for p in ir.get("objects", {}).get("vba_procedures", [])
        if p.get("classification") == "backend_service"
    ]
    print(f"Phase 1-3 codegen complete: generated {len(written)} file(s) under {app_dir}")
    print(f"  Remaining AI-TODO surface: {len(ai_queries)} complex querie(s) {ai_queries}, {len(ai_vba)} backend VBA proc(s) {ai_vba}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
