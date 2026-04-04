from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ingestion.internshala_live import InternshalaLiveClient  # noqa: E402


def main() -> None:
    client = InternshalaLiveClient()
    payload = {
        "probe": client.probe_access(),
        "sample_public_jobs": client.list_public_jobs(limit=5),
        "sample_sales_jobs": client.list_public_jobs(query="sales", limit=5),
    }
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
