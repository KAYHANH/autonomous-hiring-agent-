from __future__ import annotations

import re
import statistics
from typing import Any


GENERIC_PHRASES = [
    "results-driven",
    "highly motivated",
    "passion for excellence",
    "cross-functional collaboration",
    "dynamic environments",
    "continuous improvement",
    "stakeholder-centric",
    "scalable impact",
    "organizational growth",
    "fast-paced ecosystem",
]

ABSTRACT_TERMS = {
    "innovation",
    "synergy",
    "stakeholder",
    "strategic",
    "dynamic",
    "impact",
    "growth",
    "excellence",
    "ecosystem",
    "value-driven",
    "proactive",
    "results",
    "adaptability",
    "organizational",
}

ACTION_WORDS = {
    "built",
    "designed",
    "debugged",
    "shipped",
    "improved",
    "measured",
    "deployed",
    "tested",
    "fixed",
    "implemented",
    "reproduced",
    "compared",
    "parsed",
    "scored",
}

CONCRETE_HINTS = {
    "python",
    "fastapi",
    "sql",
    "sqlite",
    "docker",
    "rest",
    "api",
    "resume",
    "interview",
    "dataset",
    "weights",
    "ranking",
    "candidate",
    "pdf",
    "parser",
    "bug",
    "metric",
    "kpi",
    "query",
    "script",
    "model",
}

FIRST_PERSON_WORDS = {"i", "my", "me", "we", "our"}


class AIDetector:
    def analyze(self, text: str) -> dict[str, Any]:
        heuristic = self._heuristic_score(text)
        combined_score = heuristic["score"]
        verdict = "high_risk" if combined_score >= 0.65 else "review" if combined_score >= 0.40 else "grounded"
        return {
            "verdict": verdict,
            "combined_score": combined_score,
            "authenticity_signal": round(max(0.0, 1.0 - combined_score), 3),
            "heuristics": heuristic,
            "gpt2": {
                "available": False,
                "score": None,
                "reason": "disabled_after_eval_feedback",
                "perplexity": None,
            },
        }

    def _heuristic_score(self, text: str) -> dict[str, Any]:
        lowered = text.lower()
        words = [word.strip(".,:;!?()[]{}\"'").lower() for word in text.split() if word.strip()]
        word_count = max(1, len(words))
        unique_ratio = len(set(words)) / word_count

        generic_hits = sum(1 for phrase in GENERIC_PHRASES if phrase in lowered)
        abstract_hits = sum(1 for word in words if word in ABSTRACT_TERMS)
        action_hits = sum(1 for word in words if word in ACTION_WORDS)
        first_person_hits = sum(1 for word in words if word in FIRST_PERSON_WORDS)
        concrete_hits = sum(1 for word in words if word in CONCRETE_HINTS or bool(re.search(r"\d", word)))

        sentences = [sentence.strip() for sentence in re.split(r"[.!?\n]+", text) if sentence.strip()]
        sentence_lengths = [len(sentence.split()) for sentence in sentences if sentence.split()]
        sentence_uniformity = 0.0
        if len(sentence_lengths) >= 2:
            sentence_uniformity = max(0.0, 1.0 - min(statistics.pstdev(sentence_lengths), 14) / 14)

        unsupported_claims = 0
        for sentence in sentences:
            sentence_lower = sentence.lower()
            has_abstract = any(term in sentence_lower for term in ABSTRACT_TERMS) or any(
                phrase in sentence_lower for phrase in GENERIC_PHRASES
            )
            has_evidence = any(term in sentence_lower for term in ACTION_WORDS | CONCRETE_HINTS) or bool(
                re.search(r"\d", sentence_lower)
            )
            if has_abstract and not has_evidence:
                unsupported_claims += 1

        generic_score = min(generic_hits / 3, 1.0)
        abstract_score = min(abstract_hits / max(3, word_count * 0.06), 1.0)
        unsupported_claim_score = min(unsupported_claims / max(1, len(sentences)), 1.0)
        repetition_score = min(max(0.0, 0.62 - unique_ratio) / 0.62, 1.0)
        low_specificity_score = max(0.0, 1.0 - min((action_hits + concrete_hits) / max(2, len(sentences) * 2), 1.0))
        detached_voice_score = 0.6 if first_person_hits == 0 else 0.15

        score = round(
            min(
                1.0,
                0.24 * generic_score
                + 0.18 * abstract_score
                + 0.24 * unsupported_claim_score
                + 0.18 * low_specificity_score
                + 0.10 * repetition_score
                + 0.04 * sentence_uniformity
                + 0.02 * detached_voice_score,
            ),
            3,
        )

        return {
            "score": score,
            "generic_phrase_hits": generic_hits,
            "abstract_term_hits": abstract_hits,
            "unsupported_claims": unsupported_claims,
            "unique_word_ratio": round(unique_ratio, 3),
            "sentence_uniformity": round(sentence_uniformity, 3),
            "action_word_hits": action_hits,
            "concrete_hint_hits": concrete_hits,
            "evidence_hits": action_hits + concrete_hits,
            "first_person_hits": first_person_hits,
        }
