# Architecture

Attendance Transfer uses Python, PySide6 Essentials/Qt Widgets, openpyxl for read-only XLSX ingestion, xlrd for independent BIFF8 reading, and olefile for same-length compound-stream updates. PyInstaller builds native portable distributions. Excel automation and web servers are unnecessary.

core/models.py defines immutable decisions and class settings. core/attendance.py contains normalization, the legacy-compatible pure calculation, deterministic response grouping, protected existing records, and undo/redo snapshots keyed by student ID and template date. UI sorting cannot change workbook row identity.

core/eligibility.py is shared by the UI, authorized_changes, and final export. Immutable analysis context binds every row to template identity, response records, explicit years, and class settings. Eligibility is evaluated independently for each date and validates decision source, roster coordinates, existing values, selected response, manual authorization, and unresolved results. The final writer rereads source workbooks and compares them with that context.

excel/readers.py validates headers, dates, unique normalized IDs, and required timestamps. Strict reader callers reject bad rows. Inspection mode retains invalid records whose Start time identifies a date, disables automatic decisions on affected dates, and allows explicit manual review. An unassignable Start time blocks ingestion. Ambiguous years are quarantined per date; selecting a recorded response from an ambiguous or mismatched year is prohibited. D/M and DD/MM headers normalize to D/M; genuine Excel date headers retain their year for matching checks.

Read-only preflight checks the attendance target encodings on Import; it never rewrites a template. BLANK/MULBLANK are recognized and reported before manual work.

excel/biff.py parses the worksheet directory and existing target records. It supports LABELSST, compatible LABEL, RK, NUMBER, and numeric members of MULRK. Every replacement has exactly the original length and preserves the cell XF index. The SST is never mutated, so shared strings outside the attendance area remain intact. Formula target cells, blank cells requiring expansion, unsupported record sizes, encrypted workbooks, and signed workbooks are blocked.

excel/writer.py constructs only the selected students' Code/Minutes changes. Existing records are skipped unless explicitly overridden. A temporary file in the chosen folder is patched and independently read with xlrd. Exact expected BIFF and compound-file bytes are compared, then a new filename is published atomically by hard link. NTFS/APFS is required; there is no unsafe overwrite fallback. A failed check leaves no published workbook.

ui/ contains the native three-step workflow, keyed table model, proxy filters, validated delegates, and comparison dialog. Academic information remains in memory. The optional output-folder setting is the only normal persistent application state. Reading/validation/export currently run on the UI thread, appropriate for small classes but potentially slow for unusually large workbooks; asynchronous progress/cancellation is a future improvement.


core/minutes.py is the single semantic parser for existing minutes, change detection, preserved decisions, and date evidence. Template.existing retains raw values; semantically equal final minutes do not become authorized patches. Raw equality explicitly handles unchanged NaN values without treating them as valid attendance. Boolean/error Excel cells are distinguished from numeric values.

The Forms streaming reader resets worksheet dimensions in memory and uses one normalized exact-header map, including the final security reread. ui/theme.py resolves packaged SVG control assets relative to the package and defines foreground/background selection colors for nested editors. The import page keeps its primary action outside the scrolling body. Schedule synchronization changes only settings and staleness, not date authorization or manual decisions.
