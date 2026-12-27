"""Thin crud_service_gen.py generator delegating to ui_shell.crud.CrudEngine (FIND-080)."""

from __future__ import annotations

import pprint
from typing import Any

from .common import GEN_HEADER, UI_SHELL_BOOTSTRAP


def generate_crud_service(ir: dict[str, Any]) -> str:
    slug = ir["app"]["slug"]
    pk_map = {tbl["slug"]: tbl["pk_columns"][0].lower() for tbl in ir["tables"]}
    return (
        GEN_HEADER
        + f'''"""Thin CRUD facade binding {slug} registries onto shared ui_shell.crud.CrudEngine."""

from __future__ import annotations

{UI_SHELL_BOOTSTRAP}
from ui_shell.crud import (  # type: ignore[import-not-found]
    ConflictError,
    CrudEngine,
    NotFoundError,
)

from . import models_gen, schemas_gen

APP_SLUG = "{slug}"
TABLE_PK_MAP: dict[str, str] = {pprint.pformat(pk_map, width=100, sort_dicts=False)}

_ENGINE = CrudEngine(
    app_slug=APP_SLUG,
    model_registry=models_gen.MODEL_REGISTRY,
    schema_registry=schemas_gen.SCHEMA_REGISTRY,
    table_pk_map=TABLE_PK_MAP,
    audit_model=models_gen.AuditFieldLog,
)

create_record = _ENGINE.create_record
update_record = _ENGINE.update_record
delete_record = _ENGINE.delete_record
bulk_update_records = _ENGINE.bulk_update_records
bulk_delete_records = _ENGINE.bulk_delete_records
bulk_paste_column = _ENGINE.bulk_paste_column
preview_replace_field = _ENGINE.preview_replace_field
commit_replace_field = _ENGINE.commit_replace_field
export_table_xlsx = _ENGINE.export_table_xlsx

__all__ = [
    "APP_SLUG",
    "TABLE_PK_MAP",
    "ConflictError",
    "NotFoundError",
    "bulk_delete_records",
    "bulk_paste_column",
    "bulk_update_records",
    "commit_replace_field",
    "create_record",
    "delete_record",
    "export_table_xlsx",
    "preview_replace_field",
    "update_record",
]
'''
    )
