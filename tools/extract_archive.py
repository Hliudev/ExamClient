#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inspect an ExamClient.exe PyInstaller one-dir archive (read-only).

Usage:
  python tools/extract_archive.py ExamClient.exe
  python tools/extract_archive.py ExamClient.exe --dump-dir extracted

Running it with CPython 3.12 allows --dump-dir to also unpack PYZ modules
into .pyc files (bytecode from a 3.12 build cannot be unmarshalled by other
Python versions).
"""

import argparse
import json
import marshal
import os
import struct
import sys
import zlib

MAGIC = b"MEI\x0c\x0b\x0a\x0b\x0e"


def parse(data):
    idx = data.rfind(MAGIC)
    if idx < 0:
        raise SystemExit("PyInstaller cookie not found")
    _, pkg_len, toc_off, toc_len, pyver = struct.unpack("!8siiii", data[idx:idx + 24])
    pylib = data[idx + 24:idx + 88].split(b"\0")[0].decode("ascii", "replace")
    base = idx + 88 - pkg_len
    raw = data[base + toc_off: base + toc_off + toc_len]

    entries = []
    off = 0
    while off < len(raw):
        elen, eoff, dlen, ulen, cflag, typ = struct.unpack("!iIIIBc", raw[off:off + 18])
        name = raw[off + 18:off + elen].split(b"\0")[0].decode("utf-8")
        blob = data[base + eoff: base + eoff + dlen]
        payload = zlib.decompress(blob) if cflag else blob
        entries.append({"name": name, "type": typ.decode("ascii", "replace"),
                        "offset": eoff, "compressed": dlen, "size": ulen,
                        "cflag": cflag, "payload": payload})
        off += elen
    return {"base": base, "pyver": pyver, "pylib": pylib,
            "archive_size": pkg_len, "entries": entries}


def dump_pyz(pyz_raw, out_dir):
    if pyz_raw[:4] != b"PYZ\0":
        raise SystemExit("not a PYZ archive")
    toc_off = struct.unpack("!i", pyz_raw[8:12])[0]
    toc_obj = marshal.loads(pyz_raw[toc_off:])
    modules = []
    for name, (typ, off, ln) in toc_obj:
        blob = pyz_raw[off:off + ln]
        try:
            code = marshal.loads(zlib.decompress(blob))
        except Exception:
            continue
        path = os.path.join(out_dir, "modules", name + ".pyc")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(importlib_magic() + b"\0" * 12 + marshal.dumps(code))
        modules.append({"name": name, "code_size": len(marshal.dumps(code)),
                        "doc": (code.co_consts[0][:120] if code.co_consts and isinstance(code.co_consts[0], str) else "")})
    return modules


def importlib_magic():
    import importlib.util
    return importlib.util.MAGIC_NUMBER


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exe")
    ap.add_argument("--dump-dir")
    args = ap.parse_args()

    data = open(args.exe, "rb").read()
    info = parse(data)
    print("CArchive base=%d size=%d pyver=%d pylib=%s" % (info["base"], info["archive_size"], info["pyver"], info["pylib"]))
    for e in info["entries"]:
        print("  %-36s type=%s offset=%-8d compressed=%-8d size=%d" %
              (e["name"], e["type"], e["offset"], e["compressed"], e["size"]))

    if args.dump_dir:
        os.makedirs(args.dump_dir, exist_ok=True)
        for e in info["entries"]:
            if e["name"] == "main":
                with open(os.path.join(args.dump_dir, "main.pyc"), "wb") as f:
                    f.write(importlib_magic() + b"\0" * 12 + e["payload"])
            elif e["name"].endswith(".pyz"):
                with open(os.path.join(args.dump_dir, "archive.pyz"), "wb") as f:
                    f.write(e["payload"])
                if sys.version_info[:2] != (12, info["pyver"] % 100):
                    print("note: PYZ module decompilation needs CPython %d.%d, skipping" % (info["pyver"] // 100, info["pyver"] % 100))
                else:
                    mods = dump_pyz(e["payload"], args.dump_dir)
                    with open(os.path.join(args.dump_dir, "pyz_modules.json"), "w", encoding="utf-8") as f:
                        json.dump(mods, f, ensure_ascii=False, indent=1)
                    print("dumped %d PYZ modules" % len(mods))


if __name__ == "__main__":
    main()
