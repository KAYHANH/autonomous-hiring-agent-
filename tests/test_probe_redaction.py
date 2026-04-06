from __future__ import annotations

import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from auth_probe.redaction import redact_text, redact_url  # noqa: E402
from auth_probe.schema import ProbeRunReport  # noqa: E402


def test_redact_text_strips_candidate_identifiers() -> None:
    source = (
        '{"candidate_name":"Aarav Mehta","email":"aarav@example.com","phone":"+91-9812345678",'
        '"cover_letter":"I built APIs.","resume_text":"Worked on scoring.","candidate_id":"998877"}'
    )
    redacted = redact_text(source, max_chars=400)

    assert "Aarav Mehta" not in redacted
    assert "aarav@example.com" not in redacted
    assert "+91-9812345678" not in redacted
    assert "Worked on scoring." not in redacted
    assert "998877" not in redacted
    assert "[redacted-email]" in redacted


def test_redact_url_removes_queries_and_long_ids() -> None:
    redacted = redact_url("https://internshala.com/applications/998877?token=secret")

    assert redacted == "https://internshala.com/applications/[id]"


def test_report_dump_does_not_require_raw_candidate_content() -> None:
    report = ProbeRunReport(
        run_id="run-1",
        timestamp="2026-04-06T00:00:00Z",
        environment={"platform": "test"},
        browser_mode="cdp_attach",
        session_mode="automated_attached_context",
        source_of_authentication="user-controlled browser session",
        attachment={"attached": False, "failure_stage": "discover_cdp"},
    )

    dumped = report.model_dump(mode="json")

    assert "route_observations" in dumped
    assert dumped["route_observations"] == []
