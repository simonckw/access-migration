"""MS Access Navigation Pane registry generator (nav_registry_gen.py)."""

from __future__ import annotations

import json
import pprint
from typing import Any

from .common import GEN_HEADER


def generate_nav_registry(ir: dict[str, Any]) -> str:
    prefix = ir["app"]["mount_prefix"]
    objs = ir["objects"]
    lines = [
        GEN_HEADER,
        "from __future__ import annotations\n",
        "from dataclasses import dataclass\nfrom typing import Any\n\n",
        "@dataclass(frozen=True)",
        "class NavItem:",
        "    slug: str",
        "    label: str",
        "    url: str",
        '    min_role: str = "viewer"  # viewer | editor | admin',
        '    kind: str = "view"  # table | select_query | action_query | form | report | macro\n\n',
        'ROLE_RANK: dict[str, int] = {"viewer": 1, "editor": 2, "admin": 3}\n\n',
        "NAV_REGISTRY: dict[str, list[NavItem]] = {",
    ]

    groups = [
        ("tables", "tables", "table"),
        ("queries", "queries", None),
        ("forms", "forms", "form"),
        ("reports", "reports", "report"),
        ("macros", "macros", "macro"),
    ]
    for gkey, url_seg, fixed_kind in groups:
        lines.append(f'    "{gkey}": [')
        for item in objs.get(gkey, []):
            if gkey == "macros" and item.get("is_startup_macro"):
                continue
            kind = fixed_kind or item.get("kind", "view")
            min_role = item.get("min_role", "viewer")
            label = str(item["label"]).replace('"', '\\"')
            slug = item["slug"]
            lines.append(
                f'        NavItem(slug="{slug}", label="{label}", '
                f'url="{prefix}/{url_seg}/{slug}", min_role="{min_role}", kind="{kind}"),'
            )
        lines.append("    ],")

    lines.append("}\n\n")
    nav_pane = ir.get("nav_pane") or {}
    default_cat = str(nav_pane.get("default_category") or "object_type")
    custom_cats = nav_pane.get("categories") or []
    lines.append(f"DEFAULT_NAV_CATEGORY: str = {json.dumps(default_cat)}\n")
    lines.append(f"NAV_CUSTOM_CATEGORIES: list[dict[str, Any]] = {pprint.pformat(custom_cats, width=100)}\n\n")
    lines.append("def filter_nav_for_role(role: str) -> dict[str, list[NavItem]]:")
    lines.append("    rank = ROLE_RANK.get(role.lower(), 1)")
    lines.append("    return {")
    lines.append("        group: [item for item in items if ROLE_RANK.get(item.min_role, 1) <= rank]")
    lines.append("        for group, items in NAV_REGISTRY.items()")
    lines.append("    }\n\n")
    lines.append("def filter_nav_categories_for_role(role: str) -> dict[str, object]:")
    lines.append("    \"\"\"Return MS Access custom Navigation Pane categories + standard Object Type view (FIND-048).\"\"\"")
    lines.append("    by_type = filter_nav_for_role(role)")
    lines.append("    lookup = {(g, it.slug): it for g, items in by_type.items() for it in items}")
    lines.append("    categories: list[dict[str, object]] = []")
    lines.append("    for cat in NAV_CUSTOM_CATEGORIES:")
    lines.append("        cat_groups: list[dict[str, object]] = []")
    lines.append("        for grp in cat.get('groups', []):")
    lines.append("            grp_items: list[dict[str, object]] = []")
    lines.append("            for ref in grp.get('items', []):")
    lines.append("                gkey = str(ref.get('group_key', ''))")
    lines.append("                slug = str(ref.get('slug', ''))")
    lines.append("                nav_item = lookup.get((gkey, slug))")
    lines.append("                if nav_item is not None:")
    lines.append("                    grp_items.append({")
    lines.append("                        'slug': nav_item.slug,")
    lines.append("                        'label': nav_item.label,")
    lines.append("                        'url': nav_item.url,")
    lines.append("                        'kind': nav_item.kind,")
    lines.append("                        'tab_group': gkey,")
    lines.append("                    })")
    lines.append("            if grp_items:")
    lines.append("                cat_groups.append({'key': str(grp.get('key', '')), 'label': str(grp.get('label', '')), 'items': grp_items})")
    lines.append("        if cat_groups:")
    lines.append("            categories.append({'id': str(cat.get('id', '')), 'label': str(cat.get('label', '')), 'is_custom': True, 'groups': cat_groups})")
    lines.append("    obj_type_defs = [('tables', 'Tables'), ('queries', 'Queries'), ('forms', 'Forms'), ('reports', 'Reports'), ('macros', 'Macros')]")
    lines.append("    obj_groups: list[dict[str, object]] = []")
    lines.append("    for gkey, glabel in obj_type_defs:")
    lines.append("        gitems = by_type.get(gkey, [])")
    lines.append("        if gitems:")
    lines.append("            obj_groups.append({")
    lines.append("                'key': gkey,")
    lines.append("                'label': glabel,")
    lines.append("                'items': [{'slug': it.slug, 'label': it.label, 'url': it.url, 'kind': it.kind, 'tab_group': gkey} for it in gitems],")
    lines.append("            })")
    lines.append("    categories.append({'id': 'object_type', 'label': 'Object Type', 'is_custom': False, 'groups': obj_groups})")
    lines.append("    valid_ids = {str(c['id']) for c in categories}")
    lines.append("    active_default = DEFAULT_NAV_CATEGORY if DEFAULT_NAV_CATEGORY in valid_ids else 'object_type'")
    lines.append("    return {'default_category': active_default, 'categories': categories}\n")
    return "\n".join(lines)

