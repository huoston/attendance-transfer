# Workbook compatibility

## Student identity in 2.0.4

[RMIT Vietnam IT](https://www.rmit.edu.vn/students/support/it-support) documents student IDs at `rmit.edu.vn`. [RMIT ID and password](https://www.rmit.edu.au/students/support-services/it-support-systems/id-password) documents `student.rmit.edu.au` for students and `rmit.edu.au` for staff. The [partner institute guide](https://www.rmit.edu.au/students/my-course/enrolment/enrol-partner-institute) covers enrollment outside Australia. The same offline checks apply to exchange students. No country or nationality is inferred.

The exact student domain and an ASCII digit string with an optional S or s are required. Numeric-only addresses are accepted as input variants. Outer whitespace is trimmed. Internal separators and lookalike domains fail. Text IDs retain leading zeros. Excel numeric cells must be whole numbers within 15 digits. The roster determines enrollment. An otherwise valid ID outside the roster is reported separately and never creates a student. Email syntax alone cannot establish mailbox ownership.

For an additional domain, first document an official student-ID-based format here. Add the exact ASCII domain to `STUDENT_DOMAINS` in core/attendance.py and add positive, lookalike, conflict, and roster tests in tests/regression/test_international.py. Never use substring or wildcard matching.

## Workbook handling since 2.0.2

Some Microsoft Forms workbooks declare an incorrect worksheet dimension, including `A1:A1`, while their XML contains many rows and columns. The canonical streaming reader resets its in-memory dimension bounds and reads the actual cells. It does not save or modify the input. The same reader is used for import, analysis, and the writer's security reread. Empty, missing-column, duplicate-column, and corrupt-content errors remain distinct; incorrect dimension metadata is recovered quietly when the actual structure is valid.

Required headers are Email, Start time, and Completion time. Matching is exact after conservative Unicode NFKC normalization, outer whitespace/BOM removal, whitespace collapsing, and case folding. No fuzzy column matching or substitution of Start time for Completion time occurs. Additional question columns are ignored. A recognized declared ID that conflicts with the email ID requires explicit resolution. Multiple recognized ID columns are ambiguous and rejected.

Existing minutes may be a nonnegative integer, a finite whole-valued numeric cell, or an ASCII digit string after trimming outer whitespace. Examples: `150`, `150.0`, `"150"`, `" 150 "`, `"0015"`, and `"0"`. Fractional values, signs in text, exponent notation, units, comma decimals, booleans, NaN, Infinity, and non-ASCII digit strings are not silently coerced. Blank, `--`, explicit zero, valid minutes, and invalid values are distinct semantic states. Code/minutes consistency and class duration still apply.

Normalization never rewrites the workbook by itself. The raw cell representation remains in the review provenance. If the final Y/N code and minutes are academically equivalent, the original text cell and its bytes stay intact, including leading zeros and spaces. A manual change that actually changes attendance uses the existing conservative BIFF8 patch and is independently reread. Other dates, shared strings, styles, formulas, workbook streams, and unauthorized bytes remain protected.

BLANK/MULBLANK, target formulas, and record encodings that cannot be changed at the same size remain blocked. No Excel/COM/LibreOffice dependency or workbook reconstruction was introduced. Successful synthetic validation is not certification of institutional import; verify an approved small real-world import before production use.
