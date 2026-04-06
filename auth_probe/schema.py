from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class VisibleFieldsPresent(BaseModel):
    name: bool = False
    email: bool = False
    phone: bool = False
    cover_letter: bool = False
    resume_text: bool = False
    candidate_id: bool = False


class NetworkRequestSummary(BaseModel):
    url: str
    resource_type: str
    status: int | None = None
    category: str


class NetworkCaptureSummary(BaseModel):
    captured_response_count: int = 0
    classification_counts: dict[str, int] = Field(default_factory=dict)
    matched_requests: list[NetworkRequestSummary] = Field(default_factory=list)


class BrowserAttachmentEvidence(BaseModel):
    attached: bool
    cdp_base_url: str | None = None
    browser_version: str | None = None
    target_origin: str | None = None
    selected_target_title: str | None = None
    selected_target_url: str | None = None
    failure_stage: str | None = None
    error: str | None = None


class RouteObservation(BaseModel):
    target_route: str
    navigation_result: str
    page_title: str | None = None
    url_after_navigation: str | None = None
    visible_sections: list[str] = Field(default_factory=list)
    visible_entity_types: list[str] = Field(default_factory=list)
    visible_fields_present: VisibleFieldsPresent = Field(default_factory=VisibleFieldsPresent)
    counts_only_observations: list[str] = Field(default_factory=list)
    redaction_applied: bool = True
    screenshots_taken: bool = False
    limitations_observed: list[str] = Field(default_factory=list)
    confidence_level: Literal["low", "medium", "high"] = "medium"
    notes: list[str] = Field(default_factory=list)
    network_summary: NetworkCaptureSummary = Field(default_factory=NetworkCaptureSummary)


class ProbeRunReport(BaseModel):
    run_id: str
    timestamp: str
    environment: dict[str, Any]
    browser_mode: Literal["manual_assisted", "persistent_context", "cdp_attach"]
    session_mode: Literal["manual_assisted", "automated_attached_context"]
    source_of_authentication: str
    redaction_applied: bool = True
    screenshots_taken: bool = False
    target_routes: list[str] = Field(default_factory=list)
    public_probe_summary: dict[str, Any] | None = None
    attachment: BrowserAttachmentEvidence
    route_observations: list[RouteObservation] = Field(default_factory=list)
    limitations_observed: list[str] = Field(default_factory=list)
    confidence_level: Literal["low", "medium", "high"] = "medium"
    notes: list[str] = Field(default_factory=list)


def probe_run_json_schema() -> dict[str, Any]:
    return ProbeRunReport.model_json_schema()
