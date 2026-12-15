"""Run steps 1 to 6 in order. Takes under a minute and stops if a step fails.

Step 0 (fetch_geo.py) downloads the census boundaries and only needs to run once.

Usage:  python src/run_all.py
"""

import subprocess
import sys
import time
from pathlib import Path

STEPS = ["stats.py", "stop_metrics.py", "geo_analysis.py", "underserved.py", "access_detail.py", "viz.py"]


def main():
    src = Path(__file__).resolve().parent
    for number, script in enumerate(STEPS, start=1):
        print(f"\n=== Step {number} of {len(STEPS)}: {script}", flush=True)
        started = time.time()
        result = subprocess.run([sys.executable, str(src / script)])
        if result.returncode != 0:
            sys.exit(f"Stopped: {script} failed (exit code {result.returncode}).")
        print(f"--- {script} done in {time.time() - started:.0f} s", flush=True)
    print("\nAll steps done. Figures are in figures/.")


if __name__ == "__main__":
    main()
