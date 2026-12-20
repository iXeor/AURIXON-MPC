#!/usr/bin/env python3
"""CI guard: every change must increment the plugin version; tags must match it.

Usage:
    python tools/check_version.py --base <git-ref>   # PR / push to main
    python tools/check_version.py --tag mpc-v1.0.1   # tag / release builds
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REL = "mpc-plugin/AURIXON/plugin.json"
MANIFEST = ROOT / REL


def parse(v: str):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", (v or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="base commit/ref to compare the version against")
    ap.add_argument("--tag", help="release tag expected to be mpc-v<version>")
    args = ap.parse_args()
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    version = str(data.get("version", ""))
    new = parse(version)
    if new is None:
        print("::error::plugin.json version is not MAJOR.MINOR.PATCH: %r" % version)
        return 1
    print("plugin.json version: %s" % version)

    if args.tag:
        expected = "mpc-v" + version
        if args.tag != expected:
            print("::error::tag %r does not match plugin.json version %s (expected %s)" % (args.tag, version, expected))
            return 1
        print("tag matches plugin version: %s" % args.tag)

    if args.base and re.fullmatch(r"[0-9a-fA-F]{40}", args.base or "") and set(args.base) != {"0"}:
        try:
            old_raw = subprocess.check_output(["git", "show", "%s:%s" % (args.base, REL)],
                                              cwd=str(ROOT), stderr=subprocess.DEVNULL)
            old = str(json.loads(old_raw.decode("utf-8")).get("version", ""))
        except Exception as e:
            print("::warning::could not read base version from %s (%s); skipping version-bump check" % (args.base, e))
        else:
            old_t = parse(old)
            if old_t is not None:
                print("base version: %s" % old)
                if new <= old_t:
                    print("::error::plugin version was not increased (%s -> %s). "
                          "Run: python tools/bump_version.py" % (old, version))
                    return 1
                print("version increased: %s -> %s" % (old, version))
    return 0


if __name__ == "__main__":
    sys.exit(main())
