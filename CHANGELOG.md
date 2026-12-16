# Changelog

## 2.0.5 — 2026-12-16

- Export paired formatted blanks in supported indexed BIFF8 attendance sheets. Preserve styles and rebuild row offsets before validating the output.

## 2.0.4 — 2026-12-16

- Recognize RMIT student addresses in Vietnam and Australia. Keep leading zeros in text IDs and require explicit resolution when two identifiers disagree.
- Detect sessions from Forms timestamps, open the most recent relevant date, and synchronize export selections in Import and Review.
- Preserve independent calculations when a response is uncertain. Match or exclude individual rows, undo a resolution, and recalculate without reimporting.
- Show blocked dates, unresolved records, and the next action in Export. Preserve historical decisions and recheck BIFF8 support before writing.
- Add a 21-student regression to both native applications and index responses once per validation pass.

## 2.0.3 — 2026-12-13

- Show an animated activity bar beneath the header during workbook checks, analysis and export. The bar turns green on success.
- Move workbook processing off the GUI thread and guard against overlapping operations and closing during processing.
- Report unexpected analysis worker errors safely and allow retry without exposing internal details.
- Add nine worker-safety and rendering cases to the integrated 169-test suite: 178 tests total.
- Update installation links, activity documentation, and genuine screenshots for the stable desktop release.

The activity indicator is indeterminate and does not estimate remaining time. Mid-operation cancellation is not supported. Attendance rules, existing-record protection, per-date validation, and conservative BIFF8 export remain unchanged.

## 2.0.2 — 2026-12-13

### Added

- Shared and individual class schedules, with replacement confirmation and stale-result protection.
- Specific workbook validation messages, integrated synthetic fixtures, and rendered control checks.
- 71 additional test cases, bringing the suite from 97 to 168; Qt offscreen scale simulations.
- Official Windows x64 and macOS Apple Silicon downloads, installation guides, and checksums.

### Fixed

- Incomplete reading of Forms worksheets with incorrect dimension metadata.
- Recognition of integral minutes stored as numeric text, without rewriting equivalent cells.
- Text selection contrast, checkbox visibility, and time/duration arrows.
- Import layout, file removal states, long filenames, and per-date feedback.

### Preserved

- Manual corrections, Undo/Redo, and compatible decisions after recalculation.
- Independent per-date validation and protection against unsafe absence inference.
- Existing attendance, original inputs, and local processing.
- Conservative BIFF8 byte-preservation safeguards; unsupported structures remain blocked.

The published packages are unchanged artifacts from functional commit `0fda2d622f5a3e70138850b27b03d32f869a5c7a`. Publication changes cover documentation and screenshots. Institutional import approval and physical Mac validation remain pending; packages are not commercially signed or notarized.

## 2.0.1 — corrective validation candidate

- Fixed unsafe absence inference when one selected date had matches but another had only unknown responses.
- Centralized independent date evidence and export eligibility, with explicit manual review and undecided records when automatic attendance is disabled.
- Added per-date received/matched/unknown/invalid/duplicate counts, existing-record and manual-decision counts, and safe reset/undo/redo behavior.
- Protected direct Python exports against mixed invalid dates, stale class settings, changed source responses, inconsistent provenance, and unresolved decisions.
- Quarantined known-date invalid responses and ambiguous years without converting them into absences; retained Start time association and Completion time calculation from the legacy rules.
- Added read-only BIFF8 target preflight, BLANK/MULBLANK diagnostics, and synthetic RK/NUMBER/format-preservation checks. Unsupported expansion remains blocked.
- Preserved the approved desktop design, previous distributions, and legacy source. Extended the original 55 tests with 42 additional cases and expanded native packaged smoke validation.

## 2.0.0 — validation candidate

- Native Qt desktop workflow with import, review, and export.
- Direct validated attendance/minutes editing, optional reasons, source comparison, duplicate selection, reset, undo, and redo.
- Student/date keyed corrections preserved across compatible recalculation; invalid duration changes fail explicitly.
- Existing Y/N decisions preserved by default; unknown existing records require explicit resolution.
- Multiple dates with separate class settings and explicit export selection.
- Byte-preserving BIFF8 target-record editing, independent output validation, original-input hashes, and exclusive atomic publication.
- Synthetic calculation, regression, workbook, GUI, and packaged smoke checks; native Windows/macOS build workflow.
- Original project retained under legacy/v1.3 with hashes.

Institutional template/import validation remains necessary. Blank and unsupported BIFF target encodings fail closed; the Mac package is not notarized. Publication does not imply institutional certification.
