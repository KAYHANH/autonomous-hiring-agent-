from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pdfplumber


KNOWN_SKILLS = {
    "python",
    "fastapi",
    "django",
    "sql",
    "git",
    "rest apis",
    "docker",
    "sqlite",
    "postgresql",
    "pandas",
    "numpy",
    "excel",
    "visualization",
    "statistics",
    "javascript",
    "react",
    "html",
    "css",
    "typescript",
    "linux",
    "ci/cd",
    "aws",
    "monitoring",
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
        projects = self._extract_projects(lines)
        return {
            "name": lines[0] if lines else "Unknown Candidate",
            "email": self._extract_first_match(r"[\w\.-]+@[\w\.-]+\.\w+", text),
            "phone": self._extract_first_match(r"(\+?\d[\d\-\s]{9,}\d)", text),
            "location": self._extract_labeled_value(lines, "Location"),
            "experience_years": self._extract_experience(text),
            "education": self._extract_labeled_value(lines, "Education"),
            "skills": self._extract_skills(lowered),
            "projects": projects,
            "project_count": len(projects),
            "summary": self._extract_summary(lines),
            "resume_path": resume_path,
            "text": text,
        }

    def _extract_projects(self, lines: list[str]) -> list[str]:
        projects: list[str] = []
        in_projects = False
        for line in lines:
            if line.lower() == "projects:":
                in_projects = True
                continue
            if in_projects and line.lower() == "summary:":
                break
            if in_projects and line.startswith("-"):
                projects.append(line[1:].strip())
        return projects

    def _extract_summary(self, lines: list[str]) -> str:
        summary_lines: list[str] = []
        in_summary = False
        for line in lines:
            if line.lower() == "summary:":
                in_summary = True
                continue
            if in_summary:
                summary_lines.append(line)
        return " ".join(summary_lines).strip()

    def _extract_labeled_value(self, lines: list[str], label: str) -> str:
        prefix = f"{label.lower()}:"
        for line in lines:
            if line.lower().startswith(prefix):
                return line.split(":", 1)[1].strip()
        return ""

    def _extract_experience(self, text: str) -> float:
        match = re.search(r"(\d+(?:\.\d+)?)\s+years", text, flags=re.IGNORECASE)
        return float(match.group(1)) if match else 0.0

    def _extract_skills(self, lowered_text: str) -> list[str]:
        found = []
        for skill in sorted(KNOWN_SKILLS, key=len, reverse=True):
            if skill in lowered_text:
                found.append(skill.title() if skill != "ci/cd" else "CI/CD")
        return sorted(dict.fromkeys(found))

    def _extract_first_match(self, pattern: str, text: str) -> str:
        match = re.search(pattern, text)
        if not match:
            return ""
        return match.group(1) if match.groups() else match.group(0)

