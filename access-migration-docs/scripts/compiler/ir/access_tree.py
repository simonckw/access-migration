"""MS Access SaveAsText tree parser, Office .thmx theme palette, color, image & control-label helpers."""

from __future__ import annotations

import base64
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any


def unquote_access_str(val: str) -> str:
    s = val.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    return s.replace('\\"', '"').replace('""', '"')


def parse_access_tree(text: str) -> dict[str, Any]:
    """Parse MS Access SaveAsText / msaccess-vcs-addin 'Begin [Type] ... End' hierarchy."""
    root: dict[str, Any] = {"type": "Root", "props": {}, "children": []}
    stack: list[dict[str, Any]] = [root]
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        i += 1
        if not stripped:
            continue
        if stripped == "End":
            if len(stack) > 1:
                stack.pop()
            continue
        m_begin = re.match(r"^Begin(?:\s+([A-Za-z0-9_]+))?$", stripped)
        if m_begin:
            node: dict[str, Any] = {"type": m_begin.group(1) or "Block", "props": {}, "children": []}
            stack[-1]["children"].append(node)
            stack.append(node)
            continue
        # Key = Begin (embedded binary or macro block)
        m_kv_begin = re.match(r"^([A-Za-z0-9_]+)\s*=\s*Begin$", stripped)
        if m_kv_begin:
            key = m_kv_begin.group(1)
            blob_lines: list[str] = []
            depth = 1
            while i < len(lines) and depth > 0:
                bl = lines[i].strip()
                i += 1
                if bl == "End":
                    depth -= 1
                elif bl.startswith("Begin") and (bl == "Begin" or bl.startswith("Begin ")):
                    depth += 1
                    blob_lines.append(bl)
                else:
                    blob_lines.append(bl)
            stack[-1]["props"][key] = "\n".join(blob_lines)
            continue
        if "=" in stripped:
            k, v = stripped.split("=", 1)
            key = k.strip()
            val = v.strip()
            # Handle Access multi-line quoted string continuations
            if val.startswith('"'):
                parts = [unquote_access_str(val)]
                while i < len(lines) and lines[i].strip().startswith('"'):
                    parts.append(unquote_access_str(lines[i].strip()))
                    i += 1
                stack[-1]["props"][key] = "".join(parts)
            else:
                stack[-1]["props"][key] = val
    return root


def _twips_int(val: Any, default: int = 0) -> int:
    s = str(val or "").strip()
    if s and s.lstrip("-").isdigit():
        return int(s)
    return default


def _twips_to_px(twips: int) -> int:
    return round(twips / 15)


def _clean_access_caption(raw: Any) -> str:
    s = str(raw or "")
    s = s.replace("\\015\\012", "\n").replace("\\012", "\n").replace("\\r\\n", "\n")
    s = s.replace("&&", "\x00AMP\x00").replace("&", "").replace("\x00AMP\x00", "&")
    return s.strip()


_DEFAULT_OFFICE_THEME: dict[int, str] = {
    0: "#000000",  # dk1
    1: "#ffffff",  # lt1
    2: "#44546a",  # dk2
    3: "#e7e6e6",  # lt2
    4: "#5b9bd5",  # accent1
    5: "#ed7d31",  # accent2
    6: "#a5a5a5",  # accent3
    7: "#ffc000",  # accent4
    8: "#4472c4",  # accent5
    9: "#70ad47",  # accent6
    10: "#0563c1",  # hlink
    11: "#954f72",  # folHlink
}

_THEME_SLOT_TAGS: tuple[tuple[int, str], ...] = (
    (0, "dk1"),
    (1, "lt1"),
    (2, "dk2"),
    (3, "lt2"),
    (4, "accent1"),
    (5, "accent2"),
    (6, "accent3"),
    (7, "accent4"),
    (8, "accent5"),
    (9, "accent6"),
    (10, "hlink"),
    (11, "folHlink"),
)

_WIN_SYS_COLORS: dict[int, str] = {
    -2147483643: "#ffffff",  # COLOR_WINDOW
    -2147483640: "#0f172a",  # COLOR_WINDOWTEXT
    -2147483633: "#f0f0f0",  # COLOR_BTNFACE
    -2147483630: "#1f2937",  # COLOR_BTNTEXT
    -2147483615: "#1f2937",
    -2147483610: "#f8fafc",
    -2147483609: "#cbd5e1",
}


