from __future__ import annotations

import uuid
from typing import Any


COMPETENCIES = ("technical_depth", "problem_solving", "communication", "evidence")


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
                "score": answer_score["overall"],
                "competencies": answer_score["competencies"],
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
                "latest_score": answer_score["overall"],
                "latest_competencies": answer_score["competencies"],
                "round_summary": self._round_summary(round_scores[round_key]),
                "competency_summary": self._session_competencies(transcript),
                "next_question": self._question_for(round_number, session["question_index"], job, candidate),
            }

        if round_number == 1:
            session["current_round"] = 2
            session["question_index"] = 0
            self.store.save_interview_session(session)
            return {
                **session,
                "latest_score": answer_score["overall"],
                "latest_competencies": answer_score["competencies"],
                "round_summary": self._round_summary(round_scores[round_key]),
                "competency_summary": self._session_competencies(transcript),
                "next_question": self._question_for(2, 0, job, candidate),
            }

        competency_summary = self._session_competencies(transcript)
        final_average = round(sum(competency_summary.values()) / len(COMPETENCIES), 2)
        decision = "advance" if final_average >= 5.8 and competency_summary["technical_depth"] >= 5.0 else "reject"
        session["status"] = "completed"
        session["decision"] = decision
        self.store.save_interview_session(session)
        return {
            **session,
            "latest_score": answer_score["overall"],
            "latest_competencies": answer_score["competencies"],
            "competency_summary": competency_summary,
            "final_average": final_average,
            "decision_rationale": self._decision_rationale(decision, competency_summary),
        }

    def _question_for(
        self,
        round_number: int,
        question_index: int,
        job: dict[str, Any],
        candidate: dict[str, Any],
    ) -> str:
        skills = candidate["parsed_resume"].get("skills", []) if candidate.get("parsed_resume") else []
        projects = candidate["parsed_resume"].get("projects", []) if candidate.get("parsed_resume") else []
        top_skill = skills[0] if skills else job["skills"][0]
        top_project = projects[0] if projects else "a recent project you are proud of"
        question_bank = {
            1: [
                f"Why does this {job['title']} role fit the work you want to do next?",
                f"Walk me through {top_project} and explain how you used {top_skill}.",
            ],
            2: [
                f"How would you design a small service using {job['skills'][0]} and {job['skills'][1]} for this team?",
                "A recruiter says rankings suddenly look wrong. How would you isolate the bug and prove the fix?",
            ],
        }
        return question_bank[round_number][question_index]

    def _question_count(self, round_number: int) -> int:
        return 2 if round_number in {1, 2} else 0

    def _score_answer(self, answer: str, job: dict[str, Any]) -> dict[str, Any]:
        lowered = answer.lower()
        words = answer.split()
        word_count = max(1, len(words))
        length_score = min(word_count / 45, 1.0)

        skill_hits = sum(1 for skill in job["skills"] if skill.lower() in lowered)
        architecture_hits = sum(
            1
            for term in ["service", "api", "database", "schema", "pipeline", "queue", "query", "fastapi", "sql"]
            if term in lowered
        )
        debugging_hits = sum(
            1
            for term in ["debug", "inspect", "compare", "reproduce", "trace", "measure", "fix", "rollback", "verify"]
            if term in lowered
        )
        context_hits = sum(
            1
            for term in ["ranking", "weights", "resume", "dataset", "fields", "sqlite", "reporting", "workflow"]
            if term in lowered
        )
        evidence_hits = sum(
            1
            for term in ["built", "designed", "shipped", "improved", "measured", "reduced", "owned", "implemented"]
            if term in lowered
        )
        structure_hits = sum(1 for term in ["first", "then", "because", "so that", "finally"] if term in lowered)
        quantified = 1.0 if any(char.isdigit() for char in answer) else 0.0

        technical_depth = min(
            (0.4 * skill_hits + 0.2 * architecture_hits + 0.2 * debugging_hits + 0.2 * context_hits + 0.1 * quantified) / 2.8,
            1.0,
        ) * 10
        problem_solving = min(
            (0.45 * debugging_hits + 0.2 * structure_hits + 0.25 * context_hits + 0.1 * quantified) / 2.4,
            1.0,
        ) * 10
        communication = min((0.55 * length_score + 0.25 * structure_hits + 0.2 * (1 if word_count >= 18 else 0.4)), 1.0) * 10
        evidence = min(
            (0.4 * evidence_hits + 0.25 * context_hits + 0.2 * quantified + 0.15 * (1 if word_count >= 16 else 0.4)) / 2.1,
            1.0,
        ) * 10

        competencies = {
            "technical_depth": round(technical_depth, 2),
            "problem_solving": round(problem_solving, 2),
            "communication": round(communication, 2),
            "evidence": round(evidence, 2),
        }
        overall = round(sum(competencies.values()) / len(COMPETENCIES), 2)
        return {"overall": overall, "competencies": competencies}

    def _round_summary(self, entries: list[dict[str, Any]]) -> dict[str, Any]:
        competency_totals = {name: 0.0 for name in COMPETENCIES}
        for entry in entries:
            for name in COMPETENCIES:
                competency_totals[name] += float(entry["competencies"].get(name, 0.0))

        count = max(1, len(entries))
        competency_summary = {name: round(total / count, 2) for name, total in competency_totals.items()}
        return {
            "average": round(sum(float(entry["overall"]) for entry in entries) / count, 2),
            "competencies": competency_summary,
        }

    def _session_competencies(self, transcript: list[dict[str, Any]]) -> dict[str, float]:
        competency_totals = {name: 0.0 for name in COMPETENCIES}
        for item in transcript:
            item_competencies = item.get("competencies", {})
            for name in COMPETENCIES:
                competency_totals[name] += float(item_competencies.get(name, 0.0))

        count = max(1, len(transcript))
        return {name: round(total / count, 2) for name, total in competency_totals.items()}

    def _decision_rationale(self, decision: str, competency_summary: dict[str, float]) -> str:
        if decision == "advance":
            weakest = min(competency_summary, key=competency_summary.get)
            return f"Advanced because the technical bar was met and the weakest competency was still {weakest}."
        weakest = min(competency_summary, key=competency_summary.get)
        return f"Rejected because {weakest} stayed below the level needed for a confident advance."
