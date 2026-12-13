# Installation

Download Attendance Transfer from the [official GitHub Release](https://github.com/huoston/attendance-transfer/releases/tag/v2.0.2). No separate installation of Python or Microsoft Excel is required.

| Computer | Package |
|---|---|
| Windows 10 or 11, x64 | [Windows ZIP](https://github.com/huoston/attendance-transfer/releases/download/v2.0.2/AttendanceTransfer-2.0.2-Windows-x64.zip) |
| macOS 15 or later, Apple Silicon | [macOS ZIP](https://github.com/huoston/attendance-transfer/releases/download/v2.0.2/AttendanceTransfer-2.0.2-macOS-arm64.zip) |

Windows 10/11 x64 are supported targets. Native execution was validated on Windows 11 and a Windows CI runner; Windows 10 was not tested on a physical machine. The macOS application was validated on a native macOS 15 ARM64 CI runner with offscreen rendering, rather than a physical user Mac. Intel Macs and older macOS versions are not supported by this release.

## Windows

1. Download the Windows ZIP file.
2. Open your Downloads folder.
3. Right-click the ZIP and select **Extract All**.
4. Choose a permanent location for the application.
5. Open the extracted **AttendanceTransfer** folder.
6. Double-click **AttendanceTransfer.exe**.

Attendance Transfer is a portable application. No installation wizard is required. Keep the executable and its accompanying files together. The **_internal** folder contains required components. Do not run the executable from inside the ZIP.

### Creating a desktop shortcut

1. Right-click **AttendanceTransfer.exe**.
2. Select **Show more options**, if necessary.
3. Select **Send to**.
4. Choose **Desktop (create shortcut)**.

The shortcut points to the extracted application; leave that folder in place.

### Windows security

The current release is not commercially signed. Windows may display a security warning or restrict execution. Download from the official repository, verify package integrity, and follow your organization's software approval procedures. Contact IT if blocked. Keep antivirus, SmartScreen, and organizational protections enabled.

## macOS

1. Download the macOS Apple Silicon ZIP file.
2. Open Finder and navigate to Downloads.
3. Double-click the ZIP to extract it on your Mac.
4. Locate **Attendance Transfer.app**.
5. Drag the application into Applications.
6. Open Attendance Transfer from Applications.

Keep the bundle intact. Extract it on the Mac so its permissions and internal links are preserved.

### macOS security

The application has an ad-hoc integrity signature. It does not have a Developer ID signature and has not been notarized by Apple. macOS may restrict execution depending on your settings and organizational policies.

Follow Apple's supported application approval procedures or contact IT if blocked. Do not disable Gatekeeper or other operating-system protections.

## Verify a download

Download [SHA256SUMS.txt](https://github.com/huoston/attendance-transfer/releases/download/v2.0.2/SHA256SUMS.txt) from the same Release and compare the hash for your ZIP with its entry.

On Windows, open PowerShell in the download folder:

```powershell
Get-FileHash -Algorithm SHA256 .\AttendanceTransfer-2.0.2-Windows-x64.zip
```

On macOS, open Terminal in the download folder:

```sh
shasum -a 256 AttendanceTransfer-2.0.2-macOS-arm64.zip
```

The complete SHA-256 value must match. Do not use a download with a mismatch.

## Updating

Download the [latest release](https://github.com/huoston/attendance-transfer/releases/latest) and extract it into a new folder. On Windows, keep all files from the new release together. On macOS, close the previous version before installing the new bundle.

Keep workbooks and exports separately from the application folder. There is no automatic updater. Finish any current transfer before closing: manual decisions are not saved between sessions.

## Uninstalling

On Windows, close the application and remove its extracted folder when no longer needed. Remove any shortcut you created. On macOS, close the application and move **Attendance Transfer.app** to the Trash.

Workbooks and exported files stored separately are unaffected. An optional remembered output-folder preference may remain in the operating system's application settings.

## First use

Keep an untouched template backup. Follow the [user guide](user-guide.md), review the generated workbook, and test institutional import on an approved sample before broader use. See [troubleshooting](troubleshooting.md) if the application or a workbook is blocked.
