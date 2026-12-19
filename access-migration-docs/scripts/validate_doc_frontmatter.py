#!/usr/bin/env python3
"""Validate all documentation frontmatter, GOV-000 registry parity, JSON templates, and depends_on links."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

REQUIRED_KEYS = (
    "doc_id",
    "tier",
    "status",
    "owner",
    "supersedes",
    "depends_on",
    "ai_load_trigger",
    "ci_gate",
)


def parse_frontmatter(fm_text: str) -> dict[str, object]:
    data: dict[str, object] = {}
    current_key: str | None = None
    for line in fm_text.splitlines():
        if not line.strip():
            continue
        if line.startswith("  - ") and current_key is not None:
            lst = data.setdefault(current_key, [])
            if isinstance(lst, list):
                lst.append(line[4:].strip().strip("'\""))
        elif ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            current_key = k
            if v in ("[]", ""):
                data[k] = []
            elif v.isdigit():
                data[k] = int(v)
            else:
                data[k] = v.strip("'\"")
    return data


def validate_repo(root: Path) -> list[str]:
    errors: list[str] = []
    index_path = root / "docs/00-governance/00-doc-index-and-ripple-map.md"
    if not index_path.exists():
        return [f"Missing master registry: {index_path}"]

    registry: dict[str, dict[str, object]] = {}
    for line in index_path.read_text(encoding="utf-8").splitlines():
        m = re.match(
            r"^\|\s*`([^`]+)`\s*\|\s*`([^`]+)`[^|]*\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|",
            line,
        )
        if m:
            doc_id, rel_path, tier, status, owner = m.groups()
            registry[rel_path] = {
                "doc_id": doc_id,
                "tier": int(tier),
                "status": status.strip(),
                "owner": owner.strip(),
            }

    for link_name in ("CLAUDE.md", "GEMINI.md"):
        link = root / link_name
        if not link.is_symlink() or os.readlink(link) != "AGENTS.md":
            errors.append(f"{link_name} must be a symlink to AGENTS.md")

    disk_docs = {"AGENTS.md"} | {
        p.relative_to(root).as_posix()
        for p in (root / "docs").rglob("*")
        if p.is_file() and not p.is_symlink()
    }
    missing = sorted(set(registry.keys()) - disk_docs)
    extra = sorted(disk_docs - set(registry.keys()))
    if missing:
        errors.append(f"Missing indexed docs: {missing}")
    if extra:
        errors.append(f"Unindexed docs under docs/: {extra}")

    for rel_path, expected in sorted(registry.items()):
        full_path = root / rel_path
        if not full_path.exists():
            continue
        text = full_path.read_text(encoding="utf-8")
        if rel_path.endswith(".json"):
            try:
                obj = json.loads(text)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel_path}: invalid JSON ({exc})")
                continue
            meta = obj.get("_template_metadata", {})
            for key in ("doc_id", "tier", "status", "owner"):
                if meta.get(key) != expected[key]:
                    errors.append(f"{rel_path}: metadata {key}={meta.get(key)!r} != {expected[key]!r}")
            for dep in meta.get("depends_on", []):
                if not (root / dep).exists():
                    errors.append(f"{rel_path}: broken depends_on -> {dep}")
        else:
            if not text.startswith("---\n"):
                errors.append(f"{rel_path}: missing YAML frontmatter")
                continue
            end_idx = text.find("\n---\n", 4)
            if end_idx == -1:
                errors.append(f"{rel_path}: unterminated YAML frontmatter")
                continue
            fm = parse_frontmatter(text[4:end_idx])
            for key in REQUIRED_KEYS:
                if key not in fm:
                    errors.append(f"{rel_path}: missing frontmatter key '{key}'")
            for key in ("doc_id", "tier", "status", "owner"):
                if fm.get(key) != expected[key]:
                    errors.append(f"{rel_path}: {key}={fm.get(key)!r} != registry {expected[key]!r}")
            deps = fm.get("depends_on", [])
            if isinstance(deps, list):
                for dep in deps:
                    if isinstance(dep, str) and (dep.startswith("docs/") or dep == "AGENTS.md"):
                        if not (root / dep).exists():
                            errors.append(f"{rel_path}: broken depends_on -> {dep}")

    agents_lines = len((root / "AGENTS.md").read_text(encoding="utf-8").splitlines())
    if agents_lines > 120:
        errors.append(f"AGENTS.md exceeds 120-line budget ({agents_lines} lines)")

    opencode_cfg = root / "opencode.json"
    if opencode_cfg.exists():
        try:
            json.loads(opencode_cfg.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"opencode.json: invalid JSON ({exc})")

    skill_name_re = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
    for skills_dir_label, skills_dir in (
        ("Antigravity plugin", root / ".agents/plugins/access-migration-factory/skills"),
        ("Cross-agent (.agents/skills)", root / ".agents/skills"),
    ):
        if not skills_dir.exists():
            errors.append(f"Missing {skills_dir_label} skills directory: {skills_dir}")
            continue
        for skill_link in sorted(skills_dir.iterdir()):
            skill_md = skill_link / "SKILL.md"
            if not skill_link.is_symlink() or not skill_md.exists():
                errors.append(f"Broken {skills_dir_label} skill symlink: {skill_link}")
                continue
            text = skill_md.read_text(encoding="utf-8")
            end_idx = text.find("\n---\n", 4)
            if not text.startswith("---\n") or end_idx == -1:
                errors.append(f"{skill_md}: missing YAML frontmatter")
                continue
            fm = parse_frontmatter(text[4:end_idx])
            sname = str(fm.get("name", ""))
            sdesc = str(fm.get("description", ""))
            if not skill_name_re.match(sname) or sname != skill_link.name:
                errors.append(
                    f"{skill_md}: agentskills.io invalid/mismatched name={sname!r} vs dir {skill_link.name!r}"
                )
            if not sdesc or len(sdesc) > 1024:
                errors.append(f"{skill_md}: agentskills.io description must be 1..1024 chars")

    # Guardrail (FIND-063): Keep deterministic compiler scripts 100% database-agnostic
    forbidden_compiler_tokens = (
        "frm_main_menu",
        "frm_login",
        "frm_order_details",
        "frm_customer_detail",
        "frm_product_detail",
        "sfrm_orders_most_recent",
        "sfrm_main_menu_order_list",
        "qry_orders_most_recent",
        "models_gen.Orders",
        "models_gen.Customers",
        "models_gen.Employees",
        "models_gen.Products",
        "models_gen.SystemSettings",
        "models_gen.Assets",
        "models_gen.Contacts",
        "lblOrdersSub",
        "lblAddOrderSub",
        "lblVideo",
        "NW2Logo",
    )
    for rel_script in ("scripts/parse_access_ir.py", "scripts/generate_from_ir.py"):
        sp = root / rel_script
        if sp.is_file():
            stext = sp.read_text(encoding="utf-8")
            for tok in forbidden_compiler_tokens:
                if tok in stext:
                    errors.append(
                        f"{rel_script}: contains app-specific token {tok!r} (move to ir_overrides.json or app custom facade)"
                    )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate MS Access Migration Factory documentation.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to access-migration-docs root",
    )
    args = parser.parse_args()
    errors = validate_repo(args.root.resolve())
    if errors:
        print("DOCUMENTATION VALIDATION FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print(f"OK: Documentation validation passed ({args.root.resolve()}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
