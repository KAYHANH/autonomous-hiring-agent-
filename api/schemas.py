from __future__ import annotations

from pydantic import BaseModel, Field


class SeedRequest(BaseModel):
    job_id: str = "python-backend-intern"
    candidate_count: int = Field(default=1000, ge=1, le=5000)
    seed: int = 7


class RankRequest(BaseModel):
    limit: int = Field(default=20, ge=1, le=200)


class InterviewStartRequest(BaseModel):
    job_id: str
    candidate_id: str


class InterviewAnswerRequest(BaseModel):
    answer: str


class DetectionRequest(BaseModel):
    text: str


class LearningOutcome(BaseModel):
    job_id: str
    candidate_id: str
    outcome: str


class LearningRequest(BaseModel):
    outcomes: list[LearningOutcome]

