"""Standalone dev host (app/main.py), Alembic config, and starter ir_overrides.json generators."""

from __future__ import annotations

import json
from typing import Any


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

