# Local execution contract — 2.0.4

Objective: validate attendance calculations, manual decisions, and safe workbook export using synthetic fixtures only. Institutional import and real student processing are outside automated validation.

Entrypoint: `python scripts/run_tests.py --output results/test-unique`. The output directory must not exist. For packaged validation first run `python scripts/make_synthetic.py results/smoke-unique`, then `AttendanceTransfer.exe --synthetic-smoke results/smoke-unique` (macOS: the binary inside Contents/MacOS).

Inputs: generated fictional BIFF8 .xls template and .xlsx Forms workbooks. Inputs are read-only after fixture generation. Never submit academic data to CI. Normal application inputs follow docs/excel-compatibility.md.

Outputs: one unique run directory with manifest.json, summary.md, test XML/log or metrics.json, screenshots, and synthetic output workbooks. No completed run is overwritten by the test entrypoint. Build output is explicitly chosen with `python scripts/build_desktop.py --output dist --work build`.

Environment: native Windows x64 or macOS arm64, Python 3.13, pinned pyproject.toml dependencies. CI uses QT_QPA_PLATFORM=offscreen and PYTEST_QT_API=pyside6. Configure TEMP, TMP, TMPDIR, PIP_CACHE_DIR, PYINSTALLER_CONFIG_DIR, and XDG_CACHE_HOME within the project workspace when directory containment is required.

Resources: a single process/test worker; typical synthetic tests take seconds, builds several minutes and a few GB of workspace. No GPU required. Workbook I/O, calculation, and export use one background worker per operation; Qt continues painting/timers while user input is deferred. GUI-side validation/model updates can still take time for unusually large inputs. No cancellation or percentage estimate is provided.

Restart: use a new run ID/directory. Exports are validated temporary copies, then atomically linked to exclusive unique filenames on NTFS/APFS. Prior exports and original inputs are not overwritten.

Verification: automated unit/integration/regression/GUI checks and explicit packaged smoke. Interpret manifest status and test XML together; file presence alone is not success.

Failure: tests and smoke return nonzero, preserve diagnostics, and write a failed manifest. Normal export reports errors and publishes no workbook unless validation succeeds. The optional correction report can fail independently after a valid workbook is published; that condition is surfaced as a warning.


Date-safety entrypoint: `python scripts/reproduce_date_safety.py --output results/date-safety-unique`. Optional `--inputs path/to/previous/synthetic/inputs` keeps exact input bytes for before/after comparison. It writes reproduction.json and synthetic workbooks; exit 0 means unsafe mixed-date export was blocked and the valid-only date exported without changing the invalid date. No-match dates require explicit manual authorization and every final decision resolved. Source hashes, immutable analysis context, and current class settings are revalidated by the final writer.


2.0.2 validation adds the generated compatibility workbook pair and rendered controls. Run `python scripts/validate_ui_scales.py --output results/ui-scales-unique` for Qt offscreen scaling simulations, with optional `--executable` for the packaged application. Standard --synthetic-smoke produces the requested new UI screenshots and compatibility-output with independent Excel validation. No real user workbook XML is edited, and no OS DPI setting is changed. Existing integral text minutes remain raw when semantically unchanged. Missing/duplicate/empty/corrupt Forms schemas still fail explicitly.

2.0.3 validation includes worker thread identity, GUI timer heartbeat, import/analysis/export animation, overlapping-operation rejection, deferred close, failure/retry, and rendered green completion/fade checks. That version contained 178 cases.

2.0.4 runs 210 tests. The standard packaged smoke now also imports a fictional six-session template with 21 students and 16 submissions, checks the Australian address on Forms row 5, validates the initial 16/12 selection, and independently rereads the exported Y/N values. See incident and incident_validation in metrics.json.
