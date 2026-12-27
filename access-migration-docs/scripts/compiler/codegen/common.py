"""Shared constants and ui_shell bootstrap snippet for compiler.codegen."""

from __future__ import annotations

GEN_HEADER = "# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.\n\n"

UI_SHELL_BOOTSTRAP = (
    "\n"
    "def _ensure_ui_shell() -> None:\n"
    "    import sys\n"
    "    from pathlib import Path\n"
    "\n"
    "    for _base in (Path.cwd(), *Path(__file__).resolve().parents):\n"
    '        _cand = _base / "ui-shell-ref"\n'
    "        if _cand.is_dir():\n"
    "            _parent = str(_cand.resolve().parent)\n"
    "            if _parent not in sys.path:\n"
    "                sys.path.insert(0, _parent)\n"
    "            return\n"
    "\n"
    "\n"
    "_ensure_ui_shell()\n"
)
