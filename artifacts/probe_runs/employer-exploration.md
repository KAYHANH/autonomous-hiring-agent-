# Authenticated Probe Summary

- Run ID: `1d511f67-7656-4565-9b2c-c7f12a10deb4`
- Timestamp: `2026-04-06T17:42:02Z`
- Browser mode: `persistent_context`
- Session mode: `automated_attached_context`
- Source of authentication: user-controlled browser session
- Redaction applied: `true`

## Attachment

- Attached: `false`
- CDP base URL: `None`
- Browser version: `146.0.7680.178`
- Failure stage: `capture`
- Error: `Page.wait_for_timeout: Target page, context or browser has been closed`

## Route Observations

- Route: `https://internshala.com/`
  Result: `capture_failed`
  Visible fields present: name=false, email=false, phone=false, cover_letter=false, resume_text=false, candidate_id=false
  Limitations: Persistent browser launched but page-state capture failed before evidence was assembled.

## Limitations

- Persistent browser launched but page-state capture failed before evidence was assembled.
- This run did not confirm employer-side applicant PII in the inspected browser surface.

## Notes

- The authenticated probe records visibility evidence and redacted network summaries only.
- Use the dedicated persistent browser profile for repeatable reruns of the same employer routes.
