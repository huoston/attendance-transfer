# Development and reproduction

Use Python 3.13 x64 on Windows or arm64 on macOS. Runtime and developer requirements are pinned in pyproject.toml. Tested dependency manifests and platform details are included in the audit return package. Do not change the original v1.3 checkout while working on this independent branch.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
.venv/Scripts/python -m attendance_transfer
.venv/Scripts/python scripts/run_tests.py --output results/test-unique
.venv/Scripts/python scripts/make_synthetic.py results/smoke-unique
.venv/Scripts/python -m attendance_transfer --synthetic-smoke results/smoke-unique
.venv/Scripts/python scripts/build_desktop.py --output dist --work build
```

On macOS use .venv/bin/python. Builds must run on their native platform. The GitHub Actions matrix runs tests, creates a native app, executes the bundled app with controlled synthetic inputs, creates checksums, and uploads packages plus test evidence. No release, tag, pull request, or main merge is part of the workflow.

The smoke entrypoint is an explicit developer feature requiring a known synthetic marker. It exercises import, keyed edits, review, conflict comparison, export, independent rereading, and actual widget screenshots. It is not used during ordinary application startup. CI uses Qt's offscreen plugin, so native execution there is distinct from human interaction on a physical display.

Code and comments use English. Preserve the MIT author attribution, keep academic data out of fixtures, and add tests for consequential attendance or workbook changes. See COMPUTE_SPEC.md for the run contract. The original calculation and last-file-row duplicate behavior are regression-tested against the preserved legacy source; existing-record protection and stricter invalid-input handling are deliberate improvements.
