from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import pdfplumber


SKILL_ALIASES = {
    "python": "Python",
    "fastapi": "FastAPI",
    "django": "Django",
    "sql": "SQL",
    "git": "Git",
    "rest apis": "REST APIs",
    "rest api": "REST APIs",
    "docker": "Docker",
    "sqlite": "SQLite",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "excel": "Excel",
    "visualization": "Visualization",
    "statistics": "Statistics",
    "javascript": "JavaScript",
    "react": "React",
    "html": "HTML",
    "css": "CSS",
    "typescript": "TypeScript",
    "linux": "Linux",
    "ci/cd": "CI/CD",
    "aws": "AWS",
    "monitoring": "Monitoring",
}

SECTION_HEADERS = {
    "summary": {"summary"},
    "projects": {"projects", "project experience"},
    "experience_highlights": {"experience highlights", "experience", "work experience"},
    "skills_section": {"skills", "technical skills"},
    "education_section": {"education"},
}

ACTION_WORDS = {
    "built",
    "created",
    "designed",
    "debugged",
    "deployed",
    "fixed",
    "implemented",
    "improved",
    "measured",
    "owned",
    "optimized",
    "reduced",
    "shipped",
    "tracked",
}


class ResumeParser:
    def parse_pdf(self, pdf_path: str | Path) -> dict[str, Any]:
        path = Path(pdf_path)
        with pdfplumber.open(path) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
        text = "\n".join(page for page in pages if page.strip())
        return self.parse_text(text=text, resume_path=str(path))

    def parse_text(self, text: str, resume_path: str = "") -> dict[str, Any]:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        lowered = text.lower()
        sections = self._split_sections(lines)

        summary = self._extract_summary(lines, sections)
        projects = self._extract_bullets(sections.get("projects", []))
        experience_highlights = self._extract_bullets(sections.get("experience_highlights", []))
        skills = self._extract_skills(lines, lowered, sections)
        education = self._extract_labeled_value(lines, "Education") or " ".join(sections.get("education_section", []))

        evidence_lines = [line for line in [summary, *experience_highlights, *projects] if line]
        quantified_evidence = sum(1 for line in evidence_lines if re.search(r"\d", line))
        action_word_hits = self._count_action_words(" ".join(evidence_lines))
        summary_sentences = len([sentence for sentence in re.split(r"[.!?\n]+", summary) if sentence.strip()])

        return {
            "name": self._extract_name(lines),
            "target_role": self._extract_labeled_value(lines, "Target Role"),
            "email": self._extract_first_match(r"[\w\.-]+@[\w\.-]+\.\w+", text),
            "phone": self._extract_first_match(r"(\+?\d[\d\-\s]{9,}\d)", text),
            "location": self._extract_labeled_value(lines, "Location"),
            "experience_years": self._extract_experience(text),
            "education": education,
            "skills": skills,
            "projects": projects,
            "project_count": len(projects),
            "experience_highlights": experience_highlights,
            "work_highlights_count": len(experience_highlights),
            "summary": summary,
            "summary_sentences": summary_sentences,
            "action_word_hits": action_word_hits,
            "quantified_evidence": quantified_evidence,
            "evidence_examples": evidence_lines[:4],
            "resume_path": resume_path,
            "text": text,
        }

    def _extract_name(self, lines: list[str]) -> str:
        for line in lines:
            if ":" not in line:
                return line
        return "Unknown Candidate"

    def _split_sections(self, lines: list[str]) -> dict[str, list[str]]:
        sections: dict[str, list[str]] = defaultdict(list)
        current_section: str | None = None

        for line in lines:
            header = self._normalize_section_header(line)
            if header:
                current_section = header
                continue

            if current_section:
                sections[current_section].append(line)

        return dict(sections)

    def _normalize_section_header(self, line: str) -> str | None:
        candidate = line.strip().rstrip(":").lower()
        if ":" in line and not line.endswith(":"):
            return None
        for section_name, aliases in SECTION_HEADERS.items():
            if candidate in aliases:
                return section_name
        return None

    def _extract_bullets(self, lines: list[str]) -> list[str]:
        bullets: list[str] = []
        for line in lines:
            cleaned = line[1:].strip() if line.startswith("-") else line.strip()
            if cleaned:
                bullets.append(cleaned)
        return bullets

    def _extract_summary(self, lines: list[str], sections: dict[str, list[str]]) -> str:
        summary_lines = sections.get("summary", [])
        if summary_lines:
            return " ".join(summary_lines).strip()

        summary = self._extract_labeled_value(lines, "Summary")
        if summary:
            return summary

        for line in lines[1:]:
            if ":" not in line and len(line.split()) > 10:
                return line.strip()
        return ""

    def _extract_labeled_value(self, lines: list[str], label: str) -> str:
        prefix = f"{label.lower()}:"
        for line in lines:
            if line.lower().startswith(prefix):
                return line.split(":", 1)[1].strip()
        return ""

    def _extract_experience(self, text: str) -> float:
        match = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*years", text, flags=re.IGNORECASE)
        return float(match.group(1)) if match else 0.0

    def _extract_skills(
        self,
        lines: list[str],
        lowered_text: str,
        sections: dict[str, list[str]],
    ) -> list[str]:
        inline_skills = self._extract_inline_skills(lines)
        section_text = " ".join(sections.get("skills_section", []))
        combined_text = f"{lowered_text} {section_text.lower()}"
        normalized = {self._normalize_skill(skill) for skill in inline_skills if self._normalize_skill(skill)}

        for alias, canonical in sorted(SKILL_ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
            pattern = rf"(?<![a-z]){re.escape(alias)}(?![a-z])"
            if re.search(pattern, combined_text):
                normalized.add(canonical)

        return sorted(normalized)

    def _extract_inline_skills(self, lines: list[str]) -> list[str]:
        inline_value = self._extract_labeled_value(lines, "Skills")
        if not inline_value:
            return []
        return [item.strip() for item in inline_value.split(",") if item.strip()]

    def _normalize_skill(self, value: str) -> str:
        key = value.strip().lower()
        return SKILL_ALIASES.get(key, value.strip())

    def _count_action_words(self, text: str) -> int:
        words = [word.strip(".,:;!?()[]{}\"'").lower() for word in text.split()]
        return sum(1 for word in words if word in ACTION_WORDS)

    def _extract_first_match(self, pattern: str, text: str) -> str:
        match = re.search(pattern, text)
        if not match:
            return ""
        return match.group(1) if match.groups() else match.group(0)
