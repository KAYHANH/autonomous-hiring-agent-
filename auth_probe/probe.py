from __future__ import annotations

from typing import Any

from auth_probe.browser import ChromeBrowserController, PlaywrightPersistentBrowserController
from auth_probe.evidence import build_environment_snapshot, new_run_id, summarize_network_capture, utc_now
from auth_probe.redaction import redact_text, redact_url
from auth_probe.schema import BrowserAttachmentEvidence, ProbeRunReport, RouteObservation, VisibleFieldsPresent
from auth_probe.selectors import AUTH_SHELL_MARKERS, DEFAULT_PROBE_ROUTE, ENTITY_HINTS, FIELD_PATTERNS, SECTION_HINTS


class AuthenticatedAccessProbe:
    def __init__(self, browser_controller: ChromeBrowserController | None = None) -> None:
        self.browser_controller = browser_controller or ChromeBrowserController()

    def run_cdp_probe(
        self,
        *,
        public_probe_summary: dict[str, Any] | None = None,
        target_route: str = DEFAULT_PROBE_ROUTE,
        capture_seconds: float = 8.0,
        max_responses: int = 15,
        existing_tab_only: bool = False,
        source_of_authentication: str = "user-controlled browser session",
    ) -> ProbeRunReport:
        try:
            attached_page = self.browser_controller.attach(
                target_url=target_route,
                existing_tab_only=existing_tab_only,
                max_responses=max_responses,
            )
        except Exception as exc:
            failure_stage = "discover_cdp"
            if isinstance(exc, LookupError):
                failure_stage = "select_target"
            elif "json/new" in str(exc):
                failure_stage = "create_target"
            return self._unattached_report(
                browser_mode="cdp_attach",
                target_route=target_route,
                source_of_authentication=source_of_authentication,
                public_probe_summary=public_probe_summary,
                cdp_base_url=self.browser_controller.cdp_base_url,
                failure_stage=failure_stage,
                error=str(exc),
                notes=[
                    "Launch Chrome or Edge with --remote-debugging-port=9222 on a profile you control, then rerun the probe.",
                ],
            )

        page = attached_page.page
        attachment = BrowserAttachmentEvidence(
            attached=True,
            cdp_base_url=self.browser_controller.cdp_base_url,
            browser_version=attached_page.browser_version,
            target_origin=attached_page.target_origin,
            selected_target_title=redact_text(attached_page.selected_target.get("title", ""), max_chars=120),
            selected_target_url=redact_url(attached_page.selected_target.get("url", "")),
        )

        try:
            page.call("Page.enable")
            page.call("Runtime.enable")
            page.call("Network.enable")

            if attached_page.target_origin == "created_tab":
                page.call("Page.navigate", {"url": target_route}, timeout_seconds=4.0)

            page.pump(capture_seconds)
            route_observation = self._observe_route(page, target_route)
        except Exception as exc:
            attachment.attached = False
            attachment.failure_stage = "capture"
            attachment.error = redact_text(str(exc), max_chars=240)
            route_observation = RouteObservation(
                target_route=target_route,
                navigation_result="capture_failed",
                redaction_applied=True,
                screenshots_taken=False,
                limitations_observed=["CDP attach succeeded but page-state capture failed before evidence was assembled."],
                confidence_level="medium",
                notes=["Inspect the browser session manually to confirm whether the route rendered anything useful."],
            )
        finally:
            page.close()

        confidence_level = route_observation.confidence_level
        limitations = list(route_observation.limitations_observed)
        if not route_observation.network_summary.classification_counts.get("candidate_data"):
            limitations.append("This run did not confirm employer-side applicant PII in the inspected browser surface.")

        notes = [
            "The authenticated probe records visibility evidence and redacted network summaries only.",
            "Raw HTML, cookies, tokens, applicant names, emails, phone numbers, cover letters, and resume text are intentionally not persisted.",
        ]

        return ProbeRunReport(
            run_id=new_run_id(),
            timestamp=utc_now(),
            environment=build_environment_snapshot(),
            browser_mode="cdp_attach",
            session_mode="automated_attached_context",
            source_of_authentication=source_of_authentication,
            target_routes=[target_route],
            public_probe_summary=public_probe_summary,
            attachment=attachment,
            route_observations=[route_observation],
            limitations_observed=limitations,
            confidence_level=confidence_level,
            notes=notes,
        )

    def run_persistent_context_probe(
        self,
        *,
        browser_controller: PlaywrightPersistentBrowserController,
        public_probe_summary: dict[str, Any] | None = None,
        target_route: str = DEFAULT_PROBE_ROUTE,
        capture_seconds: float = 8.0,
        max_responses: int = 15,
        source_of_authentication: str = "user-controlled browser session",
        pause_for_login: bool = False,
    ) -> ProbeRunReport:
        try:
            persistent_page = browser_controller.launch(target_url=target_route, max_responses=max_responses)
        except Exception as exc:
            return self._unattached_report(
                browser_mode="persistent_context",
                target_route=target_route,
                source_of_authentication=source_of_authentication,
                public_probe_summary=public_probe_summary,
                cdp_base_url=None,
                failure_stage="launch_persistent_context",
                error=str(exc),
                notes=[
                    "Install Playwright and its browser bundle if this machine has not been prepared yet.",
                ],
            )

        page = persistent_page.page
        attachment = BrowserAttachmentEvidence(
            attached=True,
            cdp_base_url=None,
            browser_version=persistent_page.browser_version,
            target_origin=persistent_page.target_origin,
            selected_target_title=redact_text(persistent_page.selected_target.get("title", ""), max_chars=120),
            selected_target_url=redact_url(persistent_page.selected_target.get("url", "")),
        )

        try:
            if pause_for_login:
                print(
                    "\nPersistent probe browser is open.\n"
                    "1. Log into the Internshala employer account in that browser window.\n"
                    "2. Navigate to the exact employer applications or candidate-detail route.\n"
                    "3. Press Enter here to continue capture.\n"
                )
                input()
            page.wait_until_settled(capture_seconds)
            route_observation = self._observe_route(page, target_route, use_page_snapshot=True)
        except Exception as exc:
            attachment.attached = False
            attachment.failure_stage = "capture"
            attachment.error = redact_text(str(exc), max_chars=240)
            route_observation = RouteObservation(
                target_route=target_route,
                navigation_result="capture_failed",
                redaction_applied=True,
                screenshots_taken=False,
                limitations_observed=["Persistent browser launched but page-state capture failed before evidence was assembled."],
                confidence_level="medium",
                notes=["Inspect the browser session manually to confirm whether the route rendered anything useful."],
            )
        finally:
            page.close()

        confidence_level = route_observation.confidence_level
        limitations = list(route_observation.limitations_observed)
        if not route_observation.network_summary.classification_counts.get("candidate_data"):
            limitations.append("This run did not confirm employer-side applicant PII in the inspected browser surface.")

        notes = [
            "The authenticated probe records visibility evidence and redacted network summaries only.",
            "Use the dedicated persistent browser profile for repeatable reruns of the same employer routes.",
        ]

        return ProbeRunReport(
            run_id=new_run_id(),
            timestamp=utc_now(),
            environment=build_environment_snapshot(),
            browser_mode="persistent_context",
            session_mode="automated_attached_context",
            source_of_authentication=source_of_authentication,
            target_routes=[target_route],
            public_probe_summary=public_probe_summary,
            attachment=attachment,
            route_observations=[route_observation],
            limitations_observed=limitations,
            confidence_level=confidence_level,
            notes=notes,
        )

    def _observe_route(self, page: Any, target_route: str, use_page_snapshot: bool = False) -> RouteObservation:
        if use_page_snapshot:
            snapshot = page.snapshot() or {}
        else:
            snapshot = page.evaluate(
                """
                (() => {
                  const body = document.body ? document.body.innerText : "";
                  return {
                    title: document.title || "",
                    url: location.href || "",
                    bodyText: body,
                    tableRows: document.querySelectorAll("table tr").length,
                    cards: document.querySelectorAll("[class*='card'], [class*='row'], [class*='list-item']").length
                  };
                })()
                """,
                timeout_seconds=2.0,
            ) or {}

        body_text = snapshot.get("bodyText", "") or ""
        lowered = body_text.lower()
        url_after_navigation = snapshot.get("url", "")
        page_title = snapshot.get("title", "")

        if self._is_public_listing_surface(url_after_navigation, page_title, lowered):
            network_summary = summarize_network_capture(page.captured_responses)
            return RouteObservation(
                target_route=target_route,
                navigation_result="public_listing",
                page_title=redact_text(page_title, max_chars=120),
                url_after_navigation=redact_url(url_after_navigation),
                visible_sections=["public_job_listing"],
                visible_entity_types=["job_cards"],
                visible_fields_present=VisibleFieldsPresent(),
                redaction_applied=True,
                screenshots_taken=False,
                limitations_observed=[
                    "This route is a public jobs listing surface, not a confirmed employer applicant surface."
                ],
                confidence_level="high",
                notes=[
                    f"Captured {network_summary.captured_response_count} Internshala network responses during the probe window.",
                    "Route heuristics classified this page as public listing content before applicant-field inference.",
                ],
                network_summary=network_summary,
            )

        visible_sections = [name for name, hints in SECTION_HINTS.items() if any(hint in lowered for hint in hints)]

        visible_entity_types: list[str] = []
        if any(hint in lowered for hint in ENTITY_HINTS["candidate_cards"]):
            visible_entity_types.append("candidate_cards")
        if any(hint in lowered for hint in ENTITY_HINTS["detail_panels"]):
            visible_entity_types.append("detail_panels")
        if any(hint in lowered for hint in ENTITY_HINTS["counts_only"]):
            visible_entity_types.append("counts_only")

        visible_fields = VisibleFieldsPresent(
            **{name: bool(pattern.search(body_text)) for name, pattern in FIELD_PATTERNS.items()}
        )

        navigation_result = self._navigation_result(
            url_after_navigation,
            page_title,
            lowered,
            visible_fields,
            visible_entity_types,
        )

        counts_only_observations: list[str] = []
        if "counts_only" in visible_entity_types and not any(visible_fields.model_dump().values()):
            counts_only_observations.append(
                "Summary/count language was visible without clear applicant field rendering."
            )
        if snapshot.get("tableRows", 0) and not any(visible_fields.model_dump().values()):
            counts_only_observations.append(
                "Tabular structure appeared, but the probe did not confirm applicant-level fields."
            )

        limitations = []
        if navigation_result in {"dashboard_shell", "redirect_to_login"}:
            limitations.append("The route did not render a confirmed applicant detail view in the controlled session.")
        if not any(visible_fields.model_dump().values()):
            limitations.append("No sensitive applicant fields were recorded by the probe.")

        network_summary = summarize_network_capture(page.captured_responses)
        if network_summary.classification_counts.get("auth_shell"):
            limitations.append("Observed network traffic included an auth shell rather than a usable employer-side data surface.")

        confidence = "high" if navigation_result in {"dashboard_shell", "redirect_to_login", "counts_only"} else "medium"

        notes = [
            f"Captured {network_summary.captured_response_count} Internshala network responses during the probe window.",
        ]
        if snapshot.get("tableRows", 0):
            notes.append(f"Observed {snapshot['tableRows']} table rows in the rendered DOM snapshot.")
        if snapshot.get("cards", 0):
            notes.append(f"Observed {snapshot['cards']} card/row-like DOM nodes in the rendered snapshot.")

        return RouteObservation(
            target_route=target_route,
            navigation_result=navigation_result,
            page_title=redact_text(snapshot.get("title", ""), max_chars=120),
            url_after_navigation=redact_url(snapshot.get("url", "")),
            visible_sections=visible_sections,
            visible_entity_types=visible_entity_types,
            visible_fields_present=visible_fields,
            counts_only_observations=counts_only_observations,
            redaction_applied=True,
            screenshots_taken=False,
            limitations_observed=limitations,
            confidence_level=confidence,
            notes=notes,
            network_summary=network_summary,
        )

    def _is_public_listing_surface(self, url_after_navigation: str, page_title: str, lowered_body: str) -> bool:
        lowered_url = url_after_navigation.lower()
        lowered_title = page_title.lower()
        public_title = "job vacancies" in lowered_title or "search jobs" in lowered_title
        public_body = "search jobs" in lowered_body and "recommended jobs" in lowered_body
        return "/jobs/" in lowered_url and (public_title or public_body)

    def _navigation_result(
        self,
        url_after_navigation: str,
        page_title: str,
        lowered_body: str,
        visible_fields: VisibleFieldsPresent,
        visible_entity_types: list[str],
    ) -> str:
        lowered_url = url_after_navigation.lower()
        lowered_title = page_title.lower()

        if any(marker.lower() in lowered_body for marker in AUTH_SHELL_MARKERS):
            return "dashboard_shell"
        if "login" in lowered_url or "login" in lowered_title:
            return "redirect_to_login"
        if any(visible_fields.model_dump().values()):
            return "detail_render"
        if "counts_only" in visible_entity_types:
            return "counts_only"
        if "candidate_cards" in visible_entity_types:
            return "partial_render"
        return "partial_render" if lowered_body.strip() else "empty_render"

    def _unattached_report(
        self,
        *,
        browser_mode: str,
        target_route: str,
        source_of_authentication: str,
        public_probe_summary: dict[str, Any] | None,
        cdp_base_url: str | None,
        failure_stage: str,
        error: str,
        notes: list[str],
    ) -> ProbeRunReport:
        attachment = BrowserAttachmentEvidence(
            attached=False,
            cdp_base_url=cdp_base_url,
            failure_stage=failure_stage,
            error=redact_text(error, max_chars=240),
        )
        limitations = [
            "The authenticated browser session could not be attached, so only route-level availability was tested.",
            "No applicant-level DOM or network state could be validated in this run.",
        ]
        return ProbeRunReport(
            run_id=new_run_id(),
            timestamp=utc_now(),
            environment=build_environment_snapshot(),
            browser_mode=browser_mode,
            session_mode="automated_attached_context",
            source_of_authentication=source_of_authentication,
            target_routes=[target_route],
            public_probe_summary=public_probe_summary,
            attachment=attachment,
            limitations_observed=limitations,
            confidence_level="high",
            notes=notes,
        )
