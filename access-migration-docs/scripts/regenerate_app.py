#!/usr/bin/env python3
"""One-command regeneration-safe compiler runner for any per-DB MS Access Migration workspace (Phase 3).

Auto-discovers domain, slug, and tenant from migration_manifest.json (falling back to folder name +
general_services), loads ir_overrides.json if present, updates APP_IR.json + SCHEMA_MAPPING.json,
and regenerates all *_gen.py / template artifacts WITHOUT clobbering any custom facade/service code.

Usage (from ~/access-migration/<database_name>/):
  python3 scripts-ref/regenerate_app.py
  python3 scripts-ref/regenerate_app.py --exports-dir legacy_exports --overwrite-shims
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent


def discover_app_coords(project_root: Path) -> tuple[str, str, str]:
    manifests = sorted(project_root.glob("app/domains/*/*/migration_manifest.json"))
    if manifests:
        data = json.loads(manifests[0].read_text(encoding="utf-8"))
        app = data.get("app", {})
        db = data.get("database", {})
        slug = str(app.get("slug") or project_root.name)
        domain = str(app.get("domain") or "general_services")
        tenant = str(db.get("oceanbase_tenant") or "ob_tenant_01")
        return domain, slug, tenant
    return "general_services", project_root.name.lower().replace("-", "_"), "ob_tenant_01"


def main() -> int:
    parser = argparse.ArgumentParser(description="Regenerate deterministic IR & Phase 1-3 code safely.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd(), help="Per-DB workspace root (default: cwd)")
    parser.add_argument("--exports-dir", type=Path, help="Path to legacy_exports/ (default: <project-root>/legacy_exports)")
    parser.add_argument("--overwrite-shims", action="store_true", help="Force overwrite facade shim files")
    args = parser.parse_args()

    project_root = args.project_root.resolve()
    exports_dir = (args.exports_dir or (project_root / "legacy_exports")).resolve()
    domain, slug, tenant = discover_app_coords(project_root)
    app_dir = project_root / "app" / "domains" / domain / slug
    ir_path = app_dir / "APP_IR.json"
    sm_path = app_dir / "SCHEMA_MAPPING.json"
    overrides_path = app_dir / "ir_overrides.json"

    parse_cmd = [
        sys.executable,
        str(SCRIPT_DIR / "parse_access_ir.py"),
        "--exports-dir",
        str(exports_dir),
        "--slug",
        slug,
        "--domain",
        domain,
        "--tenant",
        tenant,
        "--out",
        str(ir_path),
        "--emit-schema-mapping",
        str(sm_path),
    ]
    if overrides_path.exists():
        parse_cmd.extend(["--overrides", str(overrides_path)])

    print(f"[1/2] Parsing IR ({domain}/{slug})...")
    subprocess.run(parse_cmd, check=True)

    gen_cmd = [
        sys.executable,
        str(SCRIPT_DIR / "generate_from_ir.py"),
        "--ir",
        str(ir_path),
        "--app-dir",
        str(app_dir),
    ]
    if args.overwrite_shims:
        gen_cmd.append("--overwrite-shims")

    print(f"[2/2] Regenerating deterministic artifacts ({app_dir})...")
    subprocess.run(gen_cmd, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
