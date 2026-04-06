# Autonomous Hiring Agent Prototype

Minimal local prototype of an autonomous hiring agent built with FastAPI, SQLite, `pdfplumber`, a funnel-style scorer, a stateful 2-round competency interview flow, a real Internshala access probe, an isolated authenticated browser-session probe with redaction-first evidence reports, and a heuristic authenticity reviewer that prefers evidence and consistency over perplexity tricks.

## Demo video

Recorded local run of the updated prototype:

- [Watch the demo video](./media/hiring-desk-demo.mp4)

## What it does

- Mocks an Internshala-like jobs API with local JSON data.
- Probes the real public Internshala web surface and exposes read-only live job ingestion.
- Can optionally attach to a Chrome/Edge browser session exposed over CDP and record page-state evidence without storing applicant contents.
- Generates a deterministic sample dataset and 1,000 PDF resumes locally.
- Parses resumes with `pdfplumber` into structured skills, projects, evidence lines, and experience highlights.
- Scores and ranks candidates with a filter-plus-rank funnel.
- Runs a stateful 2-round interview flow with competency scoring stored in SQLite.
- Reviews authenticity risk using evidence-based heuristics.
- Learns by adjusting scoring weights from simple hiring outcomes.

## What changed in this update

- Fixed the two main data-integrity issues:
  - reseeding one job no longer overwrites synthetic candidates for another job
  - interview start now requires a real application for that exact `job_id + candidate_id`
- Upgraded resume parsing from simple label scraping to section-aware extraction with skills, evidence lines, projects, and experience highlights.
- Replaced the single weighted ranking pass with a filter-plus-rank funnel:
  - `screened_out`
  - `manual_review`
  - `shortlisted`
- Reworked interviews to score competencies instead of only an overall answer score:
  - `technical_depth`
  - `problem_solving`
  - `communication`
  - `evidence`
- Cleaned up the UI language so it reflects the current authenticity-review behavior instead of the old GPT-2 framing.

## Fast review path

If you want to understand the repo quickly, run these three things:

1. `python -m pytest tests/test_regressions.py`
   Proves the bug fixes are locked down.
2. `python scripts/smoke_test.py`
   Runs bootstrap, ranking, competency interview flow, and the learning loop end to end.
3. `python -m uvicorn api.main:app --reload`
   Opens the local UI at `http://127.0.0.1:8000`.

Latest local verification on this machine:

- regression tests: `4 passed`
- smoke test: passed
- interview result in smoke test: `advance`
- top candidate after smoke run: `python-backend-intern__cand-0026`

## Project structure

```text
autonomous-hiring-agent/
|-- api/
|-- auth_probe/
|-- detection/
|-- ingestion/
|-- interview/
|-- memory/
|-- parser/
|-- scoring/
|-- data/
|-- docs/
|-- scripts/
`-- tests/
```

## Quick start

1. Create and activate a virtual environment.

```powershell
python -m venv .venv
.venv\Scripts\activate
```

2. Install dependencies.

```powershell
pip install -r requirements.txt
```

3. Start the API.

```powershell
python -m uvicorn api.main:app --reload
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000) for the local UI.

4. Bootstrap demo data.

```powershell
curl -X POST http://127.0.0.1:8000/demo/bootstrap ^
  -H "Content-Type: application/json" ^
  -d "{\"job_id\":\"python-backend-intern\",\"candidate_count\":1000,\"seed\":7}"
```

5. Rank candidates.

```powershell
curl -X POST http://127.0.0.1:8000/jobs/python-backend-intern/rank ^
  -H "Content-Type: application/json" ^
  -d "{\"limit\":10}"
```

## Demo scripts

- `python scripts/bootstrap_demo.py`
  Creates 1,000 sample candidates, parses all generated PDF resumes, and stores ranked results in SQLite.

- `python scripts/smoke_test.py`
  Runs a smaller end-to-end check: bootstrap, ranking, 2-round interview, and one learning update.

- `python scripts/internshala_probe.py`
  Tries real Internshala public access and can also attempt a CDP browser-session attach to a logged-in Chrome/Edge instance, then writes a structured redacted evidence report.

## Regression tests

```powershell
python -m pytest tests/test_regressions.py
```

The suite covers:

- cross-job reseed isolation
- interview start validation against a real application
- unknown leaderboard jobs returning `404`
- deterministic learning updates
- authenticated probe schema and redaction behavior

## Main endpoints

- `GET /`
- `GET /api/info`
- `GET /live/internshala/probe`
- `GET /live/internshala/browser-session-probe`
- `GET /live/internshala/jobs`
- `GET /mock/internshala/jobs`
- `GET /mock/internshala/jobs/{job_id}`
- `POST /demo/bootstrap`
- `POST /jobs/{job_id}/rank`
- `GET /jobs/{job_id}/leaderboard`
- `POST /interviews/start`
- `POST /interviews/{session_id}/answer`
- `POST /detection/analyze`
- `POST /learning/update`
- `GET /weights`

