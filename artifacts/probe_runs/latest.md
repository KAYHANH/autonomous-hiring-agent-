# Authenticated Probe Summary

- Run ID: `281f10ae-11be-4877-8f5c-2d0b20563281`
- Timestamp: `2026-04-06T17:15:48Z`
- Browser mode: `cdp_attach`
- Session mode: `automated_attached_context`
- Source of authentication: user-controlled browser session
- Redaction applied: `true`

## Attachment

- Attached: `false`
- CDP base URL: `http://127.0.0.1:9222`
- Failure stage: `discover_cdp`
- Error: `HTTPConnectionPool(host='127.0.0.1', port=[redacted-id]): Max retries exceeded with url: /json/version (Caused by NewConnectionError('<urllib3.connection.HTTPConnection object at 0x0000027F1953D550>: Failed to establish `

## Route Observations

- No route-level observation was captured.

## Limitations

- The authenticated browser session could not be attached, so only route-level availability was tested.
- No applicant-level DOM or network state could be validated in this run.

## Notes

- Launch Chrome or Edge with --remote-debugging-port=9222 on a profile you control, then rerun the probe.
