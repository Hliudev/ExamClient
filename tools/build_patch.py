#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a patched ExamClient.exe by replacing only its PyInstaller `main` script entry.

Requirements:
  * CPython 3.12 x64 (the bytecode must match the target's python312.dll)
  * The original, unmodified ExamClient.exe of the supported build (v7.9.9)

No third-party packages are needed (standard library only).
"""

import argparse
import marshal
import os
import struct
import sys
import zlib

MAGIC = b"MEI\x0c\x0b\x0a\x0b\x0e"
SENTINEL = "ZX_ORIGINAL_MAIN_CODE_SENTINEL"

# Functions from the original `main` script whose code objects are replaced.
#   _ensure_cet_exclusion : original writes HKLM IFEO / runs Set-ProcessMitigation
#   _is_admin_win32      : original forces a UAC re-launch; the patch needs no admin
STUB_SOURCE = (
    "def _ensure_cet_exclusion():\n"
    "    return False\n"
    "def _is_admin_win32():\n"
    "    return True\n"
)


def parse_carchive(data):
    """Return (base, entries, pyver, pylib) for the last PyInstaller CArchive in the file."""
    idx = data.rfind(MAGIC)
    if idx < 0:
        raise SystemExit("PyInstaller archive cookie not found")
    magic, pkg_len, toc_off, toc_len, pyver = struct.unpack("!8siiii", data[idx:idx + 24])
    pylib = data[idx + 24:idx + 88].split(b"\0")[0]
    base = idx + 88 - pkg_len
    toc_raw = data[base + toc_off: base + toc_off + toc_len]

    entries = []
    off = 0
    while off < len(toc_raw):
        elen, eoff, dlen, ulen, cflag, typ = struct.unpack("!iIIIBc", toc_raw[off:off + 18])
        name = toc_raw[off + 18:off + elen].split(b"\0")[0].decode("utf-8")
        raw = data[base + eoff: base + eoff + dlen]
        payload = zlib.decompress(raw) if cflag else raw
        entries.append({
            "name": name, "typ": typ, "cflag": cflag,
            "ulen": ulen, "payload": payload,
        })
        off += elen
    return base, entries, pyver, pylib


def replace_main_stubs(orig_main):
    """Substitute selected nested code objects of the original main module."""
    stub_mod = compile(STUB_SOURCE, "main.py", "exec")
    stubs = {c.co_name: c for c in stub_mod.co_consts if isinstance(c, type(stub_mod))}
    if set(stubs) != {"_ensure_cet_exclusion", "_is_admin_win32"}:
        raise SystemExit("unexpected stub layout")

    new_consts = []
    hits = set()
    for c in orig_main.co_consts:
        if isinstance(c, type(orig_main)) and c.co_name in stubs:
            new_consts.append(stubs[c.co_name])
            hits.add(c.co_name)
        else:
            new_consts.append(c)
    if hits != set(stubs):
        raise SystemExit("expected functions not found in original main: %s" % (set(stubs) - hits))
    return orig_main.replace(co_consts=tuple(new_consts))


def build_wrapper(patched_main, wrapper_path):
    src = open(wrapper_path, "r", encoding="utf-8").read()
    code = compile(src, "main.py", "exec")
    consts = list(code.co_consts)
    hits = [i for i, c in enumerate(consts) if c == SENTINEL]
    if len(hits) != 1:
        raise SystemExit("sentinel constant not found exactly once in wrapper")
    consts[hits[0]] = patched_main
    return code.replace(co_consts=tuple(consts))


def rebuild(original_data, base, entries, pyver, pylib, out_path):
    blob = bytearray()
    toc = bytearray()
    for e in entries:
        if e["cflag"]:
            cdata = zlib.compress(e["payload"], 9)
        else:
            cdata = e["payload"]
        eoff = len(blob)
        blob += cdata
        name_b = e["name"].encode("utf-8") + b"\0"
        elen = (18 + len(name_b) + 15) & ~15
        rec = struct.pack("!iIIIBc", elen, eoff, len(cdata), e["ulen"], e["cflag"], e["typ"]) + name_b
        toc += rec + b"\0" * (elen - len(rec))

    tocoff = len(blob)
    pkg_len = len(blob) + len(toc) + 88

    prefix = bytearray(original_data[:base])
    pe = struct.unpack_from("<I", prefix, 0x3C)[0]
    opt = pe + 24
    if struct.unpack_from("<H", prefix, opt)[0] != 0x20B:
        raise SystemExit("unexpected PE format (expected PE32+)")
    # Drop the now-invalid Authenticode signature directory and stale checksum.
    struct.pack_into("<II", prefix, opt + 112 + 4 * 8, 0, 0)
    struct.pack_into("<I", prefix, opt + 64, 0)

    cookie = struct.pack("!8siiii64s", MAGIC, pkg_len, tocoff, len(toc), pyver, pylib.ljust(64, b"\0"))
    out = bytes(prefix) + bytes(blob) + bytes(toc) + cookie
    with open(out_path, "wb") as f:
        f.write(out)
    return len(out)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Patch ExamClient.exe (replace main script entry only)")
    ap.add_argument("--original", required=True, help="path to original ExamClient.exe (v7.9.9)")
    ap.add_argument("--output", default="ExamClient.patched.exe", help="output exe path")
    ap.add_argument("--wrapper", default=os.path.join(here, "..", "src", "examclient_patch_main.py"),
                    help="wrapper script source")
    args = ap.parse_args()

    if sys.version_info[:2] != (3, 12):
        raise SystemExit("must run under CPython 3.12 (found %d.%d)" % sys.version_info[:2])

    original = open(args.original, "rb").read()
    base, entries, pyver, pylib = parse_carchive(original)
    main_entries = [e for e in entries if e["name"] == "main" and e["typ"] == b"s"]
    if len(main_entries) != 1:
        raise SystemExit("`main` script entry not found in archive")

    orig_main = marshal.loads(main_entries[0]["payload"])
    if orig_main.co_name != "<module>":
        raise SystemExit("unexpected main code object")
    patched_main = replace_main_stubs(orig_main)
    wrapper_code = build_wrapper(patched_main, args.wrapper)
    wrapper_raw = marshal.dumps(wrapper_code)

    e_main = main_entries[0]
    e_main["payload"] = wrapper_raw
    e_main["ulen"] = len(wrapper_raw)

    size = rebuild(original, base, entries, pyver, pylib, args.output)
    print("patched -> %s (%d bytes)" % (args.output, size))


if __name__ == "__main__":
    main()
