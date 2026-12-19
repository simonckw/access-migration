"""Local-folder Saved Imports & Saved Exports specification store (zero DB tables).

Stores portable JSON specs under:
  <server_spec_dir>/<app_slug>/saved_imports/<spec_slug>.import.json
  <server_spec_dir>/<app_slug>/saved_exports/<spec_slug>.export.json

All paths are strictly jailed with Path.resolve() + slug regex to block path traversal.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SPEC_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
MAX_SPEC_BYTES = 65536


class SpecStoreError(ValueError):
    """Raised when a Saved Import/Export spec is invalid or unsafe."""


def normalize_spec_slug(name: str) -> str:
    raw = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")[:64]
    if not raw or not SPEC_SLUG_RE.match(raw):
        msg = "Specification name must contain at least one letter or digit."
        raise SpecStoreError(msg)
    return raw


def validate_spec_payload(kind: str, payload: dict[str, Any], *, app_slug: str) -> dict[str, Any]:
    if kind not in ("imports", "exports"):
        msg = f"Unsupported spec kind: {kind}"
        raise SpecStoreError(msg)
    if not isinstance(payload, dict):
        msg = "Spec payload must be a JSON object."
        raise SpecStoreError(msg)

    expected_singular = "import" if kind == "imports" else "export"
    raw_name = str(payload.get("name") or "").strip()
    if not raw_name:
        msg = "Spec 'name' is required."
        raise SpecStoreError(msg)
    slug = normalize_spec_slug(str(payload.get("slug") or raw_name))

    fmt = str(payload.get("format") or "").strip().lower()
    valid_fmts = ("excel", "csv", "xml", "html") if kind == "imports" else ("excel", "csv", "pdf", "xml", "word", "html", "email")
    if fmt not in valid_fmts:
        msg = f"Invalid {expected_singular} format '{fmt}'. Expected one of {valid_fmts}."
        raise SpecStoreError(msg)

    obj_slug = str(payload.get("object_slug") or payload.get("table_slug") or "").strip()
    if not obj_slug:
        msg = "Spec 'object_slug' is required."
        raise SpecStoreError(msg)

    obj_type = str(payload.get("object_type") or "table").strip().lower()
    if obj_type not in ("table", "query", "report"):
        obj_type = "table"

    options = payload.get("options") if isinstance(payload.get("options"), dict) else {}
    return {
        "spec_version": "1.0",
        "kind": expected_singular,
        "slug": slug,
        "name": raw_name[:120],
        "description": str(payload.get("description") or "").strip()[:300],
        "app_slug": app_slug,
        "object_type": obj_type,
        "object_slug": obj_slug,
        "format": fmt,
        "options": options,
        "updated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updated_by": str(payload.get("updated_by") or "unknown"),
    }


class LocalFolderSpecStore:
    """Filesystem-backed Saved Imports & Saved Exports manager jailed under base_dir/app_slug."""

    def __init__(self, base_dir: Path | str, app_slug: str) -> None:
        self.app_slug = normalize_spec_slug(app_slug)
        self.root_dir = (Path(base_dir).expanduser().resolve() / self.app_slug).resolve()

    def _kind_dir(self, kind: str) -> Path:
        if kind not in ("imports", "exports"):
            msg = f"Invalid spec kind: {kind}"
            raise SpecStoreError(msg)
        sub = (self.root_dir / f"saved_{kind}").resolve()
        if not sub.is_relative_to(self.root_dir):
            msg = "Resolved spec directory escapes jailed root."
            raise SpecStoreError(msg)
        return sub

    def _spec_path(self, kind: str, spec_slug: str) -> Path:
        if not SPEC_SLUG_RE.match(spec_slug):
            msg = f"Invalid spec slug: {spec_slug}"
            raise SpecStoreError(msg)
        suffix = ".import.json" if kind == "imports" else ".export.json"
        kdir = self._kind_dir(kind)
        target = (kdir / f"{spec_slug}{suffix}").resolve()
        if not target.is_relative_to(kdir):
            msg = "Resolved spec path escapes jailed folder."
            raise SpecStoreError(msg)
        return target

    def list_specs(self, kind: str) -> list[dict[str, Any]]:
        kdir = self._kind_dir(kind)
        if not kdir.is_dir():
            return []
        suffix = ".import.json" if kind == "imports" else ".export.json"
        specs: list[dict[str, Any]] = []
        for fpath in sorted(kdir.glob(f"*{suffix}")):
            try:
                if fpath.stat().st_size > MAX_SPEC_BYTES:
                    continue
                data = json.loads(fpath.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data.setdefault("slug", fpath.name[: -len(suffix)])
                    specs.append(data)
            except (OSError, json.JSONDecodeError):
                continue
        return specs

    def get_spec(self, kind: str, spec_slug: str) -> dict[str, Any] | None:
        path = self._spec_path(kind, spec_slug)
        if not path.is_file():
            return None
        if path.stat().st_size > MAX_SPEC_BYTES:
            msg = "Spec file exceeds maximum allowed size."
            raise SpecStoreError(msg)
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None

    def save_spec(self, kind: str, payload: dict[str, Any], *, actor: str) -> dict[str, Any]:
        payload_copy = dict(payload)
        payload_copy["updated_by"] = actor
        clean = validate_spec_payload(kind, payload_copy, app_slug=self.app_slug)
        serialized = json.dumps(clean, indent=2) + "\n"
        if len(serialized.encode("utf-8")) > MAX_SPEC_BYTES:
            msg = "Serialized spec exceeds 64 KB limit."
            raise SpecStoreError(msg)
        kdir = self._kind_dir(kind)
        kdir.mkdir(parents=True, exist_ok=True)
        path = self._spec_path(kind, clean["slug"])
        path.write_text(serialized, encoding="utf-8")
        return clean

    def delete_spec(self, kind: str, spec_slug: str) -> bool:
        path = self._spec_path(kind, spec_slug)
        if path.is_file():
            path.unlink()
            return True
        return False
