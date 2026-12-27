#!/usr/bin/env bash
# Central Factory CI Gate — validates docs frontmatter, ui_shell runtime, compiler packages,
# Kitchen-Sink E2E scaffold, live Oracle runtime integration, and headless Playwright browser smoke tests.
#
# Usage:
#   ./scripts/run_factory_ci.sh           # Runs all gates (skips Oracle/Playwright only if unavailable)
#   ./scripts/run_factory_ci.sh --strict  # Requires BOTH live Oracle 23ai Free AND headless Playwright
set -euo pipefail

DOCS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if [[ "${1:-}" == "--strict" ]]; then
  export REQUIRE_ORACLE_TESTS=1
  export REQUIRE_BROWSER_TESTS=1
fi

echo "[1/4] Validating documentation frontmatter & hygiene..."
"$PYTHON_BIN" "$DOCS_ROOT/scripts/validate_doc_frontmatter.py" --root "$DOCS_ROOT"

echo "[2/4] Running ruff lint across ui_shell/, scripts/compiler/, entrypoints, and tests/..."
"$PYTHON_BIN" -m ruff check \
  "$DOCS_ROOT/ui_shell" \
  "$DOCS_ROOT/scripts/compiler" \
  "$DOCS_ROOT/scripts/parse_access_ir.py" \
  "$DOCS_ROOT/scripts/generate_from_ir.py" \
  "$DOCS_ROOT/scripts/new_migrated_app.py" \
  "$DOCS_ROOT/tests"

echo "[3/4] Running mypy static type checks across ui_shell/ and scripts/compiler/..."
"$PYTHON_BIN" -m mypy \
  "$DOCS_ROOT/ui_shell" \
  "$DOCS_ROOT/scripts/compiler" \
  "$DOCS_ROOT/scripts/parse_access_ir.py" \
  "$DOCS_ROOT/scripts/generate_from_ir.py" \
  "$DOCS_ROOT/scripts/new_migrated_app.py"

echo "[4/4] Running central factory unit, Kitchen-Sink E2E, Oracle integration & headless browser tests..."
"$PYTHON_BIN" -m pytest -o cache_dir=/tmp/factory_pytest_cache "$DOCS_ROOT/tests" -v

echo "ALL CENTRAL FACTORY CI GATES PASSED."
