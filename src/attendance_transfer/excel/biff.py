"""BIFF8 fixed-length edits and guarded expansion of indexed paired blanks."""
import struct
from pathlib import Path

import olefile


def workbook_stream(path: Path) -> tuple[str, bytes]:
    with olefile.OleFileIO(path) as container:
        if any("signature" in "/".join(parts).lower() for parts in container.listdir()):
            raise ValueError("Digitally signed workbooks cannot be edited without invalidating their signature.")
        name = "Workbook" if container.exists("Workbook") else "Book"
        return name, container.openstream(name).read()


def records(data: bytes):
    offset = 0
    while offset + 4 <= len(data):
        opcode, size = struct.unpack_from("<HH", data, offset)
        if opcode == size == 0:
            break
        if offset + 4 + size > len(data):
            raise ValueError("Malformed BIFF8 record length.")
        yield offset, opcode, data[offset + 4:offset + 4 + size]
        offset += size + 4


def cell_records(data: bytes) -> dict[tuple[int, int], tuple[int, int, bytes, int | None]]:
    globals_records = list(records(data))
    if any(opcode == 0x002F for _, opcode, _ in globals_records):
        raise ValueError("Encrypted templates are unsupported.")
    bounds = [struct.unpack_from("<I", payload)[0] for _, opcode, payload in globals_records if opcode == 0x0085 and len(payload) >= 6 and payload[5] == 0]
    if not bounds:
        raise ValueError("Workbook has no worksheet directory.")
    first = bounds[0]
    result = {}
    for relative, opcode, payload in records(data[first:]):
        offset = first + relative
        if opcode == 0x000A:
            break
        if opcode in {0x00FD, 0x0204, 0x027E, 0x0203, 0x0201, 0x0006, 0x0205} and len(payload) >= 6:
            row, col = struct.unpack_from("<HH", payload)
            result[(row, col)] = offset, opcode, payload, None
        elif opcode == 0x00BD:  # MULRK: separate XF and RK for each adjacent number
            row, first_col = struct.unpack_from("<HH", payload)
            last_col = struct.unpack_from("<H", payload, len(payload) - 2)[0]
            if len(payload) != 6 + 6 * (last_col - first_col + 1):
                raise ValueError("Malformed MULRK record.")
            for col in range(first_col, last_col + 1):
                result[(row, col)] = offset, opcode, payload, 4 + 6 * (col - first_col)
        elif opcode == 0x00BE and len(payload) >= 6:  # MULBLANK
            row, first_col = struct.unpack_from("<HH", payload)
            last_col = struct.unpack_from("<H", payload, len(payload) - 2)[0]
            for col in range(first_col, last_col + 1):
                result[(row, col)] = offset, opcode, payload, None
    return result


def patch_stream(original: bytes, changes: dict[tuple[int, int], str | int]) -> tuple[bytes, list[tuple[int, int]]]:
    cells = cell_records(original)
    if any(key in cells and cells[key][1] == 0xBE for key in changes):
        from .paired import expand
        pairs = {key: value for key, value in changes.items()
                 if key in cells and cells[key][1] == 0xBE}
        fixed = {key: value for key, value in changes.items() if key not in pairs}
        base, _ = patch_stream(original, fixed) if fixed else (original, [])
        return expand(base, cells, pairs, records)
    patched = bytearray(original)
    ranges = []
    for key, value in changes.items():
        if key not in cells:
            raise ValueError(f"Cell R{key[0]+1}C{key[1]+1} has no supported existing BIFF record. Blank cells cannot be safely expanded; use an institutional template with -- placeholders.")
        offset, opcode, payload, member = cells[key]
        if opcode in {0x0201, 0x00BE}:
            raise ValueError(f"Cell R{key[0]+1}C{key[1]+1} is a formatted blank (BLANK/MULBLANK). It cannot be expanded safely; this template is not supported for attendance edits.")
        if opcode == 0x00BD and isinstance(value, int):
            start = offset + 4 + member + 2
            patched[start:start+4] = struct.pack("<I", (value << 2) | 2)
            ranges.append((start, start + 4))
            continue
        if opcode not in {0x00FD, 0x0204, 0x027E, 0x0203}:
            raise ValueError(f"Cell R{key[0]+1}C{key[1]+1} uses an unsupported or formula record. Export blocked to preserve the workbook.")
        prefix = payload[:6]
        if isinstance(value, int):
            if len(payload) == 10:
                new_opcode, replacement = 0x027E, prefix + struct.pack("<I", (value << 2) | 2)
            elif len(payload) == 14:
                new_opcode, replacement = 0x0203, prefix + struct.pack("<d", value)
            else:
                raise ValueError("Minutes cell uses an unsupported BIFF record size.")
        else:
            if value not in {"Y", "N"}:
                raise ValueError("Only Y and N may be written as attendance codes.")
            if len(payload) == 10:
                replacement = prefix + struct.pack("<HB", 1, 0) + value.encode("ascii")
            elif len(payload) == 11:
                replacement = prefix + struct.pack("<HB", 1, 1) + value.encode("utf-16le")
            else:
                raise ValueError("Code cell uses an unsupported BIFF record size.")
            new_opcode = 0x0204
        packed = struct.pack("<HH", new_opcode, len(replacement)) + replacement
        patched[offset:offset+len(packed)] = packed
        ranges.append((offset, offset + len(packed)))
    if len(patched) != len(original):
        raise ValueError("BIFF stream size changed unexpectedly.")
    return bytes(patched), ranges


def verify_stream(original: bytes, output: bytes, changes: dict) -> None:
    expected, _ = patch_stream(original, changes)
    if output != expected:
        raise ValueError("Post-export validation failed: unauthorized BIFF changes.")


def preflight_template(template) -> dict[str, tuple[str, ...]]:
    """Check target encodings without writing or reconstructing the workbook."""
    stream_name, data = workbook_stream(template.path)
    result = {}
    for day, columns in template.dates.items():
        errors = []
        samples = {(student.row, column): sample for student in template.students for column, sample in zip(columns, ("Y", 1))}
        try:
            probe, _ = patch_stream(data, samples)
            if len(probe) != len(data):
                from .paired import container_bytes
                container_bytes(template.path.read_bytes(), stream_name, probe)
        except ValueError as error:
            errors.append(str(error))
        result[day] = tuple(errors)
    return result
