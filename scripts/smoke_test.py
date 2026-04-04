from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api.main import bootstrap_demo_data, interview_engine, learner, store  # noqa: E402


def main() -> None:
    bootstrap_result = bootstrap_demo_data(job_id="python-backend-intern", candidate_count=40, seed=11)
    top_candidate = bootstrap_result["top_candidate"]
    job = store.get_job("python-backend-intern")
    candidate = store.get_candidate(top_candidate["candidate_id"])

    session = interview_engine.start_session(job, candidate)
    answers = [
        "I want this Python Backend Intern role because I enjoy building FastAPI services, writing SQL, and improving small internal tools with measurable impact.",
        "In my last project I built a resume ingestion workflow using Python and SQLite, then debugged parsing issues by checking edge cases in PDF extraction.",
        "I would design a small service with Python and FastAPI, store applications in SQLite first, and keep the ranking logic isolated so it is easy to test and debug.",
        "I would inspect recent scoring weights, compare parsed resume fields against stored rankings, and reproduce the issue with a small known dataset before patching the bug.",
    ]

    current = session
    for answer in answers:
        current = interview_engine.submit_answer(current["session_id"], answer, job, candidate)

    learning_result = learner.apply_outcomes(
        [{"job_id": "python-backend-intern", "candidate_id": candidate["id"], "outcome": "hired"}]
    )

    print(
        json.dumps(
            {
                "bootstrap": bootstrap_result,
                "interview_status": current["status"],
                "interview_decision": current.get("decision"),
                "interview_final_average": current.get("final_average"),
                "interview_competencies": current.get("competency_summary"),
                "learning": learning_result,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
