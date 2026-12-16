# User guide

Attendance Transfer follows three steps: Import, Review, and Export. Processing is local. Original inputs remain unchanged, and you decide the final attendance values.

## 1. Import your files

Download a genuine BIFF8 **.xls** template from myTimetable and export Forms responses as **.xlsx**. Keep backups. Choose the template first and responses second, using **Choose file…** or dragging one local file onto each card. **Remove** clears a selection without deleting the file.

The first Forms worksheet requires unique Email, Start time, and Completion time headers. Identity comes from the institutional email ID. An inconsistent declared student number requires a decision. A personal address or typed number cannot verify a student. See [workbook compatibility](workbook-compatibility.md).

### Class schedule

Enter **Start time** and **Class duration**. The end time updates automatically.

- Keep **Use the same schedule for all dates** checked for a common schedule. Changes apply to every date without changing export selections.
- Uncheck it to edit individual dates, starting from current values.
- Rechecking after individual changes requires **Replace schedules** confirmation. **Cancel** preserves the individual settings.
- With one date, the checkbox is hidden and the common controls edit that session directly.

Check the detected dates against the template. The application uses the contents of Forms regardless of the file name. The template uses day/month. A date outside the template cannot be moved to another session. Check that both files cover the same class and year.

The app selects dates with usable matches, supported cells, and no pending responses. Fully populated dates start unchecked. Existing decisions remain unchanged even when you include the date. Review each date's received responses, matching IDs, unknown students, duplicates, and invalid rows. Select **Analyze Attendance**.

## Processing activity

Workbook checks, analysis, and export run in a background worker. A thin animated bar appears beneath the header with the current stage; successful completion turns it green briefly before it fades. It is an activity signal, not a percentage. The window continues drawing and animating while input is temporarily deferred to protect the operation.

Wait for the operation to finish before changing files, schedules, or decisions. Overlapping operations are rejected, and the window cannot close while busy. There is no mid-operation cancellation. If an operation fails, the indicator clears and the step reports an error. Correct the issue and retry; original input files remain unchanged.

## 2. Review attendance

Review opens the latest template session found in Forms, including a session with pending responses. Changing the displayed date does not authorize an export. **Include this date in export** controls the same selection as Import. **Recalculate** retains the displayed date, your selection and compatible edits.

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

### Resolve responses and duplicates

1. Choose **Resolve responses…** in Review or Export. Check the original Forms row, local timestamps, email, name and any declared number. Compare conflicting IDs against reliable enrollment evidence.
2. Search by name or ID, select the correct student and choose **Match to student**. Confirm the displayed name and ID. The student must already be enrolled. Matching requires valid local timestamps.
3. If a response should be disregarded, enter a reason and confirm **Exclude response**. The source stays intact. Review any outstanding attendance manually. Never infer an absence from an invalid response.
4. Choose **Review duplicates…** to compare check-ins and use the selected response. The last file row is the default. Selecting another check-in recalculates minutes.
5. Use **Undo resolution** for a specific row or **Undo** and **Redo** for session history. If a selected duplicate would be invalidated, reset its selection first.

One issue can affect several students. **Needs Review** shows undecided rows and warnings. Independent check-ins remain available. An invalid Start time can affect every session. Cross-day responses affect both possible dates. Resolve or exclude bad timestamps and explicitly decide outstanding attendance. Verify ambiguous years against the source. Replacing inputs clears the session after confirmation. The optional corrections CSV includes applicable matches and exclusions.

### Dates without usable matching responses

A date without responses or usable matching students does not automatically create absences. Valid existing official records remain preserved; unanswered records stay **Needs review / Undecided**.

Choose **Review manually** to decide explicitly. Assign Present or Late with positive integer minutes, or Absent with zero. Every applicable record must have a valid final decision before the date becomes **Manually Confirmed** and exportable. Confirming one date does not authorize another. Alternatively, exclude that date from export.

Canceling manual review requires confirmation and restores the preserved baseline. Undo can recover canceled decisions.

## Manual corrections

Double-click **Attendance Status** or **Minutes**, or select **Review decision…**. Compare the existing and automatic results, then set final status and minutes. A present student may receive fewer minutes for early departure without becoming Late. Absent sets minutes to zero; changing Absent to Present offers the full duration. The instructor retains the final decision.

An optional reason stays out of the official workbook. If you enable the separate correction CSV, protect it as attendance data.

### Existing records, reset, and history

Known existing Y/N records are preserved by default. Integral text minutes are interpreted consistently; equivalent values are not rewritten. Unsupported existing decisions block export until resolved.

For a valid automatic date, **Reset to automatic** explicitly adopts the calculated result, including over an existing record. Without reliable matches, reset restores a valid existing record or an undecided result; it never creates an automatic absence. **Reset all manual changes** requires confirmation and restores protected existing records. **Undo** and **Redo** recover decisions during the session.

### Changing files or schedules

After changing a schedule, results become outdated and export is blocked until **Analyze Attendance** runs again. Compatible manual decisions survive. Decisions exceeding the new duration are reported and retained until resolved.

Replacing files, starting a new transfer, or closing with manual changes requires confirmation. A failed Forms replacement must be resolved before analysis/export. Decisions are not saved between application sessions.

## 3. Export the workbook

Select **Continue to export** and check dates and the summary. If a date is blocked, **Resolve responses…**, **Review attendance** or **Select dates** takes you back to the relevant step. You may export other eligible dates by selecting only those dates. Check the blocked list and the number of records before saving. Attendance counts cover student-date records; Total Students is a unique student count.

Choose a local output folder. The default is **Downloads/Attendance Transfer/Output**. The application remembers only this folder if requested. Export requires atomic hard-link support, such as a suitable local NTFS/APFS folder. Some network, cloud, FAT, and exFAT locations may be rejected.

**Export correction report** is off by default. It creates a separate UTF-8 CSV with decisions and any reasons. Store it under your institution's policies.

Select **Export Attendance**. The new BIFF8 workbook is independently reread, and bytes outside authorized changes are checked. A uniquely named copy is published without replacing earlier files.

If any selected date is blocked, no workbook is published. Deselect that date or finish its explicit manual review. Unsupported BIFF8 target structures remain blocked even after manual correction; see [Excel safeguards](excel-compatibility.md).

Use **Open file** or **Open folder** after success. Review the result before importing into myTimetable. Uploading is your own institutional step; certified import compatibility is not claimed.

See [installation](installation.md), [troubleshooting](troubleshooting.md), and [privacy](privacy.md).
