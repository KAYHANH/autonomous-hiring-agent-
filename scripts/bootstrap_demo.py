from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api.main import bootstrap_demo_data  # noqa: E402


def main() -> None:
    result = bootstrap_demo_data(job_id="python-backend-intern", candidate_count=1000, seed=7)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

