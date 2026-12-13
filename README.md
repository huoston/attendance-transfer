# Attendance Transfer

![Attendance Transfer review](docs/images/review.png)

A private desktop workspace for reviewing Microsoft Forms attendance and exporting a validated copy of a myTimetable Excel template. Designed and maintained by Dr. Huoston Rodrigues. Independent software, not an official RMIT product.

Version 2.0.2 is a validation candidate. Institutional import approval remains pending.

## A simple workflow

1. **Import** an `.xls` attendance template and `.xlsx` Forms responses. Confirm the class start, duration, and selected dates. The shared schedule checkbox synchronizes dates; opt out for individual schedules.
2. **Review** each student. Search, sort, filter, compare existing records, and correct status or minutes. Undo and redo work across the review session.
3. **Export** a new BIFF8 `.xls` after cell-by-cell and byte-preservation checks. Your original files and previous exports remain intact.

Each date is validated independently. A date without matching, usable responses is never selected automatically and cannot generate automatic absences. Choose **Review manually** to enter explicit decisions; every undecided record must be resolved before export. A mixed selection containing a blocked date fails as a whole.

Manual decisions take precedence. Present and Late both export `Y` with positive integer minutes; Absent exports `N` and zero. An optional separate correction report is off by default. Existing attendance is preserved until explicitly changed.

## Desktop distributions

The development workflow builds a Windows x64 portable folder and a macOS Apple Silicon application. Download the artifacts from a successful [Desktop CI run](https://github.com/huoston/attendance-transfer/actions/workflows/desktop-ci.yml), extract the entire ZIP, and open the application. Python, Excel, LibreOffice, and a terminal are not needed by the end user. There is no official release download yet.

Windows 10/11 x64 are targets; native validation is recorded in the audit package. The macOS build requires macOS 15 or later, matching the native build runner. Physical Mac and institutional validation are still required. Packages are not commercially signed or notarized. See [installation](docs/installation.md).

## Workbook compatibility

The reader recovers complete Microsoft Forms worksheets with under-declared dimensions. Existing numeric minutes stored as text are accepted without rewriting equivalent cells. The import layout has visible SVG controls, accessible selected text, and a fixed Analyze action on smaller windows. See [workbook compatibility](docs/workbook-compatibility.md).

## Attendance rules

The legacy calculation is preserved: use Completion time, award full duration before or at the start, deduct the integer part of elapsed minutes during class, and mark arrivals at or after the end absent. For a 13:00–16:00 session, 13:15:30 gives `Y`, 165 minutes. The template day comes from Start time, as in v1.3; cross-day or reversed response timestamps disable automatic attendance for the affected dates and require explicit review. A Start time that cannot be assigned reliably blocks the entire input. The last response in file order wins by default, with all alternatives visible in Review decision.

## Compatibility and privacy

Everything runs locally. No account, server, telemetry, network API, or permanent student history is used. Only an explicitly requested output-folder preference may be stored. Do not commit student files or screenshots with real students.

The writer edits only existing supported BIFF8 records and preserves every byte outside authorized cell-record replacements, including formula tokens and formatting. A read-only preflight flags blank or unusual target-cell encodings before manual editing; unsupported cells remain blocked rather than reconstructed. No real institutional template was supplied for this validation. See [Excel compatibility](docs/excel-compatibility.md) before using a production template.

## Development

Use Python 3.13 in an isolated environment:

```powershell
python -m pip install -e ".[dev]"
python -m attendance_transfer
python scripts/run_tests.py --output results/test-run-unique
python scripts/build_desktop.py --output dist --work build
```

See the [user guide](docs/user-guide.md), [architecture](docs/architecture.md), [development guide](docs/development.md), and [compute contract](COMPUTE_SPEC.md). CI runs synthetic unit, integration, regression, GUI, and packaged application checks on native Windows and ARM64 macOS runners.

## License and history

The application is MIT licensed. Bundled components retain their own licenses; see [third-party notices](docs/third-party.md). The complete original tracked project is preserved in [legacy/v1.3](legacy/v1.3), with a [SHA-256 manifest](legacy/manifest.json). See [CHANGELOG](CHANGELOG.md).
