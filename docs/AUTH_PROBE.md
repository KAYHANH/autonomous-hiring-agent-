# Authenticated Probe

## Goal

Validate what an authorized, user-controlled browser session can actually see on selected Internshala routes without turning the probe into a data-extraction tool.

## Scope

- Confirm whether a route renders a login wall, JS shell, partial dashboard, counts-only summary, or a richer detail view.
- Record route-level page-state evidence and redacted network summaries only.
- Avoid storing applicant names, emails, phone numbers, cover letters, resume text, cookies, tokens, or raw HTML.

## Modes

- `manual_assisted`
  Use a browser session you control and record observations by hand with the evidence template.
- `persistent_context`
  Launch a dedicated Playwright browser profile, log in manually once, and let the probe record redacted evidence from that controlled profile.
- `cdp_attach`
  Attach to a debug-enabled Chrome or Edge session and write a structured report automatically.

## Current Automated Path

The repo currently automates `cdp_attach` through:

- `auth_probe/browser.py`
- `auth_probe/probe.py`
- `auth_probe/evidence.py`
- `auth_probe/redaction.py`
- `auth_probe/schema.py`

## Example Run

```powershell
python scripts/internshala_probe.py ^
  --cdp-url http://127.0.0.1:9222 ^
  --target-url https://internshala.com/student/dashboard ^
  --out artifacts/probe_runs/latest.json ^
  --summary-out artifacts/probe_runs/latest.md
```

## Report Shape

Each run records:

- run metadata
- browser/session mode
- attachment outcome
- target routes
- route observations
- redaction status
- limitations and notes

## Compliance Boundary

The authenticated probe is for controlled validation in accounts and sessions you own. It is not intended to bypass access controls, automate unauthorized scraping, or retain applicant data.
