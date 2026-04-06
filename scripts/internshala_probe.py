from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ingestion.internshala_live import InternshalaLiveClient  # noqa: E402
from auth_probe.evidence import write_probe_run  # noqa: E402
from auth_probe.schema import ProbeRunReport  # noqa: E402
from auth_probe.selectors import DEFAULT_PROBE_ROUTE  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Probe Internshala public access plus optional browser-session access.")
    parser.add_argument(
        "--browser-mode",
        choices=["cdp_attach", "persistent_context"],
        default="cdp_attach",
        help="Authenticated probe mode. Use persistent_context to launch a dedicated Playwright browser profile.",
    )
    parser.add_argument("--cdp-url", default="http://127.0.0.1:9222", help="Base URL of a Chrome/Edge CDP endpoint.")
    parser.add_argument(
        "--target-url",
        default=DEFAULT_PROBE_ROUTE,
        help="Target URL to open in the attached browser session.",
    )
    parser.add_argument(
        "--profile-dir",
        default=".playwright-probe-profile",
        help="Persistent browser profile directory when using --browser-mode persistent_context.",
    )
    parser.add_argument(
        "--browser-channel",
        default="chrome",
        help="Playwright browser channel for persistent_context mode. Use chrome, msedge, or blank for bundled chromium.",
    )
    parser.add_argument(
        "--pause-for-login",
        action="store_true",
        help="When using persistent_context mode, pause after launching the browser so you can log in manually.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run the persistent_context browser headless. Usually leave this off for manual login.",
    )
    parser.add_argument("--capture-seconds", type=float, default=8.0, help="How long to listen for network traffic.")
    parser.add_argument("--max-responses", type=int, default=15, help="Maximum response bodies to summarize.")
    parser.add_argument(
        "--existing-tab-only",
        action="store_true",
        help="Do not create a new tab. Only attach if a logged-in Internshala tab already exists.",
    )
    parser.add_argument("--skip-browser-session", action="store_true", help="Skip the CDP/browser-session probe.")
    parser.add_argument("--out", help="Optional JSON output path.")
    parser.add_argument("--summary-out", help="Optional markdown summary path for the authenticated probe report.")
    args = parser.parse_args()

    client = InternshalaLiveClient()
    payload = {
        "probe": client.probe_access(),
        "sample_public_jobs": client.list_public_jobs(limit=5),
        "sample_sales_jobs": client.list_public_jobs(query="sales", limit=5),
    }

    if not args.skip_browser_session:
        payload["browser_session_probe"] = client.probe_browser_session(
            browser_mode=args.browser_mode,
            cdp_base_url=args.cdp_url,
            target_url=args.target_url,
            capture_seconds=args.capture_seconds,
            max_responses=args.max_responses,
            existing_tab_only=args.existing_tab_only,
            public_probe_summary=payload["probe"]["summary"],
            profile_dir=args.profile_dir,
            headless=args.headless,
            pause_for_login=args.pause_for_login,
            browser_channel=args.browser_channel or None,
        )

    rendered = json.dumps(payload, indent=2)
    if args.out:
        if "browser_session_probe" in payload:
            report = ProbeRunReport.model_validate(payload["browser_session_probe"])
            summary_out = args.summary_out or str(Path(args.out).with_suffix(".md"))
            write_probe_run(report, args.out, summary_out)
        else:
            output_path = Path(args.out)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
