from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from api.schemas import (
    DetectionRequest,
    InterviewAnswerRequest,
    InterviewStartRequest,
    LearningRequest,
    RankRequest,
    SeedRequest,
)
from detection.ai_detector import AIDetector
from ingestion.dataset import DemoDatasetBuilder
from ingestion.internshala_live import InternshalaLiveClient
from ingestion.internshala_mock import MockInternshalaService
from interview.engine import InterviewEngine
from memory.store import SQLiteMemory
from parser.resume_parser import ResumeParser
from scoring.engine import RuleBasedScorer
from scoring.learning import WeightLearner


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
DB_PATH = ROOT_DIR / "memory" / "hiring_agent.db"
UI_DIR = ROOT_DIR / "ui"

store = SQLiteMemory(DB_PATH)
internshala = MockInternshalaService(DATA_DIR / "jobs.json")
live_internshala = InternshalaLiveClient()
dataset_builder = DemoDatasetBuilder(DATA_DIR / "candidate_blueprints.json")
resume_parser = ResumeParser()
ai_detector = AIDetector()
scorer = RuleBasedScorer(store)
interview_engine = InterviewEngine(store)
learner = WeightLearner(store)
internshala.seed_jobs(store)

app = FastAPI(title="Autonomous Hiring Agent Prototype", version="0.1.0")
app.mount("/static", StaticFiles(directory=UI_DIR), name="static")


def render_ui() -> str:
    asset_files = [UI_DIR / "index.html", UI_DIR / "styles.css", UI_DIR / "app.js"]
    asset_version = str(int(max(path.stat().st_mtime for path in asset_files)))
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")
    return html.replace("__ASSET_VERSION__", asset_version)


def get_job_or_404(job_id: str) -> dict[str, Any]:
    job = store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return job


def refresh_ranking(job_id: str) -> list[dict[str, Any]]:
    job = get_job_or_404(job_id)
    applications = store.list_applications(job_id)
    ranked = scorer.rank_candidates(job, applications, ai_detector)

    for rank_position, item in enumerate(ranked, start=1):
        store.save_score(
            job_id=job_id,
            candidate_id=item["candidate_id"],
            score=item["score"],
            rank_position=rank_position,
            score_breakdown=item["features"],
            explanation=item["explanation"],
            ai_detection=item["ai_detection"],
            status=item["status"],
        )
        item["rank"] = rank_position
    return ranked


def bootstrap_demo_data(job_id: str, candidate_count: int, seed: int) -> dict[str, Any]:
    internshala.seed_jobs(store)
    job = get_job_or_404(job_id)
    store.reset_demo_candidates(job_id)
    generated = dataset_builder.generate(job=job, count=candidate_count, output_dir=DATA_DIR / "generated", seed=seed)

    for candidate in generated:
        parsed_resume = resume_parser.parse_pdf(candidate["resume_path"])
        candidate["parsed_resume"] = parsed_resume
        store.save_candidate(candidate)
        store.upsert_application(job_id=job_id, candidate_id=candidate["id"], source="synthetic")

    ranked = refresh_ranking(job_id)
    return {
        "job_id": job_id,
        "candidate_count": len(generated),
        "top_candidate": ranked[0] if ranked else None,
    }


@app.get("/")
def root() -> HTMLResponse:
    return HTMLResponse(
        content=render_ui(),
        headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
    )


