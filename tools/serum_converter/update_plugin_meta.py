#!/usr/bin/env python3
"""Refresh vendor/plugin_meta.json from the current plugin.json + skins/parameters.json.

Needed for standalone XPL generation (no SDK/native build): the XPL fingerprint
includes the plugin version and all parameter definitions, so run this after a
version bump or parameter change.  CI runs it before packaging the converter.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
META = HERE / "vendor" / "plugin_meta.json"


def plugin_uid(manifest):
    uid = manifest.get("uid")
    if isinstance(uid, bool):
        return 0
    if isinstance(uid, int):
        return uid & 0xFFFFFFFF
    if not isinstance(uid, str):
        return 0
    text = uid.strip()
    if text.lower().startswith("0x") and len(text) > 2 and len(text) <= 10 and re.fullmatch(r"[0-9a-fA-F]+", text[2:]):
        return int(text[2:], 16) & 0xFFFFFFFF
    if text and len(text) <= 10 and text.isdigit():
        return int(text) & 0xFFFFFFFF
    if len(text) == 4 and all(0x20 <= ord(c) < 0x7F for c in text):
        return (ord(text[0]) << 24 | ord(text[1]) << 16 | ord(text[2]) << 8 | ord(text[3])) & 0xFFFFFFFF
    return 0


def fingerprint(manifest, params):
    def f(v):
        return "%.6g" % float(v)
    body = {
        "uid": plugin_uid(manifest), "name": manifest["name"], "manufacturer": manifest["manufacturer"],
        "version": str(manifest.get("version", "")), "category": str(manifest.get("category", "")),
        "instrument": str(manifest.get("kind", "")).lower() != "effect",
        "in": manifest.get("numInputs", 0), "out": manifest.get("numOutputs", 2),
        "params": [[p["id"], p["kind"], f(p["min"]), f(p["max"]), f(p["default"]), f(p["skew"]),
                    bool(p["log"]), list(p.get("choices", []))] for p in params],
    }
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]


def main():
    manifest = json.load(open(ROOT / "mpc-plugin" / "AURIXON" / "plugin.json", encoding="utf-8"))
    params = json.load(open(ROOT / "mpc-plugin" / "AURIXON" / "skins" / "parameters.json", encoding="utf-8"))["parameters"]
    old = json.load(open(META, encoding="utf-8")) if META.exists() else {}
    meta = {
        "manifest": manifest,
        "uid": plugin_uid(manifest),
        "fingerprint": fingerprint(manifest, params),
        "vst_version": old.get("vst_version", 1000),
        "num_programs": old.get("num_programs", 1),
        "params": [[p["id"], p["default"]] for p in params],
        "factory_count": 15,
    }
    META.parent.mkdir(parents=True, exist_ok=True)
    json.dump(meta, open(META, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("plugin_meta.json updated: version %s, uid %s, fingerprint %s, %d params" % (
        manifest.get("version"), meta["uid"], meta["fingerprint"], len(meta["params"])))


if __name__ == "__main__":
    main()
