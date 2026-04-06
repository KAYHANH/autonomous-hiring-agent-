# Authenticated Probe Summary

- Run ID: `12a6c5c8-f290-4944-8947-5e78f956fd29`
- Timestamp: `2026-04-06T17:33:09Z`
- Browser mode: `persistent_context`
- Session mode: `automated_attached_context`
- Source of authentication: user-controlled browser session
- Redaction applied: `true`

## Attachment

- Attached: `true`
- CDP base URL: `None`
- Browser version: `146.0.7680.178`

## Route Observations

- Route: `https://internshala.com/jobs/`
  Result: `public_listing`
  Page title: `Jobs: [redacted-id] Job Vacancies & Openings in India | Search Jobs Online`
  Final URL: `https://internshala.com/jobs/`
  Visible sections: public_job_listing
  Visible entity types: job_cards
  Visible fields present: name=false, email=false, phone=false, cover_letter=false, resume_text=false, candidate_id=false
  Limitations: This route is a public jobs listing surface, not a confirmed employer applicant surface.

## Limitations

- This route is a public jobs listing surface, not a confirmed employer applicant surface.
- This run did not confirm employer-side applicant PII in the inspected browser surface.

## Notes

- The authenticated probe records visibility evidence and redacted network summaries only.
- Use the dedicated persistent browser profile for repeatable reruns of the same employer routes.
