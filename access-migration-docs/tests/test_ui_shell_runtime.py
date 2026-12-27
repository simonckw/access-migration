"""Unit tests for shared ui_shell runtime modules (crud, reporting, auth, csrf)."""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DOCS_ROOT = Path(__file__).resolve().parents[1]
if str(DOCS_ROOT) not in sys.path:
    sys.path.insert(0, str(DOCS_ROOT))

from ui_shell.crud import ConflictError, CrudEngine, NotFoundError
from ui_shell.design_inspector.config import DesignInspectorConfig
from ui_shell.design_inspector.health import compute_table_health
from ui_shell.reporting import (
    SafeStaticURLFetcher,
    SecurityError,
    build_report_chart_svg,
    format_report_value,
)


class _Base(DeclarativeBase):
    pass


class _Item(_Base):
    __tablename__ = "items"
    item_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(80), nullable=False)
    notes = Column(Text, nullable=True)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, nullable=True)
    created_by = Column(String(128), nullable=True)
    updated_at = Column(DateTime, nullable=True)
    updated_by = Column(String(128), nullable=True)


class _Audit(_Base):
    __tablename__ = "audit_field_log"
    audit_id = Column(Integer, primary_key=True, autoincrement=True)
    actor_username = Column(String(128), nullable=False)
    app_slug = Column(String(128), nullable=False)
    entity_type = Column(String(128), nullable=False)
    entity_id = Column(String(128), nullable=False)
    action = Column(String(32), nullable=False)
    changed_fields_json = Column(String(4000), nullable=True)
    request_id = Column(String(128), nullable=True)
    created_at = Column(DateTime, nullable=False)


class _ItemCreate(BaseModel):
    name: str


class _ItemUpdate(BaseModel):
    name: str | None = None
    version: int | None = None


def test_format_report_value_respects_decimal_places_half_even() -> None:
    assert format_report_value(Decimal("1234.50"), "currency", decimal_places=0) == "$1,234"
    assert format_report_value(Decimal("1235.50"), "currency", decimal_places=0) == "$1,236"
    assert format_report_value(Decimal("1234.50"), "currency", decimal_places=2) == "$1,234.50"
    assert format_report_value(Decimal("1234.50"), "currency", decimal_places=None) == "$1,234.50"
    assert format_report_value(Decimal("0.125"), "percent", decimal_places=1) == "12.5%"


def test_build_report_chart_svg_renders_pie_and_bar() -> None:
    rows = [{"emp": "Alice", "sales": 600}, {"emp": "Bob", "sales": 400}]
    def _to_dec(v: object) -> Decimal:
        return Decimal(str(v))

    pie_svg = build_report_chart_svg(
        {"chart_type": "pie", "axis_attr": "emp", "value_attr": "sales", "value_format": "currency", "decimal_places": 0},
        rows,
        {},
        to_decimal=_to_dec,
        format_value=format_report_value,
    )
    assert pie_svg is not None and "<svg" in pie_svg and "Alice" in pie_svg and "60.0%" in pie_svg

    bar_svg = build_report_chart_svg(
        {"chart_type": "bar", "axis_attr": "emp", "value_attr": "sales"},
        rows,
        {},
        to_decimal=_to_dec,
        format_value=format_report_value,
    )
    assert bar_svg is not None and "<rect" in bar_svg


def test_safe_static_url_fetcher_blocks_ssrf(tmp_path: Path) -> None:
    fetcher = SafeStaticURLFetcher([tmp_path])
    with pytest.raises(SecurityError):
        fetcher("http://169.254.169.254/latest/meta-data/")
    with pytest.raises(SecurityError):
        fetcher("https://example.com/evil.css")
    with pytest.raises(SecurityError):
        fetcher("file:///etc/passwd")


def test_crud_engine_lifecycle_conflict_and_replace() -> None:
    engine = create_engine("sqlite:///:memory:")
    _Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    crud = CrudEngine(
        app_slug="unit_test_app",
        model_registry={"items": _Item},
        schema_registry={"items": {"create": _ItemCreate, "update": _ItemUpdate}},
        table_pk_map={"items": "item_id"},
        audit_model=_Audit,
    )

    with SessionLocal() as db:
        created = crud.create_record(db, "items", {"name": "Alpha Widget"}, actor="tester")
        assert created.item_id == 1
        assert created.version == 1

        updated = crud.update_record(db, "items", 1, {"name": "Beta Widget", "version": 1}, actor="tester")
        assert updated.version == 2

        with pytest.raises(ConflictError):
            crud.update_record(db, "items", 1, {"name": "Stale", "version": 1}, actor="tester")

        preview = crud.preview_replace_field(
            db, "items", field="name", find_text="Beta", replace_text="Gamma", match_mode="any"
        )
        assert preview["match_count"] == 1

        committed = crud.commit_replace_field(
            db, "items", field="name", find_text="Beta", replace_text="Gamma", match_mode="any", actor="tester"
        )
        assert committed == 1

        crud.delete_record(db, "items", 1, expected_version=3, actor="tester")
        with pytest.raises(NotFoundError):
            crud.delete_record(db, "items", 1, expected_version=3, actor="tester")

        audit_count = db.query(_Audit).count()
        assert audit_count >= 4


def test_design_inspector_health_handles_clob_columns() -> None:
    engine = create_engine("sqlite:///:memory:")
    _Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    with SessionLocal() as db:
        db.add(_Item(name="Widget A", notes="Long memo text", version=1))
        db.add(_Item(name="Widget B", notes=None, version=1))
        db.commit()

        health = compute_table_health(
            db,
            table_slug="items",
            model=_Item,
            table_design={
                "columns": [
                    {"attr_name": "item_id", "target_col": "item_id", "label": "ItemID", "py_type": "int", "oracle_type": "NUMBER(19)", "nullable": False},
                    {"attr_name": "name", "target_col": "name", "label": "Name", "py_type": "str", "oracle_type": "VARCHAR2(80 CHAR)", "max_length": 80, "nullable": False},
                    {"attr_name": "notes", "target_col": "notes", "label": "Notes", "py_type": "str", "oracle_type": "CLOB", "sa_type": "Text", "nullable": True},
                ],
                "foreign_keys": [],
            },
            models_registry={"items": _Item},
            cfg=DesignInspectorConfig(),
        )
        assert health["total_rows"] == 2
        by_attr = {c["attr_name"]: c for c in health["columns"]}
        assert by_attr["item_id"]["non_null_count"] == 2
        assert by_attr["name"]["distinct_count"] == 2
        assert by_attr["notes"]["non_null_count"] == 1
        assert by_attr["notes"]["null_count"] == 1
        assert by_attr["notes"]["distinct_count"] == "— (CLOB)"
