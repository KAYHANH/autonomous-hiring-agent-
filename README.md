# Autonomous Hiring Agent Prototype

Minimal local prototype of an autonomous hiring agent built with FastAPI, SQLite, `pdfplumber`, a rule-based scorer, a stateful 2-round interview flow, a real Internshala access probe, and a heuristic anti-cheat detector that prefers evidence and consistency over perplexity tricks.

## What it does

- Mocks an Internshala-like jobs API with local JSON data.
- Probes the real public Internshala web surface and exposes read-only live job ingestion.
- Generates a deterministic sample dataset and 1,000 PDF resumes locally.
- Parses resumes with `pdfplumber`.
- Scores and ranks candidates with a readable rule-based engine.
- Runs a stateful 2-round interview flow stored in SQLite.
- Detects likely AI-written summaries using evidence-based heuristics.
- Learns by adjusting scoring weights from simple hiring outcomes.

## Project structure

```text
autonomous-hiring-agent/
├── api/
├── detection/
├── ingestion/
├── interview/
├── memory/
├── parser/
├── scoring/
├── data/
└── scripts/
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
  Tries real Internshala access, reports what worked, and records where auth-protected paths stop being useful.

## Main endpoints

- `GET /`
- `GET /api/info`
- `GET /live/internshala/probe`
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
- The current detector intentionally does not use GPT-2 perplexity. Evaluator feedback called that path anti-correlated with writing quality, so the active scoring path now uses concrete-vs-abstract language heuristics only.
- The `vendor/` folder is legacy from the earlier GPT-2 experiment and is no longer required by the active code path.

## What I Tried

### Internshala access

- `GET /jobs/` worked. Public HTML contains real job cards, company names, locations, salary bands, and detail links.
- `GET /student/dashboard` did not yield usable recruiter data. It returned a generic JS shell instead of authenticated content.
- `POST /login/user` with a normal browser user-agent plus CSRF token did not produce a usable machine-readable failure response or session.
- `robots.txt` explicitly disallows `/student` and several query/detail patterns, which is one reason I kept the production prototype on a mock API and exposed real Internshala only as a read-only probe.

### AI detection

- GPT-2 perplexity was implemented first, then removed from the active path after feedback.
- The replacement detector now scores unsupported abstract claims, boilerplate phrase density, lack of concrete evidence, repetition, and detached voice.

## What Worked

- Public Internshala job ingestion now works in read-only mode.
- Full local pipeline works: bootstrap, parse, score, rank, interview, learning update.
- Local UI at `/` works against the live backend.

## What Broke

- Authenticated Internshala access is still the wall. Without a valid user session, the recruiter/student workflows are not available from simple HTTP.
- This prototype is intentionally not production-grade scraping infra; it is a local working submission focused on core functionality.

## Example interview flow

1. Start an interview.

```powershell
curl -X POST http://127.0.0.1:8000/interviews/start ^
  -H "Content-Type: application/json" ^
  -d "{\"job_id\":\"python-backend-intern\",\"candidate_id\":\"cand-0001\"}"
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
  -d "{\"outcomes\":[{\"job_id\":\"python-backend-intern\",\"candidate_id\":\"cand-0001\",\"outcome\":\"hired\"}]}"
```
