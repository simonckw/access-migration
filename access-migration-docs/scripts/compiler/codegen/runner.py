"""Phase 1-3 deterministic codegen orchestrator & CLI entrypoint (FIND-080)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .crud import generate_crud_service
from .forms_html import generate_form_template
from .host_files import (
    generate_alembic_env,
    generate_alembic_ini,
    generate_ir_overrides_template,
    generate_standalone_main,
)
from .models import generate_alembic_initial, generate_models
from .nav_registry import generate_nav_registry
from .queries import generate_queries
from .reporting import generate_report_service
from .router import generate_router, serialize_runtime_meta
from .schemas import generate_schemas
from .shims import ensure_facade_shims
from .tests_gen import generate_phase1_tests, generate_phase2_tests
from .vba_notes import (
    generate_ui_macro_notes,
    generate_vba_stub_tests,
    generate_vba_stubs,
)
from .views_html import (
    generate_macro_template,
    generate_query_template,
    generate_report_print_template,
    generate_report_template,
    generate_table_template,
)


def generate_all(
    ir: dict[str, Any],
    app_dir: Path,
    *,
    overwrite_shims: bool = False,
) -> list[Path]:
    slug = ir["app"]["slug"]
    for sub in (
        "migrations/versions",
        "services",
        f"templates/{slug}/tables",
        f"templates/{slug}/forms",
        f"templates/{slug}/queries",
        f"templates/{slug}/reports",
        f"templates/{slug}/reports_print",
        f"templates/{slug}/macros",
        "reports/weasyprint",
        "tests",
    ):
        (app_dir / sub).mkdir(parents=True, exist_ok=True)
    if not (app_dir / "services" / "__init__.py").exists():
        (app_dir / "services" / "__init__.py").write_text("", encoding="utf-8")

    written: list[Path] = []
    outputs = {
        app_dir / "app_runtime_meta_gen.json": serialize_runtime_meta(ir),
        app_dir / "models_gen.py": generate_models(ir),
        app_dir / "migrations" / "versions" / "0001_initial_schema_gen.py": generate_alembic_initial(ir),
        app_dir / "schemas_gen.py": generate_schemas(ir),
        app_dir / "nav_registry_gen.py": generate_nav_registry(ir),
        app_dir / "queries_gen.py": generate_queries(ir),
        app_dir / "crud_service_gen.py": generate_crud_service(ir),
        app_dir / "services" / "report_service_gen.py": generate_report_service(ir),
        app_dir / "services" / "vba_stubs_gen.py": generate_vba_stubs(ir),
        app_dir / "router_gen.py": generate_router(ir),
        app_dir / "UI_MACRO_NOTES.md": generate_ui_macro_notes(ir),
        app_dir / "tests" / "test_generated_phase1.py": generate_phase1_tests(ir),
        app_dir / "tests" / "test_generated_phase2.py": generate_phase2_tests(ir),
        app_dir / "tests" / "test_vba_stubs_gen.py": generate_vba_stub_tests(ir),
    }

    for out_path, content in outputs.items():
        out_path.write_text(content, encoding="utf-8")
        written.append(out_path)

    overrides_path = app_dir / "ir_overrides.json"
    if not overrides_path.exists():
        overrides_path.write_text(generate_ir_overrides_template(ir), encoding="utf-8")
        written.append(overrides_path)

    for tbl in ir["tables"]:
        tpl_path = app_dir / "templates" / slug / "tables" / f"{tbl['slug']}.html"
        tpl_path.write_text(generate_table_template(ir, tbl), encoding="utf-8")
        written.append(tpl_path)

    for form_obj in ir.get("objects", {}).get("forms", []):
        fpath = app_dir / "templates" / slug / "forms" / f"{form_obj['slug']}.html"
        fpath.write_text(generate_form_template(ir, form_obj), encoding="utf-8")
        written.append(fpath)

    for q_obj in ir.get("objects", {}).get("queries", []):
        qpath = app_dir / "templates" / slug / "queries" / f"{q_obj['slug']}.html"
        qpath.write_text(generate_query_template(ir, q_obj), encoding="utf-8")
        written.append(qpath)

    for r_obj in ir.get("objects", {}).get("reports", []):
        rpath = app_dir / "templates" / slug / "reports" / f"{r_obj['slug']}.html"
        rpath.write_text(generate_report_template(ir, r_obj), encoding="utf-8")
        written.append(rpath)
        print_html = generate_report_print_template(ir, r_obj)
        ppath = app_dir / "templates" / slug / "reports_print" / f"{r_obj['slug']}.html"
        ppath.write_text(print_html, encoding="utf-8")
        written.append(ppath)
        wpath = app_dir / "reports" / "weasyprint" / f"{r_obj['slug']}.html"
        wpath.write_text(print_html, encoding="utf-8")
        written.append(wpath)

    for m_obj in ir.get("objects", {}).get("macros", []):
        mpath = app_dir / "templates" / slug / "macros" / f"{m_obj['slug']}.html"
        mpath.write_text(generate_macro_template(ir, m_obj), encoding="utf-8")
        written.append(mpath)

    written.extend(ensure_facade_shims(app_dir, overwrite=overwrite_shims))

    if len(app_dir.parents) >= 4 and app_dir.parents[2].name == "app" and app_dir.parents[1].name == "domains":
        project_root = app_dir.parents[3]
        (project_root / "alembic").mkdir(parents=True, exist_ok=True)
        host_files = {
            project_root / "app" / "main.py": generate_standalone_main(ir),
            project_root / "alembic.ini": generate_alembic_ini(ir),
            project_root / "alembic" / "env.py": generate_alembic_env(ir),
        }
        for hpath, hcontent in host_files.items():
            if not hpath.exists():
                hpath.write_text(hcontent, encoding="utf-8")
                written.append(hpath)

    return written


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Deterministically generate Phase 1-3 FastAPI/SQLAlchemy/ui_shell artifacts from APP_IR.json."
    )
    parser.add_argument("--ir", type=Path, required=True, help="Path to APP_IR.json produced by parse_access_ir.py")
    parser.add_argument("--app-dir", type=Path, help="Target app sub-package dir (defaults to <ir_dir>)")
    parser.add_argument("--overwrite-shims", action="store_true", help="Overwrite facade shim files")
    args = parser.parse_args()

    ir = json.loads(args.ir.read_text(encoding="utf-8"))
    app_dir = (args.app_dir or args.ir.parent).resolve()
    written = generate_all(ir, app_dir, overwrite_shims=args.overwrite_shims)

    ai_queries = [q["legacy_name"] for q in ir.get("objects", {}).get("queries", []) if q.get("needs_ai_review")]
    ai_vba = [
        f"{p['module_name']}.{p['proc_name']}"
        for p in ir.get("objects", {}).get("vba_procedures", [])
        if p.get("classification") == "backend_service"
    ]
    print(f"Phase 1-3 codegen complete: generated {len(written)} file(s) under {app_dir}")
    print(
        f"  Remaining AI-TODO surface: {len(ai_queries)} complex querie(s) {ai_queries}, "
        f"{len(ai_vba)} backend VBA proc(s) {ai_vba}"
    )
    return 0
