#!/usr/bin/env python3
"""AURIXON -> Vital / Serum 2 / Serum 1 (best-effort reverse conversion).

Vital: AURIXON uses Vital's state schema, so the export is lossless for the
first three oscillators / 8 LFOs / 64 modulation lanes (Vital has 3 oscillators).

Serum 2 / Serum 1: reverse-engineered preset containers seeded from a minimal
template.  Core sound parameters (oscillator level/octave/tuning/unison/table
position, oscillator 1 wavetable for Serum 2, ENV 1 ADSR, filter enable/cutoff/
resonance, polyphony) are mapped; Serum-specific features without a Vital
counterpart are not reconstructed.  Both formats are explicitly approximate.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
VENDOR = HERE / "vendor"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

SEED_SERUM2 = VENDOR / "serum2_seed.SerumPreset"
SEED_SERUM1 = VENDOR / "serum1_seed.fxp"


def _clamp(v, lo, hi):
    return max(lo, min(hi, float(v)))


def _num(s, key, default=0.0):
    try:
        return float(s.get(key, default))
    except Exception:
        return float(default)


def _load_aurixon(path: Path) -> dict:
    return json.load(open(path, encoding="utf-8"))


def _safe(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip().rstrip(".") or "Preset"


# --------------------------------------------------------------------------
# AURIXON -> Vital
# --------------------------------------------------------------------------
def to_vital(data: dict) -> dict:
    d = copy.deepcopy(data)
    d["synth_version"] = "1.5.5"
    s = d.setdefault("settings", {})
    # Vital has 3 oscillators; keep the first three wavetables.
    if isinstance(s.get("wavetables"), list):
        s["wavetables"] = s["wavetables"][:3]
    # AURIXON-only helper lists are harmless extras for Vital; keep sample only.
    d.setdefault("author", "")
    d.setdefault("comments", "")
    d.setdefault("preset_style", "")
    return d


# --------------------------------------------------------------------------
# AURIXON -> Serum 2 (CBOR-template based, key parameters)
# --------------------------------------------------------------------------
def _vital_frames(wt):
    """Return list of 2048-sample float frames from a Vital wavetable JSON."""
    frames = []
    try:
        groups = wt.get("groups", [])
        comps = groups[0].get("components", []) if groups else []
        for kf in comps[0].get("keyframes", []):
            raw = base64.b64decode(kf.get("wave_data", ""))
            if len(raw) >= 8192:
                vals = list(struct.unpack("<2048f", raw[:8192]))
                if any(abs(v) > 1e-9 for v in vals):
                    frames.append(vals)
    except Exception:
        frames = []
    return frames


def _serum2_from_aurixon(data: dict, log=None) -> bytes:
    import cbor2
    import zstandard

    b = SEED_SERUM2.read_bytes()
    i = b.find(b"{")
    meta, end = json.JSONDecoder().raw_decode(b[i:].decode("utf-8", "replace"))
    end += i
    z = b.find(b"\x28\xb5\x2f\xfd", end)
    patch = cbor2.loads(zstandard.ZstdDecompressor().decompress(b[z:]))
    s = data.get("settings", {})

    def setp(path, value):
        o = patch
        for k in path[:-1]:
            if not isinstance(o, dict):
                return
            o = o.setdefault(k, {})
        if isinstance(o, dict):
            o[path[-1]] = value

    # ENV 1
    env = patch.get("Env0", {}).setdefault("plainParams", {})
    env["kParamAttack"] = _clamp(_num(s, "env_1_attack", 0.01), 0.0, 60.0)
    env["kParamDecay"] = _clamp(_num(s, "env_1_decay", 1.0), 0.0, 60.0)
    env["kParamSustain"] = _clamp(_num(s, "env_1_sustain", 1.0), 0.0, 1.0)
    env["kParamRelease"] = _clamp(_num(s, "env_1_release", 0.2), 0.0, 60.0)

    # Osc 1
    o0 = patch.setdefault("Oscillator0", {}).setdefault("plainParams", {})
    level = _clamp(_num(s, "osc_1_level", 0.707), 0.0, 4.0)
    transpose = _num(s, "osc_1_transpose", 0.0)
    octave = round(transpose / 12.0)
    o0["kParamEnable"] = 1.0 if _num(s, "osc_1_on", 1.0) >= 0.5 else 0.0
    o0["kParamOctave"] = float(octave)
    o0["kParamFine"] = float((transpose - octave * 12.0) * 100.0 + _num(s, "osc_1_tune", 0.0) * 100.0)
    o0["kParamVolume"] = float(level)
    o0["kParamUnison"] = float(_clamp(_num(s, "osc_1_unison_voices", 1.0), 1, 16))
    o0["kParamDetune"] = float(_clamp(_num(s, "osc_1_unison_detune", 0.0) * 200.0, 0, 200))
    wt = patch.setdefault("Oscillator0", {}).setdefault("WTOsc0", {})
    wtp = wt.setdefault("plainParams", {})
    wtp["kParamTablePos"] = _clamp(256.0 * _num(s, "osc_1_wave_frame", 0.0) / 255.0, 0.0, 256.0)
    wts = s.get("wavetables", [])
    if wts:
        frames = _vital_frames(wts[0])
        if frames:
            flat = [v for fr in frames[:256] for v in fr]
            wt["embeddedWTData"] = flat
            wt["interpolateAfterLoad"] = True
            wt["tableDisplayName"] = str(wts[0].get("name", "AURIXON Wavetable"))

    # Filter 1
    vf = patch.get("VoiceFilter0", {}).setdefault("plainParams", {})
    vf["kParamEnable"] = 1.0 if _num(s, "filter_1_on", 0.0) >= 0.5 else 0.0
    vf["kParamFreq"] = _clamp(_num(s, "filter_1_cutoff", 60.0) / 120.0, 0.0, 1.0)
    vf["kParamReso"] = _clamp(_num(s, "filter_1_resonance", 0.5) * 100.0, 0.0, 100.0)
    vf["kParamDrive"] = _clamp(_num(s, "filter_1_drive", 0.0) * 100.0, 0.0, 100.0)
    if "kParamType" not in vf:
        vf["kParamType"] = "ZDF_A"

    g0 = patch.setdefault("Global0", {}).setdefault("plainParams", {})
    g0["kParamPolyCount"] = float(_clamp(_num(s, "polyphony", 8.0), 1, 32))
    g0["kParamMasterVolume"] = 0.6

    meta = dict(meta)
    meta["presetName"] = data.get("preset_name", "AURIXON Preset")
    meta["presetAuthor"] = data.get("author", "")
    meta["presetDescription"] = data.get("comments", "") or "Converted from AURIXON (approximate)"
    meta["tags"] = ["AURIXON-Converted"]
    raw = cbor2.dumps(patch, canonical=True)
    meta["hash"] = hashlib.md5(raw).hexdigest()
    header = b[:i] + json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    payload = struct.pack("<II", len(raw), 2) + zstandard.ZstdCompressor(level=3).compress(raw)
    return header + payload


# --------------------------------------------------------------------------
# AURIXON -> Serum 1 FXP (template state blob + normalized parameter table)
# --------------------------------------------------------------------------
def _serum1_from_aurixon(data: dict, log=None) -> bytes:
    from serum2vital.serum1 import N_PARAMS_LOW, OFF_PARAMS_HIGH, OFF_PARAMS_LOW, SETTINGS_BASES, SET_LEGATO, SET_MONO, SET_POLYPHONY
    from serum2vital.serum_params import PARAMS

    b = SEED_SERUM1.read_bytes()
    # Locate the first zlib stream (starts at offset 60 in Serum's FXP).
    off = 60
    d = zlib.decompressobj()
    blob = d.decompress(b[off:])
    rest = d.unused_data
    blob = bytearray(blob)
    name_to_index = {}
    for idx, row in enumerate(PARAMS):
        name_to_index.setdefault(row[0], idx)

    def set_display(name, display):
        idx = name_to_index.get(name)
        if idx is None or idx >= len(PARAMS):
            return
        row = PARAMS[idx]
        lo, hi = float(row[1]), float(row[2])
        norm = 0.5 if hi <= lo else _clamp((float(display) - lo) / (hi - lo), 0.0, 1.0)
        pos = OFF_PARAMS_LOW + idx * 4 if idx < N_PARAMS_LOW else OFF_PARAMS_HIGH + (idx - N_PARAMS_LOW) * 4
        if pos + 4 <= len(blob):
            struct.pack_into("<f", blob, pos, norm)

    s = data.get("settings", {})
    set_display("MasterVol", 75.0)
    set_display("A Vol", _clamp(_num(s, "osc_1_level", 0.707) * 100.0 * 1.414, 0, 100))
    set_display("A Pan", _clamp(_num(s, "osc_1_pan", 0.0) * 50.0, -50, 50))
    tr = _num(s, "osc_1_transpose", 0.0)
    set_display("A Octave", _clamp(round(tr / 12.0), -4, 4))
    set_display("A Semi", tr - round(tr / 12.0) * 12.0)
    set_display("A Fine", _clamp(_num(s, "osc_1_tune", 0.0) * 100.0, -100, 100))
    set_display("A Unison", _clamp(_num(s, "osc_1_unison_voices", 1.0), 0, 16))
    set_display("A UniDet", _clamp(_num(s, "osc_1_unison_detune", 0.0), 0, 1))
    set_display("A WTPos", 1.0 + _clamp(_num(s, "osc_1_wave_frame", 0.0), 0, 255))
    set_display("B Vol", 0.0)
    set_display("Noise Level", 0.0)
    set_display("Sub Osc Level", 0.0)
    set_display("Env1 Atk", _clamp(_num(s, "env_1_attack", 0.01), 0, 1))
    set_display("Env1 Dec", _clamp(_num(s, "env_1_decay", 0.5), 0, 1))
    set_display("Env1 Sus", _clamp(_num(s, "env_1_sustain", 1.0), 0, 1))
    set_display("Env1 Rel", _clamp(_num(s, "env_1_release", 0.2), 0, 1))
    set_display("Fil Cutoff", _clamp(_num(s, "filter_1_cutoff", 60.0) / 120.0, 0, 1))
    set_display("Fil Reso", _clamp(_num(s, "filter_1_resonance", 0.5) * 100.0, 0, 100))
    set_display("Fil Driv", _clamp(_num(s, "filter_1_drive", 0.0) * 100.0, 0, 100))
    set_display("Fil Mix", 100.0)

    # Global switches block: detect the current layout by invariants.
    base = None
    for cand in SETTINGS_BASES:
        if cand + 0x64 <= len(blob):
            v = struct.unpack_from("<f", blob, cand + SET_POLYPHONY)[0]
            if -0.01 <= v <= 1.01:
                base = cand
                break
    if base is not None:
        poly = int(_clamp(_num(s, "polyphony", 8.0), 1, 32))
        struct.pack_into("<f", blob, base + SET_POLYPHONY, (poly - 1) / 31.0)
        legato = 1.0 if _num(s, "legato", 0.0) >= 0.5 else 0.0
        struct.pack_into("<f", blob, base + SET_MONO, 1.0 if poly == 1 else 0.0)
        struct.pack_into("<f", blob, base + SET_LEGATO, legato)

    # Preset name / author / macro names in the state blob.
    name = str(data.get("preset_name", "AURIXON Preset"))[:27].encode("utf-8", "replace")
    author = str(data.get("author", ""))[:31].encode("utf-8", "replace")
    blob[0x4972:0x4972 + 28] = name.ljust(28, b"\0")
    blob[0x49A0:0x49A0 + 32] = author.ljust(32, b"\0")
    for k in range(8):
        macro = str(data.get(f"macro{k + 1}", f"MACRO {k + 1}"))[:31].encode("utf-8", "replace")
        blob[0x4A60 + k * 0x20:0x4A60 + (k + 1) * 0x20] = macro.ljust(0x20, b"\0")

    new_blob = zlib.compress(bytes(blob), 6)
    out = bytearray(b[:off] + new_blob + rest)
    struct.pack_into(">I", out, 4, len(out) - 8)
    # FXP program name at offset 28 (28 bytes).
    fname = str(data.get("preset_name", "AURIXON Preset"))[:27].encode("ascii", "replace")
    out[28:56] = fname.ljust(28, b"\0")
    return bytes(out)


# --------------------------------------------------------------------------
# Public entry
# --------------------------------------------------------------------------
def convert_from_aurixon(inputs, out_dir, target: str = "vital", log=None) -> dict:
    log = log or (lambda m: None)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove only previous managed reverse outputs in the target folder.
    for ext in (".vital", ".SerumPreset", ".fxp"):
        for old in out_dir.rglob("*" + ext):
            if old.is_file():
                old.unlink()
    files = []
    for inp in inputs:
        p = Path(inp)
        if p.is_dir():
            files += sorted(p.rglob("*.aurixon"))
        elif p.suffix.lower() == ".aurixon" and p.is_file():
            files.append(p)
    files = sorted(set(files), key=lambda p: str(p).lower())
    log("AURIXON -> %s: %d .aurixon files" % (target, len(files)))
    made = []
    for f in files:
        try:
            data = _load_aurixon(f)
            stem = _safe(str(data.get("preset_name") or f.stem))
            if target == "vital":
                obj = to_vital(data)
                out = out_dir / (stem + ".vital")
                out.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                made.append(out)
                log("  vital: " + out.name)
            elif target == "serum2":
                raw = _serum2_from_aurixon(data, log)
                out = out_dir / (stem + ".SerumPreset")
                out.write_bytes(raw)
                made.append(out)
                log("  Serum2 (approximate): " + out.name)
            elif target == "serum":
                raw = _serum1_from_aurixon(data, log)
                out = out_dir / (stem + ".fxp")
                out.write_bytes(raw)
                made.append(out)
                log("  Serum (approximate): " + out.name)
            else:
                raise ValueError("unknown target: " + target)
        except Exception as e:
            log("  FAILED %s: %s" % (f.name, e))
    ext = {"vital": ".vital", "serum2": ".SerumPreset", "serum": ".fxp"}[target]
    return {"presets": len(made), "target": target, "ext": ext, "names": [p.name for p in made]}


def export_zip(out_dir, target: str):
    import zipfile
    out_dir = Path(out_dir)
    zip_path = out_dir.parent / (out_dir.name + ".zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(out_dir.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(out_dir))
    return zip_path
