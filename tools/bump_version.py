#!/usr/bin/env python3
"""Increment the MPC plugin version (mpc-plugin/AURIXON/plugin.json).

Every change should bump the version; CI enforces that the version in
plugin.json is greater than the base commit's version.  Release tags must be
`mpc-v<version>`.

Usage:
    python tools/bump_version.py            # patch (1.0.0 -> 1.0.1)
    python tools/bump_version.py --minor    # 1.0.1 -> 1.1.0
    python tools/bump_version.py --major    # 1.1.0 -> 2.0.0
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "mpc-plugin" / "AURIXON" / "plugin.json"


def parse(v: str) -> tuple[int, int, int]:
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", v.strip())
    if not m:
        raise SystemExit("plugin.json version must be MAJOR.MINOR.PATCH, got: %r" % v)
    return tuple(int(x) for x in m.groups())


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--major", action="store_true")
    g.add_argument("--minor", action="store_true")
    ap.add_argument("--print-only", action="store_true")
    args = ap.parse_args()
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    old = data.get("version", "0.0.0")
    major, minor, patch = parse(old)
    if args.major:
        major, minor, patch = major + 1, 0, 0
    elif args.minor:
        minor, patch = minor + 1, 0
    else:
        patch += 1
    new = "%d.%d.%d" % (major, minor, patch)
    if not args.print_only:
        data["version"] = new
        MANIFEST.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("plugin version: %s -> %s" % (old, new))


if __name__ == "__main__":
    main()
