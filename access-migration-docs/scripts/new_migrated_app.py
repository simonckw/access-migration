#!/usr/bin/env python3
"""Factory CLI Scaffolder (AREA-08 / TOOL-03).

Generates the canonical sub-package layout under app/domains/<domain>/<slug>/ inside a batch project,
instantiating migration_manifest.json v2.0, SCHEMA_MAPPING.json, MIGRATION_PLAN.md, UI_MACRO_NOTES.md,
CUTOVER_CHECKLIST.md, and FastAPI/SQLAlchemy/service/template/test stubs.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

VALID_DOMAINS = (
    "finance",
    "supply_chain",
    "hr",
    "compliance",
    "operations",
    "sales",
    "rnd",
    "general_services",
)
VALID_TENANTS = ("ob_tenant_01", "ob_tenant_02", "ob_tenant_03", "ob_tenant_04")
VALID_TIERS = ("tier_1_sox", "tier_2_operational", "tier_3_departmental")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_]{1,40}$")


def scaffold_app(
    batch_root: Path,
    docs_root: Path,
    domain: str,
    slug: str,
    tenant: str,
    archetype: int,
    tier: str,
    owner: str,
    display_name: str,
) -> Path:
    if domain not in VALID_DOMAINS:
        raise ValueError(f"Invalid domain {domain!r}; expected one of {VALID_DOMAINS}")
    if not SLUG_RE.match(slug):
        raise ValueError(f"Invalid slug {slug!r}; must match {SLUG_RE.pattern}")
    if tenant not in VALID_TENANTS:
        raise ValueError(f"Invalid OceanBase tenant {tenant!r}; expected one of {VALID_TENANTS}")
    if tier not in VALID_TIERS:
        raise ValueError(f"Invalid tier {tier!r}; expected one of {VALID_TIERS}")

    app_dir = batch_root / "app" / "domains" / domain / slug
    if app_dir.exists():
        raise FileExistsError(f"App directory already exists: {app_dir}")

    for sub in (
        "",
        "services",
        f"templates/{slug}/partials",
        "reports/weasyprint",
        "reports/typst",
        "tests",
    ):
        (app_dir / sub).mkdir(parents=True, exist_ok=True)

    # Ensure package __init__.py files exist along the domain hierarchy
    for pkg in (
        batch_root / "app",
        batch_root / "app" / "domains",
        batch_root / "app" / "domains" / domain,
        app_dir,
        app_dir / "services",
    ):
        init_file = pkg / "__init__.py"
        if not init_file.exists():
            init_file.write_text("", encoding="utf-8")

    # 1. migration_manifest.json v2.0 (OceanBase Oracle Mode + Corporate S3 + Strictly IT-Implemented Reporting per ASM-04/ASM-05)
    slug_upper = slug.upper()
    manifest = {
        "schema_version": "2.0",
        "app": {
            "slug": slug,
            "display_name": display_name,
            "domain": domain,
            "archetype": archetype,
            "criticality_tier": tier,
            "business_owner_sam": owner,
        },
        "database": {
            "oceanbase_tenant": tenant,
            "wire_protocol_mode": "oracle",
            "schema_name": f"ACCESS_{slug_upper}",
            "bi_resource_group": "BI_OLAP",
            "external_oracle_dblinks": [],
            "synced_reference_schemas": [],
        },
        "storage": {
            "s3_prefix": f"s3://corp-access-mig/{domain}/{slug}/",
        },
        "security": {
            "security_status": "deferred_for_prod",
            "pii_rls_reviewed": False,
            "ad_groups": {
                "admin": f"GRP_APP_{slug_upper}_ADMIN",
                "editor": f"GRP_APP_{slug_upper}_EDITOR",
                "viewer": f"GRP_APP_{slug_upper}_VIEWER",
            },
            "row_level_scoping": {
                "enabled": False,
                "filter_expression": None,
            },
            "column_masking": [],
        },
        "reporting": {
            "enabled": archetype == 2,
            "source_layer": "oceanbase_ro_view",
            "excel_download_enabled": True,
            "excel_upload_enabled": archetype != 2,
            "pdf_engines": [],
        },
        "legacy_source": {
            "original_path": "legacy_exports/",
            "retirement_date": None,
            "archive_s3_uri": None,
        },
    }
    (app_dir / "migration_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # 2. Instantiate per-app templates from central docs
    tmpl_dir = docs_root / "docs" / "06-operations-and-templates" / "templates"
    for src_name, dst_name in (
        ("MIGRATION_PLAN.template.md", "MIGRATION_PLAN.md"),
        ("SCHEMA_MAPPING.template.json", "SCHEMA_MAPPING.json"),
        ("UI_MACRO_NOTES.template.md", "UI_MACRO_NOTES.md"),
        ("CUTOVER_CHECKLIST.template.md", "CUTOVER_CHECKLIST.md"),
    ):
        src = tmpl_dir / src_name
        if src.exists():
            text = src.read_text(encoding="utf-8")
            text = text.replace("<slug>", slug).replace("<SLUG>", slug_upper).replace("<domain>", domain).replace("ob_tenant_01", tenant)
            (app_dir / dst_name).write_text(text, encoding="utf-8")

    # 3. Canonical Python stubs
    (app_dir / "models.py").write_text(
        f'"""SQLAlchemy 2.0 ORM models for {slug} (Oracle Dev / OceanBase Oracle Mode schema: ACCESS_{slug_upper})."""\n\n'
        f'SCHEMA_NAME = "ACCESS_{slug_upper}"\n',
        encoding="utf-8",
    )
    (app_dir / "schemas.py").write_text(
        f'"""Pydantic v2 request/response DTOs for {slug} (enforce RTRIM and version field)."""\n',
        encoding="utf-8",
    )
    (app_dir / "queries.py").write_text(
        f'"""Lane 1 parameterized SQLAlchemy 2.0 queries for {slug}."""\n',
        encoding="utf-8",
    )
    (app_dir / "services" / "domain_service.py").write_text(
        f'"""Transactional business logic, VBA ports, optimistic locking, and audit_field_log for {slug}."""\n',
        encoding="utf-8",
    )
    (app_dir / "services" / "report_service.py").write_text(
        f'"""Pre-computed ReportContext (grouping, subtotals, RunningSum, HideDuplicates) for {slug}."""\n',
        encoding="utf-8",
    )
    (app_dir / "nav_registry.py").write_text(
        f'"""Declarative MS Access-style Navigation Pane registry for {slug} (SPEC-04 Sec. 1b).\n\n'
        'Populated in Stage 4c so migration-ui-shell renders the familiar 5-group left sidebar\n'
        '(Tables, Queries, Forms, Reports, Macros) filtered by the signed-in user role.\n'
        '"""\n\n'
        "from __future__ import annotations\n\n"
        "from dataclasses import dataclass\n\n\n"
        "@dataclass(frozen=True)\n"
        "class NavItem:\n"
        "    slug: str\n"
        "    label: str\n"
        "    url: str\n"
        '    min_role: str = "viewer"  # viewer | editor | admin\n'
        '    kind: str = "view"  # table | select_query | action_query | form | report | macro\n\n\n'
        "NAV_REGISTRY: dict[str, list[NavItem]] = {\n"
        '    "tables": [],\n'
        '    "queries": [],\n'
        '    "forms": [],\n'
        '    "reports": [],\n'
        '    "macros": [],\n'
        "}\n",
        encoding="utf-8",
    )
    (app_dir / "router.py").write_text(
        f'"""FastAPI APIRouter for {slug}, mounted at /apps/{domain}/{slug}."""\n\n'
        "from fastapi import APIRouter\n\n"
        f'router = APIRouter(prefix="/apps/{domain}/{slug}", tags=["{domain}:{slug}"])\n\n\n'
        '@router.get("/healthz")\n'
        "def healthz() -> dict[str, str]:\n"
        f'    return {{"status": "ok", "app": "{slug}", "domain": "{domain}"}}\n',
        encoding="utf-8",
    )

    for test_name in ("test_queries.py", "test_services.py", "test_ui_routes.py", "test_pdf_reports.py"):
        (app_dir / "tests" / test_name).write_text(
            f'"""Automated verification tests ({test_name}) for {slug}."""\n',
            encoding="utf-8",
        )

    return app_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Scaffold a migrated MS Access app sub-package.")
    parser.add_argument(
        "--project-root",
        "--batch-root",
        dest="project_root",
        type=Path,
        default=Path.cwd(),
        help="Target per-DB project root (e.g., ~/access-migration/<database_name>)",
    )
    parser.add_argument("--domain", default="general_services", choices=VALID_DOMAINS)
    parser.add_argument("--slug", required=True, help="Lowercase snake_case app slug")
    parser.add_argument("--tenant", default="ob_tenant_01", choices=VALID_TENANTS, help="Target OceanBase tenant")
    parser.add_argument("--archetype", type=int, default=3, choices=(1, 2, 3, 4))
    parser.add_argument("--tier", default="tier_2_operational", choices=VALID_TIERS)
    parser.add_argument("--owner", required=True, help="Business owner AD sAMAccountName")
    parser.add_argument("--display-name", default=None, help="Human-readable application name")
    args = parser.parse_args()

    docs_root = Path(__file__).resolve().parent.parent
    display_name = args.display_name or args.slug.replace("_", " ").title()
    try:
        app_dir = scaffold_app(
            batch_root=args.project_root.resolve(),
            docs_root=docs_root,
            domain=args.domain,
            slug=args.slug,
            tenant=args.tenant,
            archetype=args.archetype,
            tier=args.tier,
            owner=args.owner,
            display_name=display_name,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Scaffolded app sub-package: {app_dir}")
    print(f"  Manifest: {app_dir / 'migration_manifest.json'}")
    print(f"  Plan:     {app_dir / 'MIGRATION_PLAN.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
