# Changelog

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

This candidate requires institutional template/import validation. Blank and unsupported BIFF target encodings fail closed; the Mac package is not notarized, and no production readiness claim is made.
