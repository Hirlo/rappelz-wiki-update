#!/usr/bin/env python3
"""
Phase 1: Decode data.000 from /data2/Rappelz/Rappelz_FR.zip and extract
relevant .rdb files (strings, skills, skilltrees, states, creatures, jobs)
and optionally skill icons.
"""

import json
import os
import struct
import sys
import zipfile
from pathlib import Path

ZIP_PATH = Path("/data2/Rappelz/Rappelz_FR.zip")
OUT_DIR = Path(__file__).resolve().parent.parent / "extracted"
RDB_DIR = OUT_DIR / "rdb"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# From XOREn.cpp (szResourceEncodeKey)
XOR_KEY = bytes([
    0x77, 0xe8, 0x5e, 0xec, 0xb7, 0x4e, 0xc1, 0x87, 0x4f, 0xe6, 0xf5, 0x3c, 0x1f, 0xb3, 0x15, 0x43,
    0x6a, 0x49, 0x30, 0xa6, 0xbf, 0x53, 0xa8, 0x35, 0x5b, 0xe5, 0x9e, 0x0e, 0x41, 0xec, 0x22, 0xb8,
    0xd4, 0x80, 0xa4, 0x8c, 0xce, 0x65, 0x13, 0x1d, 0x4b, 0x08, 0x5a, 0x6a, 0xbb, 0x6f, 0xad, 0x25,
    0xb8, 0xdd, 0xcc, 0x77, 0x30, 0x74, 0xac, 0x8c, 0x5a, 0x4a, 0x9a, 0x9b, 0x36, 0xbc, 0x53, 0x0a,
    0x3c, 0xf8, 0x96, 0x0b, 0x5d, 0xaa, 0x28, 0xa9, 0xb2, 0x82, 0x13, 0x6e, 0xf1, 0xc1, 0x93, 0xa9,
    0x9e, 0x5f, 0x20, 0xcf, 0xd4, 0xcc, 0x5b, 0x2e, 0x16, 0xf5, 0xc9, 0x4c, 0xb2, 0x1c, 0x57, 0xee,
    0x14, 0xed, 0xf9, 0x72, 0x97, 0x22, 0x1b, 0x4a, 0xa4, 0x2e, 0xb8, 0x96, 0xef, 0x4b, 0x3f, 0x8e,
    0xab, 0x60, 0x5d, 0x7f, 0x2c, 0xb8, 0xad, 0x43, 0xad, 0x76, 0x8f, 0x5f, 0x92, 0xe6, 0x4e, 0xa7,
    0xd4, 0x47, 0x19, 0x6b, 0x69, 0x34, 0xb5, 0x0e, 0x62, 0x6d, 0xa4, 0x52, 0xb9, 0xe3, 0xe0, 0x64,
    0x43, 0x3d, 0xe3, 0x70, 0xf5, 0x90, 0xb3, 0xa2, 0x06, 0x42, 0x02, 0x98, 0x29, 0x50, 0x3f, 0xfd,
    0x97, 0x58, 0x68, 0x01, 0x8c, 0x1e, 0x0f, 0xef, 0x8b, 0xb3, 0x41, 0x44, 0x96, 0x21, 0xa8, 0xda,
    0x5e, 0x8b, 0x4a, 0x53, 0x1b, 0xfd, 0xf5, 0x21, 0x3f, 0xf7, 0xba, 0x68, 0x47, 0xf9, 0x65, 0xdf,
    0x52, 0xce, 0xe0, 0xde, 0xec, 0xef, 0xcd, 0x77, 0xa2, 0x0e, 0xbc, 0x38, 0x2f, 0x64, 0x12, 0x8d,
    0xf0, 0x5c, 0xe0, 0x0b, 0x59, 0xd6, 0x2d, 0x99, 0xcd, 0xe7, 0x01, 0x15, 0xe0, 0x67, 0xf4, 0x32,
    0x35, 0xd4, 0x11, 0x21, 0xc3, 0xde, 0x98, 0x65, 0xed, 0x54, 0x9d, 0x1c, 0xb9, 0xb0, 0xaa, 0xa9,
    0x0c, 0x8a, 0xb4, 0x66, 0x60, 0xe1, 0xff, 0x2e, 0xc8, 0x00, 0x43, 0xa9, 0x67, 0x37, 0xdb, 0x9c,
])

