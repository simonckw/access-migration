#!/usr/bin/env python3
"""CI Gate #2 — migration_manifest.json v2.0 validator (ASM-04, ASM-05), OceanBase policy SQL & Unified Portal catalog exporter."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VALID_DOMAINS = {
    "finance",
    "supply_chain",
    "hr",
    "compliance",
    "operations",
    "sales",
    "rnd",
    "general_services",
}
VALID_TIERS = {"tier_1_sox", "tier_2_operational", "tier_3_departmental"}
VALID_TENANTS = {"ob_tenant_01", "ob_tenant_02", "ob_tenant_03", "ob_tenant_04"}
VALID_REPORT_LAYERS = {"oceanbase_ro_view", "oceanbase_olap_mv", "oltp_rowstore"}
VALID_PDF_ENGINES = {"weasyprint", "typst"}
VALID_SECURITY_STATUSES = {"deferred_for_prod", "prod_ready"}
PLACEHOLDER_OWNERS = {"", "tbd", "tbd_owner", "deferred_prod", "unknown", "<business_owner_sam>"}
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_]{1,40}$")
ACCESS_SCHEMA_RE = re.compile(r"^ACCESS_[A-Z0-9_]{1,53}$")


def validate_manifest(path: Path, seen_slugs: set[str], seen_schemas: set[str], prod: bool = False) -> list[str]:
    errs: list[str] = []
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"{path}: invalid JSON ({exc})"]

    raw_lower = json.dumps(m).lower()
    for forbidden in ("superset", "tableau", "trino", "cloudera", "ozone_prefix", "minio", "user_saved_views"):
        if forbidden in raw_lower:
            errs.append(
                f"{path}: forbidden retired stack/design reference {forbidden!r} "
                f"(replaced by OceanBase HTAP + Corporate S3 + IT-authored FastAPI reporting per ASM-04/ASM-05)"
            )

    if m.get("schema_version") != "2.0":
        errs.append(f"{path}: schema_version must be '2.0'")

    app = m.get("app", {})
    slug = app.get("slug", "")
    domain = app.get("domain", "")
    tier = app.get("criticality_tier", "")
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        errs.append(f"{path}: invalid app.slug {slug!r}")
    elif slug in seen_slugs:
        errs.append(f"{path}: duplicate app.slug {slug!r}")
    else:
        seen_slugs.add(slug)

    if domain not in VALID_DOMAINS:
        errs.append(f"{path}: invalid app.domain {domain!r}")
    if tier not in VALID_TIERS:
        errs.append(f"{path}: invalid app.criticality_tier {tier!r}")

    db = m.get("database", {})
    tenant = db.get("oceanbase_tenant", "")
    wire_mode = db.get("wire_protocol_mode", "oracle")
    schema = db.get("schema_name", "")
    rg = db.get("bi_resource_group", "")
    if tenant not in VALID_TENANTS:
        errs.append(f"{path}: invalid database.oceanbase_tenant {tenant!r}")
    if wire_mode != "oracle":
        errs.append(f"{path}: database.wire_protocol_mode must be 'oracle' per ASM-04 (got {wire_mode!r})")
    if not isinstance(schema, str) or (
        not ACCESS_SCHEMA_RE.match(schema.upper()) and schema.upper() != f"DB_{slug.upper()}"
    ):
        errs.append(
            f"{path}: database.schema_name must follow 'ACCESS_<NORMALIZED_MS_ACCESS_DATABASE_NAME>' "
            f"(e.g. 'ACCESS_{slug.upper()}'), got {schema!r}"
        )
    elif schema.upper() in seen_schemas:
        errs.append(f"{path}: duplicate database.schema_name {schema!r}")
    else:
        seen_schemas.add(schema.upper())
    if not isinstance(rg, str) or rg.upper() != "BI_OLAP":
        errs.append(f"{path}: database.bi_resource_group must be 'BI_OLAP' for HTAP isolation (got {rg!r})")

    sec = m.get("security", {})
    sec_status = sec.get("security_status", "deferred_for_prod")
    pii_reviewed = bool(sec.get("pii_rls_reviewed", False))
    if sec_status not in VALID_SECURITY_STATUSES:
        errs.append(f"{path}: invalid security.security_status {sec_status!r} (expected one of {sorted(VALID_SECURITY_STATUSES)})")

    if prod:
        owner = str(app.get("business_owner_sam", "")).strip().lower()
        if owner in PLACEHOLDER_OWNERS:
            errs.append(f"{path}: PROD GATE (ASM-06) — app.business_owner_sam must be a confirmed AD username (got {app.get('business_owner_sam')!r})")
        if sec_status != "prod_ready":
            errs.append(f"{path}: PROD GATE (ASM-06) — security.security_status must be 'prod_ready' before production rollout (got {sec_status!r})")
        if not pii_reviewed:
            errs.append(f"{path}: PROD GATE (ASM-06) — security.pii_rls_reviewed must be true after PII/masking/DBMS_RLS review")

    rls = sec.get("row_level_scoping", {})
    rls_enabled = bool(rls.get("enabled", False))
    masking = sec.get("column_masking", [])
    if rls_enabled and not rls.get("filter_expression"):
        errs.append(f"{path}: security.row_level_scoping.filter_expression required when enabled=true")

    rep = m.get("reporting")
    if not isinstance(rep, dict):
        errs.append(f"{path}: missing required 'reporting' section (AREA-06 / ASM-05)")
    else:
        source_layer = rep.get("source_layer", "")
        if source_layer not in VALID_REPORT_LAYERS:
            errs.append(f"{path}: invalid reporting.source_layer {source_layer!r} (expected one of {sorted(VALID_REPORT_LAYERS)})")
        pdf_engines = rep.get("pdf_engines", [])
        if not isinstance(pdf_engines, list) or any(e not in VALID_PDF_ENGINES for e in pdf_engines):
            errs.append(f"{path}: invalid reporting.pdf_engines {pdf_engines!r} (expected subset of {sorted(VALID_PDF_ENGINES)})")
        has_sensitive = rls_enabled or (isinstance(masking, list) and len(masking) > 0)
        if has_sensitive and source_layer == "oceanbase_olap_mv":
            errs.append(
                f"{path}: AREA-06 VIOLATION — RLS or column_masking active, so "
                f"reporting.source_layer MUST NOT be unscoped 'oceanbase_olap_mv' (use governed 'oceanbase_ro_view')"
            )

    return errs


def emit_oceanbase_policy_sql(manifest: dict[str, object]) -> str:
    app = manifest["app"]
    db = manifest["database"]
    sec = manifest["security"]
    slug = app["slug"]
    tenant = db["oceanbase_tenant"]
    schema = db["schema_name"]
    rg = db["bi_resource_group"]
    rls = sec.get("row_level_scoping", {})
    masks = sec.get("column_masking", [])

    lines = [
        f"-- Declarative Oracle Dev / OceanBase Enterprise Oracle-Mode Security Policy for {slug}",
        f"-- Target Tenant: {tenant} | Schema: {schema} | Reporting Resource Group: {rg}",
        "-- Portable across Oracle 23ai Free Docker (Months 1-3 Dev) and OceanBase Oracle Mode (Month +3 Prod)",
        "-- Generated from migration_manifest.json (AREA-01 / AREA-04 / AREA-06 / ASM-05)",
        "",
        f"-- 1. Bind SVC_FASTAPI_RO to capped {rg} Resource Group (OceanBase DBMS_RESOURCE_MANAGER):",
        f"-- BEGIN DBMS_RESOURCE_MANAGER.SET_CONSUMER_GROUP_MAPPING('ORACLE_USER', 'SVC_FASTAPI_RO', '{rg}'); END;",
        "-- /",
        "",
        "-- 2. FastAPI reporting pool session hook (sets CLIENT_IDENTIFIER per checked-out connection for DBMS_RLS):",
        "-- BEGIN DBMS_SESSION.SET_IDENTIFIER(:actor_sam); END;",
        "-- /",
    ]
    if rls.get("enabled"):
        lines.extend([
            "",
            f"-- 3. Kernel-Level Row-Level Security (DBMS_RLS / VPD) predicate for {schema}:",
            f"--    WHERE {rls.get('filter_expression')}",
            "-- BEGIN",
            "--   DBMS_RLS.ADD_POLICY(",
            f"--     object_schema   => '{schema}',",
            f"--     object_name     => 'V_{slug.upper()}_RPT_MAIN',",
            f"--     policy_name     => 'RLS_{slug.upper()}_SCOPE',",
            f"--     function_schema => '{schema}',",
            f"--     policy_function => 'FN_RLS_{slug.upper()}_PREDICATE',",
            "--     statement_types => 'SELECT'",
            "--   );",
            "-- END;",
            "-- /",
        ])
    else:
        lines.append("-- 3. Row-Level Security (DBMS_RLS): disabled (unrestricted reporting views permitted)")

    if masks:
        lines.append("-- 4. Column Masking rules to enforce inside governed reporting views:")
        for item in masks:
            lines.append(f"--   {schema}.{item['table']}.{item['column']} -> {item['mask_type']}")
    else:
        lines.append("-- 4. Column Masking: none")

    lines.append("-- 5. Least-privilege view-only grant for FastAPI/Celery reporting (zero end-user DB accounts per ASM-05):")
    lines.append(f"-- GRANT SELECT ON {schema}.V_{slug.upper()}_RPT_MAIN TO SVC_FASTAPI_RO;")
    return "\n".join(lines) + "\n"


def build_portal_catalog(manifests: list[dict[str, object]]) -> dict[str, object]:
    """Build portal_catalog.json v2.0 for the Unified App Portal (/ and /portal/nav)."""
    entries: list[dict[str, object]] = []
    domains: set[str] = set()

    for m in manifests:
        app = m["app"]
        db = m["database"]
        sec = m["security"]
        rep = m.get("reporting", {})

        slug = str(app["slug"])
        domain = str(app["domain"])
        archetype = int(app.get("archetype", 3))
        domains.add(domain)

        ad_groups = sec.get("ad_groups", {})
        allowed_groups: set[str] = set()
        if isinstance(ad_groups, dict):
            for val in ad_groups.values():
                if isinstance(val, str) and val.strip():
                    allowed_groups.add(val.strip())
                elif isinstance(val, list):
                    for item in val:
                        if isinstance(item, str) and item.strip():
                            allowed_groups.add(item.strip())

        entry = {
            "slug": slug,
            "display_name": app.get("display_name") or slug.replace("_", " ").title(),
            "domain": domain,
            "archetype": archetype,
            "entry_type": "reporting_hub" if archetype == 2 else "oltp_web_app",
            "criticality_tier": app.get("criticality_tier", "tier_2_operational"),
            "business_owner_sam": app.get("business_owner_sam", ""),
            "status": app.get("status", "active"),
            "mount_path": f"/apps/{domain}/{slug}/",
            "allowed_ad_groups": sorted(allowed_groups),
            "ad_groups": ad_groups,
            "security_status": sec.get("security_status", "deferred_for_prod"),
            "oceanbase_tenant": db.get("oceanbase_tenant", ""),
            "schema_name": db.get("schema_name", ""),
            "rls_enabled": bool(sec.get("row_level_scoping", {}).get("enabled", False)),
            "reporting": rep,
        }
        entries.append(entry)

    entries.sort(key=lambda e: (str(e["domain"]), str(e["display_name"]).lower(), str(e["slug"])))
    return {
        "schema_version": "2.0",
        "app_count": len(entries),
        "domains": sorted(domains),
        "apps": entries,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate migration_manifest.json files, emit OceanBase policy SQL, and build portal_catalog.json."
    )
    parser.add_argument(
        "--root",
        type=Path,
        action="append",
        help="Root directory to search for migration_manifest.json (repeatable across multiple batch repos; defaults to cwd)",
    )
    parser.add_argument("--validate-only", action="store_true", help="CI Gate #2 validation only")
    parser.add_argument("--prod", action="store_true", help="Enforce Stage 5 production security gate (ASM-06: prod_ready, pii_rls_reviewed, real owner SAM)")
    parser.add_argument("--emit-ob-policies", type=Path, help="Output directory for generated OceanBase SQL security policy files")
    parser.add_argument("--emit-portal-catalog", type=Path, help="Output JSON path for Unified App Portal catalog (portal_catalog.json)")
    args = parser.parse_args()

    roots = args.root if args.root else [Path.cwd()]
    manifests: list[Path] = []
    seen_paths: set[Path] = set()
    skip_dirs = {".git", ".venv", "venv", "__pycache__", "templates", "access-migration-docs", "docs-ref", "scripts-ref"}
    for root in roots:
        for p in sorted(root.rglob("migration_manifest.json")):
            rp = p.resolve()
            if not any(part in skip_dirs for part in p.parts) and rp not in seen_paths:
                seen_paths.add(rp)
                manifests.append(p)

    if not manifests:
        print(f"CI GATE #2 PASSED: no migration_manifest.json files found under {', '.join(str(r) for r in roots)}.")
        if args.emit_portal_catalog and not args.validate_only:
            args.emit_portal_catalog.parent.mkdir(parents=True, exist_ok=True)
            args.emit_portal_catalog.write_text(
                json.dumps(build_portal_catalog([]), indent=2) + "\n", encoding="utf-8"
            )
            print(f"  Emitted empty Unified Portal catalog: {args.emit_portal_catalog}")
        return 0

    seen_slugs: set[str] = set()
    seen_schemas: set[str] = set()
    all_errors: list[str] = []
    parsed: list[tuple[Path, dict[str, object]]] = []

    for mp in manifests:
        errs = validate_manifest(mp, seen_slugs, seen_schemas, prod=args.prod)
        all_errors.extend(errs)
        if not errs:
            parsed.append((mp, json.loads(mp.read_text(encoding="utf-8"))))

    if all_errors:
        print("CI GATE #2 FAILED:", file=sys.stderr)
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    mode_label = "PROD STRICT (ASM-06)" if args.prod else "DEV/TEST (ASM-06 deferral allowed)"
    print(f"CI GATE #2 PASSED [{mode_label}]: {len(parsed)} manifest(s) validated cleanly (OceanBase Oracle Mode + ASM-05).")
    if args.emit_ob_policies and not args.validate_only:
        args.emit_ob_policies.mkdir(parents=True, exist_ok=True)
        for _, m in parsed:
            slug = m["app"]["slug"]
            out_file = args.emit_ob_policies / f"ob_policy_{slug}.sql"
            out_file.write_text(emit_oceanbase_policy_sql(m), encoding="utf-8")
            print(f"  Emitted OceanBase policy SQL: {out_file}")

    if args.emit_portal_catalog and not args.validate_only:
        args.emit_portal_catalog.parent.mkdir(parents=True, exist_ok=True)
        catalog = build_portal_catalog([m for _, m in parsed])
        args.emit_portal_catalog.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
        print(f"  Emitted Unified Portal catalog ({catalog['app_count']} app(s)): {args.emit_portal_catalog}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
