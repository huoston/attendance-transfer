# Installation

Obtain a package from the development branch's successful GitHub Actions run. Check its SHA-256 against the accompanying checksum file. No production releases are published by this workflow.

On Windows 10/11 x64, extract the entire portable ZIP into a folder you control, then open AttendanceTransfer.exe. Keep the _internal folder alongside it; it contains Python, Qt, icons, and license notices. No separate Python or Microsoft Excel installation is needed. The package is not Authenticode signed. Follow your institution's software approval process if Windows blocks it.

On Apple Silicon, extract the ZIP while preserving the bundle and open Attendance Transfer.app. The build uses macOS 15 ARM64 and targets macOS 15 or later; older macOS versions and Intel Macs are not claimed. The bundle has only an ad-hoc integrity signature, no Developer ID signature or notarization. Gatekeeper may block it. Follow current Apple and institutional guidance for approved software; do not disable operating-system security controls. Validation on a physical Mac, including an M5 Pro, remains required.

No automatic updates, authentication, or online service is involved. Keep an untouched copy of the original template and verify the new workbook before institutional import.
