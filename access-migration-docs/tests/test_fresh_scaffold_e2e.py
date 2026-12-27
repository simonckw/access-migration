"""End-to-end fresh scaffold -> regenerate_app -> Phase 1 & 2 tests + ruff + mypy on Kitchen-Sink Corpus."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from kitchen_sink_fixture import write_kitchen_sink_access_export

DOCS_ROOT = Path(__file__).resolve().parents[1]


def test_fresh_scaffold_and_regenerate_passes_all_generated_gates(tmp_path: Path) -> None:
    proj = tmp_path / "service_desk_ci"
    proj.mkdir()
    (proj / "docs-ref").symlink_to(DOCS_ROOT / "docs")
    (proj / "scripts-ref").symlink_to(DOCS_ROOT / "scripts")
    (proj / "ui-shell-ref").symlink_to(DOCS_ROOT / "ui_shell")
    write_kitchen_sink_access_export(proj / "legacy_exports")

    env = dict(os.environ)
    env["PYTHONPATH"] = str(proj)

    # 1. Fresh scaffold via new_migrated_app.py
    r1 = subprocess.run(
        [
            sys.executable,
            "scripts-ref/new_migrated_app.py",
            "--domain",
            "general_services",
            "--slug",
            "service_desk_ci",
            "--tenant",
            "ob_tenant_01",
            "--archetype",
            "2",
            "--tier",
            "tier_2_operational",
            "--owner",
            "ci_owner",
            "--display-name",
            "Service Desk CI",
        ],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r1.returncode == 0, f"new_migrated_app failed:\n{r1.stdout}\n{r1.stderr}"

    # 2. Deterministic IR parse + codegen via regenerate_app.py
    r2 = subprocess.run(
        [sys.executable, "scripts-ref/regenerate_app.py"],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r2.returncode == 0, f"regenerate_app failed:\n{r2.stdout}\n{r2.stderr}"

    app_dir = proj / "app" / "domains" / "general_services" / "service_desk_ci"
    meta_file = app_dir / "app_runtime_meta_gen.json"
    assert meta_file.is_file()
    assert len((app_dir / "router_gen.py").read_text(encoding="utf-8").splitlines()) < 220
    assert len((app_dir / "crud_service_gen.py").read_text(encoding="utf-8").splitlines()) < 100
    assert len((app_dir / "services" / "report_service_gen.py").read_text(encoding="utf-8").splitlines()) < 100

    # Verify Kitchen-Sink IR invariants (FIND-065 DefaultControl, FIND-077 ModernChart, FIND-078 DecimalPlaces, FIND-081 Nested JOINs)
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    qry_joins = meta["query_design"]["qry_tickets_full"]["design"]["joins"]
    assert len(qry_joins) == 3
    for j in qry_joins:
        assert j["on_expr"].upper().count(" ON ") == 0
    rep = meta["reports"]["rpt_tickets_by_dept"]
    assert rep["header_title"] == "Department Budget Summary"
    assert len(rep["charts"]) == 1 and rep["charts"][0]["chart_type"] == "pie"

    # 3. Run generated Phase 1 & Phase 2 tests directly (now covering seeded Live Data Health & ALL query joins!)
    r3 = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            str(app_dir / "tests" / "test_generated_phase1.py"),
            str(app_dir / "tests" / "test_generated_phase2.py"),
            "-q",
        ],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r3.returncode == 0, f"generated tests failed:\n{r3.stdout}\n{r3.stderr}"

    # 4. Verify ruff + mypy pass on generated app package
    r4 = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "app/"],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r4.returncode == 0, f"ruff failed on generated app:\n{r4.stdout}\n{r4.stderr}"

    r5 = subprocess.run(
        [sys.executable, "-m", "mypy", "app/"],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r5.returncode == 0, f"mypy failed on generated app:\n{r5.stdout}\n{r5.stderr}"
