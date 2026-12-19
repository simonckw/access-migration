"""Celery prefork report tasks for Stage 4d (SPEC-05 / AREA-05 / AREA-07).

Workers must run with ``--pool=prefork``:
  celery -A app.domains.general_services.northwind_starter_opencode.services.report_tasks.celery_app worker --pool=prefork -Q pdf_weasyprint,pdf_typst
"""

from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from celery import Celery
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# === CUSTOM_EXTENSIONS ===

_VALKEY_URL = os.environ.get("VALKEY_URL", "redis://127.0.0.1:6379/0")
celery_app = Celery("northwind_starter_opencode_reports", broker=_VALKEY_URL, backend=_VALKEY_URL)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_default_queue="reports",
    task_routes={
        "pdf_weasyprint": {"queue": "pdf_weasyprint"},
        "pdf_typst": {"queue": "pdf_typst"},
    },
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    timezone="UTC",
)


def _cache_dir() -> Path:
    path = Path(os.environ.get("REPORT_CACHE_DIR") or (Path(tempfile.gettempdir()) / "northwind_reports"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _resolve_dsn(explicit: str | None) -> str:
    dsn = (
        explicit
        or os.environ.get("DATABASE_RO_URL")
        or os.environ.get("DATABASE_URL")
        or os.environ.get("ALEMBIC_DATABASE_URL")
    )
    if not dsn:
        raise RuntimeError("No database DSN configured for report task (set DATABASE_RO_URL or pass dsn).")
    return dsn


def _store_pdf(job_id: str, report_slug: str, pdf_bytes: bytes) -> str:
    """Store PDF in Corporate S3 when configured, else in the local report cache."""
    bucket = os.environ.get("REPORT_S3_BUCKET") or os.environ.get("S3_BUCKET")
    if bucket:
        import boto3

        key = f"reports/{report_slug}/{job_id}.pdf"
        client = boto3.client("s3")
        client.put_object(Bucket=bucket, Key=key, Body=pdf_bytes, ContentType="application/pdf")
        return f"s3://{bucket}/{key}"
    out_path = _cache_dir() / f"{job_id}.pdf"
    out_path.write_bytes(pdf_bytes)
    return out_path.resolve().as_uri()


def _render_pdf_task(
    report_slug: str,
    *,
    dsn: str | None,
    app_title: str,
    job_id: str | None,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    from . import report_service

    engine = create_engine(_resolve_dsn(dsn), pool_pre_ping=True)
    try:
        with Session(engine) as db:
            pdf_bytes = report_service.render_report_pdf_bytes(
                db, report_slug, app_title=app_title, params=params
            )
    finally:
        engine.dispose()
    job = job_id or uuid.uuid4().hex
    storage_uri = _store_pdf(job, report_slug, pdf_bytes)
    return {
        "job_id": job,
        "report_slug": report_slug,
        "engine": "weasyprint",
        "status": "complete",
        "bytes": len(pdf_bytes),
        "storage_uri": storage_uri,
    }


def _typst_escape(value: Any) -> str:
    text = str(value).replace("\n", " ")
    for ch in ("\\", "[", "]", "#", "$", "*", "_"):
        text = text.replace(ch, f"\\{ch}")
    return text


def render_typst_report_bytes(ctx: Any, *, app_title: str = "Northwind Traders") -> bytes:
    """Track 2 (100–500+ page ledgers): deterministic Typst compilation to PDF bytes."""
    import typst

    lines = [
        '#set page(paper: "us-letter", margin: 14mm)',
        "#set text(size: 9pt)",
        f"= {_typst_escape(ctx.title)}",
        f"#text(size: 8pt)[{_typst_escape(app_title)} — {int(ctx.total_rows)} record(s)]",
        "",
        "#table(",
        "  columns: (" + ", ".join(["1fr"] * max(1, len(ctx.columns))) + ",),",
        "  table.header("
        + ", ".join(f"[{_typst_escape(c['label'])}]" for c in ctx.columns)
        + "),",
    ]
    for band in ctx.bands:
        if ctx.is_banded:
            lines.append(
                "  table.cell(colspan: "
                + str(len(ctx.columns))
                + ", strong(["
                + _typst_escape(band.group_key)
                + "])),"
            )
        for row in band.rows:
            disp = row.get("__disp") or {}
            cells = [_typst_escape(disp.get(c["attr_name"], "")) for c in ctx.columns]
            lines.append("  " + ", ".join(f"[{cell}]" for cell in cells) + ",")
    lines.append(")")
    source = "\n".join(lines)
    compiled = typst.compile(source.encode("utf-8"))
    if isinstance(compiled, bytes):
        return compiled
    return bytes(compiled)


@celery_app.task(name="pdf_weasyprint")
def pdf_weasyprint(
    report_slug: str,
    *,
    dsn: str | None = None,
    app_title: str = "Northwind Traders",
    job_id: str | None = None,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render a Track 1 report PDF asynchronously (WeasyPrint 70.x, prefork)."""
    return _render_pdf_task(
        report_slug,
        dsn=dsn,
        app_title=app_title,
        job_id=job_id,
        params=params,
    )


@celery_app.task(name="pdf_typst")
def pdf_typst(
    report_slug: str,
    *,
    dsn: str | None = None,
    app_title: str = "Northwind Traders",
    job_id: str | None = None,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render a Track 2 report PDF asynchronously (Typst, prefork)."""
    from sqlalchemy.orm import Session as _Session

    from . import report_service

    engine = create_engine(_resolve_dsn(dsn), pool_pre_ping=True)
    try:
        with _Session(engine) as db:
            ctx = report_service.build_report_context(db, report_slug, params=params)
            pdf_bytes = render_typst_report_bytes(ctx, app_title=app_title)
    finally:
        engine.dispose()
    job = job_id or uuid.uuid4().hex
    storage_uri = _store_pdf(job, report_slug, pdf_bytes)
    return {
        "job_id": job,
        "report_slug": report_slug,
        "engine": "typst",
        "status": "complete",
        "bytes": len(pdf_bytes),
        "storage_uri": storage_uri,
    }


def enqueue_pdf_job(
    report_slug: str,
    *,
    app_title: str = "Northwind Traders",
    params: dict[str, Any] | None = None,
) -> str:
    """Dispatch report PDF generation to the Celery prefork worker."""
    task = pdf_weasyprint.delay(report_slug, app_title=app_title, params=params)
    return str(task.id)


def load_stored_pdf(storage_uri: str) -> bytes:
    """Load a cached report PDF from Corporate S3 or the local report cache."""
    parsed = urlparse(storage_uri)
    if parsed.scheme == "s3":
        import boto3

        client = boto3.client("s3")
        obj = client.get_object(Bucket=parsed.netloc, Key=parsed.path.lstrip("/"))
        return bytes(obj["Body"].read())
    if parsed.scheme == "file":
        return Path(unquote(parsed.path)).read_bytes()
    raise ValueError(f"Unsupported report storage URI: {storage_uri}")
