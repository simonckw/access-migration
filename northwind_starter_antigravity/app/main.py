"""Standalone FastAPI dev/single-app host entrypoint for northwind_starter_antigravity (booted by scripts-ref/run_dev_server.sh).

Keeps app/domains/general_services/northwind_starter_antigravity/ 100% deployment-neutral (APIRouter-only per TOOL-03 Sec. 2a):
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

from app.domains.general_services.northwind_starter_antigravity import (
    models,
    router_gen,
)
from app.domains.general_services.northwind_starter_antigravity import (
    router as app_router,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./dev_local.db")

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool if ":memory:" in DATABASE_URL else None,
        execution_options={"schema_translate_map": {models.SCHEMA_NAME: None}},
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
                cur.execute(f"ALTER SESSION SET CURRENT_SCHEMA = {models.SCHEMA_NAME}")
            finally:
                cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(title="Northwind Traders Starter Edition  2.5     Simon Wong")

ui_static = PROJECT_ROOT / "ui-shell-ref" / "static"
if ui_static.is_dir():
    app.mount("/static/ui-shell", StaticFiles(directory=str(ui_static)), name="ui_shell_static")

app.dependency_overrides[router_gen.get_db] = _get_db
app.include_router(app_router.router)


@app.get("/")
def root_redirect() -> RedirectResponse:
    return RedirectResponse(url="/apps/general_services/northwind_starter_antigravity/", status_code=302)
