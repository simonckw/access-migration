# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.

"""Thin CRUD facade binding northwind_starter_antigravity registries onto shared ui_shell.crud.CrudEngine."""

from __future__ import annotations


def _ensure_ui_shell() -> None:
    import sys
    from pathlib import Path

    for _base in (Path.cwd(), *Path(__file__).resolve().parents):
        _cand = _base / "ui-shell-ref"
        if _cand.is_dir():
            _parent = str(_cand.resolve().parent)
            if _parent not in sys.path:
                sys.path.insert(0, _parent)
            return


_ensure_ui_shell()

from ui_shell.crud import (  # type: ignore[import-not-found]
    ConflictError,
    CrudEngine,
    NotFoundError,
)

from . import models_gen, schemas_gen

APP_SLUG = "northwind_starter_antigravity"
TABLE_PK_MAP: dict[str, str] = {'customers': 'customer_id',
 'employees': 'employee_id',
 'northwind_features': 'northwind_features_id',
 'order_details': 'order_detail_id',
 'order_status': 'status_id',
 'orders': 'order_id',
 'products': 'product_id',
 'system_settings': 'setting_id',
 'welcome': 'id'}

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
