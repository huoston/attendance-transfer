# Troubleshooting

## Do I need to install Python?

No. Packaged applications include their runtime components. Extract the entire package and follow the [installation guide](installation.md).

## Do I need Microsoft Excel?

No. Attendance Transfer reads and writes supported formats directly. Use an approved spreadsheet viewer to inspect results before institutional import.

## Can I use Attendance Transfer offline?

Yes. Processing is local, without an account or remote service. Downloading the application and obtaining/uploading institutional files are separate steps.

## Why does Windows restrict the application?

The application is not commercially signed. Download from the official Release, verify the checksum, and follow organizational approval procedures. Contact IT if blocked. Keep antivirus and SmartScreen enabled.

## Why does macOS restrict the application?

The Apple Silicon bundle is ad-hoc signed and not notarized. Follow Apple's supported approval procedures or contact IT. Do not disable Gatekeeper or bypass institutional protections.

## Why was my attendance template rejected?

It must be genuine BIFF8 `.xls` with the [documented layout](excel-compatibility.md). Renamed HTML, CSV, `.xlsx`, or another format is unsupported. Duplicate IDs/dates, unexpected populated footer rows, or unsupported target-cell structures can also block processing. Keep the original and provide a de-identified structural example for investigation.

## Why are some responses unmatched?

The institutional email ID must match a student in the template. Another account, mistyped ID, or student absent from the template may be unmatched. Use **Resolve responses…** to verify an identity, confirm a match or document an exclusion. Invalid timestamps cannot be repaired by changing the student. Unknown IDs are never added automatically; typed names do not substitute for email identity.

## How are duplicate responses handled?

The last response in file order is selected by default for each student and date. Inspect alternatives in **Review decision…**. File order is not necessarily chronological order.

## Can I correct attendance manually?

Yes. Double-click status/minutes or choose **Review decision…**. Set Present, Late, or Absent with valid integer minutes. Undo/Redo work during the session; decisions are not saved after closing. See the [user guide](user-guide.md).

## Will my original files be overwritten?

No. Inputs are read without saving. Export produces a uniquely named workbook without replacing earlier outputs. Existing attendance remains unless explicitly changed.

## Where are exported workbooks saved?

The Export screen shows the chosen folder; the default is **Downloads/Attendance Transfer/Output**. Use **Open file** or **Open folder** after success. Try a suitable local NTFS/APFS location if a network/cloud folder is rejected.

## What happens when a date has no matching responses?

Automatic attendance is disabled for that date. Valid existing records remain; other records stay undecided. Choose **Review manually** and resolve every applicable record, or exclude the date. Matches on another date do not authorize absences here.

## Can different dates use different schedules?

Yes. Uncheck **Use the same schedule for all dates**. Re-enabling it with differing values asks before replacing them. Run **Analyze Attendance** again after schedule changes.

## Which Excel formats are supported?

Forms `.xlsx` and the documented myTimetable BIFF8 `.xls` structure. The first worksheet is used. Forms needs unique Email, Start time, and Completion time headers. Incorrect dimension metadata is handled without rewriting the file; header, timestamp, and matching checks remain active.

## Why are some workbook structures rejected?

The writer edits supported existing records without rebuilding the workbook. Empty BLANK/MULBLANK targets, target formulas, signed/encrypted files, and unsupported encodings lack the current preservation guarantee. Unsafe writing is blocked. Do not modify an official template just to bypass this safeguard.

## Why is export disabled after a change?

Analysis may be outdated, a date unresolved, or an input changed. Review the message, reanalyze schedule changes, and resolve each selected date. A blocked mixed-date selection never silently exports a partial result.

## Where can I report a problem?

Use [repository issues](https://github.com/huoston/attendance-transfer/issues). Describe the platform, version, steps, and error. Do not attach real student records, institutional emails, correction reports, credentials, or personal screenshots. Provide a fictional or properly de-identified structural example.
