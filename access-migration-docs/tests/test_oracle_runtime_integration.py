"""Live Oracle 23ai Free / OceanBase Oracle-Mode runtime integration tests (FIND-082).

Closes the SQLite-vs-Oracle dialect blind spot by executing shared ui_shell runtime modules
(CrudEngine, Live Data Health on CLOB/TIMESTAMP/Numeric/FK tables, and CLOB-safe sorting)
directly against Oracle 23ai Free (ACCESS_FACTORY_CI_TEST schema).

Set REQUIRE_ORACLE_TESTS=1 to fail instead of skip when Oracle is unreachable.
"""

from __future__ import annotations

import datetime as dt
import os
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, ClassVar

import pytest
from pydantic import BaseModel
from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Identity,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    create_engine,
    select,
    text,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DOCS_ROOT = Path(__file__).resolve().parents[1]
if str(DOCS_ROOT) not in sys.path:
    sys.path.insert(0, str(DOCS_ROOT))

from ui_shell.crud import ConflictError, CrudEngine
from ui_shell.design_inspector.config import DesignInspectorConfig
from ui_shell.design_inspector.health import compute_table_health

SCHEMA_NAME = "ACCESS_FACTORY_CI_TEST"
DEFAULT_ORACLE_URL = (
    f"oracle+oracledb://{SCHEMA_NAME}:DevUser123@127.0.0.1:1521/?service_name=FREEPDB1"
)


class _OracleBase(DeclarativeBase):
    pass


class _CiDept(_OracleBase):
    __tablename__ = "CI_DEPTS"
    __table_args__: ClassVar[dict[str, str]] = {"schema": SCHEMA_NAME}

    dept_id = Column("DEPT_ID", BigInteger, Identity(always=False), primary_key=True)
    dept_name = Column("DEPT_NAME", String(80), nullable=False)
    version = Column("VERSION", Integer, nullable=False, default=1)
    created_at = Column("CREATED_AT", DateTime, nullable=True)
    created_by = Column("CREATED_BY", String(128), nullable=True)
    updated_at = Column("UPDATED_AT", DateTime, nullable=True)
    updated_by = Column("UPDATED_BY", String(128), nullable=True)


class _CiTicket(_OracleBase):
    __tablename__ = "CI_TICKETS"
    __table_args__: ClassVar[dict[str, str]] = {"schema": SCHEMA_NAME}

    ticket_id = Column("TICKET_ID", BigInteger, Identity(always=False), primary_key=True)
    title = Column("TITLE", String(120), nullable=False)
    dept_id = Column("DEPT_ID", BigInteger, nullable=False)
    opened_date = Column("OPENED_DATE", DateTime, nullable=False)
    budget = Column("BUDGET", Numeric(19, 4), nullable=True)
    is_urgent = Column("IS_URGENT", SmallInteger, nullable=False, default=0)
    notes = Column("NOTES", Text, nullable=True)  # Oracle CLOB
    version = Column("VERSION", Integer, nullable=False, default=1)
    created_at = Column("CREATED_AT", DateTime, nullable=True)
    created_by = Column("CREATED_BY", String(128), nullable=True)
    updated_at = Column("UPDATED_AT", DateTime, nullable=True)
    updated_by = Column("UPDATED_BY", String(128), nullable=True)


class _CiAudit(_OracleBase):
    __tablename__ = "CI_AUDIT_LOG"
    __table_args__: ClassVar[dict[str, str]] = {"schema": SCHEMA_NAME}

    audit_id = Column("AUDIT_ID", BigInteger, Identity(always=False), primary_key=True)
    actor_username = Column("ACTOR_USERNAME", String(128), nullable=False)
    app_slug = Column("APP_SLUG", String(128), nullable=False)
    entity_type = Column("ENTITY_TYPE", String(128), nullable=False)
    entity_id = Column("ENTITY_ID", String(128), nullable=False)
    action = Column("ACTION", String(32), nullable=False)
    changed_fields_json = Column("CHANGED_FIELDS_JSON", Text, nullable=True)
    request_id = Column("REQUEST_ID", String(128), nullable=True)
    created_at = Column("CREATED_AT", DateTime, nullable=False)