@app.get("/api/info")
def api_info() -> dict[str, Any]:
    return {
        "name": "Autonomous Hiring Agent Prototype",
        "status": "running",
        "docs": "/docs",
        "useful_endpoints": [
            "/health",
            "/live/internshala/probe",
            "/live/internshala/browser-session-probe",
            "/live/internshala/jobs",
            "/mock/internshala/jobs",
            "/demo/bootstrap",
            "/jobs/python-backend-intern/leaderboard",
            "/weights",
        ],
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/mock/internshala/jobs")
def list_mock_jobs(query: str | None = None, location: str | None = None) -> list[dict[str, Any]]:
    return internshala.list_jobs(query=query, location=location)


@app.get("/mock/internshala/jobs/{job_id}")
def get_mock_job(job_id: str) -> dict[str, Any]:
    job = internshala.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Mock job '{job_id}' not found.")
    return job


@app.get("/live/internshala/jobs")
def list_live_jobs(query: str | None = None, limit: int = 20) -> dict[str, Any]:
    try:
        jobs = live_internshala.list_public_jobs(query=query, limit=limit)
        return {"source": "internshala_public_web", "query": query, "count": len(jobs), "jobs": jobs}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Live Internshala fetch failed: {exc}") from exc


@app.get("/live/internshala/probe")
def probe_live_internshala() -> dict[str, Any]:
    try:
        return live_internshala.probe_access()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Live Internshala probe failed: {exc}") from exc


@app.get("/live/internshala/browser-session-probe")
def probe_live_internshala_browser_session(
    browser_mode: str = "cdp_attach",
    cdp_base_url: str = "http://127.0.0.1:9222",
    target_url: str | None = "https://internshala.com/student/dashboard",
    capture_seconds: float = 8.0,
    max_responses: int = 15,
    existing_tab_only: bool = False,
    profile_dir: str = ".playwright-probe-profile",
    headless: bool = False,
    pause_for_login: bool = False,
    browser_channel: str = "chrome",
) -> dict[str, Any]:
    try:
        return live_internshala.probe_browser_session(
            browser_mode=browser_mode,
            cdp_base_url=cdp_base_url,
            target_url=target_url,
            capture_seconds=capture_seconds,
            max_responses=max_responses,
            existing_tab_only=existing_tab_only,
            profile_dir=profile_dir,
            headless=headless,
            pause_for_login=pause_for_login,
            browser_channel=browser_channel or None,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Browser-session Internshala probe failed: {exc}") from exc


@app.post("/demo/bootstrap")
def seed_demo(request: SeedRequest) -> dict[str, Any]:
    return bootstrap_demo_data(
        job_id=request.job_id,
        candidate_count=request.candidate_count,
        seed=request.seed,
    )


@app.post("/jobs/{job_id}/rank")
def rank_job(job_id: str, request: RankRequest) -> dict[str, Any]:
    ranked = refresh_ranking(job_id)
    return {
        "job_id": job_id,
        "total_candidates": len(ranked),
        "weights": store.get_weights(),
        "top_candidates": ranked[: request.limit],
    }


@app.get("/jobs/{job_id}/leaderboard")
def leaderboard(job_id: str, limit: int = 20) -> dict[str, Any]:
    get_job_or_404(job_id)
    applications = store.list_applications(job_id)
    ordered = sorted(applications, key=lambda item: (item["rank_position"] or 999999, -item["score"]))
    return {"job_id": job_id, "results": ordered[:limit], "total_candidates": len(ordered)}


@app.post("/interviews/start")
def start_interview(request: InterviewStartRequest) -> dict[str, Any]:
    job = get_job_or_404(request.job_id)
    candidate = store.get_candidate(request.candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail=f"Candidate '{request.candidate_id}' not found.")
    if not store.candidate_has_application(request.job_id, request.candidate_id):
        raise HTTPException(
            status_code=404,
            detail=f"Application for candidate '{request.candidate_id}' under job '{request.job_id}' not found.",
        )
    return interview_engine.start_session(job=job, candidate=candidate)


@app.post("/interviews/{session_id}/answer")
def answer_interview(session_id: str, request: InterviewAnswerRequest) -> dict[str, Any]:
    session = store.get_interview_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Interview session '{session_id}' not found.")

    job = get_job_or_404(session["job_id"])
    candidate = store.get_candidate(session["candidate_id"])
    if not candidate:
        raise HTTPException(status_code=404, detail=f"Candidate '{session['candidate_id']}' not found.")

    return interview_engine.submit_answer(
        session_id=session_id,
        answer=request.answer,
        job=job,
        candidate=candidate,
    )


@app.post("/detection/analyze")
def detect_ai(request: DetectionRequest) -> dict[str, Any]:
    return ai_detector.analyze(request.text)


@app.post("/learning/update")
def update_learning(request: LearningRequest) -> dict[str, Any]:
    payload = [item.model_dump() for item in request.outcomes]
    result = learner.apply_outcomes(payload)
    return {"updated": len(payload), **result}


@app.get("/weights")
def get_weights() -> dict[str, Any]:
    return store.get_weights()
