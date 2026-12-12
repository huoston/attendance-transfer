#!/usr/bin/env python3
"""Validate the structure and manifest of a local-compute result bundle."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

REQUIRED_FIELDS = {
    "schema_version",
    "run_id",
    "status",
    "started_at",
    "completed_at",
    "entrypoint",
    "artifacts",
    "warnings",
    "errors",
}
VALID_STATUSES = {"success", "partial", "failed"}


def parse_timestamp(value: object, field: str, errors: list[str]) -> None:
    """Append an error when a timestamp is absent or not ISO 8601."""
    if not isinstance(value, str):
        errors.append(f"{field} must be an ISO 8601 string")
        return
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        errors.append(f"{field} is not a valid ISO 8601 timestamp: {value}")


def safe_relative_path(value: object) -> bool:
    """Return whether a manifest path is relative and cannot escape the bundle."""
    if not isinstance(value, str) or not value.strip():
        return False
    path = PurePosixPath(value.replace("\\", "/"))
    has_windows_drive = bool(path.parts) and path.parts[0].endswith(":")
    return not path.is_absolute() and not has_windows_drive and ".." not in path.parts


def load_manifest(path: Path, errors: list[str]) -> dict[str, Any] | None:
    """Load a JSON manifest, recording actionable validation errors."""
    if not path.is_file():
        errors.append("missing manifest.json")
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read manifest.json: {exc}")
        return None
    if not isinstance(value, dict):
        errors.append("manifest.json must contain a JSON object")
        return None
    return value


def validate_bundle(bundle: Path) -> list[str]:
    """Return structural errors found in a result bundle."""
    errors: list[str] = []
    if not bundle.is_dir():
        return [f"bundle directory does not exist: {bundle}"]
    if not (bundle / "summary.md").is_file():
        errors.append("missing summary.md")

    manifest = load_manifest(bundle / "manifest.json", errors)
    if manifest is None:
        return errors

    for field in sorted(REQUIRED_FIELDS - manifest.keys()):
        errors.append(f"manifest missing required field: {field}")
    if manifest.get("schema_version") != "1.0":
        errors.append("schema_version must be '1.0'")
    if manifest.get("status") not in VALID_STATUSES:
        errors.append("status must be success, partial, or failed")
    if not isinstance(manifest.get("run_id"), str) or not manifest.get("run_id", "").strip():
        errors.append("run_id must be a non-empty string")
    if not isinstance(manifest.get("entrypoint"), str) or not manifest.get("entrypoint", "").strip():
        errors.append("entrypoint must be a non-empty string")

    parse_timestamp(manifest.get("started_at"), "started_at", errors)
    parse_timestamp(manifest.get("completed_at"), "completed_at", errors)

    for field in ("warnings", "errors"):
        if not isinstance(manifest.get(field), list):
            errors.append(f"{field} must be a JSON array")

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list):
        errors.append("artifacts must be a JSON array")
        return errors

    artifact_paths: set[str] = set()
    for index, artifact in enumerate(artifacts):
        if not isinstance(artifact, dict):
            errors.append(f"artifacts[{index}] must be an object")
            continue
        relative = artifact.get("path")
        if not safe_relative_path(relative):
            errors.append(f"artifacts[{index}].path is not a safe relative path")
            continue
        artifact_paths.add(str(relative))
        if not isinstance(artifact.get("kind"), str) or not artifact.get("kind", "").strip():
            errors.append(f"artifacts[{index}].kind must be a non-empty string")
        if not (bundle / str(relative)).is_file():
            errors.append(f"declared artifact does not exist: {relative}")

    if "summary.md" not in artifact_paths:
        errors.append("manifest artifacts must declare summary.md")

    return errors


def main() -> int:
    """Run the command-line validator."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="Path to one run directory")
    args = parser.parse_args()
    errors = validate_bundle(args.bundle)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"Valid result bundle: {args.bundle}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