# From KFileNameCipher.cpp
DEC_TABLE = [
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    ord('!'), ord('d'), 0, ord('3'), ord('7'), ord('-'), ord('#'), ord('b'),
    ord('Z'), ord('G'), 0, ord('_'), ord('%'), ord('6'), ord(','), 0,
    ord('C'), ord('5'), ord('W'), ord('p'), ord('X'), ord('~'), ord('K'), ord('+'),
    ord('0'), ord('L'), 0, ord('y'), 0, ord('R'), 0, 0,
    ord('D'), ord('H'), ord('h'), ord('c'), ord('a'), ord('M'), ord('N'), ord('E'),
    ord('n'), ord('f'), ord('e'), ord('@'), ord('q'), ord('Y'), ord('\''), ord(')'),
    ord('4'), ord('o'), ord('S'), ord('F'), ord('}'), ord('i'), ord('8'), ord('P'),
    ord('('), ord(';'), ord('t'), ord('9'), 0, ord('2'), ord('='), ord('1'),
    ord('j'), ord('^'), ord('Q'), ord('{'), ord('g'), ord('.'), ord('l'), ord(' '),
    ord('V'), ord('u'), ord('B'), ord('['), ord('&'), ord(']'), ord('r'), ord('s'),
    ord('m'), ord('k'), ord('v'), ord('w'), ord('U'), ord('x'), ord('T'), ord('$'),
    ord('I'), ord('J'), ord('z'), ord('O'), 0, ord('A'), ord('`'), 0,
]

REF_TABLE = "^&T_Nsd{xo5v`rOYV+,iIU#kCJq8$'~L0P]FeBn-Au(pXHZhwDy2}agWG7K=bQ;SRt)46l@jE%9!c1[3fmMz"
MAGIC_DEPTH_NUMBER = 32


def _reverse_string_buggy(s: str) -> str:
    """Exact replica of ReverseString() in KFileNameCipher.cpp (note: strTemp is unused, only 2 swaps happen)."""
    chars = list(s)
    n = len(chars)
    i1 = int(n * 0.66)
    i2 = int(n * 0.33)
    chars[0], chars[i1] = chars[i1], chars[0]
    chars[1], chars[i2] = chars[i2], chars[1]
    return "".join(chars)


def _get_parity_char(s: str) -> str:
    key = sum(ord(c) for c in s) % len(REF_TABLE)
    return REF_TABLE[key]


def decode_filename(name: str) -> str:
    if len(name) < 4 or name.lower().endswith(".ogg"):
        return name
    inner = name[1:-1]
    if len(inner) < 2:
        return name
    test = _reverse_string_buggy(inner)
    if name[0] != _get_parity_char(test):
        return name
    depth = REF_TABLE.find(name[-1])
    if depth <= 0:
        return name
    out = []
    for ch in test:
        c = ord(ch)
        for _ in range(depth):
            if c >= len(DEC_TABLE) or DEC_TABLE[c] == 0:
                return name
            c = DEC_TABLE[c]
        out.append(chr(c))
        depth = (depth + c * 17 + 1) % MAGIC_DEPTH_NUMBER
        if depth == 0:
            depth = MAGIC_DEPTH_NUMBER
    return "".join(out)


def get_data_file_index(encoded_name: str, data_file_count: int = 8) -> int:
    """Exact replica of KPackingFileSystem::getFileHashKey (32-bit signed int)."""
    key = 0
    for ch in encoded_name:
        tmp = ord(ch)
        if 65 <= tmp <= 90:  # 'A'..'Z'
            tmp += 32
        key = ((key * 31 + tmp) & 0xFFFFFFFF)
        if key >= 0x80000000:
            key -= 0x100000000
    if key < 0:
        key = -key
    return (key % data_file_count) + 1


def xor_decode(buf: bytes) -> bytes:
    key = XOR_KEY
    return bytes(b ^ key[i & 0xFF] for i, b in enumerate(buf))


