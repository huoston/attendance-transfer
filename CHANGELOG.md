# Changelog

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
