"""Reproducible synthetic-only test entrypoint with isolated output paths."""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    command = [sys.executable, "-m", "pytest", "--basetemp", str(folder / "temporary"), "--junitxml", str(folder / "tests.xml"), "-q"]
    with (folder / "run.log").open("w", encoding="utf-8") as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
    (folder / "summary.md").write_text("# Synthetic test results\n\n" + ("PASS" if result.returncode == 0 else "FAIL") + ": see tests.xml and run.log. No institutional import claim is made.\n", encoding="utf-8")
    manifest = {"schema_version": "1.0", "run_id": folder.name, "status": "success" if result.returncode == 0 else "failed", "started_at": started, "completed_at": datetime.now(timezone.utc).isoformat(), "entrypoint": "python scripts/run_tests.py --output RUN_DIRECTORY", "artifacts": [{"path": name, "kind": kind} for name, kind in [("summary.md", "summary"), ("tests.xml", "tests"), ("run.log", "log")]], "warnings": ["Synthetic tests do not replace institutional validation."], "errors": [] if result.returncode == 0 else ["pytest failed; inspect run.log"]}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
