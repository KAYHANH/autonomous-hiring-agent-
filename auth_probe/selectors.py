from __future__ import annotations

import re

from auth_probe.redaction import EMAIL_RE, PHONE_RE


AUTH_SHELL_MARKERS = (
    "Loading, please wait",
    "Please use Internshala in another browser",
)

SECTION_HINTS = {
    "applications_tab": ("applications", "application list", "applied"),
    "candidate_list": ("candidate", "candidates", "applicant", "applicants"),
    "interview_queue": ("interview", "interviews", "assessment"),
    "summary_counts": ("count", "total applications", "summary"),
    "login_wall": ("login", "sign in", "sign-in"),
}

ENTITY_HINTS = {
    "candidate_cards": ("candidate", "applicant"),
    "counts_only": ("total applications", "applications count", "summary"),
    "detail_panels": ("cover letter", "resume", "profile"),
}

FIELD_PATTERNS = {
    "name": re.compile(r"\b(candidate|applicant)\s+name\b", flags=re.IGNORECASE),
    "email": EMAIL_RE,
    "phone": PHONE_RE,
    "cover_letter": re.compile(r"\bcover\s+letter\b", flags=re.IGNORECASE),
    "resume_text": re.compile(r"\bresume\b", flags=re.IGNORECASE),
    "candidate_id": re.compile(r"\b(candidate|applicant)\s+id\b", flags=re.IGNORECASE),
}

DEFAULT_PROBE_ROUTE = "https://internshala.com/student/dashboard"