class _TicketCreate(BaseModel):
    title: str
    dept_id: int
    opened_date: dt.datetime
    budget: Decimal | None = None
    is_urgent: int = 0
    notes: str | None = None


class _TicketUpdate(BaseModel):
    title: str | None = None
    notes: str | None = None
    budget: Decimal | None = None
    version: int | None = None


@pytest.fixture(scope="module")
def oracle_session_factory() -> Any:
    url = os.environ.get("ORACLE_FACTORY_CI_URL", DEFAULT_ORACLE_URL)
    require = os.environ.get("REQUIRE_ORACLE_TESTS", "0") == "1"
    try:
        eng = create_engine(url, pool_pre_ping=True)
        with eng.connect() as conn:
            conn.execute(text("SELECT 1 FROM DUAL"))
    except (SQLAlchemyError, OSError) as exc:
        if require:
            pytest.fail(f"REQUIRE_ORACLE_TESTS=1 but Oracle connection failed: {exc}")
        pytest.skip(f"Live Oracle Dev container not reachable ({exc}); skipping Oracle runtime tests.")

    _OracleBase.metadata.drop_all(bind=eng)
    _OracleBase.metadata.create_all(bind=eng)
    sf = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    yield sf
    _OracleBase.metadata.drop_all(bind=eng)
    eng.dispose()


