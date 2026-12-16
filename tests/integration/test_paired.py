"""Synthetic indexed worksheet with one formatted Code/Minutes pair per student."""

from struct import pack, unpack_from

import pytest
import xlrd
import xlwt
from xlwt.CompoundDoc import XlsDoc

from attendance_transfer.excel.biff import (
    records,
    patch_stream,
    workbook_stream,
    preflight_template,
)
from attendance_transfer.excel.paired import container_bytes
from attendance_transfer.excel.readers import read_template
from attendance_transfer.excel.writer import validate_output


def record(op, payload):
    return pack("<HH", op, len(payload)) + payload


def indexed_sheet():
    book = xlwt.Workbook()
    sheet = book.add_sheet("Attendance")
    style = xlwt.easyxf("align: horiz center;")
    for row in range(4):
        sheet.write(row, 0, "Example")
    sheet.write(3, 2, "16/12")
    sheet.write(4, 2, "Code")
    sheet.write(4, 3, "Minutes")
    for row in range(5, 26):
        sheet.write(row, 0, str(9900000 + row))
        sheet.write(row, 1, "Example")
        sheet.write(row, 2, None, style)
        sheet.write(row, 3, None, style)
    raw = book.get_biff_data()
    parts = list(records(raw))
    base = next(off for off, op, _ in parts if op == 0x208)
    bof = next(off for off, op, _ in parts if op == 0x809 and off)
    prefix = raw[: bof + 20]
    middle = raw[bof + 20 : base]
    rows = []
    groups = []
    for off, op, payload in parts:
        if off < base:
            continue
        if op == 0x208:
            rows.append(record(op, payload))
            groups.append(b"")
        elif op in {0xFD, 0xBE}:
            groups[-1] += record(op, payload)
        else:
            tail = raw[off:]
            break
    rowdata = b"".join(rows)
    block = rowdata + b"".join(groups)
    db = record(
        0xD7,
        pack("<IH", len(block), len(rowdata) - 20)
        + b"".join(pack("<H", len(g)) for g in groups[:-1]),
    )
    idx = record(0x20B, pack("<5I", 0, 0, len(rows), 0, base + 24 + len(block)))
    return prefix + idx + middle + block + db + tail


def test_paired_workbook_roundtrip(tmp_path):
    original = tmp_path / "input.xls"
    target = tmp_path / "output.xls"
    data = indexed_sheet()
    XlsDoc().save(str(original), data)
    name, raw = workbook_stream(original)
    edits = {
        (r, c): v
        for r in range(5, 26)
        for c, v in [(2, "Y" if r < 22 else "N"), (3, 120 if r < 22 else 0)]
    }
    out, _ = patch_stream(raw, edits)
    db = next(off for off, op, _ in records(out) if op == 0xD7)
    idx = next(body for _, op, body in records(out) if op == 0x20B)
    assert unpack_from("<I", idx, 16)[0] == db
    assert len(out) == len(raw) + 294
    target.write_bytes(container_bytes(original.read_bytes(), name, out))
    assert xlrd.open_workbook(target).sheet_by_index(0).cell_value(25, 2) == "N"
    assert validate_output(original, target, edits)["changed_cells"] == 42
    assert not preflight_template(read_template(original))["16/12"]


def test_partial_pair_rejected():
    with pytest.raises(ValueError):
        patch_stream(indexed_sheet(), {(5, 2): "Y"})


def test_inconsistent_offsets_rejected():
    data = bytearray(indexed_sheet())
    index = next(off for off, op, _ in records(data) if op == 0x20B)
    data[index + 20] ^= 1
    with pytest.raises(ValueError):
        patch_stream(bytes(data), {(5, 2): "Y", (5, 3): 120})
