# Privacy

The application processes the selected workbooks locally without telemetry, servers, accounts, analytics, generative services, or network calls. It never submits attendance to myTimetable. No persistent student history or normal PII-bearing log is created.

The original workbooks are read-only. Input hashes are checked before publication. Export creates only a new official-format workbook and, when explicitly selected, a separate corrections CSV. Reasons never become new columns or comments in the official template. CSV fields are escaped against spreadsheet formula injection.

The user may opt to remember the output folder. This stores only a folder string using the native Qt settings mechanism. Clear that preference using the platform's application-settings facilities if needed. Source and packaged validation use a private INI path inside their supplied result directory and synthetic fixtures only.

The OS, Excel, antivirus, backup, and cloud-sync tools may maintain their own histories. Choose approved local storage. Do not publish real inputs, exported student records, correction reports, screenshots, or logs in public issues or CI. All committed fixtures are generated from fictional records; no academic files are committed.
