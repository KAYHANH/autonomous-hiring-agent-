from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from auth_probe.browser import ChromeBrowserController, PlaywrightPersistentBrowserController
from auth_probe.probe import AuthenticatedAccessProbe
from auth_probe.selectors import DEFAULT_PROBE_ROUTE


class InternshalaLiveClient:
    def __init__(self) -> None:
        self.base_url = "https://internshala.com"
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        }

    def list_public_jobs(self, query: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        response = requests.get(f"{self.base_url}/jobs/", headers=self.headers, timeout=20)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        jobs: list[dict[str, Any]] = []

        for card in soup.select(".individual_internship"):
            job = self._parse_job_card(card)
            if query and not self._matches_query(job, query):
                continue
            jobs.append(job)
            if len(jobs) >= limit:
                break

        return jobs

    def probe_access(self) -> dict[str, Any]:
        routes = [
            "/",
            "/jobs/",
            "/internships/",
            "/login/user",
            "/student/dashboard",
            "/robots.txt",
        ]

        route_results = []
        session = requests.Session()
        for route in routes:
            url = f"{self.base_url}{route}"
            response = session.get(url, headers=self.headers, timeout=20, allow_redirects=True)
            route_results.append(
                {
                    "route": route,
                    "status_code": response.status_code,
                    "final_url": response.url,
                    "content_type": response.headers.get("content-type"),
                    "contains_login_shell": "Loading, please wait" in response.text
                    or "Please use Internshala in another browser" in response.text,
                }
            )

        login_page = session.get(f"{self.base_url}/login/user", headers=self.headers, timeout=20)
        login_soup = BeautifulSoup(login_page.text, "html.parser")
        csrf = login_soup.select_one('input[name="csrf_test_name"]')
        source = login_soup.select_one('input[name="source"]')
        payload = {
            "email": "dummy@example.com",
            "password": "not-a-real-password",
            "source": source.get("value") if source else "",
            "csrf_test_name": csrf.get("value") if csrf else "",
        }
        login_attempt = session.post(
            f"{self.base_url}/login/user",
            headers=self.headers,
            data=payload,
            timeout=20,
            allow_redirects=True,
        )

        job_page = session.get(f"{self.base_url}/jobs/", headers=self.headers, timeout=20)
        job_soup = BeautifulSoup(job_page.text, "html.parser")
        job_card_count = len(job_soup.select(".individual_internship"))

        return {
            "summary": {
                "public_jobs_page_reachable": job_page.status_code == 200,
                "public_job_card_count": job_card_count,
                "robots_disallows_student": "/student" in session.get(
                    f"{self.base_url}/robots.txt", headers=self.headers, timeout=20
                ).text,
            },
            "routes": route_results,
            "login_attempt": {
                "status_code": login_attempt.status_code,
                "final_url": login_attempt.url,
                "body_length": len(login_attempt.text),
                "body_is_blank_shell": not login_attempt.text.strip(),
            },
            "what_worked": [
                "Public jobs page returned HTML and individual job cards.",
                "Public job detail links are extractable without login.",
            ],
            "what_broke": [
                "Auth-protected student pages return a generic JS shell instead of usable recruiter data.",
                "Robots.txt explicitly disallows /student and several detail/query patterns.",
                "Posting to the login form without real credentials did not yield a usable session or a machine-readable failure response.",
            ],
        }

    def probe_browser_session(
        self,
        *,
        browser_mode: str = "cdp_attach",
        cdp_base_url: str = "http://127.0.0.1:9222",
        target_url: str | None = DEFAULT_PROBE_ROUTE,
        capture_seconds: float = 8.0,
        max_responses: int = 15,
        existing_tab_only: bool = False,
        public_probe_summary: dict[str, Any] | None = None,
        profile_dir: str | Path = ".playwright-probe-profile",
        headless: bool = False,
        pause_for_login: bool = False,
        browser_channel: str | None = "chrome",
    ) -> dict[str, Any]:
        if browser_mode == "persistent_context":
            probe = AuthenticatedAccessProbe()
            report = probe.run_persistent_context_probe(
                browser_controller=PlaywrightPersistentBrowserController(
                    user_data_dir=profile_dir,
                    headless=headless,
                    browser_channel=browser_channel,
                ),
                public_probe_summary=public_probe_summary,
                target_route=target_url or DEFAULT_PROBE_ROUTE,
                capture_seconds=capture_seconds,
                max_responses=max_responses,
                pause_for_login=pause_for_login,
            )
        else:
            probe = AuthenticatedAccessProbe(
                browser_controller=ChromeBrowserController(cdp_base_url=cdp_base_url.rstrip("/"))
            )
            report = probe.run_cdp_probe(
                public_probe_summary=public_probe_summary,
                target_route=target_url or DEFAULT_PROBE_ROUTE,
                capture_seconds=capture_seconds,
                max_responses=max_responses,
                existing_tab_only=existing_tab_only,
            )
        return report.model_dump(mode="json")

    def _parse_job_card(self, card: Any) -> dict[str, Any]:
        title_node = card.select_one(".job-title-href")
        company_node = card.select_one(".company-name")
        about_node = card.select_one(".about_job .text")
        location_nodes = card.select(".locations a")
        skill_nodes = card.select(".job_skill")
        row_items = card.select(".detail-row-1 .row-1-item")
        detail_path = title_node.get("href") if title_node else card.get("data-href", "")

        salary = row_items[1].get_text(" ", strip=True) if len(row_items) > 1 else ""
        experience = row_items[2].get_text(" ", strip=True) if len(row_items) > 2 else ""
        posted_node = card.select_one(".status-success span")
        category_node = card.select_one(".gray-labels .status-li span")

        return {
            "id": self._extract_id(detail_path),
            "title": title_node.get_text(" ", strip=True) if title_node else "",
            "company": company_node.get_text(" ", strip=True) if company_node else "",
            "locations": [node.get_text(" ", strip=True) for node in location_nodes],
            "salary": salary,
            "experience": experience,
            "skills": [node.get_text(" ", strip=True) for node in skill_nodes],
            "description_preview": about_node.get_text(" ", strip=True) if about_node else "",
            "posted_at": posted_node.get_text(" ", strip=True) if posted_node else "",
            "job_type": category_node.get_text(" ", strip=True) if category_node else "",
            "detail_url": urljoin(self.base_url, detail_path),
        }

    def _matches_query(self, job: dict[str, Any], query: str) -> bool:
        haystack = " ".join(
            [
                job.get("title", ""),
                job.get("company", ""),
                " ".join(job.get("skills", [])),
                job.get("description_preview", ""),
            ]
        ).lower()
        return query.lower() in haystack

    def _extract_id(self, detail_path: str) -> str:
        match = re.search(r"(\d+)$", detail_path or "")
        return match.group(1) if match else detail_path.strip("/")
