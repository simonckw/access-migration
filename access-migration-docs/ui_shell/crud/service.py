"""Shared transactional CRUD, optimistic locking, AUDIT_FIELD_LOG, bulk ops & openpyxl export (SPEC-04 / FIND-080)."""

from __future__ import annotations

import io
import json
import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    pass


def json_safe(val: Any) -> Any:
    if isinstance(val, (datetime, Decimal)):
        return str(val)
    return val


def write_audit(
    db: Session,
    *,
    audit_model: type[Any],
    app_slug: str,
    actor: str,
    entity_type: str,
    entity_id: Any,
    action: str,
    diff: dict[str, Any],
    request_id: str | None = None,
) -> None:
    db.add(
        audit_model(
            actor_username=actor,
            app_slug=app_slug,
            entity_type=entity_type,
            entity_id=str(entity_id),
            action=action,
            changed_fields_json=json.dumps(diff, default=json_safe),
            request_id=request_id,
            created_at=utc_now(),
        )
    )


def _compute_replaced_str(
    val: str,
    find_text: str,
    replace_text: str,
    *,
    match_mode: str,
    match_case: bool,
) -> str | None:
    if not find_text:
        return None
    flags = 0 if match_case else re.IGNORECASE
    if match_mode == "whole":
        matched = (val == find_text) if match_case else (val.lower() == find_text.lower())
        return replace_text if matched and replace_text != val else None
    if match_mode == "start":
        matched = val.startswith(find_text) if match_case else val.lower().startswith(find_text.lower())
        if not matched:
            return None
        new_v = replace_text + val[len(find_text) :]
        return new_v if new_v != val else None
    new_v = re.sub(re.escape(find_text), lambda _m: replace_text, val, flags=flags)
    return new_v if new_v != val else None


