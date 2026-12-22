"""Run the available Phase 2–7 pipeline sequentially from existing cleaned articles/events."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from vn_news_trends.config import get_paths

STEPS = [
    "02_build_mask_and_filter.py", "03_build_branch_a_terms.py", "03_eval_branch_b.py",
    "04_build_timeseries_panels.py", "05_detect_unsupervised_trends.py",
    "06_cluster_trend_lifecycles.py", "07_run_unsupervised_evaluation.py",
]


def main() -> None:
    paths = get_paths()
    required = ["articles_clean", "coverage_daily", "article_events", "events",
                "phase3_sample", "phase3_gold_labels", "phase3_annotation_validation"]
    missing = [str(paths[k]) for k in required if not paths[k].is_file()]
    if missing:
        raise FileNotFoundError("Missing required inputs:\n" + "\n".join(missing))
    report = {"status": "running", "scope": "Existing clean articles and event assignments -> Phase 7", "steps": []}
    output = paths["interim_dir"] / "pipeline_run.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "MPLBACKEND": "Agg", "PYTHONUNBUFFERED": "1"}
    for script in STEPS:
        start = time.monotonic()
        print(f"\nRunning {script}", flush=True)
        result = subprocess.run([sys.executable, "-u", str(ROOT / "scripts" / script)], cwd=ROOT, env=env)
        report["steps"].append({"script": script, "exit_code": result.returncode,
                                 "seconds": round(time.monotonic() - start, 2)})
        if result.returncode:
            report["status"] = "failed"
            output.write_text(json.dumps(report, indent=2), encoding="utf-8")
            raise SystemExit(result.returncode)
    report["status"] = "complete"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\nPipeline completed; human trend labels are still required for Precision@K.")


if __name__ == "__main__":
    main()
