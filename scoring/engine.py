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
        features = self.compute_features(job, parsed_resume, ai_detection)
        funnel = self.evaluate_funnel(job, parsed_resume, features)

        weighted_total = sum(features[name] * weights.get(name, 0.0) for name in features)
        active_weight_total = sum(weights.get(name, 0.0) for name in features)
        normalized_total = weighted_total / max(active_weight_total, 1e-9)
        final_score = max(0.0, min(100.0, round(normalized_total * funnel["score_multiplier"] * 100, 2)))

        explanation = [f"Funnel stage: {funnel['label']}"]
        explanation.extend(funnel["reasons"])
        explanation.extend(
            [
                f"Skill match: {round(features['skill_match'] * 100, 1)}%",
                f"Evidence strength: {round(features['evidence'] * 100, 1)}%",
                f"Authenticity confidence: {round(features['authenticity'] * 100, 1)}%",
            ]
        )

        return {
            "score": final_score,
            "features": features,
            "weights": weights,
            "explanation": explanation,
            "status": funnel["status"],
            "funnel": funnel,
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
                    "status": score_result["status"],
                    "funnel": score_result["funnel"],
                    "ai_detection": ai_detection,
                }
            )

        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked

    def evaluate_funnel(
        self,
        job: dict[str, Any],
        parsed_resume: dict[str, Any],
        features: dict[str, float],
    ) -> dict[str, Any]:
        job_skills = {skill.lower() for skill in job.get("skills", [])}
        candidate_skills = {skill.lower() for skill in parsed_resume.get("skills", [])}
        matched_skill_count = len(job_skills & candidate_skills)
        required_skill_hits = 2 if len(job_skills) >= 4 else 1
        reasons: list[str] = []

        candidate_experience = float(parsed_resume.get("experience_years", 0.0))
        target_experience = float(job.get("min_experience_years", 0) or 0.0)

        if matched_skill_count < required_skill_hits:
            reasons.append(f"Needs at least {required_skill_hits} job-skill hits before ranking strongly.")
        if target_experience and candidate_experience + 0.25 < target_experience:
            reasons.append("Experience is below the role floor for automatic shortlist.")

        if reasons:
            return {
                "eligible": False,
                "label": "screened out",
                "status": "screened_out",
                "reasons": reasons,
                "score_multiplier": 0.45,
            }

        if features["authenticity"] < 0.35:
            return {
                "eligible": True,
                "label": "manual review",
                "status": "manual_review",
                "reasons": ["High authenticity risk moved this profile into manual review."],
                "score_multiplier": 0.82,
            }

        return {
            "eligible": True,
            "label": "qualified",
            "status": "shortlisted",
            "reasons": ["Passed the minimum fit screen and entered weighted ranking."],
            "score_multiplier": 1.0,
        }

    def compute_features(
        self,
        job: dict[str, Any],
        parsed_resume: dict[str, Any],
        ai_detection: dict[str, Any] | None = None,
    ) -> dict[str, float]:
        ai_detection = ai_detection or {}
        job_skills = {skill.lower() for skill in job.get("skills", [])}
        candidate_skills = {skill.lower() for skill in parsed_resume.get("skills", [])}
        matched_skills = len(job_skills & candidate_skills)
        skill_match = matched_skills / max(1, len(job_skills))

        target_experience = max(0.5, float(job.get("min_experience_years", 0) or 0.5))
        candidate_experience = float(parsed_resume.get("experience_years", 0.0))
        experience = min(candidate_experience / target_experience, 1.0)

        education = parsed_resume.get("education", "").lower()
        if any(term in education for term in ["b.tech", "b.e.", "computer", "mca"]):
            education_score = 1.0
        elif education:
            education_score = 0.7
        else:
            education_score = 0.45

        project_count = float(parsed_resume.get("project_count", 0))
        work_highlights = float(parsed_resume.get("work_highlights_count", 0))
        quantified_evidence = float(parsed_resume.get("quantified_evidence", 0))
        project_score = min((project_count + 0.5 * work_highlights + 0.5 * quantified_evidence) / 4.0, 1.0)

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
        summary_sentences = max(1, int(parsed_resume.get("summary_sentences", 0) or 0))
        action_word_hits = int(parsed_resume.get("action_word_hits", 0) or 0)
        communication_score = 0.35
        if len(summary_text.split()) >= 12:
            communication_score += 0.25
        if summary_sentences <= 3:
            communication_score += 0.15
        if action_word_hits >= 2:
            communication_score += 0.25
        communication_score = min(1.0, communication_score)

        evidence_score = min((action_word_hits + quantified_evidence + work_highlights) / 6.0, 1.0)
        authenticity_score = max(0.0, min(1.0, 1.0 - float(ai_detection.get("combined_score", 0.0))))

        return {
            "skill_match": round(skill_match, 3),
            "experience": round(experience, 3),
            "education": round(education_score, 3),
            "projects": round(project_score, 3),
            "location": round(location_score, 3),
            "communication": round(communication_score, 3),
            "evidence": round(evidence_score, 3),
            "authenticity": round(authenticity_score, 3),
        }
