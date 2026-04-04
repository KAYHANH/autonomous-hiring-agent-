from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_WEIGHTS = {
    "skill_match": 0.28,
    "experience": 0.18,
    "education": 0.08,
    "projects": 0.14,
    "location": 0.05,
    "communication": 0.10,
    "evidence": 0.10,
    "authenticity": 0.07,
}


def utc_now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def _dump(value: Any) -> str:
    if value is None:
        value = {}
    return json.dumps(value, ensure_ascii=True)


def _load(value: Any, default: Any = None) -> Any:
    if value in (None, ""):
        return {} if default is None else default
    if isinstance(value, (dict, list)):
        return value
    return json.loads(value)


class SQLiteMemory:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    location TEXT NOT NULL,
                    skills TEXT NOT NULL,
                    description TEXT NOT NULL,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS candidates (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    phone TEXT,
                    location TEXT,
                    resume_path TEXT NOT NULL,
                    resume_text TEXT NOT NULL,
                    parsed_resume TEXT NOT NULL,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS applications (
                    job_id TEXT NOT NULL,
                    candidate_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'new',
                    score REAL NOT NULL DEFAULT 0,
                    rank_position INTEGER,
                    score_breakdown TEXT NOT NULL DEFAULT '{}',
                    explanation TEXT NOT NULL DEFAULT '[]',
                    ai_detection TEXT NOT NULL DEFAULT '{}',
                    source TEXT NOT NULL DEFAULT 'mock_internshala',
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (job_id, candidate_id)
                );

                CREATE TABLE IF NOT EXISTS interviews (
                    session_id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    candidate_id TEXT NOT NULL,
                    current_round INTEGER NOT NULL,
                    question_index INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    transcript TEXT NOT NULL DEFAULT '[]',
                    round_scores TEXT NOT NULL DEFAULT '{}',
                    decision TEXT,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scoring_weights (
                    metric TEXT PRIMARY KEY,
                    weight REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS learning_events (
                    event_id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    candidate_id TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    features TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                """
            )

            for metric, weight in DEFAULT_WEIGHTS.items():
                connection.execute(
                    "INSERT OR IGNORE INTO scoring_weights(metric, weight) VALUES (?, ?)",
                    (metric, weight),
                )

    def upsert_job(self, job: dict[str, Any]) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO jobs(id, title, company, location, skills, description, metadata, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    company = excluded.company,
                    location = excluded.location,
                    skills = excluded.skills,
                    description = excluded.description,
                    metadata = excluded.metadata,
                    updated_at = excluded.updated_at
                """,
                (
                    job["id"],
                    job["title"],
                    job["company"],
                    job["location"],
                    _dump(job.get("skills", [])),
                    job.get("description", ""),
                    _dump(
                        {
                            "mode": job.get("mode"),
                            "stipend": job.get("stipend"),
                            "min_experience_years": job.get("min_experience_years", 0),
                        }
                    ),
                    utc_now(),
                ),
            )

    def list_jobs(self) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM jobs ORDER BY id").fetchall()
        return [self._row_to_job(row) for row in rows]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return self._row_to_job(row) if row else None

    def save_candidate(self, candidate: dict[str, Any]) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO candidates(id, name, email, phone, location, resume_path, resume_text, parsed_resume, metadata, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    email = excluded.email,
                    phone = excluded.phone,
                    location = excluded.location,
                    resume_path = excluded.resume_path,
                    resume_text = excluded.resume_text,
                    parsed_resume = excluded.parsed_resume,
                    metadata = excluded.metadata
                """,
                (
                    candidate["id"],
                    candidate["name"],
                    candidate["email"],
                    candidate.get("phone"),
                    candidate.get("location"),
                    candidate["resume_path"],
                    candidate.get("resume_text", ""),
                    _dump(candidate.get("parsed_resume", {})),
                    _dump(candidate.get("metadata", {})),
                    utc_now(),
                ),
            )

    def reset_demo_candidates(self, job_id: str) -> None:
        with self.connect() as connection:
            candidate_rows = connection.execute(
                "SELECT candidate_id FROM applications WHERE job_id = ? AND source = 'synthetic'",
                (job_id,),
            ).fetchall()
            candidate_ids = [row["candidate_id"] for row in candidate_rows]
            connection.execute("DELETE FROM interviews WHERE job_id = ?", (job_id,))
            connection.execute("DELETE FROM applications WHERE job_id = ?", (job_id,))
            for candidate_id in candidate_ids:
                still_used = connection.execute(
                    "SELECT 1 FROM applications WHERE candidate_id = ? LIMIT 1",
                    (candidate_id,),
                ).fetchone()
                if not still_used:
                    connection.execute("DELETE FROM candidates WHERE id = ?", (candidate_id,))

    def get_candidate(self, candidate_id: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
        return self._row_to_candidate(row) if row else None

    def upsert_application(self, job_id: str, candidate_id: str, source: str = "mock_internshala") -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO applications(job_id, candidate_id, source, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(job_id, candidate_id) DO UPDATE SET
                    source = excluded.source,
                    updated_at = excluded.updated_at
                """,
                (job_id, candidate_id, source, utc_now()),
            )

    def list_applications(self, job_id: str) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT a.job_id, a.candidate_id, a.status, a.score, a.rank_position,
                       a.score_breakdown, a.explanation, a.ai_detection, a.source,
                       c.name, c.email, c.phone, c.location, c.resume_path, c.resume_text,
                       c.parsed_resume, c.metadata
                FROM applications a
                JOIN candidates c ON c.id = a.candidate_id
                WHERE a.job_id = ?
                ORDER BY c.id
                """,
                (job_id,),
            ).fetchall()
        return [self._row_to_application(row) for row in rows]

    def get_application(self, job_id: str, candidate_id: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT a.job_id, a.candidate_id, a.status, a.score, a.rank_position,
                       a.score_breakdown, a.explanation, a.ai_detection, a.source,
                       c.name, c.email, c.phone, c.location, c.resume_path, c.resume_text,
                       c.parsed_resume, c.metadata
                FROM applications a
                JOIN candidates c ON c.id = a.candidate_id
                WHERE a.job_id = ? AND a.candidate_id = ?
                """,
                (job_id, candidate_id),
            ).fetchone()
        return self._row_to_application(row) if row else None

    def candidate_has_application(self, job_id: str, candidate_id: str) -> bool:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM applications WHERE job_id = ? AND candidate_id = ? LIMIT 1",
                (job_id, candidate_id),
            ).fetchone()
        return row is not None

    def save_score(
        self,
        job_id: str,
        candidate_id: str,
        score: float,
        rank_position: int | None,
        score_breakdown: dict[str, Any],
        explanation: list[str],
        ai_detection: dict[str, Any],
        status: str = "scored",
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE applications
                SET score = ?, rank_position = ?, score_breakdown = ?, explanation = ?,
                    ai_detection = ?, status = ?, updated_at = ?
                WHERE job_id = ? AND candidate_id = ?
                """,
                (
                    score,
                    rank_position,
                    _dump(score_breakdown),
                    _dump(explanation),
                    _dump(ai_detection),
                    status,
                    utc_now(),
                    job_id,
                    candidate_id,
                ),
            )

    def get_weights(self) -> dict[str, float]:
        with self.connect() as connection:
            rows = connection.execute("SELECT metric, weight FROM scoring_weights ORDER BY metric").fetchall()
        return {row["metric"]: float(row["weight"]) for row in rows}

    def save_weights(self, weights: dict[str, float]) -> dict[str, float]:
        with self.connect() as connection:
            for metric, weight in weights.items():
                connection.execute(
                    """
                    INSERT INTO scoring_weights(metric, weight)
                    VALUES (?, ?)
                    ON CONFLICT(metric) DO UPDATE SET weight = excluded.weight
                    """,
                    (metric, weight),
                )
        return self.get_weights()

    def save_interview_session(self, session: dict[str, Any]) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO interviews(session_id, job_id, candidate_id, current_round, question_index, status, transcript, round_scores, decision, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    current_round = excluded.current_round,
                    question_index = excluded.question_index,
                    status = excluded.status,
                    transcript = excluded.transcript,
                    round_scores = excluded.round_scores,
                    decision = excluded.decision,
                    updated_at = excluded.updated_at
                """,
                (
                    session["session_id"],
                    session["job_id"],
                    session["candidate_id"],
                    session["current_round"],
                    session["question_index"],
                    session["status"],
                    _dump(session.get("transcript", [])),
                    _dump(session.get("round_scores", {})),
                    session.get("decision"),
                    utc_now(),
                ),
            )

    def get_interview_session(self, session_id: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM interviews WHERE session_id = ?", (session_id,)).fetchone()
        if not row:
            return None
        return {
            "session_id": row["session_id"],
            "job_id": row["job_id"],
            "candidate_id": row["candidate_id"],
            "current_round": row["current_round"],
            "question_index": row["question_index"],
            "status": row["status"],
            "transcript": _load(row["transcript"], []),
            "round_scores": _load(row["round_scores"], {}),
            "decision": row["decision"],
            "updated_at": row["updated_at"],
        }

    def record_learning_event(
        self, job_id: str, candidate_id: str, outcome: str, features: dict[str, Any]
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO learning_events(event_id, job_id, candidate_id, outcome, features, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), job_id, candidate_id, outcome, _dump(features), utc_now()),
            )

    def _row_to_job(self, row: sqlite3.Row) -> dict[str, Any]:
        metadata = _load(row["metadata"])
        return {
            "id": row["id"],
            "title": row["title"],
            "company": row["company"],
            "location": row["location"],
            "skills": _load(row["skills"], []),
            "description": row["description"],
            "mode": metadata.get("mode"),
            "stipend": metadata.get("stipend"),
            "min_experience_years": metadata.get("min_experience_years", 0),
        }

    def _row_to_candidate(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "phone": row["phone"],
            "location": row["location"],
            "resume_path": row["resume_path"],
            "resume_text": row["resume_text"],
            "parsed_resume": _load(row["parsed_resume"]),
            "metadata": _load(row["metadata"]),
            "created_at": row["created_at"],
        }

    def _row_to_application(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "job_id": row["job_id"],
            "candidate_id": row["candidate_id"],
            "status": row["status"],
            "score": float(row["score"]),
            "rank_position": row["rank_position"],
            "score_breakdown": _load(row["score_breakdown"]),
            "explanation": _load(row["explanation"], []),
            "ai_detection": _load(row["ai_detection"]),
            "source": row["source"],
            "name": row["name"],
            "email": row["email"],
            "phone": row["phone"],
            "location": row["location"],
            "resume_path": row["resume_path"],
            "resume_text": row["resume_text"],
            "parsed_resume": _load(row["parsed_resume"]),
            "metadata": _load(row["metadata"]),
        }
