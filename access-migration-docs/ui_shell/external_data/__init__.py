"""Pre-implemented MS Access External Data module shared across all migrated applications.

Provides non-design operational data transfer functions (Import, Export, Saved Imports, Saved Exports)
with per-database enable/disable configuration (compiled from ir_overrides.json + optional runtime
external_data_config.json override), hybrid local-folder spec storage (zero DB tables), two-step
staging validation preview with Append/Upsert commit, RBAC, CSRF, and AUDIT_FIELD_LOG attribution.
"""

from __future__ import annotations

from .config import (
    ALL_EXTERNAL_DATA_FUNCTIONS,
    DEFAULT_EXTERNAL_DATA_CONFIG,
    DEFAULT_EXTERNAL_DATA_FUNCTIONS,
    ExternalDataConfig,
    build_external_data_menu,
    load_external_data_config,
)
from .router import attach_external_data_routes

__all__ = [
    "ALL_EXTERNAL_DATA_FUNCTIONS",
    "DEFAULT_EXTERNAL_DATA_CONFIG",
    "DEFAULT_EXTERNAL_DATA_FUNCTIONS",
    "ExternalDataConfig",
    "attach_external_data_routes",
    "build_external_data_menu",
    "load_external_data_config",
]
