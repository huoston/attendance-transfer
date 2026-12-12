"""Generate and export the two-date regression using fictional records only."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import xlrd

from attendance_transfer.core.attendance import build_review
from attendance_transfer.core.models import ClassConfig
from attendance_transfer.excel.readers import read_forms, read_template, sha256
from attendance_transfer.excel.writer import export_attendance
from tests.factories import make_critical_inputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, help="Read an existing synthetic fixture directory without changing it")
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    if args.inputs:
        marker = args.inputs / "synthetic_fixture.json"
        if not marker.is_file() or not json.loads(marker.read_text(encoding="utf-8")).get("synthetic_only"):
            raise ValueError("Existing inputs must be explicitly marked synthetic fixtures.")
        template_path, forms = args.inputs / "synthetic_template.xls", args.inputs / "synthetic_forms.xlsx"
    else:
        template_path, forms = make_critical_inputs(folder / "inputs")
    template = read_template(template_path)
    rows, _ = build_review(template, read_forms(forms), {day: ClassConfig() for day in template.dates})
    result = {"scenario": "Five students; valid 3/12; unknown-only 10/12", "input_hashes": [sha256(template_path), sha256(forms)]}
    try:
        output, validation = export_attendance(template, rows, {"3/12", "10/12"}, folder / "both_dates", forms, sha256(forms))
        sheet = xlrd.open_workbook(output).sheet_by_index(0)
        result.update(blocked=False, invalid_date_codes=[sheet.cell_value(row, 4) for row in range(5, 10)], invalid_date_minutes=[sheet.cell_value(row, 5) for row in range(5, 10)])
    except ValueError as error:
        result.update(blocked=True, error=str(error))
    output, validation = export_attendance(template, rows, {"3/12"}, folder / "valid_date_only", forms, sha256(forms))
    sheet = xlrd.open_workbook(output).sheet_by_index(0)
    result["valid_only_invalid_date_codes"] = [sheet.cell_value(row, 4) for row in range(5,10)]
    result["valid_only_validation"] = validation
    result["inputs_unchanged"] = result["input_hashes"] == [sha256(template_path), sha256(forms)]
    (folder / "reproduction.json").write_text(json.dumps(result,indent=2), encoding="utf-8")
    print(json.dumps(result,indent=2))
    return 0 if result["blocked"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