def parse_data000(raw: bytes) -> list[dict]:
    dec = xor_decode(raw)
    entries = []
    pos = 0
    total = len(dec)
    while pos < total:
        name_len = dec[pos]
        pos += 1
        if pos + name_len + 8 > total:
            break
        enc_name = dec[pos:pos + name_len].decode("latin1")
        pos += name_len
        offset, size = struct.unpack_from("<II", dec, pos)
        pos += 8
        dec_name = decode_filename(enc_name)
        data_idx = get_data_file_index(enc_name, 8)
        entries.append({
            "enc_name": enc_name,
            "name": dec_name,
            "data_file": f"data.{data_idx:03d}",
            "offset": offset,
            "size": size,
        })
    return entries


def main():
    RDB_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        raw_index = zf.read("data.000")
        entries = parse_data000(raw_index)
        print(f"Total entries in data.000: {len(entries)}")

        # Find all .rdb files
        rdb_entries = [e for e in entries if e["name"].lower().endswith(".rdb")]
        print(f"Total .rdb files found: {len(rdb_entries)}")
        for e in sorted(rdb_entries, key=lambda x: x["name"].lower()):
            print(f"  {e['name']:45s}  {e['data_file']}  offset={e['offset']:10d}  size={e['size']:10d}")

        # Save full index summary for .rdb and skill icons
        skill_icons = [
            e for e in entries
            if ("skill" in e["name"].lower() or "icon" in e["name"].lower())
            and e["name"].lower().endswith((".jpg", ".dds", ".png", ".tga"))
        ]
        print(f"Total icon/skill image files found: {len(skill_icons)}")

        with open(DATA_DIR / "data000_rdb_index.json", "w", encoding="utf-8") as f:
            json.dump(rdb_entries, f, indent=2, ensure_ascii=False)

        # Target RDBs to extract
        target_keywords = [
            "string", "skill", "state", "summon", "creature", "job", "pet", "monster", "item"
        ]
        to_extract = [
            e for e in rdb_entries
            if any(k in e["name"].lower() for k in target_keywords)
        ]

        # Group by data_file to avoid reopening large entries repeatedly
        by_pack: dict[str, list[dict]] = {}
        for e in to_extract:
            by_pack.setdefault(e["data_file"], []).append(e)

        for pack_name, items in sorted(by_pack.items()):
            print(f"\nExtracting {len(items)} .rdb files from {pack_name}...")
            # Stream through zip member in offset order
            items_sorted = sorted(items, key=lambda x: x["offset"])
            with zf.open(pack_name, "r") as pf:
                cur_pos = 0
                for item in items_sorted:
                    skip = item["offset"] - cur_pos
                    if skip < 0:
                        raise RuntimeError(f"Negative skip for {item['name']}")
                    # Read and discard skipped bytes in chunks
                    while skip > 0:
                        chunk = pf.read(min(skip, 4 * 1024 * 1024))
                        if not chunk:
                            raise EOFError(f"Unexpected EOF in {pack_name}")
                        skip -= len(chunk)
                        cur_pos += len(chunk)
                    raw_blob = pf.read(item["size"])
                    cur_pos += len(raw_blob)
                    # Check if XOR-encoded (RDB files in client usually start with a date like 202104xx after XOR or plain)
                    dec_blob = xor_decode(raw_blob)
                    # Detect whether plain or XOR'd by checking if bytes 0..7 look like YYYYMMDD
                    is_plain = raw_blob[:2] in (b"20", b"19") and raw_blob[:8].isdigit()
                    is_xor = dec_blob[:2] in (b"20", b"19") and dec_blob[:8].isdigit()
                    out_bytes = raw_blob if is_plain else (dec_blob if is_xor else raw_blob)
                    mode = "plain" if is_plain else ("xor" if is_xor else "raw_unknown")
                    out_path = RDB_DIR / item["name"]
                    out_path.write_bytes(out_bytes)
                    header_preview = out_bytes[:16]
                    print(f"  -> {item['name']:40s} ({len(out_bytes):9d} B, {mode}) hdr={header_preview!r}")


if __name__ == "__main__":
    main()