def _load_office_theme_palette(exports_dir: Path) -> dict[int, str]:
    """Parse legacy_exports/themes/*.thmx (theme1.xml) into MS Access ThemeColorIndex 0..11 hex map (FIND-038)."""
    palette = dict(_DEFAULT_OFFICE_THEME)
    tdir = exports_dir / "themes"
    if not tdir.is_dir():
        return palette
    thmx_files = sorted(tdir.glob("*.thmx"))
    if not thmx_files:
        return palette
    try:
        with zipfile.ZipFile(thmx_files[0]) as zf:
            xml_name = next((n for n in zf.namelist() if n.lower().endswith("theme1.xml")), None)
            if not xml_name:
                return palette
            root = ET.fromstring(zf.read(xml_name))
    except (OSError, zipfile.BadZipFile, ET.ParseError):
        return palette

    a_ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    clr_scheme = root.find(f".//{a_ns}clrScheme")
    if clr_scheme is None:
        return palette
    for idx, tag in _THEME_SLOT_TAGS:
        el = clr_scheme.find(f"{a_ns}{tag}")
        if el is None:
            continue
        srgb = el.find(f"{a_ns}srgbClr")
        sys_clr = el.find(f"{a_ns}sysClr")
        val = (
            srgb.attrib.get("val")
            if srgb is not None
            else (sys_clr.attrib.get("lastClr") if sys_clr is not None else None)
        )
        if val and re.fullmatch(r"[0-9A-Fa-f]{6}", val):
            palette[idx] = f"#{val.lower()}"
    return palette


def _apply_tint_shade(hex_color: str, tint: float | None = None, shade: float | None = None) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return hex_color
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    if tint is not None and 0.0 <= tint <= 100.0:
        f = tint / 100.0
        r = round(r * f + 255 * (1.0 - f))
        g = round(g * f + 255 * (1.0 - f))
        b = round(b * f + 255 * (1.0 - f))
    if shade is not None and 0.0 <= shade <= 100.0:
        f = shade / 100.0
        r = round(r * f)
        g = round(g * f)
        b = round(b * f)
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"


def _access_bgr_to_hex(raw: Any) -> str | None:
    if raw is None:
        return None
    try:
        val = int(float(str(raw).strip()))
    except ValueError:
        return None
    if val < 0:
        return _WIN_SYS_COLORS.get(val)
    if val > 0xFFFFFF:
        return None
    r = val & 0xFF
    g = (val >> 8) & 0xFF
    b = (val >> 16) & 0xFF
    return f"#{r:02x}{g:02x}{b:02x}"


def _parse_opt_float(raw: Any) -> float | None:
    if raw is None:
        return None
    try:
        return float(str(raw).strip())
    except ValueError:
        return None


def _resolve_access_color(
    props: dict[str, Any],
    *,
    color_key: str,
    theme_key: str,
    tint_key: str | None = None,
    shade_key: str | None = None,
    palette: dict[int, str],
) -> str | None:
    """Resolve an MS Access color from ThemeColorIndex + Tint/Shade or BGR integer."""
    if theme_key in props:
        try:
            tidx = int(str(props[theme_key]).strip())
        except ValueError:
            tidx = -1
        if tidx in palette:
            tint = _parse_opt_float(props.get(tint_key)) if tint_key else None
            shade = _parse_opt_float(props.get(shade_key)) if shade_key else None
            return _apply_tint_shade(palette[tidx], tint=tint, shade=shade)
    if color_key in props:
        return _access_bgr_to_hex(props.get(color_key))
    return None


