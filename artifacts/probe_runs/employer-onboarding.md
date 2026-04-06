# Authenticated Probe Summary

- Run ID: `a009e21e-6590-4524-b905-7a0376ab3097`
- Timestamp: `2026-04-06T17:45:26Z`
- Browser mode: `persistent_context`
- Session mode: `automated_attached_context`
- Source of authentication: user-controlled browser session
- Redaction applied: `true`

## Attachment

- Attached: `true`
- CDP base URL: `None`
- Browser version: `146.0.7680.178`

## Route Observations

- Route: `https://internshala.com/`
  Result: `dashboard_shell`
  Page title: `Internships | Jobs | Trainings & Placement Courses | Post a Job`
  Final URL: `https://internshala.com/job/form`
  Visible sections: applications_tab, candidate_list, summary_counts
  Visible entity types: candidate_cards, detail_panels
  Visible fields present: name=false, email=false, phone=false, cover_letter=false, resume_text=true, candidate_id=false
  Limitations: The route did not render a confirmed applicant detail view in the controlled session.

## Limitations

- The route did not render a confirmed applicant detail view in the controlled session.
- This run did not confirm employer-side applicant PII in the inspected browser surface.

## Notes

- The authenticated probe records visibility evidence and redacted network summaries only.
- Use the dedicated persistent browser profile for repeatable reruns of the same employer routes.
