from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit


EMAIL_RE = re.compile(r"[\w\.-]+@[\w\.-]+\.\w+")
PHONE_RE = re.compile(r"(\+?\d[\d\-\s]{9,}\d)")
LONG_ID_RE = re.compile(r"\b\d{4,}\b")

STRUCTURED_FIELD_PATTERNS = (
    (re.compile(r'((?:candidate_|applicant_)?name"\s*:\s*")[^"]*"', flags=re.IGNORECASE), r'\1[redacted-name]"'),
    (re.compile(r'((?:candidate_|applicant_)?name\s*[:=]\s*)[^\n,]+', flags=re.IGNORECASE), r"\1[redacted-name]"),
    (re.compile(r'(cover[_\s]?letter"\s*:\s*")[^"]*"', flags=re.IGNORECASE), r'\1[redacted-cover-letter]"'),
    (re.compile(r'(cover[_\s]?letter\s*[:=]\s*)[^\n,]+', flags=re.IGNORECASE), r"\1[redacted-cover-letter]"),
    (re.compile(r'(resume[_\s]?text"\s*:\s*")[^"]*"', flags=re.IGNORECASE), r'\1[redacted-resume-text]"'),
    (re.compile(r'(resume[_\s]?text\s*[:=]\s*)[^\n,]+', flags=re.IGNORECASE), r"\1[redacted-resume-text]"),
    (re.compile(r'((?:candidate_|applicant_)?id"\s*:\s*")[^"]*"', flags=re.IGNORECASE), r'\1[redacted-id]"'),
    (re.compile(r'((?:candidate_|applicant_)?id\s*[:=]\s*)[^\n,]+', flags=re.IGNORECASE), r"\1[redacted-id]"),
)


def redact_text(text: str, max_chars: int = 320) -> str:
    redacted = " ".join(str(text).split())
    for pattern, replacement in STRUCTURED_FIELD_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    redacted = EMAIL_RE.sub("[redacted-email]", redacted)
    redacted = PHONE_RE.sub("[redacted-phone]", redacted)
    redacted = LONG_ID_RE.sub("[redacted-id]", redacted)
    return redacted[:max_chars]


def redact_url(url: str) -> str:
    if not url:
        return ""
    parts = urlsplit(url)
    safe_path = LONG_ID_RE.sub("[id]", parts.path)
    return urlunsplit((parts.scheme, parts.netloc, safe_path, "", ""))
