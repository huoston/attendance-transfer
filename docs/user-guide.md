# User guide

Choose the myTimetable template first and Forms responses second. Drag one local file onto each card or select Choose file. Remove clears only the selection. Invalid content is rejected even if the extension looks correct. The first worksheet must contain the documented schema.

The session table lets you choose dates and assign individual start times and durations. Apply to all dates is an explicit action. Only dates present in Forms are selected initially. Selecting a date with no matching responses deliberately marks missing students absent; inspect that date carefully. Select Analyze Attendance after changing session times. No-match inputs are blocked entirely.

Review shows every student for the chosen date. Present and Late are separate categories; Total Y includes both. Counts cover the whole date before search/category filters. In the export summary, attendance counts cover student-date records, while Total Students is a unique student count.

Double-click Attendance Status or Minutes, or select a row and choose Review decision. The latter compares the existing result with the automatic calculation and permits selecting another Forms response. A present student may receive fewer minutes for early departure without becoming Late. Absent sets minutes to zero; changing an absent student to Present offers the full duration. No timestamp is invented for a manual correction.

Use the optional reason field for explanations. It is not written into the official workbook. Reset to automatic explicitly adopts the original automatic result, even over an existing record. Reset all requires confirmation and clears manual decisions. Use Undo/Redo or the platform shortcuts to recover decisions. Unknown existing records block export until you choose a valid final result. Known existing Y/N records are preserved by default.

Returning to Import retains compatible corrections on recalculation. A shorter duration that invalidates a correction is rejected. Replacing input files or starting a new transfer requires confirmation when manual decisions exist. Closing with manual decisions also requests confirmation. Decisions are not saved between application sessions.

Review unmatched response details before export. Unknown students are never added automatically. In Export choose a local NTFS/APFS output folder. The default is Downloads/Attendance Transfer/Output. Optional folder persistence stores only the folder. The correction report is a separate UTF-8 CSV, off by default, containing academic information. Protect it under your institution's policy.

A validated copy gets a unique timestamped name. Open file/folder are explicit actions. Upload to myTimetable is always your own institutional step. Test institutional import on an approved small sample first; this project does not claim certified import compatibility.
