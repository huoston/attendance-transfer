# User guide

Attendance Transfer follows three steps: Import, Review, and Export. Processing is local. Original inputs remain unchanged, and you decide the final attendance values.

## 1. Import your files

Download a genuine BIFF8 **.xls** template from myTimetable and export Forms responses as **.xlsx**. Keep backups. Choose the template first and responses second, using **Choose file…** or dragging one local file onto each card. **Remove** clears a selection without deleting the file.

The first Forms worksheet requires unique Email, Start time, and Completion time headers. Identity comes from the institutional email ID. A declared student-number field may produce a discrepancy warning but never replaces that identity. See [workbook compatibility](workbook-compatibility.md).

### Class schedule

Enter **Start time** and **Class duration**. The end time updates automatically.

- Keep **Use the same schedule for all dates** checked for a common schedule. Changes apply to every date without changing export selections.
- Uncheck it to edit individual dates, starting from current values.
- Rechecking after individual changes requires **Replace schedules** confirmation. **Cancel** preserves the individual settings.
- With one date, the checkbox is hidden and the common controls edit that session directly.

Only dates with usable matching students and no blocking issues are selected initially. Review each date's received responses, matching IDs, unknown students, duplicates, and invalid rows. Select **Analyze Attendance**.

## Processing activity

Workbook checks, analysis, and export run in a background worker. A thin animated bar appears beneath the header with the current stage; successful completion turns it green briefly before it fades. It is an activity signal, not a percentage. The window continues drawing and animating while input is temporarily deferred to protect the operation.

Wait for the operation to finish before changing files, schedules, or decisions. Overlapping operations are rejected, and the window cannot close while busy. There is no mid-operation cancellation. If an operation fails, the indicator clears and the step reports an error. Correct the issue and retry; original input files remain unchanged.

## 2. Review attendance

Choose a date and inspect check-in, status, minutes, source, and warnings. Search, sort, and filter without changing which student a correction belongs to. Present and Late are separate categories; **Total Y** includes both. Counts cover the whole date before filters.

### Calculation example

Forms **Completion time** is the check-in used for calculation. **Start time** associates a response with its template date. For a fictional 13:00 class lasting 180 minutes:

| Check-in | Status | Attendance minutes | Export code |
|---|---|---:|---|
| 12:55 | Present | 180 | Y |
| 13:00 | Present | 180 | Y |
| 13:15 | Late | 165 | Y |
| 14:00 | Late | 120 | Y |
| 16:00 | Absent | 0 | N |

During class, the integer part of elapsed minutes is deducted. 13:15:30 also gives 165 minutes. Check-in at or after the end gives Absent and zero minutes.

### Duplicate and unmatched responses

The last response in file order is selected by default for each student and date. **Review decision…** lets you inspect alternatives and select another usable response. **Unmatched responses…** shows IDs absent from the template. Unknown students are never added automatically.

Cross-day or reversed timestamps and ambiguous years block automatic attendance on affected dates. An uninterpretable Start time blocks the input because its date cannot be reliably assigned. No missing timestamp is invented.

### Dates without usable matching responses

A date without responses or usable matching students does not automatically create absences. Valid existing official records remain preserved; unanswered records stay **Needs review / Undecided**.

Choose **Review manually** to decide explicitly. Assign Present or Late with positive integer minutes, or Absent with zero. Every applicable record must have a valid final decision before the date becomes **Manually Confirmed** and exportable. Confirming one date does not authorize another. Alternatively, exclude that date from export.

Canceling manual review requires confirmation and restores the preserved baseline. Undo can recover canceled decisions.

## Manual corrections

Double-click **Attendance Status** or **Minutes**, or select **Review decision…**. Compare the existing and automatic results, then set final status and minutes. A present student may receive fewer minutes for early departure without becoming Late. Absent sets minutes to zero; changing Absent to Present offers the full duration. The instructor retains the final decision.

An optional reason stays out of the official workbook. If you enable the separate correction CSV, protect it as attendance data.

### Existing records, reset, and history

Known existing Y/N records are preserved by default. Integral text minutes are interpreted consistently; equivalent values are not rewritten. Unsupported existing decisions block export until resolved.

For a valid automatic date, **Reset to automatic** explicitly adopts the calculated result, including over an existing record. Without reliable matches, reset restores a valid existing record or an undecided result; it never creates an automatic absence. **Reset all manual changes** requires confirmation. **Undo** and **Redo** recover decisions during the session.

### Changing files or schedules

After changing a schedule, results become outdated and export is blocked until **Analyze Attendance** runs again. Compatible manual decisions survive. Decisions exceeding the new duration are reported and retained until resolved.

Replacing files, starting a new transfer, or closing with manual changes requires confirmation. A failed Forms replacement must be resolved before analysis/export. Decisions are not saved between application sessions.

## 3. Export the workbook

Select **Continue to export** and check dates and summary. Attendance counts cover student-date records; Total Students is a unique student count.

Choose a local output folder. The default is **Downloads/Attendance Transfer/Output**. The application remembers only this folder if requested. Export requires atomic hard-link support, such as a suitable local NTFS/APFS folder. Some network, cloud, FAT, and exFAT locations may be rejected.

**Export correction report** is off by default. It creates a separate UTF-8 CSV with decisions and any reasons. Store it under your institution's policies.

Select **Export Attendance**. The new BIFF8 workbook is independently reread, and bytes outside authorized changes are checked. A uniquely named copy is published without replacing earlier files.

If any selected date is blocked, no workbook is published. Deselect that date or finish its explicit manual review. Unsupported BIFF8 target structures remain blocked even after manual correction; see [Excel safeguards](excel-compatibility.md).

Use **Open file** or **Open folder** after success. Review the result before importing into myTimetable. Uploading is your own institutional step; certified import compatibility is not claimed.

See [installation](installation.md), [troubleshooting](troubleshooting.md), and [privacy](privacy.md).
