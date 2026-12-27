"""Modular MS Access IR parser package (scripts/compiler/ir)."""

from .builder import build_ir, emit_schema_mapping, main
from .naming import map_jet_type, to_oracle_ident, to_pascal_case, to_slug

__all__ = [
    "build_ir",
    "emit_schema_mapping",
    "main",
    "map_jet_type",
    "to_oracle_ident",
    "to_pascal_case",
    "to_slug",
]