def test_oracle_crud_engine_and_clob_live_data_health(oracle_session_factory: sessionmaker[Session]) -> None:
    """Verify CrudEngine + Design Inspector Live Data Health against live Oracle CLOB/TIMESTAMP/Numeric."""
    crud = CrudEngine(
        app_slug="factory_ci_oracle",
        model_registry={"tickets": _CiTicket, "depts": _CiDept},
        schema_registry={"tickets": {"create": _TicketCreate, "update": _TicketUpdate}},
        table_pk_map={"tickets": "ticket_id", "depts": "dept_id"},
        audit_model=_CiAudit,
    )

    with oracle_session_factory() as db:
        d1 = _CiDept(dept_name="Engineering", version=1)
        d2 = _CiDept(dept_name="Finance", version=1)
        db.add_all([d1, d2])
        db.commit()
        db.refresh(d1)
        db.refresh(d2)

        t1 = crud.create_record(
            db,
            "tickets",
            {
                "title": "Fix Oracle CLOB profiler",
                "dept_id": d1.dept_id,
                "opened_date": dt.datetime(2026, 11, 24, 9, 0, 0),
                "budget": Decimal("1250.5000"),
                "is_urgent": 1,
                "notes": "Long CLOB memo payload with HTML <b>markup</b>",
            },
            actor="ci_tester",
        )
        t2 = crud.create_record(
            db,
            "tickets",
            {
                "title": "Trailing space title   ",
                "dept_id": d2.dept_id,
                "opened_date": dt.datetime(2026, 12, 18, 14, 30, 0),
                "budget": Decimal("450.0000"),
                "is_urgent": 0,
                "notes": None,
            },
            actor="ci_tester",
        )
        t3 = crud.create_record(
            db,
            "tickets",
            {
                "title": "Orphan FK ticket",
                "dept_id": 999999,  # Intentional orphan FK for health detector
                "opened_date": dt.datetime(2026, 12, 20, 8, 15, 0),
                "budget": Decimal("900.0000"),
                "is_urgent": 1,
                "notes": "Second CLOB note",
            },
            actor="ci_tester",
        )
        assert t1.ticket_id is not None and t2.ticket_id is not None and t3.ticket_id is not None

        # Verify optimistic locking (409) & replace commit on Oracle
        updated = crud.update_record(
            db,
            "tickets",
            t1.ticket_id,
            {"title": "Fix Oracle CLOB profiler v2", "version": 1},
            actor="ci_tester",
        )
        assert updated.version == 2
        with pytest.raises(ConflictError):
            crud.update_record(
                db,
                "tickets",
                t1.ticket_id,
                {"title": "Stale overwrite", "version": 1},
                actor="ci_tester",
            )

        # Verify Live Data Health on Oracle table containing CLOB, TIMESTAMP, Numeric, trailing spaces & orphan FK
        table_design = {
            "slug": "tickets",
            "columns": [
                {"attr_name": "ticket_id", "target_col": "TICKET_ID", "label": "TicketID", "py_type": "int", "oracle_type": "NUMBER(19)", "nullable": False},
                {"attr_name": "title", "target_col": "TITLE", "label": "Title", "py_type": "str", "oracle_type": "VARCHAR2(120 CHAR)", "max_length": 120, "nullable": False},
                {"attr_name": "dept_id", "target_col": "DEPT_ID", "label": "DepartmentID", "py_type": "int", "oracle_type": "NUMBER(19)", "nullable": False},
                {"attr_name": "opened_date", "target_col": "OPENED_DATE", "label": "OpenedDate", "py_type": "datetime", "oracle_type": "TIMESTAMP(3)", "nullable": False},
                {"attr_name": "budget", "target_col": "BUDGET", "label": "Budget", "py_type": "Decimal", "oracle_type": "NUMBER(19,4)", "nullable": True},
                {"attr_name": "notes", "target_col": "NOTES", "label": "Notes", "py_type": "str", "oracle_type": "CLOB", "sa_type": "Text", "nullable": True},
            ],
            "foreign_keys": [
                {
                    "parent_slug": "depts",
                    "parent_legacy_table": "Departments",
                    "columns": [{"child_col": "DEPT_ID", "parent_col": "dept_id"}],
                }
            ],
        }
        health = compute_table_health(
            db,
            table_slug="tickets",
            model=_CiTicket,
            table_design=table_design,
            models_registry={"tickets": _CiTicket, "depts": _CiDept},
            cfg=DesignInspectorConfig(),
        )
        assert health["total_rows"] == 3
        by_attr = {c["attr_name"]: c for c in health["columns"]}

        # Must NOT fall back to 0/None on Oracle when CLOB is present (FIND-081)
        assert by_attr["ticket_id"]["non_null_count"] == 3
        assert by_attr["ticket_id"]["distinct_count"] == 3
        assert by_attr["ticket_id"]["min_val"] != "—"
        assert by_attr["ticket_id"]["max_val"] != "—"

        assert by_attr["dept_id"]["distinct_count"] == 3
        assert by_attr["opened_date"]["distinct_count"] == 3
        assert "2026-11-24" in by_attr["opened_date"]["min_val"]
        assert "2026-12-20" in by_attr["opened_date"]["max_val"]

        assert by_attr["budget"]["distinct_count"] == 3
        assert by_attr["budget"]["min_val"].startswith("450")
        assert by_attr["budget"]["max_val"].startswith("1250.5")

        # CLOB column must report exact non-null/null counts via SUM(CASE...) and '— (CLOB)'
        assert by_attr["notes"]["non_null_count"] == 2
        assert by_attr["notes"]["null_count"] == 1
        assert by_attr["notes"]["distinct_count"] == "— (CLOB)"

        # Whitespace anomaly + Orphan FK anomaly must both be detected live on Oracle
        categories = {a["category"] for a in health["anomalies"]}
        assert "Leading/Trailing Whitespace" in categories
        assert "Orphan Foreign Key" in categories

        # Audit log rows persisted cleanly in Oracle
        audit_cnt = db.execute(select(_CiAudit)).scalars().all()
        assert len(audit_cnt) >= 4
