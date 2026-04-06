from __future__ import annotations

import json
import os
import platform
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from auth_probe.redaction import EMAIL_RE, PHONE_RE, redact_text, redact_url
from auth_probe.schema import NetworkCaptureSummary, NetworkRequestSummary, ProbeRunReport
from auth_probe.selectors import AUTH_SHELL_MARKERS


CANDIDATE_TERMS = (
    "candidate",
    "candidates",
    "applicant",
    "applicants",
    "application",
    "applications",
    "cover letter",
    "resume",
    "phone",
    "email",
    "profile",
)

JOB_LISTING_TERMS = (
    "individual_internship",
    "job-title-href",
    "company-name",
    "description_preview",
    "stipend",
    "salary",
    "posted_at",
)


def utc_now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def build_environment_snapshot() -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "python_version": sys.version.split()[0],
        "cwd": os.getcwd(),
    }


def new_run_id() -> str:
    return str(uuid.uuid4())


def classify_internshala_payload(url: str, mime_type: str, body_text: str) -> dict[str, Any]:
    lowered = body_text.lower()
    lowered_url = url.lower()

    email_hits = len(EMAIL_RE.findall(body_text))
    phone_hits = len(PHONE_RE.findall(body_text))
    candidate_term_hits = sum(1 for term in CANDIDATE_TERMS if term in lowered)
    job_term_hits = sum(1 for term in JOB_LISTING_TERMS if term in lowered)
    auth_shell = any(marker.lower() in lowered for marker in AUTH_SHELL_MARKERS)

    if auth_shell:
        category = "auth_shell"
    elif (email_hits or phone_hits) and candidate_term_hits >= 2:
        category = "candidate_data"
    elif "/jobs/" in lowered_url and job_term_hits >= 2:
        category = "public_job_listing"
    elif "/login/" in lowered_url or "csrf_test_name" in lowered:
        category = "login_page"
    elif "dashboard" in lowered_url:
        category = "dashboard_page"
    else:
        category = "unknown"

    return {
        "category": category,
        "signal_counts": {
            "email_hits": email_hits,
            "phone_hits": phone_hits,
            "candidate_term_hits": candidate_term_hits,
            "job_term_hits": job_term_hits,
            "auth_shell": auth_shell,
        },
        "mime_type": mime_type,
        "safe_url": redact_url(url),
    }


def summarize_network_capture(captured_responses: list[dict[str, Any]]) -> NetworkCaptureSummary:
    classification_counts: dict[str, int] = {}
    matched_requests: list[NetworkRequestSummary] = []

    for item in captured_responses:
        classification = classify_internshala_payload(
            item.get("url", ""),
            item.get("mime_type", ""),
            item.get("body_text", ""),
        )
        category = classification["category"]
        classification_counts[category] = classification_counts.get(category, 0) + 1
        matched_requests.append(
            NetworkRequestSummary(
                url=classification["safe_url"],
                resource_type=item.get("resource_type", "unknown"),
                status=item.get("status"),
                category=category,
            )
        )

    return NetworkCaptureSummary(
        captured_response_count=len(captured_responses),
        classification_counts=classification_counts,
        matched_requests=matched_requests,
    )


def write_probe_run(report: ProbeRunReport, json_path: str | Path, markdown_path: str | Path | None = None) -> None:
    json_target = Path(json_path)
    json_target.parent.mkdir(parents=True, exist_ok=True)
    json_target.write_text(json.dumps(report.model_dump(mode="json"), indent=2), encoding="utf-8")

    if markdown_path is not None:
        md_target = Path(markdown_path)
        md_target.parent.mkdir(parents=True, exist_ok=True)
        md_target.write_text(build_markdown_summary(report), encoding="utf-8")


def build_markdown_summary(report: ProbeRunReport) -> str:
    lines = [
        "# Authenticated Probe Summary",
        "",
        f"- Run ID: `{report.run_id}`",
        f"- Timestamp: `{report.timestamp}`",
        f"- Browser mode: `{report.browser_mode}`",
        f"- Session mode: `{report.session_mode}`",
        f"- Source of authentication: {report.source_of_authentication}",
        f"- Redaction applied: `{str(report.redaction_applied).lower()}`",
        "",
        "## Attachment",
        "",
        f"- Attached: `{str(report.attachment.attached).lower()}`",
        f"- CDP base URL: `{report.attachment.cdp_base_url}`",
    ]

    if report.attachment.browser_version:
        lines.append(f"- Browser version: `{report.attachment.browser_version}`")
    if report.attachment.failure_stage:
        lines.append(f"- Failure stage: `{report.attachment.failure_stage}`")
    if report.attachment.error:
        lines.append(f"- Error: `{redact_text(report.attachment.error, max_chars=220)}`")

    lines.extend(["", "## Route Observations", ""])
    if not report.route_observations:
        lines.append("- No route-level observation was captured.")

    for observation in report.route_observations:
        lines.append(f"- Route: `{observation.target_route}`")
        lines.append(f"  Result: `{observation.navigation_result}`")
        if observation.page_title:
            lines.append(f"  Page title: `{redact_text(observation.page_title, max_chars=120)}`")
        if observation.url_after_navigation:
            lines.append(f"  Final URL: `{redact_url(observation.url_after_navigation)}`")
        if observation.visible_sections:
            lines.append(f"  Visible sections: {', '.join(observation.visible_sections)}")
        if observation.visible_entity_types:
            lines.append(f"  Visible entity types: {', '.join(observation.visible_entity_types)}")
        lines.append(
            "  Visible fields present: "
            + ", ".join(
                f"{field}={str(value).lower()}"
                for field, value in observation.visible_fields_present.model_dump().items()
            )
        )
        if observation.counts_only_observations:
            lines.append(f"  Counts-only observations: {'; '.join(observation.counts_only_observations)}")
        if observation.limitations_observed:
            lines.append(f"  Limitations: {'; '.join(observation.limitations_observed)}")

    if report.limitations_observed:
        lines.extend(["", "## Limitations", ""])
        lines.extend(f"- {item}" for item in report.limitations_observed)

    if report.notes:
        lines.extend(["", "## Notes", ""])
        lines.extend(f"- {item}" for item in report.notes)

    return "\n".join(lines) + "\n"