def _extract_image_data_uri(props: dict[str, Any], exports_dir: Path) -> str | None:
    """Decode embedded MS Access ImageData/PictureData hex blobs (or images/ fallback) into a data URI."""
    raw_bytes: bytes | None = None
    blob_txt = str(props.get("ImageData") or props.get("PictureData") or "")
    if blob_txt:
        hex_chunks = re.findall(r"0x([0-9a-fA-F]+)", blob_txt)
        if hex_chunks:
            hex_str = "".join(hex_chunks)
            if len(hex_str) % 2 == 1:
                hex_str = hex_str[:-1]
            try:
                raw_bytes = bytes.fromhex(hex_str)
            except ValueError:
                raw_bytes = None
    if not raw_bytes:
        pic = str(props.get("Picture") or "").strip()
        if pic and pic.lower() != "(none)":
            pic_name = Path(pic).name
            images_dir = exports_dir / "images"
            cand = images_dir / pic_name
            if not cand.is_file() and "." not in pic_name:
                for ext in (".png", ".jpg", ".jpeg", ".bmp", ".gif"):
                    test_cand = images_dir / f"{pic_name}{ext}"
                    if test_cand.is_file():
                        cand = test_cand
                        break
            if not cand.is_file() and images_dir.is_dir():
                matches = sorted(images_dir.glob(f"*{pic_name}*.png"))
                if matches:
                    cand = matches[0]
            if cand.is_file():
                raw_bytes = cand.read_bytes()
    if not raw_bytes or len(raw_bytes) > 131072:
        return None

    mime: str | None = None
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif raw_bytes.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif raw_bytes.startswith((b"GIF87a", b"GIF89a")):
        mime = "image/gif"
    elif raw_bytes.startswith(b"BM"):
        mime = "image/bmp"
    if not mime:
        return None
    b64 = base64.b64encode(raw_bytes).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _parse_access_placeholder(fmt: Any) -> str:
    """Extract placeholder text from MS Access Format strings such as `@;[Black]\"Search\"`."""
    if not fmt:
        return ""
    m = re.search(r'"([^"]+)"', str(fmt))
    return m.group(1).strip() if m else ""


def _is_access_visible(props: dict[str, Any]) -> bool:
    raw = str(props.get("Visible", "1")).strip().lower()
    return raw not in ("0", "false", "notdefault")


def _find_child_label(ctrl_node: dict[str, Any], palette: dict[int, str] | None = None) -> dict[str, Any] | None:
    pal = palette or _DEFAULT_OFFICE_THEME
    for ch in ctrl_node.get("children", []):
        if ch["type"] == "Label":
            p = ch["props"]
            cap = _clean_access_caption(p.get("Caption"))
            if cap:
                return {
                    "caption": cap,
                    "left_twips": _twips_int(p.get("Left"), -1),
                    "top_twips": _twips_int(p.get("Top"), -1),
                    "width_twips": _twips_int(p.get("Width"), 0),
                    "height_twips": _twips_int(p.get("Height"), 0),
                    "font_name": str(p.get("FontName") or ""),
                    "font_size": _twips_int(p.get("FontSize"), 9),
                    "font_weight": _twips_int(p.get("FontWeight"), 400),
                    "text_align": _twips_int(p.get("TextAlign"), 1),
                    "fore_color": _resolve_access_color(
                        p,
                        color_key="ForeColor",
                        theme_key="ForeThemeColorIndex",
                        tint_key="ForeTint",
                        shade_key="ForeShade",
                        palette=pal,
                    ),
                }
        nested = _find_child_label(ch, pal)
        if nested:
            return nested
    return None


def _find_child_label_caption(ctrl_node: dict[str, Any]) -> str | None:
    info = _find_child_label(ctrl_node)
    return info["caption"] if info else None


def _find_option_buttons(opt_group_node: dict[str, Any]) -> list[dict[str, Any]]:
    options: list[dict[str, Any]] = []

    def _walk(node: dict[str, Any]) -> None:
        for ch in node.get("children", []):
            if ch["type"] == "OptionButton":
                p = ch["props"]
                val = str(p.get("OptionValue") or len(options) + 1).strip()
                cap = _find_child_label_caption(ch) or str(p.get("Name") or f"Option {val}")
                options.append({"value": val, "label": cap})
            else:
                _walk(ch)

    _walk(opt_group_node)
    return options


def _collect_nodes_by_type(node: dict[str, Any], types: set[str], out: list[dict[str, Any]]) -> None:
    if node["type"] in types:
        out.append(node)
    for ch in node.get("children", []):
        _collect_nodes_by_type(ch, types, out)


def _access_bool(props: dict[str, Any], key: str, *, default: bool) -> bool:
    """Decode MS Access form/control boolean properties, honoring `NotDefault` inversion (FIND-036)."""
    if key not in props:
        return default
    raw = str(props[key]).strip().lower()
    if raw == "notdefault":
        return not default
    if raw in ("0", "false", "no"):
        return False
    if raw in ("1", "-1", "true", "yes"):
        return True
    return default

