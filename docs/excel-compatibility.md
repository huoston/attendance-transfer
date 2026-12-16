# Excel compatibility and validation boundary

Input must be genuine BIFF8 .xls, not renamed HTML, CSV, XML, or XLSX. The first worksheet has student IDs in column A and names in column B; dates are on row 4, Code/Minutes headers on row 5, and students from row 6. Duplicate normalized IDs and duplicate D/M dates are rejected. Unexpected populated footer rows are rejected, not guessed to be students.

The Forms first sheet requires unique Email, Start time, and Completion time headers. See [student identity rules](workbook-compatibility.md). Use native Excel timestamps, Excel serial values in the workbook’s 1900 or 1904 system, or local ISO date-times with a time component. Offset-bearing timestamps and ambiguous text require review. Start identifies the session and Completion determines minutes. Template text headers use D/M, D/M/YYYY or YYYY-MM-DD. Native date cells retain the year. The app never invents a missing time or shifts a response to a nearby date.

Strict ingestion rejects problematic records. Inspection retains the original row. Invalid Start times block export across possible dates until resolved. A cross-day response can affect either date. An explicit exclusion can leave attendance pending. Empty Forms sheets with valid headers are available for manual review without automatic absences.

The writer preserves the entire compound file and changes supported existing BIFF cell records only. LABELSST and RK records of 10-byte payload, supported LABEL records, NUMBER minute cells, and MULRK minute members are supported. Unallocated or unsupported blank attendance cells, formula targets, incompatible record sizes, and digitally signed workbooks are blocked. Do not manually alter a production template merely to bypass this safeguard; submit a de-identified structural example for a writer extension.

xlwt/xlutils were evaluated as the legacy strategy and retained only for fixture generation/regression testing. Rebuilding a workbook with them cannot guarantee preservation of formulas, drawings, and arbitrary BIFF features. V2 therefore uses bounded raw-record edits and validates every byte against the expected patch. Independent xlrd rereading checks target values, all other cell values/types, sheet order/names, dimensions, merged cells, and XF indexes. Raw-byte preservation covers styles, fonts, widths, heights, formulas, borders, and other streams that are not fully represented by xlrd.

Synthetic tests cover Vietnamese/Unicode names, merged cells, multiple sheets and dates, existing decisions, formulas outside targets, manual overrides, collision-safe repeated exports, changed inputs, and injected validation failure. No real official workbook was available in the authorized root. Institutional import acceptance, legacy Excel versions, protected templates, and unusual BIFF encodings are not certified. Safe rejection is expected when a target encoding is outside the tested subset.

Output is published only after validation in a local NTFS/APFS folder. FAT/exFAT and some network/cloud folders do not support the required atomic links and may be rejected. Long paths depend on OS policy. The application never replaces a pre-existing filename.


In 2.0.1, preflight is conservative: a date with any unsupported attendance target is flagged before editing even if some existing cells could remain untouched. Synthetic tests verify the actual BLANK, MULBLANK, LABELSST, RK, and NUMBER opcodes, plus Unicode, grouping, extra sheets, and formulas outside attendance cells. No real institutional template was available. The hard-link requirement remains deliberate; an unsupported filesystem fails with no final file rather than falling back to a visible partial copy.


Version 2.0.2 recovers under-declared worksheet dimensions in the streaming Forms reader and accepts existing ASCII digit-string minutes semantically. This never rescues malformed content or rewrites equivalent text cells. See workbook-compatibility.md for the exact normalization boundary and raw-byte guarantees.

## Paired blank attendance cells in 2.0.5

The writer can expand two adjacent formatted blanks stored together as one MULBLANK for Code and Minutes. This path requires a single indexed worksheet with one row block (up to 32 ROW records) and a regular Workbook stream in a version 3 compound file with a single FAT sector and sufficient capacity. It preserves the two XF style indexes, adjusts INDEX and DBCELL offsets, and verifies the generated file before publication. Standalone blanks, longer blank runs and unsupported containers still fail closed. A successful local export does not confirm acceptance by the institutional importer.
