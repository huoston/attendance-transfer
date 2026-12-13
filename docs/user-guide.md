# User guide

Choose the myTimetable template first and Forms responses second. Drag one local file onto each card or select Choose file. Remove clears only the selection. Invalid content is rejected even if the extension looks correct. The first worksheet must contain the documented schema.

The session table lets you choose dates and assign individual start times and durations. Use the same schedule for all dates is checked by default. Changing the common start/duration updates every date without changing export selections. Uncheck it to edit individual schedules, starting from the current values. Rechecking after individual changes requires Replace schedules confirmation; Cancel preserves them. With one date, the checkbox is hidden and the common controls edit that date directly. Only dates with at least one matching student and no invalid or ambiguous responses are selected initially. The date evidence separates known students without a response from unknown student responses and invalid rows. No-match and empty dates stay available for inspection, with automatic attendance disabled. Select Analyze Attendance after changing session times.

For a date without usable matches, choose **Review manually**. No absence is inferred: unanswered records remain **Needs review / Undecided**, while official existing records are preserved. Assign Present/Late with positive minutes or explicitly choose Absent with zero minutes. All applicable records must have valid final decisions before this date becomes **Manually Confirmed** and exportable. A confirmation in one date does not authorize another date. Cancel manual review requires confirmation and restores the preserved baseline; Undo can recover the cancelled decisions.

Review shows every student for the chosen date. Present and Late are separate categories; Total Y includes both. Counts cover the whole date before search/category filters. In the export summary, attendance counts cover student-date records, while Total Students is a unique student count.

Double-click Attendance Status or Minutes, or select a row and choose Review decision. The latter compares the existing result with the automatic calculation and permits selecting another Forms response. A present student may receive fewer minutes for early departure without becoming Late. Absent sets minutes to zero; changing an absent student to Present offers the full duration. No timestamp is invented for a manual correction.

Use the optional reason field for explanations. It is not written into the official workbook. For a valid automatic date, Reset to automatic explicitly adopts the original automatic result, even over an existing record. For a date without reliable matches, reset restores a valid existing official record or an undecided result; it never creates an automatic absence. Reset all requires confirmation and clears manual decisions. Use Undo/Redo or the platform shortcuts to recover decisions. Unknown existing records block export until you choose a valid final result. Known existing Y/N records are preserved by default.

Returning to Import retains compatible corrections on recalculation. A shorter duration that invalidates a correction is rejected. Replacing input files or starting a new transfer requires confirmation when manual decisions exist. Closing with manual decisions also requests confirmation. Decisions are not saved between application sessions.

Review unmatched response details before export. Unknown students are never added automatically. In Export choose a local NTFS/APFS output folder. The default is Downloads/Attendance Transfer/Output. Optional folder persistence stores only the folder. The correction report is a separate UTF-8 CSV, off by default, containing academic information. Protect it under your institution's policy.

If any selected date is blocked, no workbook is published. Deselect it to export only eligible dates, or finish its explicit manual review. Unsupported BIFF8 attendance cells are reported on Import before editing.

A validated copy gets a unique timestamped name. Open file/folder are explicit actions. Upload to myTimetable is always your own institutional step. Test institutional import on an approved small sample first; this project does not claim certified import compatibility.


After a schedule change, results are explicitly marked outdated and export is blocked until Analyze Attendance is run again. Compatible manual decisions survive; decisions that exceed a new duration are reported and retained until resolved. Remove is disabled when a card has no file. Failed imports are distinct from a date with no responses; a failed Forms replacement must be resolved before analysis/export. Long file names are elided with their extension retained and a full-path tooltip.

Forms dimension metadata is recovered automatically without resaving your file. Valid minutes stored as text in an official template are preserved when the final academic result is equivalent. See workbook-compatibility.md.
