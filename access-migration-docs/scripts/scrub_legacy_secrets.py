#!/usr/bin/env python3
"""CI Gate #1 & Stage 2 Pre-Commit Scrubber for msaccess-vcs-addin exports (GOV-003).

Usage:
  # Scrub a raw Windows msaccess-vcs-addin export into legacy_exports/<db_slug>/
  python3 scripts/scrub_legacy_secrets.py --scrub /path/to/raw_export --out legacy_exports/<db_slug>

  # Blocking CI Gate #1 check (fails with exit code 1 if any .env or secret pattern exists)
  python3 scripts/scrub_legacy_secrets.py --check legacy_exports/
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

REDACTED = "<REDACTED_SECRET>"
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules", "dist", "build"}

TEXT_EXTENSIONS = {
    ".bas",
    ".cls",
    ".json",
    ".sql",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
    ".ini",
    ".cfg",
    ".py",
    ".md",
    ".csv",
    ".def",
}

SECRET_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "odbc_pwd",
        re.compile(r"(?i)\b(PWD|Password)\s*=\s*(?!<REDACTED_SECRET>)(?![`\"';/\s])([^;\"'`\r\n]+)"),
        r"\1=" + REDACTED,
    ),
    (
        "odbc_uid_with_pwd",
        re.compile(r"(?i)\b(UID|User\s+ID)\s*=\s*(?!<REDACTED_SECRET>)(?![`\"';/\s])([^;\"'`\r\n]+)(?=;[^\"\r\n]*(?:PWD|Password)\s*=)"),
        r"\1=" + REDACTED,
    ),
    (
        "bearer_token",
        re.compile(r"(?i)(Bearer\s+)(?!<REDACTED_SECRET>)[A-Za-z0-9._~+/=-]{16,}"),
        r"\1" + REDACTED,
    ),
    (
        "api_or_smtp_secret",
        re.compile(
            r"(?i)\b(api_?key|client_?secret|smtp_?pass(?:word)?|secret_?key|access_?token)\b(\s*[:=]\s*[\"']?)(?!<REDACTED_SECRET>)([^\"'\s;,\r\n]{6,})"
        ),
        r"\1\2" + REDACTED,
    ),
    (
        "private_key_block",
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"),
        REDACTED,
    ),
]


def is_env_file(path: Path) -> bool:
    name = path.name.lower()
    return name == ".env" or name.startswith(".env.")


def scrub_text(content: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    updated = content
    for rule_name, pattern, replacement in SECRET_PATTERNS:
        updated, n = pattern.subn(replacement, updated)
        if n:
            counts[rule_name] = counts.get(rule_name, 0) + n
    return updated, counts


def run_scrub(src: Path, out: Path) -> int:
    if not src.exists() or not src.is_dir():
        print(f"Error: source directory does not exist: {src}", file=sys.stderr)
        return 2

    if src.resolve() != out.resolve():
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(src, out, ignore=shutil.ignore_patterns(".git", "*.accdb", "*.mdb", "*.accde", "*.mde", "*.ldb", "*.laccdb"))

    deleted_envs = 0
    total_redactions: dict[str, int] = {}
    files_modified = 0

    for path in sorted(out.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts) or path.is_symlink():
            continue
        if path.is_file() and is_env_file(path):
            path.unlink()
            deleted_envs += 1
            continue
        if path.is_file() and path.suffix.lower() in TEXT_EXTENSIONS:
            try:
                raw = path.read_text(encoding="utf-8", errors="surrogateescape")
            except OSError:
                continue
            cleaned, counts = scrub_text(raw)
            if counts:
                path.write_text(cleaned, encoding="utf-8", errors="surrogateescape")
                files_modified += 1
                for k, v in counts.items():
                    total_redactions[k] = total_redactions.get(k, 0) + v

    print(f"Scrub complete: {out}")
    print(f"  Deleted .env files: {deleted_envs}")
    print(f"  Files redacted:     {files_modified}")
    if total_redactions:
        for rule_name, cnt in sorted(total_redactions.items()):
            print(f"    - {rule_name}: {cnt} occurrence(s) replaced with {REDACTED}")
    else:
        print("    - No inline secret patterns detected.")
    return 0


def run_check(target: Path) -> int:
    if not target.exists():
        print(f"Error: scan path does not exist: {target}", file=sys.stderr)
        return 2

    findings: list[str] = []
    paths = [target] if target.is_file() else sorted(target.rglob("*"))
    for path in paths:
        if any(part in SKIP_DIRS for part in path.parts) or path.is_symlink() or not path.is_file():
            continue
        if is_env_file(path):
            findings.append(f"{path}: forbidden .env file present")
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(content.splitlines(), 1):
            for rule_name, pattern, _ in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(f"{path}:{lineno}: unredacted secret pattern [{rule_name}]")

    if findings:
        print("CI GATE #1 FAILED — UNSCRUBBED SECRETS DETECTED:", file=sys.stderr)
        for item in findings:
            print(f"  - {item}", file=sys.stderr)
        return 1

    print(f"CI GATE #1 PASSED: zero .env files or unredacted secrets in {target}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Scrub or scan MS Access VCS exports for plaintext credentials.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--scrub", type=Path, help="Raw msaccess-vcs-addin export directory to scrub")
    mode.add_argument("--check", type=Path, help="Directory or file to scan (CI Gate #1)")
    parser.add_argument("--out", type=Path, help="Output directory for --scrub (defaults to in-place)")
    args = parser.parse_args()

    if args.scrub is not None:
        return run_scrub(args.scrub, args.out or args.scrub)
    return run_check(args.check)


if __name__ == "__main__":
    raise SystemExit(main())
