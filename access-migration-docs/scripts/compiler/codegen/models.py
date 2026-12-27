"""SQLAlchemy 2.0 ORM model and Alembic initial migration generators."""

from __future__ import annotations

from typing import Any

from .common import GEN_HEADER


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

