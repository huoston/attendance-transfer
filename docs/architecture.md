# Architecture

Attendance Transfer uses Python, PySide6 Essentials/Qt Widgets, openpyxl for read-only XLSX ingestion, xlrd for independent BIFF8 reading, and olefile for same-length compound-stream updates. PyInstaller builds native portable distributions. Excel automation and web servers are unnecessary.

core/models.py defines immutable decisions and class settings. core/attendance.py contains normalization, the legacy-compatible pure calculation, deterministic response grouping, protected existing records, and undo/redo snapshots keyed by student ID and template date. UI sorting cannot change workbook row identity.

excel/readers.py validates headers, dates, unique normalized IDs, and required timestamps. Bad response rows fail ingestion rather than becoming absences. Ambiguous text dates and repeated day/month across years fail closed. D/M and DD/MM headers normalize to D/M; genuine Excel date headers retain their year for matching checks.

excel/biff.py parses the worksheet directory and existing target records. It supports LABELSST, compatible LABEL, RK, NUMBER, and numeric members of MULRK. Every replacement has exactly the original length and preserves the cell XF index. The SST is never mutated, so shared strings outside the attendance area remain intact. Formula target cells, blank cells requiring expansion, unsupported record sizes, encrypted workbooks, and signed workbooks are blocked.

excel/writer.py constructs only the selected students' Code/Minutes changes. Existing records are skipped unless explicitly overridden. A temporary file in the chosen folder is patched and independently read with xlrd. Exact expected BIFF and compound-file bytes are compared, then a new filename is published atomically by hard link. NTFS/APFS is required; there is no unsafe overwrite fallback. A failed check leaves no published workbook.

ui/ contains the native three-step workflow, keyed table model, proxy filters, validated delegates, and comparison dialog. Academic information remains in memory. The optional output-folder setting is the only normal persistent application state. Reading/validation/export currently run on the UI thread, appropriate for small classes but potentially slow for unusually large workbooks; asynchronous progress/cancellation is a future improvement.
