"""Parsers for macros/*.macro, modules/*.bas|.cls VBA procedures, and object catalog scanning."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .access_tree import parse_access_tree
from .naming import to_slug

UI_ONLY_MACRO_ACTIONS = {
    "openform", "openreport", "close", "closewindow", "requery", "gotocontrol",
    "gotorecord", "setvalue", "msgbox", "beep", "stopmacro", "setproperty",
    "maximize", "restore", "minimize", "settempvar", "removetempvar", "runmacro",
    "selectobject", "repaint", "showallrecords",
}
ASM05_MACRO_ACTIONS = {"applyfilter"}
COM_MACRO_ACTIONS = {"sendobject", "emaildatabaseobject", "transferspreadsheet", "outputto"}

VBA_PROC_START_RE = re.compile(
    r"^\s*(?:(Public|Private|Friend)\s+)?(?:Static\s+)?"
    r"(Sub|Function|Property\s+Get|Property\s+Let|Property\s+Set)\s+"
    r"([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)(?:\s+As\s+([A-Za-z0-9_.()]+))?",
    re.IGNORECASE,
)
VBA_PROC_END_RE = re.compile(r"^\s*End\s+(?:Sub|Function|Property)\b", re.IGNORECASE)
VBA_TYPE_MAP: dict[str, str] = {
    "string": "str",
    "long": "int",
    "longlong": "int",
    "integer": "int",
    "byte": "int",
    "currency": "Decimal",
    "double": "float",
    "single": "float",
    "boolean": "bool",
    "date": "datetime",
    "variant": "Any",
    "object": "Any",
}
VBA_TRAPS: list[tuple[str, re.Pattern[str]]] = [
    ("BANKERS_ROUNDING", re.compile(r"(?i)\bRound\s*\(")),
    ("IIF_EAGER_EVAL", re.compile(r"(?i)\bIIf\s*\(")),
    ("DAO_RECORDSET_LOOP", re.compile(r"(?i)\b(?:OpenRecordset|MoveNext|CurrentDb|DAO\.Recordset)\b")),
    ("COM_OUTLOOK", re.compile(r"(?i)(?:Outlook\.Application|DoCmd\.SendObject|CDO\.Message)")),
    ("COM_EXCEL", re.compile(r"(?i)(?:Excel\.Application|TransferSpreadsheet)")),
    ("COM_FSO_UNC", re.compile(r"(?i)(?:Scripting\.FileSystemObject|\\\\[A-Za-z0-9_.-]+\\)")),
    ("WIN32_OR_ACTIVEX", re.compile(r"(?i)(?:Declare\s+(?:PtrSafe\s+)?(?:Function|Sub)|ActiveX|SendKeys)")),
    ("ON_ERROR_RESUME_NEXT", re.compile(r"(?i)\bOn\s+Error\s+Resume\s+Next\b")),
]
VBA_UI_ONLY_RE = re.compile(r"(?i)\b(?:Me\.|DoCmd\.|Screen\.|MsgBox\b|FollowHyperlink\b)")
VBA_BACKEND_HINT_RE = re.compile(
    r"(?i)\b(?:OpenRecordset|CurrentDb|Execute\b|DLookup|DSum|DCount|DMax|DMin|Round\s*\(|SQL|INSERT\s+INTO|UPDATE\s+|DELETE\s+FROM)\b"
)


def parse_macros_ir(exports_dir: Path) -> list[dict[str, Any]]:
    mdir = exports_dir / "macros"
    if not mdir.is_dir():
        return []

    macros_out: list[dict[str, Any]] = []
    for mf in sorted(mdir.glob("*.macro")):
        text = mf.read_text(encoding="utf-8-sig", errors="replace")
        tree = parse_access_tree(text)
        steps: list[dict[str, Any]] = []
        current_sub = "Main"
        action_names: set[str] = set()

        for block in tree["children"]:
            bp = block["props"]
            if "MacroName" in bp:
                current_sub = str(bp["MacroName"])
            act = bp.get("Action")
            if act:
                act_str = str(act).strip()
                action_names.add(act_str)
                steps.append(
                    {
                        "sub_macro": current_sub,
                        "action": act_str,
                        "condition": bp.get("Condition") or None,
                        "argument": bp.get("Argument") or None,
                        "comment": bp.get("Comment") or None,
                    }
                )

        lower_actions = {a.lower() for a in action_names}
        is_startup = mf.stem.lower() == "autoexec"
        has_asm05 = bool(lower_actions & ASM05_MACRO_ACTIONS)
        com_traps = sorted(a for a in action_names if a.lower() in COM_MACRO_ACTIONS)
        if is_startup:
            classification = "startup"
        elif has_asm05:
            classification = "asm05_prohibited"
        elif lower_actions and lower_actions.issubset(UI_ONLY_MACRO_ACTIONS):
            classification = "ui_only"
        else:
            classification = "business_workflow"

        macros_out.append(
            {
                "legacy_name": mf.stem,
                "slug": to_slug(mf.stem),
                "label": mf.stem,
                "is_startup_macro": is_startup,
                "classification": classification,
                "actions": sorted(action_names),
                "com_traps": com_traps,
                "steps": steps,
                "min_role": "editor",
                "source_file": mf.relative_to(exports_dir).as_posix(),
            }
        )
    return macros_out


def _parse_vba_params(raw_params: str) -> list[dict[str, Any]]:
    if not raw_params.strip():
        return []
    params: list[dict[str, Any]] = []
    for part in raw_params.split(","):
        tok = part.strip()
        if not tok:
            continue
        is_optional = bool(re.match(r"(?i)^Optional\b", tok))
        tok = re.sub(r"(?i)^Optional\s+", "", tok)
        passing = "ByRef"
        if re.match(r"(?i)^ByVal\b", tok):
            passing = "ByVal"
            tok = re.sub(r"(?i)^ByVal\s+", "", tok)
        elif re.match(r"(?i)^ByRef\b", tok):
            passing = "ByRef"
            tok = re.sub(r"(?i)^ByRef\s+", "", tok)
        tok = re.sub(r"(?i)^ParamArray\s+", "", tok)
        default_val = None
        if "=" in tok:
            tok, default_val = tok.split("=", 1)
            default_val = default_val.strip()
        vba_type = "Variant"
        m_as = re.search(r"(?i)\s+As\s+([A-Za-z0-9_.()]+)\s*$", tok)
        if m_as:
            vba_type = m_as.group(1).strip()
            tok = tok[: m_as.start()].strip()
        pname = re.sub(r"[^A-Za-z0-9_]", "", tok.rstrip("()"))
        if not pname:
            continue
        py_name = to_slug(pname)
        py_type = VBA_TYPE_MAP.get(vba_type.lower().rstrip("()"), "Any")
        params.append(
            {
                "legacy_name": pname,
                "py_name": py_name,
                "vba_type": vba_type,
                "py_type": py_type,
                "passing": passing,
                "optional": is_optional or default_val is not None,
                "default": default_val,
            }
        )
    return params


def parse_vba_ir(exports_dir: Path) -> list[dict[str, Any]]:
    """Deterministically parse .bas modules and form/report .cls code-behind into VBA procedure IR."""
    sources: list[tuple[str, Path]] = []
    for kind, sub, patterns in (
        ("bas", "modules", ("*.bas", "*.cls")),
        ("form_cls", "forms", ("*.cls",)),
        ("report_cls", "reports", ("*.cls",)),
    ):
        d = exports_dir / sub
        if d.is_dir():
            for pat in patterns:
                for f in sorted(d.glob(pat)):
                    sources.append((kind, f))

    procedures: list[dict[str, Any]] = []
    seen_py_func_names: set[str] = set()
    for mod_kind, fpath in sources:
        raw_text = fpath.read_text(encoding="utf-8-sig", errors="replace")
        # Join VBA line continuations (" _\n") while tracking approximate line numbers
        raw_lines = raw_text.splitlines()
        option_base_1 = bool(re.search(r"(?im)^\s*Option\s+Base\s+1\b", raw_text))
        option_compare_text = bool(re.search(r"(?im)^\s*Option\s+Compare\s+Text\b", raw_text))

        i = 0
        while i < len(raw_lines):
            line = raw_lines[i]
            start_line = i + 1
            joined = line
            while joined.rstrip().endswith(" _") and i + 1 < len(raw_lines):
                i += 1
                joined = joined.rstrip()[:-1] + raw_lines[i].strip()
            m = VBA_PROC_START_RE.match(joined)
            if not m:
                i += 1
                continue
            visibility = (m.group(1) or "Public").capitalize()
            proc_kind = m.group(2).strip()
            proc_name = m.group(3).strip()
            params = _parse_vba_params(m.group(4) or "")
            ret_vba = (m.group(5) or ("Variant" if proc_kind.lower().startswith("function") else "None")).strip()
            ret_py = "None" if ret_vba == "None" else VBA_TYPE_MAP.get(ret_vba.lower(), "Any")

            body_lines: list[str] = []
            i += 1
            while i < len(raw_lines):
                bl = raw_lines[i]
                if VBA_PROC_END_RE.match(bl):
                    break
                body_lines.append(bl)
                i += 1
            end_line = i + 1
            body_text = "\n".join(body_lines)

            traps = [tname for tname, pat in VBA_TRAPS if pat.search(body_text)]
            if option_base_1:
                traps.append("OPTION_BASE_1")
            # Detect ByRef parameter reassignment inside body
            mutated_byref: list[str] = []
            for p in params:
                if p["passing"] == "ByRef" and re.search(
                    rf"(?im)^\s*(?:Set\s+)?{re.escape(p['legacy_name'])}\s*=", body_text
                ):
                    mutated_byref.append(p["py_name"])
            if mutated_byref:
                traps.append("BYREF_MUTATION")

            is_ui_event = (
                mod_kind in ("form_cls", "report_cls")
                and bool(VBA_UI_ONLY_RE.search(body_text))
                and not bool(VBA_BACKEND_HINT_RE.search(body_text))
            )
            classification = "ui_event" if is_ui_event else "backend_service"

            base_fn = to_slug(f"{fpath.stem}_{proc_name}")
            fn_name = base_fn
            suffix_idx = 2
            while fn_name in seen_py_func_names:
                sfx = f"_{suffix_idx}"
                fn_name = f"{base_fn[: max(1, 40 - len(sfx))]}{sfx}"
                suffix_idx += 1
            seen_py_func_names.add(fn_name)

            procedures.append(
                {
                    "module_name": fpath.stem,
                    "module_kind": mod_kind,
                    "proc_name": proc_name,
                    "py_func_name": fn_name,
                    "proc_kind": proc_kind,
                    "visibility": visibility,
                    "classification": classification,
                    "params": params,
                    "mutated_byref_params": mutated_byref,
                    "return_vba_type": ret_vba,
                    "return_py_type": ret_py,
                    "option_base_1": option_base_1,
                    "option_compare_text": option_compare_text,
                    "detected_traps": sorted(set(traps)),
                    "start_line": start_line,
                    "end_line": end_line,
                    "loc": sum(1 for ln in body_lines if ln.strip() and not ln.strip().startswith("'")),
                    "source_file": fpath.relative_to(exports_dir).as_posix(),
                }
            )
            i += 1

    return procedures


