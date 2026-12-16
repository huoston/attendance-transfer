# Attendance Transfer

Attendance Transfer is a standalone desktop application for transferring attendance records from Microsoft Forms to myTimetable Excel templates. It calculates attendance, supports manual corrections, and generates updated workbooks while preserving the original files.

[![Latest release](https://img.shields.io/github/v/release/huoston/attendance-transfer)](https://github.com/huoston/attendance-transfer/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Desktop CI](https://github.com/huoston/attendance-transfer/actions/workflows/desktop-ci.yml/badge.svg?branch=main)](https://github.com/huoston/attendance-transfer/actions/workflows/desktop-ci.yml?query=branch%3Amain)

## Download

Download [Attendance Transfer 2.0.5](https://github.com/huoston/attendance-transfer/releases/tag/v2.0.5) for your computer.

| Platform | Architecture | Download |
|---|---|---|
| Windows 10 and 11 | x64 | [Download for Windows](https://github.com/huoston/attendance-transfer/releases/download/v2.0.5/AttendanceTransfer-2.0.5-Windows-x64.zip) |
| macOS 15 or later | Apple Silicon | [Download for macOS](https://github.com/huoston/attendance-transfer/releases/download/v2.0.5/AttendanceTransfer-2.0.5-macOS-arm64.zip) |

[View all releases](https://github.com/huoston/attendance-transfer/releases) · [Verify download integrity](https://github.com/huoston/attendance-transfer/releases/download/v2.0.5/SHA256SUMS.txt)

No separate installation of Python or Microsoft Excel is required. Windows 10/11 x64 are supported targets; execution was validated on Windows 11 and a native Windows CI runner. The macOS bundle was validated on a native macOS 15 ARM64 runner. Physical Mac testing and institutional import approval remain pending. Intel Macs and older macOS versions are not supported by this release.

![Importing fictional attendance files in version 2.0.4](docs/images/attendance-transfer-import.png)

*All student records in these screenshots are fictional.*

## Features

- Import Microsoft Forms responses and myTimetable attendance templates.
- Match both Vietnamese and Australian RMIT student email formats to the class roster.
- Detect class dates from Forms and open the most recent relevant session.
- Resolve individual responses without discarding independent check-ins.
- Calculate attendance status and minutes, with separate validation for each date.
- Review students, duplicate submissions, unmatched responses, and existing records.
- Correct status and minutes manually, with Undo and Redo.
- Share a class schedule or set different times for individual dates.
- Preserve existing attendance unless you explicitly change it.
- Export a validated workbook and an optional separate correction report.
- Process files locally and keep original inputs unchanged.

## Installation

### Windows

1. Download the Windows ZIP above and open your Downloads folder.
2. Right-click the ZIP and select **Extract All**.
3. Choose a permanent location for the application.
4. Open the extracted **AttendanceTransfer** folder.
5. Double-click **AttendanceTransfer.exe**.

This is a portable application with no installation wizard. Keep the executable and all accompanying files together, including **_internal**. You can create a desktop shortcut to the executable.

### macOS

1. Download the Apple Silicon ZIP above.
2. In Finder, open Downloads and double-click the ZIP to extract it.
3. Drag **Attendance Transfer.app** into Applications.
4. Open Attendance Transfer from Applications.

The Windows application is not commercially signed. The macOS application has an ad-hoc integrity signature and has not been notarized by Apple. Your operating system or organization may restrict execution. Follow supported application approval procedures or contact your IT administrator.

See the [installation guide](docs/installation.md) for shortcuts, security information, checksums, updating, and uninstalling.

## Getting Started

### 1. Import your files

Download an attendance template from myTimetable and export responses from Microsoft Forms. Select both in Attendance Transfer: **Attendance Template** uses `.xls`; **Attendance Responses** uses `.xlsx`.

### 2. Configure the class schedule

Enter the start time and duration. Keep **Use the same schedule for all dates** enabled for a common schedule. Disable it to edit individual session times. Confirm which dates you want to export.

### 3. Review attendance

Select **Analyze Attendance**. Use **Include this date in export** to change the selection without leaving Review. **Resolve responses…** lets you check the original Forms row, match an enrolled student or document an exclusion. Review calculated attendance, existing entries, duplicate submissions, and unmatched responses. Double-click **Attendance Status** or **Minutes**, or select **Review decision…**, to make a correction.

![Attendance review with fictional student records](docs/images/attendance-transfer-review.png)

![Resolving a fictional response](docs/images/attendance-transfer-resolution.png)

### 4. Export the completed workbook

Select **Continue to export**, review the summary, choose an output folder, and select **Export Attendance**. A new workbook is created without overwriting the originals. Review it before importing it into myTimetable.

## Attendance Calculation

Forms **Completion time** is the check-in time used for calculation. **Start time** associates the response with its template date. For a fictional class starting at 13:00 and lasting 180 minutes:

| Check-in | Status | Attendance minutes |
|---|---|---:|
| 12:55 | Present | 180 |
| 13:00 | Present | 180 |
| 13:15 | Late | 165 |
| 14:00 | Late | 120 |
| 16:00 | Absent | 0 |

During class, the integer part of elapsed minutes is deducted: 13:15:30 also gives 165 minutes. Present and Late both export code `Y`; Absent exports `N` and zero. For duplicates, the last response in file order is selected by default; alternatives remain available for review.

Date and student matching checks run before automatic absence inference. A date with no usable matching responses cannot automatically mark the class absent. Use **Review manually** and resolve every undecided record, or leave that date out of the export.

## Workbook Activity

A slim animated bar beneath the header shows when workbooks are being checked, attendance is being analyzed, or an export is being validated. It turns green briefly after success and then disappears. This indicates activity, not a percentage or estimated time remaining.

Workbook processing runs in a background thread while the window continues painting and animating. Wait for the operation to finish before making another change. Overlapping operations and closing during processing are guarded; there is no cancel button. Errors are shown in the current step and leave the original files preserved.

![Actual activity indicator while reading a fictional workbook](docs/images/attendance-transfer-activity.png)

## Manual Corrections

You retain the final decision. Adjust status or minutes, compare the automatic result with existing records, and optionally record a reason. Existing attendance is preserved by default. Undo and Redo recover changes during the current session.

![A manual correction using fictional records](docs/images/attendance-transfer-manual-correction.png)

Reasons stay out of the official workbook. The optional correction CSV is off by default and should be protected as attendance data. Decisions are not saved between application sessions. See the [user guide](docs/user-guide.md).

## Privacy

Attendance Transfer processes attendance files locally on your computer. It does not require an online account or a remote processing service. Original inputs are preserved, and exported workbooks are saved separately.

Attendance records may contain personal information. Store workbooks and optional correction reports according to your institution's data handling policies. See [privacy details](docs/privacy.md).

## Supported File Formats

Forms input must be a genuine `.xlsx` workbook with unique **Email**, **Start time**, and **Completion time** headers. Student identification checks the numeric ID at `rmit.edu.vn` or `student.rmit.edu.au` against the roster. See [identity rules](docs/workbook-compatibility.md). myTimetable input must be genuine BIFF8 `.xls` with the documented attendance layout.

Version 2.0.5 supports paired blank Code and Minutes cells in qualifying indexed BIFF8 templates. It also reads Forms worksheets with incorrect dimension metadata and recognizes integral minutes stored as numeric text. Equivalent existing text cells remain unchanged. See [Excel compatibility](docs/excel-compatibility.md) for supported layouts. Renaming another format to `.xls` does not make it compatible.

See [workbook compatibility](docs/workbook-compatibility.md) and [Excel safeguards](docs/excel-compatibility.md). Institutional import acceptance is not certified.

## Troubleshooting

Python and Excel are not needed to run the packaged application, and processing works offline. Check a rejected file's actual format and headers. Unmatched responses can result from an email ID absent from the template. Dates without usable matches require explicit manual review.

See [troubleshooting](docs/troubleshooting.md) for security restrictions, duplicates, output locations, and unsupported structures.

## Documentation

- [Installation and updates](docs/installation.md)
- [User guide](docs/user-guide.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Workbook compatibility](docs/workbook-compatibility.md)
- [Privacy](docs/privacy.md)
- [Changelog](CHANGELOG.md)
- [Third-party notices](docs/third-party.md)

## Development

Dependencies are pinned in [pyproject.toml](pyproject.toml). With Python 3.13 in an isolated environment:

```powershell
python -m pip install -e ".[dev]"
python -m attendance_transfer
python scripts/run_tests.py --output results/test-run-unique
```

The suite contains 210 synthetic unit, integration, regression, and GUI cases. Native Windows and ARM64 macOS CI also checks packaged execution. See the [development guide](docs/development.md), [architecture](docs/architecture.md), and [execution contract](COMPUTE_SPEC.md). The original implementation is preserved in [legacy/v1.3](legacy/v1.3) with a [SHA-256 manifest](legacy/manifest.json).

## License

This project is distributed under the MIT License. See the [License](LICENSE) for details. Third-party components are distributed under their respective licenses.

## Author

**Dr. Huoston Rodrigues**

Digital Media Lecturer, artist and researcher.

- [Website](https://huoston.art)
- [GitHub](https://github.com/huoston)

Attendance Transfer is an independent software project and is not an official RMIT product.