class CrudEngine:
    """App-bound CRUD, bulk-edit, replace-all, and protected Excel export engine."""

    def __init__(
        self,
        *,
        app_slug: str,
        model_registry: dict[str, type[Any]],
        schema_registry: dict[str, dict[str, Any]],
        table_pk_map: dict[str, str],
        audit_model: type[Any],
    ) -> None:
        self.app_slug = app_slug
        self.model_registry = model_registry
        self.schema_registry = schema_registry
        self.table_pk_map = table_pk_map
        self.audit_model = audit_model

    def _audit(
        self,
        db: Session,
        *,
        actor: str,
        entity_type: str,
        entity_id: Any,
        action: str,
        diff: dict[str, Any],
        request_id: str | None = None,
    ) -> None:
        write_audit(
            db,
            audit_model=self.audit_model,
            app_slug=self.app_slug,
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            diff=diff,
            request_id=request_id,
        )

    def create_record(
        self,
        db: Session,
        table_slug: str,
        payload: dict[str, Any],
        *,
        actor: str,
        request_id: str | None = None,
    ) -> Any:
        model = self.model_registry[table_slug]
        create_schema = self.schema_registry[table_slug]["create"]
        validated = create_schema.model_validate(payload)
        data = validated.model_dump()
        now = utc_now()
        obj = model(**data, version=1, created_at=now, created_by=actor, updated_at=now, updated_by=actor)
        db.add(obj)
        db.flush()
        pk_val = getattr(obj, self.table_pk_map[table_slug])
        self._audit(
            db,
            actor=actor,
            entity_type=table_slug,
            entity_id=pk_val,
            action="CREATE",
            diff={"after": data},
            request_id=request_id,
        )
        db.commit()
        db.refresh(obj)
        return obj

    def update_record(
        self,
        db: Session,
        table_slug: str,
        pk_value: Any,
        payload: dict[str, Any],
        *,
        actor: str,
        request_id: str | None = None,
    ) -> Any:
        model = self.model_registry[table_slug]
        update_schema = self.schema_registry[table_slug]["update"]
        validated: Any = update_schema.model_validate(payload)
        pk_attr = self.table_pk_map[table_slug]
        obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == pk_value)).scalar_one_or_none()
        if obj is None:
            raise NotFoundError(f"{table_slug} record {pk_value!r} not found")
        if int(obj.version) != int(validated.version):
            raise ConflictError(
                f"Stale version for {table_slug}({pk_value}): expected {obj.version}, got {validated.version}"
            )
        patch = validated.model_dump(exclude_unset=True, exclude={"version"})
        diff: dict[str, dict[str, Any]] = {}
        for k, new_v in patch.items():
            old_v = getattr(obj, k)
            if old_v != new_v:
                diff[k] = {"before": old_v, "after": new_v}
                setattr(obj, k, new_v)
        obj.version = int(obj.version) + 1
        obj.updated_at = utc_now()
        obj.updated_by = actor
        self._audit(
            db,
            actor=actor,
            entity_type=table_slug,
            entity_id=pk_value,
            action="UPDATE",
            diff=diff,
            request_id=request_id,
        )
        db.commit()
        db.refresh(obj)
        return obj

    def delete_record(
        self,
        db: Session,
        table_slug: str,
        pk_value: Any,
        *,
        expected_version: int,
        actor: str,
        request_id: str | None = None,
    ) -> None:
        model = self.model_registry[table_slug]
        pk_attr = self.table_pk_map[table_slug]
        obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == pk_value)).scalar_one_or_none()
        if obj is None:
            raise NotFoundError(f"{table_slug} record {pk_value!r} not found")
        if int(obj.version) != int(expected_version):
            raise ConflictError(
                f"Stale version for {table_slug}({pk_value}): expected {obj.version}, got {expected_version}"
            )
        self._audit(
            db,
            actor=actor,
            entity_type=table_slug,
            entity_id=pk_value,
            action="DELETE",
            diff={"deleted_id": pk_value},
            request_id=request_id,
        )
        db.delete(obj)
        db.commit()

    def bulk_update_records(
        self,
        db: Session,
        table_slug: str,
        req: Any,
        *,
        actor: str,
        request_id: str | None = None,
    ) -> int:
        model = self.model_registry[table_slug]
        update_schema = self.schema_registry[table_slug]["update"]
        pk_attr = self.table_pk_map[table_slug]
        stale: list[Any] = []
        objs: list[Any] = []
        for item in req.items:
            obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == item.id)).scalar_one_or_none()
            if obj is None or int(obj.version) != int(item.version):
                stale.append(item.id)
            else:
                objs.append(obj)
        if stale:
            raise ConflictError(f"Stale or missing record IDs: {stale}")
        for obj in objs:
            validated = update_schema.model_validate({**req.patch, "version": obj.version})
            patch = validated.model_dump(exclude_unset=True, exclude={"version"})
            diff: dict[str, Any] = {}
            for k, new_v in patch.items():
                old_v = getattr(obj, k)
                if old_v != new_v:
                    diff[k] = {"before": old_v, "after": new_v}
                    setattr(obj, k, new_v)
            obj.version = int(obj.version) + 1
            obj.updated_at = utc_now()
            obj.updated_by = actor
            self._audit(
                db,
                actor=actor,
                entity_type=table_slug,
                entity_id=getattr(obj, pk_attr),
                action="BULK_UPDATE",
                diff=diff,
                request_id=request_id,
            )
        db.commit()
        return len(objs)

    def bulk_delete_records(
        self,
        db: Session,
        table_slug: str,
        req: Any,
        *,
        actor: str,
        request_id: str | None = None,
    ) -> int:
        model = self.model_registry[table_slug]
        pk_attr = self.table_pk_map[table_slug]
        stale: list[Any] = []
        objs: list[Any] = []
        for item in req.items:
            obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == item.id)).scalar_one_or_none()
            if obj is None or int(obj.version) != int(item.version):
                stale.append(item.id)
            else:
                objs.append(obj)
        if stale:
            raise ConflictError(f"Stale or missing record IDs: {stale}")
        for obj in objs:
            pk_val = getattr(obj, pk_attr)
            before = {c.name.lower(): getattr(obj, c.name.lower(), None) for c in model.__table__.columns}
            self._audit(
                db,
                actor=actor,
                entity_type=table_slug,
                entity_id=pk_val,
                action="BULK_DELETE",
                diff={"deleted": before},
                request_id=request_id,
            )
            db.delete(obj)
        db.commit()
        return len(objs)

    def bulk_paste_column(
        self,
        db: Session,
        table_slug: str,
        req: Any,
        *,
        actor: str,
        request_id: str | None = None,
    ) -> int:
        model = self.model_registry[table_slug]
        update_schema = self.schema_registry[table_slug]["update"]
        pk_attr = self.table_pk_map[table_slug]
        field = req.field.strip().lower()
        stale: list[Any] = []
        pairs: list[tuple[Any, Any]] = []
        for item in req.items:
            obj: Any = db.execute(select(model).where(getattr(model, pk_attr) == item.id)).scalar_one_or_none()
            if obj is None or int(obj.version) != int(item.version):
                stale.append(item.id)
            else:
                pairs.append((obj, item.value))
        if stale:
            raise ConflictError(f"Stale or missing record IDs: {stale}")
        validated_pairs: list[tuple[Any, dict[str, Any]]] = []
        for obj, raw_val in pairs:
            validated = update_schema.model_validate({field: raw_val, "version": obj.version})
            patch = validated.model_dump(exclude_unset=True, exclude={"version"})
            validated_pairs.append((obj, patch))
        now = utc_now()
        for obj, patch in validated_pairs:
            diff: dict[str, Any] = {}
            for k, new_v in patch.items():
                old_v = getattr(obj, k)
                if old_v != new_v:
                    diff[k] = {"before": old_v, "after": new_v}
                    setattr(obj, k, new_v)
            obj.version = int(obj.version) + 1
            obj.updated_at = now
            obj.updated_by = actor
            self._audit(
                db,
                actor=actor,
                entity_type=table_slug,
                entity_id=getattr(obj, pk_attr),
                action="BULK_PASTE",
                diff=diff,
                request_id=request_id,
            )
        db.commit()
        return len(validated_pairs)

    def preview_replace_field(
        self,
        db: Session,
        table_slug: str,
        *,
        field: str,
        find_text: str,
        replace_text: str,
        match_mode: str = "any",
        match_case: bool = False,
        max_rows: int = 5000,
    ) -> dict[str, Any]:
        model = self.model_registry[table_slug]
        pk_attr = self.table_pk_map[table_slug]
        rows: list[Any] = list(db.execute(select(model).limit(max_rows)).scalars().all())
        samples: list[dict[str, Any]] = []
        match_count = 0
        for obj in rows:
            cur = getattr(obj, field, None)
            if not isinstance(cur, str):
                continue
            nxt = _compute_replaced_str(cur, find_text, replace_text, match_mode=match_mode, match_case=match_case)
            if nxt is not None:
                match_count += 1
                if len(samples) < 10:
                    samples.append({"id": getattr(obj, pk_attr), "before": cur, "after": nxt})
        return {"match_count": match_count, "samples": samples}

    def commit_replace_field(
        self,
        db: Session,
        table_slug: str,
        *,
        field: str,
        find_text: str,
        replace_text: str,
        match_mode: str = "any",
        match_case: bool = False,
        actor: str,
        request_id: str | None = None,
        max_rows: int = 5000,
    ) -> int:
        model = self.model_registry[table_slug]
        pk_attr = self.table_pk_map[table_slug]
        rows: list[Any] = list(db.execute(select(model).limit(max_rows)).scalars().all())
        updated = 0
        now = utc_now()
        for obj in rows:
            cur = getattr(obj, field, None)
            if not isinstance(cur, str):
                continue
            nxt = _compute_replaced_str(cur, find_text, replace_text, match_mode=match_mode, match_case=match_case)
            if nxt is None:
                continue
            setattr(obj, field, nxt)
            obj.version = int(obj.version) + 1
            obj.updated_at = now
            obj.updated_by = actor
            self._audit(
                db,
                actor=actor,
                entity_type=table_slug,
                entity_id=getattr(obj, pk_attr),
                action="BULK_REPLACE",
                diff={field: {"before": cur, "after": nxt}},
                request_id=request_id,
            )
            updated += 1
        db.commit()
        return updated

    def export_table_xlsx(
        self,
        rows: list[Any],
        columns: list[dict[str, Any]],
        *,
        table_title: str,
    ) -> bytes:
        """Export rows to protected openpyxl .xlsx locking PK & VERSION columns (SPEC-04 Workflow B)."""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Protection

        wb = openpyxl.Workbook()
        ws = wb.active
        assert ws is not None
        ws.title = table_title[:31]
        headers = [c["label"] for c in columns] + ["Version"]
        ws.append(headers)
        hdr_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.fill = hdr_fill
        for r in rows:
            vals = [json_safe(getattr(r, c["attr_name"], None)) for c in columns] + [getattr(r, "version", 1)]
            ws.append(vals)
        locked_idx = {i + 1 for i, c in enumerate(columns) if c.get("is_pk")} | {len(columns) + 1}
        for row_cells in ws.iter_rows(min_row=2):
            for idx, cell in enumerate(row_cells, start=1):
                cell.protection = Protection(locked=(idx in locked_idx))
        ws.protection.sheet = True
        meta = wb.create_sheet("_migration_meta")
        meta.sheet_state = "hidden"
        meta.append(["app_slug", self.app_slug])
        meta.append(["exported_at_utc", utc_now().isoformat()])
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
