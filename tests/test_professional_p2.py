"""Priority 2: CI-ready diagnostics, redaction and actionable errors."""
from __future__ import annotations

import io
import logging

from app.core.logging_config import RedactionFilter, configure_logging, crash_report, clear_crash_reports
from app.services.job_service import friendly_error


def test_friendly_errors_are_actionable():
    assert "launcher" in friendly_error("WinError 2: ffmpeg not found")
    assert "Configurações" in friendly_error("HTTP 401 unauthorized: bad api key")
    assert "Aguarde" in friendly_error("429 Too Many Requests")
    assert friendly_error("Erro qualquer").startswith("Erro qualquer")


def test_logging_redacts_secrets():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(RedactionFilter())
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger = logging.getLogger("test.redaction")
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.info("key sk-abcdefghijklmnop1234 e x-api-key: abcdef123456")
    output = stream.getvalue()
    assert "sk-abcdefghijklmnop1234" not in output
    assert "abcdef123456" not in output
    assert "REDACTED" in output
    logger.handlers.clear()


def test_crash_report_endpoints(client):
    assert client.get("/api/system/crash-reports").status_code == 200
    assert client.get("/api/system/crash-reports/../secret.json").status_code in (400, 404)
    assert client.delete("/api/system/crash-reports").status_code == 200


def test_crash_report_writes_local_file():
    clear_crash_reports()
    path = crash_report(RuntimeError("falha de teste sk-abcdefghijklmnop1234"), context="unit-test")
    assert path is not None and path.exists()
    body = path.read_text(encoding="utf-8")
    assert "falha de teste" in body
    assert "sk-abcdefghijklmnop1234" not in body
    clear_crash_reports()


def test_logging_is_idempotent():
    first = configure_logging()
    second = configure_logging()
    assert first == second