## Notes

- SQLite database file: `memory/hiring_agent.db`
- Generated resumes: `data/generated/resumes/`
- Authenticated probe package: `auth_probe/`
- Authenticated probe artifacts: `artifacts/probe_runs/`
- Probe docs: `docs/AUTH_PROBE.md`, `docs/LIMITATIONS.md`, `docs/EVIDENCE_TEMPLATE.md`
- Synthetic candidate ids are job-scoped, for example `python-backend-intern__cand-0001`.
- The current detector intentionally does not use GPT-2 perplexity. Evaluator feedback called that path anti-correlated with writing quality, so the active scoring path now uses grounded-vs-abstract language heuristics only.
- The `vendor/` folder is legacy from the earlier GPT-2 experiment and is no longer required by the active code path.
- `artifacts/internshala_probe.json` contains public job-listing output only: title, company, locations, salary, experience, skills, listing preview text, and detail URLs. It does not contain applicant names, emails, resumes, or cover letters.

## What I tried

### Internshala access

- `GET /jobs/` worked. Public HTML contains real job cards, company names, locations, salary bands, and detail links.
- `GET /student/dashboard` did not yield usable recruiter data. It returned a generic JS shell instead of authenticated content.
- `POST /login/user` with a normal browser user-agent plus CSRF token did not produce a usable machine-readable failure response or session.
- `robots.txt` explicitly disallows `/student` and several query/detail patterns, which is one reason the prototype keeps production behavior on a mock API and exposes real Internshala only as a read-only probe.
- The public job-card probe does not expose applicant data. It only surfaces public listing metadata and preview text.
- There is now a separate browser-session attach path that can connect to a debug-enabled Chrome/Edge instance and summarize the network payloads it sees. If CDP is not exposed, the probe records that attach failure and suggests the exact `--remote-debugging-port` setup needed.

### Browser-session probe

If you already have Chrome or Edge open with an authenticated Internshala session, expose a CDP port and run:

```powershell
python scripts/internshala_probe.py ^
  --cdp-url http://127.0.0.1:9222 ^
  --target-url https://internshala.com/student/dashboard ^
  --out artifacts/probe_runs/latest.json ^
  --summary-out artifacts/probe_runs/latest.md
```

The script will:

- keep the public probe output
- attempt to attach to the browser session over CDP
- inspect route-level page state such as title, final URL, visible sections, and whether only counts or shell content rendered
- summarize matching Internshala `Document`, `XHR`, and `Fetch` responses without storing raw applicant contents
- redact emails, phone numbers, IDs, cover-letter text, and resume text from stored evidence
- write one JSON report plus one short markdown summary

The authenticated probe is intentionally isolated from the hiring workflow code:

- `auth_probe/browser.py`: CDP attach and page control
- `auth_probe/probe.py`: route inspection and evidence assembly
- `auth_probe/evidence.py`: report writing and network summaries
- `auth_probe/redaction.py`: aggressive redaction helpers
- `auth_probe/schema.py`: structured report schema
- `auth_probe/selectors.py`: narrow route/visibility heuristics

If you do not want to attach to an already-running browser, there is also a Playwright persistent-context mode that launches a dedicated probe profile:

```powershell
python scripts/internshala_probe.py ^
  --browser-mode persistent_context ^
  --profile-dir .playwright-probe-profile ^
  --target-url https://internshala.com/student/dashboard ^
  --pause-for-login ^
  --out artifacts/probe_runs/persistent-latest.json ^
  --summary-out artifacts/probe_runs/persistent-latest.md
```

That mode is usually the simplest evaluation flow:

- a dedicated browser window opens
- you log in manually in that window
- you navigate to the real employer applications or candidate-detail route
- you press Enter in the terminal to let the probe capture redacted evidence

### Authenticity review

- GPT-2 perplexity was implemented first, then removed from the active path after feedback.
- The replacement detector now scores unsupported abstract claims, boilerplate phrase density, lack of concrete evidence, repetition, and detached voice.

## Example interview flow

1. Start an interview.

```powershell
curl -X POST http://127.0.0.1:8000/interviews/start ^
  -H "Content-Type: application/json" ^
  -d "{\"job_id\":\"python-backend-intern\",\"candidate_id\":\"python-backend-intern__cand-0001\"}"
```

2. Answer each question using the returned `session_id`.

```powershell
curl -X POST http://127.0.0.1:8000/interviews/<session_id>/answer ^
  -H "Content-Type: application/json" ^
  -d "{\"answer\":\"I built a FastAPI service and debugged SQL issues in production.\"}"
```

## Learning loop

Send simple recruiter outcomes and the scorer will nudge feature weights up or down.

```powershell
curl -X POST http://127.0.0.1:8000/learning/update ^
  -H "Content-Type: application/json" ^
  -d "{\"outcomes\":[{\"job_id\":\"python-backend-intern\",\"candidate_id\":\"python-backend-intern__cand-0001\",\"outcome\":\"hired\"}]}"
```
