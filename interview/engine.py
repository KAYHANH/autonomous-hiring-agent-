from __future__ import annotations

import uuid
from typing import Any


class InterviewEngine:
    def __init__(self, store: Any) -> None:
        self.store = store

    def start_session(self, job: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
        session = {
            "session_id": str(uuid.uuid4()),
            "job_id": job["id"],
            "candidate_id": candidate["id"],
            "current_round": 1,
            "question_index": 0,
            "status": "in_progress",
            "transcript": [],
            "round_scores": {},
            "decision": None,
        }
        self.store.save_interview_session(session)
        return {
            **session,
            "next_question": self._question_for(
                round_number=1,
                question_index=0,
                job=job,
                candidate=candidate,
            ),
        }

    def submit_answer(
        self,
        session_id: str,
        answer: str,
        job: dict[str, Any],
        candidate: dict[str, Any],
    ) -> dict[str, Any]:
        session = self.store.get_interview_session(session_id)
        if not session:
            raise ValueError("Interview session not found.")
        if session["status"] == "completed":
            return session

        round_number = session["current_round"]
        question_index = session["question_index"]
        question = self._question_for(round_number, question_index, job, candidate)
        answer_score = self._score_answer(answer, job)

        transcript = session["transcript"]
        transcript.append(
            {
                "round": round_number,
                "question_index": question_index,
                "question": question,
                "answer": answer,
                "score": answer_score,
            }
        )
        session["transcript"] = transcript

        round_scores = session["round_scores"]
        round_key = f"round_{round_number}"
        round_scores.setdefault(round_key, [])
        round_scores[round_key].append(answer_score)
        session["round_scores"] = round_scores

        question_count = self._question_count(round_number)
        if question_index + 1 < question_count:
            session["question_index"] += 1
            self.store.save_interview_session(session)
            return {
                **session,
                "latest_score": answer_score,
                "next_question": self._question_for(round_number, session["question_index"], job, candidate),
            }

        if round_number == 1:
            session["current_round"] = 2
            session["question_index"] = 0
            self.store.save_interview_session(session)
            return {
                **session,
                "latest_score": answer_score,
                "round_summary": self._average(round_scores[round_key]),
                "next_question": self._question_for(2, 0, job, candidate),
            }

        final_average = self._average(
            round_scores.get("round_1", []) + round_scores.get("round_2", [])
        )
        session["status"] = "completed"
        session["decision"] = "advance" if final_average >= 5.5 else "reject"
        self.store.save_interview_session(session)
        return {
            **session,
            "latest_score": answer_score,
            "final_average": final_average,
        }

    def _question_for(
        self,
        round_number: int,
        question_index: int,
        job: dict[str, Any],
        candidate: dict[str, Any],
    ) -> str:
        skills = candidate["parsed_resume"].get("skills", []) if candidate.get("parsed_resume") else []
        top_skill = skills[0] if skills else job["skills"][0]
        question_bank = {
            1: [
                f"Why do you want this {job['title']} role at {job['company']}?",
                f"Tell me about a project where you used {top_skill}.",
            ],
            2: [
                f"How would you design a simple service using {job['skills'][0]} and {job['skills'][1]}?",
                "How would you debug a production issue where candidate rankings suddenly look wrong?",
            ],
        }
        return question_bank[round_number][question_index]

    def _question_count(self, round_number: int) -> int:
        return 2 if round_number in {1, 2} else 0

    def _score_answer(self, answer: str, job: dict[str, Any]) -> float:
        lowered = answer.lower()
        words = answer.split()
        length_score = min(len(words) / 40, 1.0)
        skill_hits = sum(1 for skill in job["skills"] if skill.lower() in lowered)
        context_hits = sum(
            1
            for term in ["debug", "ranking", "score", "weights", "resume", "dataset", "pipeline", "service", "compare", "reproduce"]
            if term in lowered
        )
        relevance_score = min((skill_hits + min(context_hits, 2)) / max(2, len(job["skills"])), 1.0)
        specificity_score = 1.0 if any(term in lowered for term in ["built", "designed", "debugged", "measured", "inspect", "compare", "reproduce"]) else 0.4
        score = (0.35 * length_score + 0.40 * relevance_score + 0.25 * specificity_score) * 10
        return round(score, 2)

    def _average(self, values: list[float]) -> float:
        if not values:
            return 0.0
        return round(sum(values) / len(values), 2)
