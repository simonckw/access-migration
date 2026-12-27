"""Pre-implemented Read-Only MS Access Design Inspector shared across all migrated applications.

Provides read-only MS Access Table Design View (top Field Grid + bottom General/Lookup/Indexes/
Where-Used/Live Data Health panes) and Query Design View (Tables & Joins diagram + horizontal QBE
grid + Active vs. Legacy SQL View + Where-Used), strictly enforcing ASM-05 (zero schema/SQL edits)
and per-database fail-closed feature configuration.
"""

from __future__ import annotations

from .config import (
    ALL_DESIGN_INSPECTOR_FEATURES,
    DEFAULT_DESIGN_INSPECTOR_CONFIG,
    DEFAULT_DESIGN_INSPECTOR_FEATURES,
    DesignInspectorConfig,
    build_design_capabilities,
    load_design_inspector_config,
)
from .router import attach_design_inspector_routes

__all__ = [
    "ALL_DESIGN_INSPECTOR_FEATURES",
    "DEFAULT_DESIGN_INSPECTOR_CONFIG",
    "DEFAULT_DESIGN_INSPECTOR_FEATURES",
    "DesignInspectorConfig",
    "attach_design_inspector_routes",
    "build_design_capabilities",
    "load_design_inspector_config",
]
