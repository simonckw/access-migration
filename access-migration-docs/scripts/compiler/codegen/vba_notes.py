"""UI_MACRO_NOTES.md, services/vba_stubs_gen.py, and tests/test_vba_stubs_gen.py generators."""

from __future__ import annotations

import pprint
from typing import Any

from .common import GEN_HEADER


def generate_ui_macro_notes(ir: dict[str, Any]) -> str:
    app = ir["app"]
    lines = [
        f"# UI Macro Notes — `{app['slug']}` (`TMPL-03`, Auto-Generated from `APP_IR.json`)\n",
        "Deterministic classification of standalone `.macro` files and embedded form button macros (`SPEC-06` / `ASM-05`).\n",
        "## 1. Standalone Macros (`legacy_exports/macros/`)\n",
        "| Macro Name | Classification | Detected Actions | COM / Policy Flags | Target Disposition |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    macros = ir.get("objects", {}).get("macros", [])
    if not macros:
        lines.append("| *(none)* | — | — | — | — |")
    for m in macros:
        cls = m.get("classification", "ui_only")
        acts = ", ".join(m.get("actions", [])) or "none"
        flags = ", ".join(m.get("com_traps", [])) or ("ASM-05 user-saved SQL filter" if cls == "asm05_prohibited" else "None")
        disp = {
            "startup": "Map startup navigation to app landing route (`/apps/<domain>/<slug>/`).",
            "ui_only": "Pure UI navigation/control logic — handled via HTMX / Navigation Pane (no backend endpoint).",
            "asm05_prohibited": "**RETIRED per ASM-05:** Dynamic user-saved SQL filters (`ApplyFilter`) are prohibited; use Tabulator `headerFilter` or IT-authored views.",
            "business_workflow": "Port into typed Python service under `services/domain_service.py` + governed `/macros/<slug>` panel.",
        }.get(cls, "Review in Stage 4b.")
        lines.append(f"| `{m['legacy_name']}` | `{cls}` | `{acts}` | {flags} | {disp} |")

    lines.append("\n## 2. Embedded Form Button Macros (`legacy_exports/forms/*.form`)\n")
    lines.append("| Form | Button Caption | Embedded Actions | COM Traps |")
    lines.append("| :--- | :--- | :--- | :--- |")
    found_btn = False
    for f in ir.get("objects", {}).get("forms", []):
        for b in f.get("buttons", []):
            if b.get("macro_actions") or b.get("com_traps"):
                found_btn = True
                acts = ", ".join(b.get("macro_actions", [])) or "—"
                traps = ", ".join(b.get("com_traps", [])) or "None"
                lines.append(f"| `{f['legacy_name']}` | {b['caption']} | `{acts}` | {traps} |")
    if not found_btn:
        lines.append("| *(none)* | — | — | — |")

    lines.append("\n## 3. Additional `msaccess-vcs-addin` v5.1 Signals (`FIND-051`)\n")
    ao_cols = ir.get("append_only_columns") or []
    if ao_cols:
        lines.append("### Append-Only Columns (`AppendOnly=1` — Implement Timestamped History Table)\n")
        for ao in ao_cols:
            lines.append(f"- `{ao['legacy_table']}.{ao['legacy_column']}` (`{ao['table_slug']}.{ao['attr_name']}`)")
        lines.append("")
    ext_refs = [r for r in (ir.get("vbe_references") or []) if r.get("is_external_com")]
    if ext_refs:
        lines.append("### External COM / ActiveX VBE References (`vbe-references.json`)\n")
        for r in ext_refs:
            lines.append(f"- `{r['name']}` (GUID `{r['guid']}`, v{r['version']})")
        lines.append("")
    dmacros = ir.get("data_macros") or []
    if dmacros:
        lines.append("### Table Data Macros (`tdmacros/` — Port to SQLAlchemy Events / Service Layer)\n")
        for dm in dmacros:
            ev_list = dm.get("events") or []
            ev_suffix = f" — events: {', '.join(ev_list)}" if ev_list else ""
            lines.append(f"- `{dm['table']}` (`{dm['source_file']}`){ev_suffix}")
        lines.append("")
    imex = ir.get("imex_specs") or []
    if imex:
        lines.append("### Saved Import/Export Specifications (`imexspecs/`)\n")
        for sp in imex:
            lines.append(f"- `{sp['name']}` (`{sp['source_file']}`)")
        lines.append("")
    cf_forms = [f for f in ir.get("objects", {}).get("forms", []) if f.get("conditional_formatting")]
    if cf_forms:
        lines.append("### Form Conditional Formatting (`forms/*.json`)\n")
        for f in cf_forms:
            lines.append(f"- `{f['legacy_name']}`: {len(f['conditional_formatting'])} rule group(s)")
        lines.append("")
    if not (ao_cols or ext_refs or dmacros or imex or cf_forms):
        lines.append("*(No additional append-only columns, external COM references, table data macros, IMEX specs, or conditional formatting rules detected.)*\n")
    return "\n".join(lines)


def generate_vba_stubs(ir: dict[str, Any]) -> str:
    procs = ir.get("objects", {}).get("vba_procedures", [])
    backend_procs = [p for p in procs if p.get("classification") == "backend_service"]
    ui_procs = [p for p in procs if p.get("classification") == "ui_event"]

    uses_decimal = any(
        p.get("return_py_type") == "Decimal" or any(pr.get("py_type") == "Decimal" for pr in p.get("params", []))
        for p in backend_procs
    )
    uses_dt = any(
        p.get("return_py_type") == "datetime" or any(pr.get("py_type") == "datetime" for pr in p.get("params", []))
        for p in backend_procs
    )

    std_imports: list[str] = []
    if uses_dt:
        std_imports.append("from datetime import datetime")
    if uses_decimal:
        std_imports.append("from decimal import Decimal")
    std_imports.append("from typing import Any")

    inv_summary = [
        {
            "py_func_name": p["py_func_name"],
            "module": p["module_name"],
            "proc": p["proc_name"],
            "classification": p["classification"],
            "traps": p["detected_traps"],
            "source": f"{p['source_file']}:{p['start_line']}-{p['end_line']}",
        }
        for p in procs
    ]

    lines = [
        GEN_HEADER,
        '"""Deterministic typed Python stubs for legacy VBA backend procedures (SPEC-06 / Phase 3)."""\n',
        "from __future__ import annotations\n",
        *std_imports,
        "",
        f"VBA_PROC_INVENTORY: list[dict[str, Any]] = {pprint.pformat(inv_summary, width=100, sort_dicts=False)}\n",
    ]

    if ui_procs:
        lines.append("# UI-only form/report code-behind procedures (handled via HTMX/ui_shell, not backend services):")
        for up in ui_procs:
            lines.append(f"#   - {up['module_name']}.{up['proc_name']} ({up['source_file']}:{up['start_line']}-{up['end_line']})")
        lines.append("")

    for proc in backend_procs:
        sig_params: list[str] = []
        for pr in proc.get("params", []):
            ann = pr["py_type"]
            if pr.get("optional"):
                sig_params.append(f"{pr['py_name']}: {ann} | None = None")
            else:
                sig_params.append(f"{pr['py_name']}: {ann}")

        mutated = proc.get("mutated_byref_params", [])
        ret_t = proc.get("return_py_type", "Any")
        if mutated:
            byref_types = [
                next((pr["py_type"] for pr in proc["params"] if pr["py_name"] == m), "Any") for m in mutated
            ]
            ret_ann = f"tuple[{ret_t}, {', '.join(byref_types)}]" if ret_t != "None" else f"tuple[{', '.join(byref_types)}]"
        else:
            ret_ann = ret_t

        traps_str = ", ".join(proc.get("detected_traps", [])) or "None"
        lines.append(f"def {proc['py_func_name']}({', '.join(sig_params)}) -> {ret_ann}:")
        lines.append(
            f'    """Port of VBA {proc["module_name"]}.{proc["proc_name"]} '
            f'({proc["source_file"]}:{proc["start_line"]}-{proc["end_line"]}).'
        )
        lines.append(f"    Detected SPEC-06 traps: {traps_str}")
        if mutated:
            lines.append(f"    ByRef mutated parameters returned in tuple: {', '.join(mutated)}")
        lines.append('    """')
        lines.append("    # AI-TODO(VBA-PORT): Implement in services/domain_service.py and add golden tests.")
        lines.append(f'    msg = "VBA procedure {proc["module_name"]}.{proc["proc_name"]} not yet ported (Stage 4b)."\n    raise NotImplementedError(msg)\n')

    return "\n".join(lines) + "\n"


def generate_vba_stub_tests(ir: dict[str, Any]) -> str:
    app_info = ir["app"]
    slug = app_info["slug"]
    domain = app_info["domain"]
    backend_procs = [
        p["py_func_name"]
        for p in ir.get("objects", {}).get("vba_procedures", [])
        if p.get("classification") == "backend_service"
    ]
    lines = [
        GEN_HEADER,
        '"""Automated Phase 3 VBA Stub Contract & Golden Test Skeletons (SPEC-06)."""\n',
        "from __future__ import annotations\n",
        *(["import pytest\n"] if backend_procs else []),
        f"from app.domains.{domain}.{slug}.services import (\n    vba_stubs_gen,\n)\n",
        f"BACKEND_VBA_FUNCS: list[str] = {pprint.pformat(backend_procs, width=100, sort_dicts=False)}\n\n",
        "def test_vba_stubs_registry_and_exports() -> None:",
        "    assert isinstance(vba_stubs_gen.VBA_PROC_INVENTORY, list)",
        "    for fn_name in BACKEND_VBA_FUNCS:",
        "        assert callable(getattr(vba_stubs_gen, fn_name, None)), f'Missing VBA stub: {fn_name}'\n",
    ]
    for fn_name in backend_procs:
        lines.extend(
            [
                "",
                '@pytest.mark.skip(reason="AI-TODO(VBA-PORT): implement body in services/domain_service.py and enable golden test")',
                f"def test_golden_{fn_name}() -> None:",
                f"    assert callable(vba_stubs_gen.{fn_name})",
            ]
        )
    return "\n".join(lines) + "\n"

