"""WeasyPrint 70.x SSRF/LFI-protected PDF renderer for migrated reports (AREA-07 / FIND-021)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from weasyprint import HTML  # type: ignore[import-untyped]
from weasyprint.urls import FatalURLFetchingError, URLFetcher  # type: ignore[import-untyped]


class SecurityError(FatalURLFetchingError):
    """Raised when a WeasyPrint template attempts to fetch a blocked external or unauthorized URI (FIND-021)."""


class SafeStaticURLFetcher(URLFetcher):
    """Strict WeasyPrint 70.x URLFetcher blocking all network URIs and unauthorized filesystem paths."""

    def __init__(self, allowed_roots: Sequence[Path]) -> None:
        super().__init__(fail_on_errors=True)
        self._allowed_roots = tuple(root.resolve() for root in allowed_roots)

    def fetch(self, url: str, headers: dict[str, str] | None = None) -> Any:
        parsed = urlparse(url)
        scheme = (parsed.scheme or "").lower()
        if scheme == "data":
            return super().fetch(url, headers=headers)
        if scheme == "file":
            target = Path(unquote(parsed.path)).resolve()
            if any(target == root or root in target.parents for root in self._allowed_roots):
                return super().fetch(url, headers=headers)
            raise SecurityError(f"Blocked unauthorized local file URI in WeasyPrint: {url!r}")
        raise SecurityError(f"Blocked external or disallowed URI scheme ({scheme!r}) in WeasyPrint: {url!r}")


def render_weasyprint_pdf(
    html_content: str,
    *,
    allowed_roots: Sequence[Path],
) -> bytes:
    """Render HTML/CSS @page markup to PDF bytes using WeasyPrint 70.x with SSRF/LFI protection."""
    fetcher = SafeStaticURLFetcher(allowed_roots=allowed_roots)
    doc = HTML(string=html_content, url_fetcher=fetcher)
    pdf_bytes = doc.write_pdf()
    if pdf_bytes is None:
        raise RuntimeError("WeasyPrint returned empty PDF payload.")
    return bytes(pdf_bytes)
