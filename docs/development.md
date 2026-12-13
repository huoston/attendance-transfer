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

## Two-date safety regression

```powershell
python scripts/reproduce_date_safety.py --output results/date-safety-unique
```

The fixture has five fictional students, three known students on 3/12, and only an unknown ID on 10/12. Exporting both dates must be blocked with no partial file. Exporting 3/12 alone must preserve all 10/12 cells as --. The command exits nonzero if unsafe export succeeds. To compare with an earlier run without changing its fixtures, add `--inputs path/to/synthetic/inputs`.

The original 55 test cases are retained. Two expectations were updated with explicit comments: no-match GUI inputs and multi-year ambiguity are now inspectable while per-date automatic inference/export remains blocked. Additional tests cover domain export calls, complete/incomplete manual dates, safe reset/undo/redo, provenance, timestamps, and BIFF8 encodings. Packaged smoke repeats the critical case and verifies manual decisions in the actual exported Excel.

## Compatibility and rendered controls

`python scripts/make_synthetic.py results/smoke-unique` now includes an entirely fictional multi-date compatibility fixture with textual minutes and under-declared Forms dimensions. The normal packaged smoke entrypoint validates it, including a manual Y/133 result, preservation of equivalent text cells, input hashes, pixel colors, schedule confirmation, and five logical window sizes.

`python scripts/validate_ui_scales.py --output results/scales-unique` runs explicit Qt offscreen simulations at 1, 1.25, 1.5, and 1.75 scale factors. Add `--executable path/to/AttendanceTransfer.exe` to test a bundle, or `--scales 1,2` for a macOS/Retina-size simulation. These are software rendering tests; they do not change OS display settings and are not claims of physical hardware tests. Each child run preserves its manifest, metrics, screenshots, and synthetic outputs.

Fixtures are generated in tests/compatibility_fixtures.py. Only those synthetic XLSX files have their XML dimension intentionally modified. Never patch XML in real user inputs. The test suite retains the previous 97 cases; one GUI duration-conflict test now explicitly opts out of the common schedule before individual editing, preserving its original safety assertions.
