#!/usr/bin/env python3
"""Phase 1 Deterministic Parser CLI: msaccess-vcs-addin v5.1 Export -> APP_IR.json + SCHEMA_MAPPING.json.

Thin CLI wrapper around scripts/compiler/ir/ (modularized under FIND-080).
"""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from compiler.ir.builder import build_ir, emit_schema_mapping, main
from compiler.ir.naming import (
    map_jet_type,
    to_oracle_ident,
    to_pascal_case,
    to_slug,
)

__all__ = [
    "build_ir",
    "emit_schema_mapping",
    "main",
    "map_jet_type",
    "to_oracle_ident",
    "to_pascal_case",
    "to_slug",
]

if __name__ == "__main__":
    raise SystemExit(main())
