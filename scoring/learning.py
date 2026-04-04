from __future__ import annotations

from typing import Any


class WeightLearner:
    def __init__(self, store: Any, learning_rate: float = 0.08) -> None:
        self.store = store
        self.learning_rate = learning_rate

    def apply_outcomes(self, outcomes: list[dict[str, str]]) -> dict[str, Any]:
        weights = self.store.get_weights()
        adjustments = {metric: 0.0 for metric in weights}

        for outcome in outcomes:
            application = self.store.get_application(outcome["job_id"], outcome["candidate_id"])
            if not application:
                continue

            direction = 1.0 if outcome["outcome"].lower() in {"hire", "hired", "advance", "pass"} else -1.0
            features = application.get("score_breakdown", {})
            for metric, value in features.items():
                adjustments[metric] += direction * (float(value) - 0.5)

            self.store.record_learning_event(
                job_id=outcome["job_id"],
                candidate_id=outcome["candidate_id"],
                outcome=outcome["outcome"],
                features=features,
            )

        if not outcomes:
            return {"weights": weights, "adjustments": adjustments}

        for metric, delta in adjustments.items():
            weights[metric] = max(0.05, weights[metric] + self.learning_rate * (delta / len(outcomes)))

        total = sum(weights.values())
        normalized = {metric: round(weight / total, 4) for metric, weight in weights.items()}
        updated = self.store.save_weights(normalized)
        return {"weights": updated, "adjustments": {key: round(value, 4) for key, value in adjustments.items()}}

