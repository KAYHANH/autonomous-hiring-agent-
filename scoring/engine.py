from __future__ import annotations

from typing import Any


class RuleBasedScorer:
    def __init__(self, store: Any) -> None:
        self.store = store

    def score_candidate(
        self,
        job: dict[str, Any],
        parsed_resume: dict[str, Any],
        ai_detection: dict[str, Any] | None = None,
        weights: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        weights = weights or self.store.get_weights()
        ai_detection = ai_detection or {}
        features = self.compute_features(job, parsed_resume)

        weighted_total = sum(features[name] * weights.get(name, 0.0) for name in features)
        normalized_total = weighted_total / max(sum(weights.values()), 1e-9)
        ai_penalty = 0.12 * float(ai_detection.get("combined_score", 0.0))
        final_score = max(0.0, min(100.0, round((normalized_total - ai_penalty) * 100, 2)))

        explanation = [
            f"Skill match: {round(features['skill_match'] * 100, 1)}%",
            f"Experience fit: {round(features['experience'] * 100, 1)}%",
            f"Project strength: {round(features['projects'] * 100, 1)}%",
            f"AI risk penalty: {round(ai_penalty * 100, 1)} points",
        ]

        return {
            "score": final_score,
            "features": features,
            "weights": weights,
            "explanation": explanation,
        }

    def rank_candidates(
        self,
        job: dict[str, Any],
        applications: list[dict[str, Any]],
        ai_detector: Any,
    ) -> list[dict[str, Any]]:
        weights = self.store.get_weights()
        ranked: list[dict[str, Any]] = []

        for application in applications:
            parsed_resume = application["parsed_resume"]
            ai_detection = ai_detector.analyze(parsed_resume.get("summary") or parsed_resume.get("text", ""))
            score_result = self.score_candidate(job, parsed_resume, ai_detection=ai_detection, weights=weights)
            ranked.append(
                {
                    "candidate_id": application["candidate_id"],
                    "name": application["name"],
                    "email": application["email"],
                    "location": application["location"],
                    "score": score_result["score"],
                    "features": score_result["features"],
                    "explanation": score_result["explanation"],
                    "ai_detection": ai_detection,
                }
            )

        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked

    def compute_features(self, job: dict[str, Any], parsed_resume: dict[str, Any]) -> dict[str, float]:
        job_skills = {skill.lower() for skill in job.get("skills", [])}
        candidate_skills = {skill.lower() for skill in parsed_resume.get("skills", [])}
        matched_skills = len(job_skills & candidate_skills)
        skill_match = matched_skills / max(1, len(job_skills))

        target_experience = max(0.5, float(job.get("min_experience_years", 0) or 0.5))
        candidate_experience = float(parsed_resume.get("experience_years", 0.0))
        experience = min(candidate_experience / target_experience, 1.0)

        education = parsed_resume.get("education", "").lower()
        education_score = 1.0 if any(term in education for term in ["b.tech", "b.e.", "computer", "mca"]) else 0.5

        project_score = min(parsed_resume.get("project_count", 0) / 3, 1.0)

        candidate_location = (parsed_resume.get("location") or "").lower()
        job_location = (job.get("location") or "").lower()
        mode = (job.get("mode") or "").lower()
        if job_location == "remote" or mode == "remote":
            location_score = 1.0
        elif candidate_location == job_location:
            location_score = 1.0
        elif candidate_location:
            location_score = 0.6
        else:
            location_score = 0.3

        summary_text = (parsed_resume.get("summary") or "").lower()
        communication_score = 0.5
        if len(summary_text.split()) >= 15:
            communication_score += 0.25
        if any(term in summary_text for term in ["built", "designed", "debugged", "improved", "shipped"]):
            communication_score += 0.25
        communication_score = min(1.0, communication_score)

        return {
            "skill_match": round(skill_match, 3),
            "experience": round(experience, 3),
            "education": round(education_score, 3),
            "projects": round(project_score, 3),
            "location": round(location_score, 3),
            "communication": round(communication_score, 3),
        }

