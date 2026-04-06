from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests
import websocket


TRACKED_RESOURCE_TYPES = {"Document", "XHR", "Fetch"}
PLAYWRIGHT_RESOURCE_TYPES = {"document", "xhr", "fetch"}


@dataclass
class AttachedBrowserPage:
    browser_version: str | None
    selected_target: dict[str, Any]
    target_origin: str
    page: "CDPPageConnection"


@dataclass
class PersistentBrowserPage:
    browser_version: str | None
    selected_target: dict[str, Any]
    target_origin: str
    page: "PlaywrightPageConnection"


class CDPPageConnection:
    def __init__(self, websocket_url: str, timeout_seconds: float = 3.0, max_bodies: int = 15) -> None:
        self.websocket_url = websocket_url
        self.timeout_seconds = timeout_seconds
        self.max_bodies = max_bodies
        self._next_id = 1
        self._responses: dict[int, dict[str, Any]] = {}
        self.ws: websocket.WebSocket | None = None
        self.current_url = ""
        self.tracked_requests: dict[str, dict[str, Any]] = {}
        self.captured_responses: list[dict[str, Any]] = []

    def open(self) -> None:
        self.ws = websocket.create_connection(self.websocket_url, timeout=self.timeout_seconds)

    def close(self) -> None:
        if self.ws is not None:
            self.ws.close()
            self.ws = None

    def call(self, method: str, params: dict[str, Any] | None = None, timeout_seconds: float | None = None) -> dict[str, Any]:
        if self.ws is None:
            raise RuntimeError("CDP websocket is not connected.")

        call_id = self._next_id
        self._next_id += 1
        self.ws.send(json.dumps({"id": call_id, "method": method, "params": params or {}}))

        deadline = time.monotonic() + (timeout_seconds or self.timeout_seconds)
        while time.monotonic() < deadline:
            if call_id in self._responses:
                message = self._responses.pop(call_id)
                if "error" in message:
                    raise RuntimeError(f"{method} failed: {message['error']}")
                return message.get("result", {})
            self._recv_once(max(0.05, deadline - time.monotonic()))

        raise TimeoutError(f"Timed out waiting for CDP response to {method}.")

    def evaluate(self, expression: str, timeout_seconds: float | None = None) -> Any:
        result = self.call(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": False},
            timeout_seconds=timeout_seconds,
        )
        return result.get("result", {}).get("value")

    def pump(self, capture_seconds: float) -> None:
        deadline = time.monotonic() + capture_seconds
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                self._recv_once(min(0.5, remaining))
            except websocket.WebSocketTimeoutException:
                continue

    def _recv_once(self, timeout_seconds: float) -> None:
        if self.ws is None:
            raise RuntimeError("CDP websocket is not connected.")
        self.ws.settimeout(timeout_seconds)
        raw_message = self.ws.recv()
        message = json.loads(raw_message)
        if "id" in message:
            self._responses[int(message["id"])] = message
            return
        self._handle_event(message)

    def _handle_event(self, message: dict[str, Any]) -> None:
        method = message.get("method")
        params = message.get("params", {})

        if method == "Page.frameNavigated":
            frame = params.get("frame", {})
            if frame.get("parentId") is None:
                self.current_url = frame.get("url", self.current_url)
            return

        if method == "Network.responseReceived":
            resource_type = params.get("type")
            response = params.get("response", {})
            url = response.get("url", "")
            if resource_type not in TRACKED_RESOURCE_TYPES or "internshala.com" not in url.lower():
                return
            self.tracked_requests[params["requestId"]] = {
                "request_id": params["requestId"],
                "resource_type": resource_type,
                "url": url,
                "status": response.get("status"),
                "mime_type": response.get("mimeType", ""),
            }
            return

        if method == "Network.loadingFinished":
            request_id = params.get("requestId")
            if not request_id or request_id not in self.tracked_requests:
                return
            if len(self.captured_responses) >= self.max_bodies:
                return

            tracked = self.tracked_requests[request_id]
            try:
                body_result = self.call("Network.getResponseBody", {"requestId": request_id}, timeout_seconds=2.0)
                body_text = body_result.get("body", "")
                if body_result.get("base64Encoded"):
                    body_text = ""
            except Exception as exc:  # pragma: no cover - target timing dependent.
                tracked["body_error"] = str(exc)
                self.captured_responses.append(tracked)
                return

            tracked["body_length"] = len(body_text)
            tracked["body_text"] = body_text
            self.captured_responses.append(tracked)


