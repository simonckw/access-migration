#!/usr/bin/env python3
"""Phase 1-3 Deterministic Code Generator CLI: APP_IR.json -> FastAPI/SQLAlchemy/ui_shell artifacts.

Thin CLI wrapper around scripts/compiler/codegen/ (modularized under FIND-080).
"""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from compiler.codegen.runner import generate_all, main

__all__ = ["generate_all", "main"]

if __name__ == "__main__":
    raise SystemExit(main())
