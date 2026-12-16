"""Refresh the playoff odds on the site in one step, between the weekly runs.

Use it when projections move mid-week (an injury, a retirement, a late scratch):
  1. fetch_projections.py   ESPN's latest projections -> data/espn/projections.csv
  2. model_projections.py   rerun the odds model      -> data/model/
  3. export_site.py         copy the results to the site -> site/src/data/model.json

Step 3 is the one that's easy to forget: without it the site keeps the old odds.
Then commit data/espn/projections.csv, data/model/ and site/src/data/model.json.

Usage:  python pipeline/refresh_odds.py
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = ["fetch_projections.py", "model_projections.py", "export_site.py"]


def main() -> int:
    for step in STEPS:
        print(f"\n== {step}", flush=True)
        result = subprocess.run([sys.executable, str(HERE / step)])
        if result.returncode != 0:
            print(f"\n{step} failed; stopped before the site data was changed further.")
            return result.returncode
    print("\nDone. Commit data/espn/projections.csv, data/model/ and site/src/data/model.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
