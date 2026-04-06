from __future__ import annotations

import sys
from pathlib import Path

import requests


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from auth_probe.browser import ChromeBrowserController, PlaywrightPersistentBrowserController  # noqa: E402
from auth_probe.evidence import classify_internshala_payload  # noqa: E402
from auth_probe.probe import AuthenticatedAccessProbe  # noqa: E402
from auth_probe.schema import ProbeRunReport  # noqa: E402


def test_classifier_marks_public_job_listing_html() -> None:
    html = """
    <div class="individual_internship">
      <a class="job-title-href">Backend Intern</a>
      <div class="company-name">Example Co</div>
      <div class="salary">15000/month</div>
    </div>
    """
    result = classify_internshala_payload(
        "https://internshala.com/jobs/",
        "text/html",
        html,
    )

    assert result["category"] == "public_job_listing"
    assert result["signal_counts"]["job_term_hits"] >= 2


def test_probe_reports_unavailable_cdp_with_structured_failure(monkeypatch) -> None:
    controller = ChromeBrowserController(cdp_base_url="http://127.0.0.1:9222")

    def raise_connection_error(path: str) -> dict[str, str]:
        raise requests.ConnectionError(f"unable to reach {path}")

    monkeypatch.setattr(controller, "_get_json", raise_connection_error)

    probe = AuthenticatedAccessProbe(browser_controller=controller)
    report = probe.run_cdp_probe(target_route="https://internshala.com/student/dashboard")

    assert isinstance(report, ProbeRunReport)
    assert report.attachment.attached is False
    assert report.attachment.failure_stage == "discover_cdp"
    assert report.target_routes == ["https://internshala.com/student/dashboard"]
    assert not report.route_observations
    assert report.redaction_applied is True


def test_probe_run_schema_has_route_observations_field() -> None:
    schema = ProbeRunReport.model_json_schema()
    properties = schema["properties"]

    assert "route_observations" in properties
    assert "attachment" in properties


def test_persistent_context_failure_is_structured(monkeypatch, tmp_path: Path) -> None:
    controller = PlaywrightPersistentBrowserController(user_data_dir=tmp_path / "profile")

    def fail_launch(*, target_url: str | None, max_responses: int = 15) -> dict[str, str]:
        raise RuntimeError("playwright missing")

    monkeypatch.setattr(controller, "launch", fail_launch)

    probe = AuthenticatedAccessProbe()
    report = probe.run_persistent_context_probe(browser_controller=controller)

    assert report.browser_mode == "persistent_context"
    assert report.attachment.attached is False
    assert report.attachment.failure_stage == "launch_persistent_context"


def test_public_jobs_surface_is_not_misclassified_as_candidate_view() -> None:
    class FakePage:
        captured_responses: list[dict[str, str]] = []

        def snapshot(self) -> dict[str, object]:
            return {
                "title": "Jobs: 1140 Job Vacancies & Openings in India | Search Jobs Online",
                "url": "https://internshala.com/jobs/",
                "bodyText": "Search jobs Recommended jobs Explore jobs",
                "tableRows": 0,
                "cards": 12,
            }

    probe = AuthenticatedAccessProbe()
    observation = probe._observe_route(FakePage(), "https://internshala.com/jobs/", use_page_snapshot=True)

    assert observation.navigation_result == "public_listing"
    assert observation.visible_entity_types == ["job_cards"]
    assert observation.visible_fields_present.model_dump() == {
        "name": False,
        "email": False,
        "phone": False,
        "cover_letter": False,
        "resume_text": False,
        "candidate_id": False,
    }