class ChromeBrowserController:
    def __init__(self, cdp_base_url: str = "http://127.0.0.1:9222", timeout_seconds: float = 3.0) -> None:
        self.cdp_base_url = cdp_base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.session = requests.Session()

    def get_version_info(self) -> dict[str, Any]:
        return self._get_json("/json/version")

    def list_targets(self) -> list[dict[str, Any]]:
        targets = self._get_json("/json/list")
        return targets if isinstance(targets, list) else []

    def attach(
        self,
        *,
        target_url: str | None,
        existing_tab_only: bool = False,
        max_responses: int = 15,
    ) -> AttachedBrowserPage:
        version_info = self.get_version_info()
        targets = self.list_targets()
        selected_target = self._pick_internshala_target(targets)
        target_origin = "existing_tab"

        if not selected_target and target_url and not existing_tab_only:
            selected_target = self._create_target(target_url)
            target_origin = "created_tab"

        if not selected_target:
            raise LookupError("No Internshala browser tab was discoverable via CDP.")

        page = CDPPageConnection(
            selected_target["webSocketDebuggerUrl"],
            timeout_seconds=self.timeout_seconds,
            max_bodies=max_responses,
        )
        page.open()
        return AttachedBrowserPage(
            browser_version=version_info.get("Browser"),
            selected_target=selected_target,
            target_origin=target_origin,
            page=page,
        )

    def _get_json(self, path: str) -> Any:
        response = self.session.get(f"{self.cdp_base_url}{path}", timeout=self.timeout_seconds)
        response.raise_for_status()
        return response.json()

    def _pick_internshala_target(self, targets: list[dict[str, Any]]) -> dict[str, Any] | None:
        for target in targets:
            url = str(target.get("url", "")).lower()
            if target.get("type") == "page" and "internshala.com" in url:
                return target
        return None

    def _create_target(self, url: str) -> dict[str, Any]:
        encoded_url = quote(url, safe=":/?&=%")
        create_url = f"{self.cdp_base_url}/json/new?{encoded_url}"
        response = self.session.put(create_url, timeout=self.timeout_seconds)
        if response.status_code >= 400:
            response = self.session.get(create_url, timeout=self.timeout_seconds)
        response.raise_for_status()
        return response.json()


class PlaywrightPageConnection:
    def __init__(self, page: Any, context: Any, playwright: Any, max_bodies: int = 15) -> None:
        self.page = page
        self.context = context
        self.playwright = playwright
        self.max_bodies = max_bodies
        self.current_url = page.url
        self.captured_responses: list[dict[str, Any]] = []

        def _handle_response(response: Any) -> None:
            if len(self.captured_responses) >= self.max_bodies:
                return

            url = response.url
            resource_type = response.request.resource_type
            if "internshala.com" not in url.lower() or resource_type not in PLAYWRIGHT_RESOURCE_TYPES:
                return

            try:
                body_text = response.text()
            except Exception as exc:  # pragma: no cover - depends on target response type.
                self.captured_responses.append(
                    {
                        "resource_type": resource_type,
                        "url": url,
                        "status": response.status,
                        "mime_type": response.headers.get("content-type", ""),
                        "body_error": str(exc),
                    }
                )
                return

            self.captured_responses.append(
                {
                    "resource_type": resource_type,
                    "url": url,
                    "status": response.status,
                    "mime_type": response.headers.get("content-type", ""),
                    "body_length": len(body_text),
                    "body_text": body_text,
                }
            )

        self.page.on("response", _handle_response)

    def wait_until_settled(self, capture_seconds: float) -> None:
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
        try:
            self.page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        self.page.wait_for_timeout(int(max(0.0, capture_seconds) * 1000))
        self.current_url = self.page.url

    def snapshot(self) -> dict[str, Any]:
        self.current_url = self.page.url
        return {
            "title": self.page.title(),
            "url": self.page.url,
            "bodyText": self.page.locator("body").inner_text() if self.page.locator("body").count() else "",
            "tableRows": self.page.locator("table tr").count(),
            "cards": self.page.locator("[class*='card'], [class*='row'], [class*='list-item']").count(),
        }

    def close(self) -> None:
        try:
            self.context.close()
        finally:
            self.playwright.stop()


class PlaywrightPersistentBrowserController:
    def __init__(
        self,
        user_data_dir: str | Path,
        *,
        headless: bool = False,
        browser_channel: str | None = "chrome",
    ) -> None:
        self.user_data_dir = Path(user_data_dir)
        self.headless = headless
        self.browser_channel = browser_channel

    def launch(
        self,
        *,
        target_url: str | None,
        max_responses: int = 15,
    ) -> PersistentBrowserPage:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:  # pragma: no cover - depends on environment.
            raise RuntimeError(
                "Playwright is not installed. Run 'python -m pip install playwright' and "
                "'python -m playwright install chromium' first."
            ) from exc

        self.user_data_dir.mkdir(parents=True, exist_ok=True)
        playwright = sync_playwright().start()

        launch_kwargs: dict[str, Any] = {
            "user_data_dir": str(self.user_data_dir),
            "headless": self.headless,
            "args": ["--start-maximized"],
        }
        if self.browser_channel:
            launch_kwargs["channel"] = self.browser_channel

        try:
            context = playwright.chromium.launch_persistent_context(**launch_kwargs)
        except Exception:
            if "channel" in launch_kwargs:
                launch_kwargs.pop("channel")
                context = playwright.chromium.launch_persistent_context(**launch_kwargs)
            else:
                playwright.stop()
                raise

        if context.pages:
            page = context.pages[0]
        else:
            page = context.new_page()

        if target_url:
            page.goto(target_url, wait_until="domcontentloaded")

        connection = PlaywrightPageConnection(page=page, context=context, playwright=playwright, max_bodies=max_responses)
        return PersistentBrowserPage(
            browser_version=getattr(context.browser, "version", None),
            selected_target={"title": page.title(), "url": page.url, "type": "page", "id": "persistent-context"},
            target_origin="persistent_context",
            page=connection,
        )
