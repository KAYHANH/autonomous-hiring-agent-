from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import HTTPException


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api import main  # noqa: E402
from api.schemas import InterviewStartRequest  # noqa: E402
from detection.ai_detector import AIDetector  # noqa: E402
from ingestion.dataset import DemoDatasetBuilder  # noqa: E402
from ingestion.internshala_mock import MockInternshalaService  # noqa: E402
from interview.engine import InterviewEngine  # noqa: E402
from memory.store import SQLiteMemory  # noqa: E402
from parser.resume_parser import ResumeParser  # noqa: E402
from scoring.engine import RuleBasedScorer  # noqa: E402
from scoring.learning import WeightLearner  # noqa: E402


def make_runtime(temp_root: Path) -> dict[str, object]:
    data_dir = temp_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    store = SQLiteMemory(temp_root / "hiring_agent.db")
    internshala = MockInternshalaService(ROOT_DIR / "data" / "jobs.json")
    dataset_builder = DemoDatasetBuilder(ROOT_DIR / "data" / "candidate_blueprints.json")
    resume_parser = ResumeParser()
    ai_detector = AIDetector()
    scorer = RuleBasedScorer(store)
    interview_engine = InterviewEngine(store)
    learner = WeightLearner(store)
    internshala.seed_jobs(store)

    return {
        "data_dir": data_dir,
        "store": store,
        "internshala": internshala,
        "dataset_builder": dataset_builder,
        "resume_parser": resume_parser,
        "ai_detector": ai_detector,
        "scorer": scorer,
        "interview_engine": interview_engine,
        "learner": learner,
    }


def install_runtime(monkeypatch: pytest.MonkeyPatch, runtime: dict[str, object]) -> None:
    monkeypatch.setattr(main, "DATA_DIR", runtime["data_dir"])
    monkeypatch.setattr(main, "store", runtime["store"])
    monkeypatch.setattr(main, "internshala", runtime["internshala"])
    monkeypatch.setattr(main, "dataset_builder", runtime["dataset_builder"])
    monkeypatch.setattr(main, "resume_parser", runtime["resume_parser"])
    monkeypatch.setattr(main, "ai_detector", runtime["ai_detector"])
    monkeypatch.setattr(main, "scorer", runtime["scorer"])
    monkeypatch.setattr(main, "interview_engine", runtime["interview_engine"])
    monkeypatch.setattr(main, "learner", runtime["learner"])


def test_bootstrap_reseed_keeps_other_jobs_isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runtime = make_runtime(tmp_path)
    install_runtime(monkeypatch, runtime)

    main.bootstrap_demo_data("python-backend-intern", 4, 7)
    python_before = runtime["store"].list_applications("python-backend-intern")
    before_ids = {item["candidate_id"] for item in python_before}

    main.bootstrap_demo_data("data-analyst-trainee", 4, 7)
    python_after = runtime["store"].list_applications("python-backend-intern")
    data_after = runtime["store"].list_applications("data-analyst-trainee")

    assert before_ids == {item["candidate_id"] for item in python_after}
    assert {item["candidate_id"] for item in python_after}.isdisjoint(
        {item["candidate_id"] for item in data_after}
    )
    assert all(item["resume_text"].splitlines()[1] == "Target Role: Python Backend Intern" for item in python_after)


def test_interview_start_requires_application_pair(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runtime = make_runtime(tmp_path)
    install_runtime(monkeypatch, runtime)

    main.bootstrap_demo_data("python-backend-intern", 3, 11)
    candidate_id = runtime["store"].list_applications("python-backend-intern")[0]["candidate_id"]

    with pytest.raises(HTTPException) as exc:
        main.start_interview(
            InterviewStartRequest(job_id="data-analyst-trainee", candidate_id=candidate_id)
        )

    assert exc.value.status_code == 404
    assert "Application for candidate" in exc.value.detail


def test_leaderboard_returns_404_for_unknown_job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runtime = make_runtime(tmp_path)
    install_runtime(monkeypatch, runtime)

    with pytest.raises(HTTPException) as exc:
        main.leaderboard("missing-job", limit=5)

    assert exc.value.status_code == 404


def test_learning_update_is_deterministic(tmp_path: Path) -> None:
    first = _run_learning_cycle(tmp_path / "one")
    second = _run_learning_cycle(tmp_path / "two")

    assert first["initial"] != first["updated"]
    assert first["updated"] == second["updated"]
    assert first["adjustments"] == second["adjustments"]


def _run_learning_cycle(temp_root: Path) -> dict[str, object]:
    runtime = make_runtime(temp_root)
    store = runtime["store"]
    internshala = runtime["internshala"]
    dataset_builder = runtime["dataset_builder"]
    resume_parser = runtime["resume_parser"]
    scorer = runtime["scorer"]
    ai_detector = runtime["ai_detector"]
    learner = runtime["learner"]

    job = store.get_job("python-backend-intern")
    generated = dataset_builder.generate(job=job, count=6, output_dir=runtime["data_dir"] / "generated", seed=17)
    for candidate in generated:
        candidate["parsed_resume"] = resume_parser.parse_pdf(candidate["resume_path"])
        store.save_candidate(candidate)
        store.upsert_application(job_id=job["id"], candidate_id=candidate["id"], source="synthetic")

    ranked = scorer.rank_candidates(job, store.list_applications(job["id"]), ai_detector)
    for position, item in enumerate(ranked, start=1):
        store.save_score(
            job_id=job["id"],
            candidate_id=item["candidate_id"],
            score=item["score"],
            rank_position=position,
            score_breakdown=item["features"],
            explanation=item["explanation"],
            ai_detection=item["ai_detection"],
            status=item["status"],
        )

    initial = store.get_weights()
    outcome = learner.apply_outcomes(
        [{"job_id": job["id"], "candidate_id": ranked[0]["candidate_id"], "outcome": "hired"}]
    )
    return {"initial": initial, "updated": outcome["weights"], "adjustments": outcome["adjustments"]}
