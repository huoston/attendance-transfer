"""Narrow BIFF8 support for paired code/minutes blanks in indexed single-sheet templates."""

import io
import struct
import olefile


def require(ok):
    if not ok:
        raise ValueError("Unsupported paired blank layout or workbook index.")


def expand(data, cells, changes, records):
    parts = list(records(data))
    bounds = [p for _, op, p in parts if op == 0x85]
    require(len(bounds) == 1 and bounds[0][5] == 0)
    start = struct.unpack_from("<I", bounds[0])[0]
    indexes = [(o, p) for o, op, p in parts if op == 0x20B]
    dbs = [(o, p) for o, op, p in parts if op == 0xD7]
    require(len(indexes) == len(dbs) == 1 and len(indexes[0][1]) == 20)
    index, header = indexes[0]
    db, block = dbs[0]
    require(start < index < db and struct.unpack_from("<I", header, 16)[0] == db)
    require(parts[-1][1] == 10 and not any(data[parts[-1][0] + 4 :]))
    rows = [(o, struct.unpack_from("<H", p)[0]) for o, op, p in parts if op == 0x208]
    require(1 <= len(rows) <= 32 and len(block) == 4 + 2 * len(rows))
    require(db - rows[0][0] == struct.unpack_from("<I", block)[0])
    first = {}
    for (r, c), (off, op, payload, member) in cells.items():
        first[r] = min(first.get(r, off), off)
    pointer = rows[0][0] + 20
    for n, (off, r) in enumerate(rows):
        require(off == rows[0][0] + 20 * n and r in first)
        pointer += struct.unpack_from("<H", block, 4 + n * 2)[0]
        require(pointer == first[r] and pointer < db)
    edits = {}
    for key in changes:
        require(key in cells)
        off, op, payload, _ = cells[key]
        require(op == 0xBE and len(payload) == 10 and first[key[0]] <= off < db)
        r, c, xf1, xf2, last = struct.unpack("<5H", payload)
        require(
            r in first and last < 256 and c + 1 == last and key in ((r, c), (r, last))
        )
        code, minutes = changes.get((r, c)), changes.get((r, last))
        require(code in ("Y", "N") and type(minutes) is int and 0 <= minutes <= 1440)
        label = struct.pack("<6HB", 0x204, 10, r, c, xf1, 1, 0) + code.encode("ascii")
        number = struct.pack("<5HI", 0x27E, 10, r, last, xf2, 4 * minutes + 2)
        edits[off] = label + number
    require(2 * len(edits) == len(changes))
    result = bytearray(data)
    growth = 14 * len(edits)
    struct.pack_into("<I", result, index + 20, db + growth)
    struct.pack_into("<I", result, db + 4, db + growth - rows[0][0])
    pointer = rows[0][0] + 20
    for n, (_, r) in enumerate(rows):
        pos = first[r] + 14 * sum(o < first[r] for o in edits)
        require(0 <= pos - pointer <= 65535)
        struct.pack_into("<H", result, db + 8 + 2 * n, pos - pointer)
        pointer = pos
    for off in sorted(edits, reverse=True):
        result[off : off + 14] = edits[off]
    return bytes(result), [
        (o + 14 * i, o + 14 * i + 28) for i, o in enumerate(sorted(edits))
    ]


def container_bytes(original, name, stream):
    """Append sectors only in CFB v3 files with spare entries in a single FAT."""
    target = io.BytesIO(original)
    with olefile.OleFileIO(target, write_mode=True) as ole:
        old = ole.get_size(name)
        if old == len(stream):
            ole.write_stream(name, stream)
            return target.getvalue()
        require(
            old >= 4096
            and old < len(stream)
            and ole.sectorsize == 512
            and len(original) % 512 == 0
        )
        require(struct.unpack_from("<I", original, 44)[0] == 1)
        fat = 512 * (1 + struct.unpack_from("<I", original, 76)[0])
        require(512 <= fat and fat + 512 <= len(original))
        idx = ole._find(name)
        require(0 < idx < 4 and ole.first_dir_sector < len(ole.fat))
        entry = 512 * (1 + ole.first_dir_sector) + 128 * idx
        require(struct.unpack_from("<Q", original, entry + 120)[0] == old)
        sid = ole.direntries[idx].isectStart
        chain = []
        for _ in range((old + 511) // 512):
            require(
                sid < len(ole.fat)
                and sid != ole.first_dir_sector
                and sid != fat // 512 - 1
                and sid not in chain
            )
            chain.append(sid)
            sid = ole.fat[sid]
        require(sid == 0xFFFFFFFE)
        count = len(original) // 512 - 1
        more = (len(stream) + 511) // 512 - len(chain)
        require(count + more <= 128)
        out = bytearray(original)
        for sid in range(count, count + more):
            require(struct.unpack_from("<I", original, fat + 4 * sid)[0] == 0xFFFFFFFF)
            struct.pack_into("<I", out, fat + 4 * chain[-1], sid)
            struct.pack_into("<I", out, fat + 4 * sid, 0xFFFFFFFE)
            out.extend(bytes(512))
            chain.append(sid)
        struct.pack_into("<Q", out, entry + 120, len(stream))
        for i, sid in enumerate(chain):
            chunk = stream[i * 512 : i * 512 + 512]
            pos = (sid + 1) * 512
            out[pos : pos + len(chunk)] = chunk
        return bytes(out)
