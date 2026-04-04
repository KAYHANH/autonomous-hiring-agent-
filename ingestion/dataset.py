from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any


class DemoDatasetBuilder:
    def __init__(self, blueprint_path: str | Path) -> None:
        self.blueprint_path = Path(blueprint_path)
        self.blueprints = json.loads(self.blueprint_path.read_text(encoding="utf-8"))

    def generate(self, job: dict[str, Any], count: int, output_dir: str | Path, seed: int = 7) -> list[dict[str, Any]]:
        rng = random.Random(seed)
        output_path = Path(output_dir)
        resume_dir = output_path / "resumes"
        resume_dir.mkdir(parents=True, exist_ok=True)

        records: list[dict[str, Any]] = []
        all_skills = sorted(
            {
                skill
                for cluster_skills in self.blueprints["skill_clusters"].values()
                for skill in cluster_skills
            }
        )

        for index in range(count):
            strength = rng.choices(["strong", "average", "weak"], weights=[0.25, 0.50, 0.25])[0]
            first_name = rng.choice(self.blueprints["first_names"])
            last_name = rng.choice(self.blueprints["last_names"])
            name = f"{first_name} {last_name} {index + 1}"
            email = f"{first_name.lower()}.{last_name.lower()}{index + 1}@example.com"
            phone = f"+91-98{rng.randint(10000000, 99999999)}"
            location = rng.choice(self.blueprints["locations"])
            education = rng.choice(self.blueprints["education"])
            summary_is_ai = rng.random() < 0.30
            summary_pool = (
                self.blueprints["ai_summaries"] if summary_is_ai else self.blueprints["human_summaries"]
            )
            summary = rng.choice(summary_pool)

            skills = self._select_skills(rng, job["skills"], all_skills, strength)
            experience_years = self._experience_for_strength(rng, strength, job.get("min_experience_years", 0))
            experience_highlights = self._build_experience_highlights(
                rng,
                job=job,
                skills=skills,
                experience_years=experience_years,
                strength=strength,
            )
            projects = self._build_projects(rng, skills)
            resume_text = self._build_resume_text(
                name=name,
                email=email,
                phone=phone,
                location=location,
                education=education,
                experience_years=experience_years,
                skills=skills,
                experience_highlights=experience_highlights,
                projects=projects,
                summary=summary,
                job=job,
            )

            candidate_id = f"{job['id']}__cand-{index + 1:04d}"
            resume_path = resume_dir / f"{candidate_id}.pdf"
            self._write_simple_pdf(resume_text, resume_path)

            records.append(
                {
                    "id": candidate_id,
                    "name": name,
                    "email": email,
                    "phone": phone,
                    "location": location,
                    "resume_path": str(resume_path),
                    "resume_text": resume_text,
                    "metadata": {
                        "job_id": job["id"],
                        "target_role": job["title"],
                        "profile_id": f"cand-{index + 1:04d}",
                        "strength": strength,
                        "summary_style": "ai-ish" if summary_is_ai else "human-ish",
                        "seed": seed,
                    },
                }
            )

        return records

    def _select_skills(
        self, rng: random.Random, job_skills: list[str], all_skills: list[str], strength: str
    ) -> list[str]:
        normalized_job_skills = list(dict.fromkeys(job_skills))
        if strength == "strong":
            overlap_count = rng.randint(max(3, len(normalized_job_skills) - 1), len(normalized_job_skills))
            extra_count = rng.randint(2, 4)
        elif strength == "average":
            overlap_count = rng.randint(max(1, len(normalized_job_skills) // 2), max(2, len(normalized_job_skills) - 1))
            extra_count = rng.randint(2, 4)
        else:
            overlap_count = rng.randint(0, max(1, len(normalized_job_skills) // 2))
            extra_count = rng.randint(3, 5)

        chosen = rng.sample(normalized_job_skills, k=min(overlap_count, len(normalized_job_skills)))
        extras_pool = [skill for skill in all_skills if skill not in chosen]
        chosen.extend(rng.sample(extras_pool, k=min(extra_count, len(extras_pool))))
        return sorted(dict.fromkeys(chosen))

    def _experience_for_strength(self, rng: random.Random, strength: str, target_years: int) -> float:
        baseline = max(0, target_years)
        if strength == "strong":
            return round(rng.uniform(max(1, baseline), baseline + 4), 1)
        if strength == "average":
            return round(rng.uniform(max(0, baseline - 0.5), baseline + 2), 1)
        return round(rng.uniform(0, max(1, baseline + 1)), 1)

    def _build_projects(self, rng: random.Random, skills: list[str]) -> list[str]:
        templates = self.blueprints["project_templates"]
        project_count = rng.randint(1, 4)
        projects: list[str] = []
        for _ in range(project_count):
            template = rng.choice(templates)
            skill_a = rng.choice(skills)
            skill_b = rng.choice(skills)
            projects.append(template.format(skill_a=skill_a, skill_b=skill_b))
        return projects

    def _build_experience_highlights(
        self,
        rng: random.Random,
        *,
        job: dict[str, Any],
        skills: list[str],
        experience_years: float,
        strength: str,
    ) -> list[str]:
        primary_skill = skills[0]
        secondary_skill = skills[1] if len(skills) > 1 else job["skills"][0]
        impact = {
            "strong": rng.randint(24, 48),
            "average": rng.randint(12, 28),
            "weak": rng.randint(4, 14),
        }[strength]
        quality = {
            "strong": "owned fixes end to end",
            "average": "shipped working improvements",
            "weak": "contributed to smaller tasks",
        }[strength]
        return [
            (
                f"Used {primary_skill} and {secondary_skill} across {experience_years:.1f} years of internship-style work "
                f"and {quality}."
            ),
            (
                f"Improved recruiter workflow speed by about {impact}% while debugging resume parsing, API, or reporting issues."
            ),
        ]

    def _build_resume_text(
        self,
        *,
        name: str,
        email: str,
        phone: str,
        location: str,
        education: str,
        experience_years: float,
        skills: list[str],
        experience_highlights: list[str],
        projects: list[str],
        summary: str,
        job: dict[str, Any],
    ) -> str:
        lines = [
            name,
            f"Target Role: {job['title']}",
            f"Email: {email}",
            f"Phone: {phone}",
            f"Location: {location}",
            f"Experience: {experience_years} years",
            f"Education: {education}",
            f"Skills: {', '.join(skills)}",
            "Experience Highlights:",
        ]
        lines.extend(f"- {highlight}" for highlight in experience_highlights)
        lines.extend(
            [
            "Projects:",
            ]
        )
        lines.extend(f"- {project}" for project in projects)
        lines.extend(["Summary:", summary])
        return "\n".join(lines)

    def _write_simple_pdf(self, text: str, path: Path) -> None:
        lines = [line.rstrip() for line in text.splitlines()]
        content_lines = ["BT", "/F1 11 Tf", "50 770 Td", "14 TL"]
        first_line = True

        for line in lines:
            safe_line = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            if first_line:
                content_lines.append(f"({safe_line}) Tj")
                first_line = False
            else:
                content_lines.append("T*")
                content_lines.append(f"({safe_line}) Tj")

        content_lines.append("ET")
        stream = "\n".join(content_lines).encode("latin-1", errors="replace")

        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream",
        ]

        pdf = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for object_index, payload in enumerate(objects, start=1):
            offsets.append(len(pdf))
            pdf.extend(f"{object_index} 0 obj\n".encode("latin-1"))
            pdf.extend(payload)
            pdf.extend(b"\nendobj\n")

        xref_start = len(pdf)
        pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
        pdf.extend(b"0000000000 65535 f \n")
        for offset in offsets[1:]:
            pdf.extend(f"{offset:010d} 00000 n \n".encode("latin-1"))

        pdf.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref_start}\n%%EOF"
            ).encode("latin-1")
        )
        path.write_bytes(pdf)
