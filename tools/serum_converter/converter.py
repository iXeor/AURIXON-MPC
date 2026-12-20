#!/usr/bin/env python3
"""AURIXON preset converter: Serum 1 (.fxp), Serum 2 (.SerumPreset), Vital (.vital)
   and Serum wavetables (.wav) -> AURIXON user presets / wavetables + MPC XPL files.

The converted files are written to a self-contained output folder and ZIP:

    <out>/Content/User/Presets/*.aurixon      AURIXON user presets
    <out>/Content/User/Wavetables/*.aurixontable   full-frame wavetables (optional)
    <out>/Presets/*.xpl                        MPC preset-list entries (optional)
    <out>/INSTALL.txt
    <out>.zip

Nothing is uploaded; conversion runs locally. The conversion engine is the
vendored serum-to-vital project (GPL-3.0; see vendor/).
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zipfile
from xml.sax.saxutils import escape, quoteattr
from pathlib import Path

IS_FROZEN = bool(getattr(sys, "frozen", False))
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]                       # AURIXON-MPC (source checkout only)
WORKSPACE = REPO.parent
VENDOR = HERE / "vendor"
DEFAULT_OUT = (Path.home() / "AURIXON-Converted") if IS_FROZEN else (WORKSPACE / "converted_presets")
PRESET_EXTS = {".serumpreset", ".fxp", ".vital"}
CATS = {
    "BA": "BASS", "BASS": "BASS", "BASSES": "BASS",
    "CHORD": "CHORD", "CHORDS": "CHORD",
    "LEAD": "LEAD", "LEADS": "LEAD",
    "PAD": "PAD", "PADS": "PAD",
    "PLUCK": "PLUCK", "PLUCKS": "PLUCK",
    "FX": "FX", "EFFECT": "FX", "EFFECTS": "FX",
}
FOLDER = {"BASS": "Bass", "CHORD": "Chord", "LEAD": "Lead", "PAD": "Pad",
          "PLUCK": "Pluck", "FX": "FX", "PRESET": "Presets"}


def find_sdk() -> Path | None:
    cands = []
    if os.environ.get("MPC_PLUGIN_BUILDER_SDK"):
        cands.append(Path(os.environ["MPC_PLUGIN_BUILDER_SDK"]))
    cands += [WORKSPACE / "mpc-plugin-builder-sdk", REPO.parent / "mpc-plugin-builder-sdk",
              Path(r"D:\MPC Porting\mpc-plugin-builder-sdk")]
    for c in cands:
        if (c / "tools" / "presets.py").is_file():
            return c
    return None


def _host_sim(sdk: Path) -> Path | None:
    for p in (sdk / ".sdk-tools" / "host_sim.exe", sdk / ".sdk-tools" / "host_sim",
              sdk / "tools" / "host-sim" / "host_sim.exe", sdk / "tools" / "host-sim" / "host_sim"):
        if p.is_file():
            return p
    return None


def _native(sdk: Path) -> Path | None:
    proj = REPO / "mpc-plugin" / "AURIXON"
    for p in (proj / "build" / "native" / "aurixon.dll", proj / "build" / "native" / "aurixon.so",
              REPO / "build" / "native" / "aurixon.dll", REPO / "build" / "native" / "aurixon.so"):
        if p.is_file():
            return p
    return None


def _run_host(exe: Path, args: list[str], stdin: str | None = None, env: dict | None = None):
    p = subprocess.run([str(exe)] + args, input=stdin.encode("utf-8") if stdin is not None else None,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=180)
    raw = p.stdout
    for enc in ("utf-8-sig", "utf-16", "utf-8"):
        try:
            out = raw.decode(enc)
            break
        except Exception:
            out = raw.decode("utf-8", "replace")
    err = p.stderr.decode("utf-8", "replace")
    if p.returncode != 0:
        raise RuntimeError("host_sim failed: " + (err.strip().splitlines()[-1:] or ["exit %d" % p.returncode])[0])
    return out, err


def _clean_strings(obj):
    if isinstance(obj, dict):
        return {k: _clean_strings(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_strings(v) for v in obj]
    if isinstance(obj, str):
        return re.sub(r"(?i)serum\s*", "", obj).strip()
    return obj


def _safe_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip().rstrip(".") or "Preset"


def _category(stem: str, fallback_style: str = "") -> tuple[str, str]:
    m = re.match(r"^\s*([A-Za-z]+)\s*-\s*(.+)$", stem)
    if m and m.group(1).upper() in CATS:
        cat = CATS[m.group(1).upper()]
        return cat, m.group(2).strip()
    title = (fallback_style or "").strip()
    if title.upper() in CATS:
        return CATS[title.upper()], stem.strip()
    return "PRESET", stem.strip()


def _normalise_preset(vital: dict, stem: str, source_author: str, used: set[str]) -> tuple[str, dict]:
    """Keep the original preset metadata (name, author, comments, style, LFO labels).

    Only missing AURIXON/Vital defaults are filled in; no author or branding rewrite.
    """
    d = json.loads(json.dumps(vital))  # deep copy
    base = str(d.get("preset_name") or stem).strip()
    name = base
    n = 2
    while name in used:
        name = f"{base} ({n})"
        n += 1
    used.add(name)
    # Author / comments / style / preset name / LFO labels stay exactly as in the source.
    d["author"] = str(d.get("author") or source_author or "")
    d["comments"] = str(d.get("comments") or "")
    d["preset_name"] = name
    for i in range(5, 9):
        d.setdefault(f"macro{i}", f"MACRO {i}")
    s = d.setdefault("settings", {})
    s.setdefault("additional_samples", [])
    s.setdefault("soundfont", {})
    return name, d


def is_wavetable_wav(path: Path) -> bool:
    try:
        b = path.read_bytes()
        if b[:4] != b"RIFF" or b[8:12] != b"WAVE":
            return False
        pos = 12
        fmt = None
        data_len = None
        while pos + 8 <= len(b):
            cid = b[pos:pos + 4]
            sz = struct.unpack_from("<I", b, pos + 4)[0]
            if cid == b"fmt ":
                fmt = struct.unpack_from("<HHIIHH", b, pos + 8)
            elif cid == b"data":
                data_len = sz
                break
            pos += 8 + sz + (sz & 1)
        if fmt is None or data_len is None:
            return False
        tag, channels, rate, _, block, bits = fmt
        if tag not in (3, 0xFFFE) or channels != 1 or bits != 32:
            return False
        if data_len % (2048 * 4) != 0:
            return False
        frames = data_len // (2048 * 4)
        return 2 <= frames <= 512
    except Exception:
        return False


def convert_wavetable(path: Path, out_dir: Path, author: str) -> bool:
    b = path.read_bytes()
    pos = 12
    data = None
    while pos + 8 <= len(b):
        cid = b[pos:pos + 4]
        sz = struct.unpack_from("<I", b, pos + 4)[0]
        if cid == b"data":
            data = b[pos + 8:pos + 8 + sz]
            break
        pos += 8 + sz + (sz & 1)
    if data is None:
        return False
    frames = len(data) // (2048 * 4)
    keyframes = []
    for i in range(frames):
        wd = data[i * 8192:(i + 1) * 8192]
        keyframes.append({"position": round(i * 255 / (frames - 1)) if frames > 1 else 0,
                          "wave_data": base64.b64encode(wd).decode("ascii")})
    obj = {"author": author, "full_normalize": True,
           "groups": [{"components": [{"interpolation": 0, "interpolation_style": 1,
                                       "keyframes": keyframes, "type": "Wave Source"}]}],
           "name": re.sub(r"(?i)serum\s*", "", path.stem).strip() or path.stem,
           "remove_all_dc": True, "version": "1.0.6"}
    out_dir.mkdir(parents=True, exist_ok=True)
    json.dump(obj, open(out_dir / (path.stem + ".aurixontable"), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    return True


def _make_install_txt(preset_count: int, wt_count: int, xpl_count: int, xpl_start: int) -> str:
    if xpl_count:
        steps = f"""2. Using a computer, open the installed plugin folder on the MPC drive/USB/SD:
   ...\\VST2 Plugins\\AURIXON - VST - AURIXON\\  (also the VST2 Plugins folder on the card)
3. Copy the contents of this archive over that folder (merge folders):
   - 'Content\\User\\Presets\\*.aurixon'     -> <plugin>\\Content\\User\\Presets\\
   - 'Content\\User\\Wavetables\\*.aurixontable' -> <plugin>\\Content\\User\\Wavetables\\
   - 'Presets\\*.xpl'                         -> <plugin>\\Presets\\
4. Restart the MPC or re-insert the AURIXON plugin.
5. The converted presets appear in the MPC preset list (grouped by Bass/Chord/Lead/Pad/Pluck/FX)
   and in the plugin's PRESET menu + LEGACY > FILE ACTIONS.
6. The new wavetables appear in the Wavetable Editor's Import Wavetable list."""
        notes = f"""- MPC XPL numbers start at {xpl_start:03d}; merge them into Presets/. If you converted a pack before,
  remove the previous converted .xpl files first to avoid duplicate numbers.
- If you only copy the Content/User files, run 'RESCAN FILES' in LEGACY > FILE ACTIONS; the MPC
  preset list additionally needs the Presets/*.xpl files."""
    else:
        steps = """2. Using a computer, open the installed plugin folder on the MPC drive/USB/SD:
   ...\\VST2 Plugins\\AURIXON - VST - AURIXON\\
3. Copy the contents of this archive's Content\\User folder over the plugin folder (merge folders):
   - 'Content\\User\\Presets\\*.aurixon'     -> <plugin>\\Content\\User\\Presets\\
   - 'Content\\User\\Wavetables\\*.aurixontable' -> <plugin>\\Content\\User\\Wavetables\\
4. Restart the MPC or re-insert the AURIXON plugin.
5. The converted presets appear in the plugin's PRESET menu and LEGACY > FILE ACTIONS (run
   RESCAN FILES if you copied them while the plugin was open). The new wavetables appear in the
   Wavetable Editor's Import Wavetable list."""
        notes = """- MPC preset conversion was OFF for this run, so no Presets/*.xpl files were produced and the
  MPC built-in preset list is NOT populated. To get the MPC preset-list entries, re-run the
  converter with the 'CONVERT TO MPC PRESETS' switch ON (CLI: --mpc-presets)."""
    return f"""AURIXON converted preset pack
=============================
Contents: {preset_count} .aurixon user presets, {wt_count} .aurixontable wavetables, {xpl_count} MPC .xpl presets.

Copy to the MPC
---------------
1. Unzip this archive.
{steps}

Notes
-----
{notes}
- Source preset metadata (preset name, author, comments, style, LFO labels) is preserved unchanged.
- Wavetables keep every source frame (no frame compression).
- Generated by AURIXON Preset Converter (Serum 1/2 + Vital + WAV wavetables).
"""


def _fxb_wrap(chunk: bytes, uid: int, vst_version: int, num_programs: int) -> bytes:
    total = 160 + len(chunk)
    head = struct.pack(">4sI4sIIII", b"CcnK", total - 8, b"FBCh", 1, uid & 0xFFFFFFFF,
                       vst_version & 0xFFFFFFFF, num_programs & 0xFFFFFFFF)
    head += b"\0" * 128 + struct.pack(">I", len(chunk))
    return head + chunk


def _xpl_text(meta: dict, preset_name: str, state: bytes) -> str:
    manifest = meta["manifest"]
    attrs = [("name", manifest["name"]), ("format", "VST"), ("category", manifest.get("category", "")),
             ("manufacturer", manifest["manufacturer"]), ("version", manifest.get("version", "")),
             ("file", "VST:" + manifest["name"]), ("uid", "%x" % meta["uid"]),
             ("isInstrument", 1 if str(manifest.get("kind", "")).lower() != "effect" else 0),
             ("fileTime", 0), ("infoUpdateTime", 0),
             ("numInputs", manifest.get("numInputs", 0)),
             ("numOutputs", manifest.get("numOutputs", 2)), ("isShell", 0),
             ("sdkPresets", "1"), ("sdkFingerprint", meta["fingerprint"])]
    plugin = "<PLUGIN " + " ".join("%s=%s" % (k, quoteattr(str(v))) for k, v in attrs) + "/>"
    return ('<?xml version="1.0" encoding="UTF-8"?>\n\n<pluginstate>\n  <version file="1" date="%s"/>\n  %s\n'
            '  <preset>%s</preset>\n  <state64>%s</state64>\n</pluginstate>\n'
            % (time.strftime("%Y-%m-%d-%H-%M"), plugin, escape(preset_name),
               base64.b64encode(state).decode("ascii")))


def _generate_xpls_pure(out_dir: Path, preset_names: list[str], xpl_start: int, log) -> tuple[int, str | None]:
    """Standalone XPL generation (no SDK / host_sim / native build required).

    The parameter block carries AURIXON's default parameter values (the plugin
    syncs its controls from the loaded engine state) and the extra state is the
    original .aurixon JSON, which the plugin's raw-state loader accepts.
    """
    meta_path = VENDOR / "plugin_meta.json"
    if not meta_path.is_file():
        return 0, "plugin_meta.json missing - skipped XPL generation"
    meta = json.load(open(meta_path, encoding="utf-8"))
    params = meta["params"]
    choices = sorted(p.stem for p in (out_dir / "Content" / "User" / "Presets").glob("*.aurixon"))
    fi = next((i for i, (pid, _) in enumerate(params) if pid == "factory_preset"), -1)
    xpl_dir = out_dir / "Presets"
    xpl_dir.mkdir(parents=True, exist_ok=True)
    made = 0
    for i, name in enumerate(preset_names):
        pfile = out_dir / "Content" / "User" / "Presets" / (_safe_filename(name) + ".aurixon")
        if not pfile.is_file():
            continue
        extra = pfile.read_bytes()
        values = [float(v) for _, v in params]
        if fi >= 0:
            # Match the sorted user-preset index after the 15 factory presets when possible.
            stem = _safe_filename(name)
            values[fi] = float(meta.get("factory_count", 15) + (choices.index(stem) if stem in choices else i))
        buf = bytearray(b"MPCP" + struct.pack("<II", 2, len(params)))
        for (pid, _), val in zip(params, values):
            b = pid.encode("utf-8")[:255]
            buf += bytes([len(b)]) + b + struct.pack("<ff", val, -1.0)  # normalised -1 -> plain wins
        buf += struct.pack("<I", len(extra)) + extra
        state = _fxb_wrap(bytes(buf), int(meta["uid"]), int(meta["vst_version"]), int(meta["num_programs"]))
        cat, title = _category(name)
        folder = FOLDER.get(cat, "Presets")
        (xpl_dir / ("%03d-%s-%s.xpl" % (xpl_start + i, folder, _safe_filename(title)))).write_text(
            _xpl_text(meta, title, state), encoding="utf-8", newline="\n")
        made += 1
    return made, None


def _generate_xpls(out_dir: Path, preset_names: list[str], xpl_start: int, log) -> tuple[int, str | None]:
    sdk = find_sdk()
    host = _host_sim(sdk)
    native = _native(sdk)
    if sdk is None or host is None or native is None:
        log("SDK / native build not available - using standalone XPL generation (no SDK required)")
        return _generate_xpls_pure(out_dir, preset_names, xpl_start, log)
    sys.path.insert(0, str(sdk / "tools"))
    try:
        import presets as sdk_presets
    except Exception as e:
        return 0, "could not import SDK presets.py - skipped XPL: %s" % e
    manifest = json.load(open(REPO / "mpc-plugin" / "AURIXON" / "plugin.json", encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="aurixon_xpl_") as td:
        stage = Path(td)
        (stage / "Content" / "User" / "Presets").mkdir(parents=True)
        for f in (out_dir / "Content" / "User" / "Presets").glob("*.aurixon"):
            shutil.copy2(f, stage / "Content" / "User" / "Presets" / f.name)
        env = dict(os.environ)
        env["MPC_PLUGIN_FOLDER"] = str(stage)
        desc_out, _ = _run_host(host, [str(native), "describe"], env=env)
        desc = json.loads(desc_out)
        params = desc["params"]
        defaults = [p["default"] for p in params]
        fi = next((p["index"] for p in params if p["id"] == "factory_preset"), -1)
        if fi < 0:
            return 0, "factory_preset not found"
        choices = params[fi]["choices"]
        chunk_lines = []
        for name in preset_names:
            choice = "User: " + name
            if choice not in choices:
                log("XPL skip (not discovered): " + name)
                continue
            vals = list(defaults)
            vals[fi] = choices.index(choice)
            chunk_lines.append("BUILD " + " ".join("%.9g" % float(x) for x in vals))
        if not chunk_lines:
            return 0, "no presets discovered for XPL"
        out, _ = _run_host(host, [str(native), "state"], stdin="\n".join(chunk_lines) + "\n", env=env)
        chunks = [base64.b64decode(l.split("CHUNK ")[1]) for l in out.splitlines() if l.startswith("CHUNK ")]
        if len(chunks) != len(chunk_lines):
            return 0, "host_sim returned %d chunks for %d presets" % (len(chunks), len(chunk_lines))
        uid = sdk_presets.plugin_uid(manifest)
        fp = sdk_presets.fingerprint(manifest, desc)
        xpl_dir = out_dir / "Presets"
        xpl_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "Presets").mkdir(exist_ok=True)
        made = 0
        for i, (name, chunk) in enumerate(zip([n for n in preset_names if "User: " + n in choices], chunks)):
            cat, title = _category(name)
            folder = FOLDER.get(cat, "Presets")
            state = sdk_presets.fxb_wrap(chunk, uid, desc["vst"]["version"], desc["vst"]["numPrograms"])
            text = sdk_presets.xpl_text(manifest, uid, fp, title, state)
            (xpl_dir / ("%03d-%s-%s.xpl" % (xpl_start + i, folder, _safe_filename(title)))).write_text(text, encoding="utf-8", newline="\n")
            made += 1
        return made, None


def convert(inputs, out_dir, xpl_start: int = 16, generate_xpl: bool = True,
            convert_wavetables: bool = True, log=None,
            direction: str = "to-aurixon", target: str = "vital") -> dict:
    log = log or (lambda m: None)
    inputs = [Path(x) for x in inputs]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if direction in ("from-aurixon", "from_aurixon"):
        import reverse as rev
        r = rev.convert_from_aurixon(inputs, out_dir, target, log)
        label = {"vital": "Vital (.vital)", "serum2": "Serum 2 (.SerumPreset)", "serum": "Serum 1 (.fxp)"}[target]
        install = (f"AURIXON -> {label} export\n=============================\n"
                   f"Exported {r['presets']} presets.\n\n"
                   f"Import the files into {label} on a desktop computer. This export is an approximation:\n"
                   "Vital keeps the full AURIXON/Vital state (first 3 oscillators); Serum 2 and Serum 1\n"
                   "are reconstructed from templates and map core oscillator/envelope/filter/polyphony\n"
                   "parameters; Serum-specific wavetables, effects and modulation are not fully reconstructed.\n")
        (out_dir / "INSTALL.txt").write_text(install, encoding="utf-8", newline="\n")
        zp = rev.export_zip(out_dir, target)
        log("Packaged: %s" % zp)
        return {"presets": r["presets"], "wavetables": 0, "xpl": 0,
                "out_dir": str(out_dir), "zip": str(zp), "names": r["names"], "direction": direction, "target": target}
    # A conversion always writes a fresh pack.  Clear the managed outputs so a
    # run with MPC presets OFF cannot leave stale .xpl files from a previous run.
    for pattern, folder in (("*.aurixon", ("Content", "User", "Presets")),
                            ("*.aurixontable", ("Content", "User", "Wavetables")),
                            ("*.xpl", ("Presets",))):
        d = out_dir.joinpath(*folder)
        if d.is_dir():
            for old in d.glob(pattern):
                try:
                    old.unlink()
                except OSError:
                    pass
    # gather input files
    preset_files, wav_files = [], []
    for inp in inputs:
        if not inp.exists():
            log("Missing input: %s" % inp)
            continue
        files = [inp] if inp.is_file() else sorted(inp.rglob("*"))
        for f in files:
            if not f.is_file():
                continue
            ext = f.suffix.lower()
            if ext in PRESET_EXTS:
                preset_files.append(f)
            elif ext == ".wav":
                wav_files.append(f)
    # de-dup by path
    preset_files = sorted(set(preset_files), key=lambda p: str(p).lower())
    wav_files = sorted(set(wav_files), key=lambda p: str(p).lower())
    log("Found %d preset files, %d WAV files" % (len(preset_files), len(wav_files)))
    if not preset_files and not wav_files:
        raise RuntimeError("No .SerumPreset / .fxp / .vital / wavetable .wav files found.")

    with tempfile.TemporaryDirectory(prefix="aurixon_conv_") as td:
        tmp = Path(td)
        vital_out = tmp / "vital"
        vital_out.mkdir()
        serum_in = tmp / "serum_in"
        serum_in.mkdir()
        direct_vital = []
        for f in preset_files:
            if f.suffix.lower() == ".vital":
                direct_vital.append(f)
            else:
                dst = serum_in / f.name
                n = 1
                while dst.exists():
                    n += 1
                    dst = serum_in / (f.stem + "_%d" % n + f.suffix)
                shutil.copy2(f, dst)
        if serum_in.iterdir():
            log("Running Serum -> Vital conversion (embedded wavetables preserved, max 256 frames)...")
            # Run the vendored engine in-process: this also works inside the
            # frozen PyInstaller executable, where sys.executable is not Python.
            if str(VENDOR) not in sys.path:
                sys.path.insert(0, str(VENDOR))
            try:
                from serum2vital.convert import main as serum_main
            except Exception as e:
                raise RuntimeError("Serum conversion engine unavailable: %s" % e)
            capture = io.StringIO()
            with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
                rc = serum_main([str(serum_in), "--out", str(vital_out), "--max-frames", "256"])
            tail = capture.getvalue().strip().splitlines()
            for line in tail[:3]:
                log("  " + line)
            if rc != 0:
                raise RuntimeError("Serum conversion failed: " + (tail[-1] if tail else "exit %d" % rc))
        vital_files = sorted(vital_out.rglob("*.vital")) + direct_vital
        log("Vital/Serum presets to normalise: %d" % len(vital_files))
        used: set[str] = set()
        authors: set[str] = set()
        written_names: list[str] = []
        pdir = out_dir / "Content" / "User" / "Presets"
        pdir.mkdir(parents=True, exist_ok=True)
        for f in vital_files:
            d = json.load(open(f, encoding="utf-8"))
            src_author = (d.get("author") or "").strip()
            name, norm = _normalise_preset(d, f.stem, src_author, used)
            if src_author:
                authors.add(src_author)
            json.dump(norm, open(pdir / (_safe_filename(name) + ".aurixon"), "w", encoding="utf-8"),
                      ensure_ascii=False, separators=(",", ":"))
            written_names.append(name)
            log("  preset: " + name)
        wt_count = 0
        if convert_wavetables and wav_files:
            wt_dir = out_dir / "Content" / "User" / "Wavetables"
            wt_dir.mkdir(parents=True, exist_ok=True)
            # WAV wavetables carry no author metadata; leave the field empty rather than inventing one.
            wt_author = ""
            for f in wav_files:
                if not is_wavetable_wav(f):
                    continue
                if convert_wavetable(f, wt_dir, wt_author):
                    wt_count += 1
            log("Wavetables converted (full source frames, no compression): %d" % wt_count)
        xpl_count, xpl_note = 0, None
        if not generate_xpl:
            log("MPC preset conversion is OFF: only .aurixon / .aurixontable files are produced (no .xpl).")
        elif written_names:
            try:
                xpl_count, xpl_note = _generate_xpls(out_dir, written_names, xpl_start, log)
            except Exception as e:
                xpl_count, xpl_note = 0, "XPL generation failed: %s" % e
            if xpl_count:
                log("MPC XPL presets generated: %d (numbers %03d-%03d)" % (xpl_count, xpl_start, xpl_start + xpl_count - 1))
            if xpl_note:
                log("  " + xpl_note)
        install = _make_install_txt(len(written_names), wt_count, xpl_count, xpl_start)
        (out_dir / "INSTALL.txt").write_text(install, encoding="utf-8", newline="\n")
        zip_path = out_dir.parent / (out_dir.name + ".zip")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in sorted(out_dir.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(out_dir))
        log("Packaged: %s" % zip_path)
        return {"presets": len(written_names), "wavetables": wt_count, "xpl": xpl_count,
                "out_dir": str(out_dir), "zip": str(zip_path), "names": written_names}


def main(argv=None):
    ap = argparse.ArgumentParser(description="AURIXON preset converter (Serum 1/2, Vital, WAV wavetables)")
    ap.add_argument("inputs", nargs="+", help="preset files/folders (folders are scanned recursively)")
    ap.add_argument("--direction", choices=["to-aurixon", "from-aurixon"], default="to-aurixon",
                    help="to-aurixon: Serum/Vital -> AURIXON (default); from-aurixon: AURIXON .aurixon -> target format")
    ap.add_argument("--target", choices=["vital", "serum2", "serum"], default="vital",
                    help="target format for --direction from-aurixon (default: vital)")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output folder (default: %(default)s)")
    ap.add_argument("--xpl-start", type=int, default=16, help="first MPC .xpl number (default 16; base plugin uses 001-015)")
    xg = ap.add_mutually_exclusive_group()
    xg.add_argument("--mpc-presets", dest="xpl", action="store_true", default=True,
                    help="convert presets for the MPC built-in preset list (.xpl; default ON)")
    xg.add_argument("--no-mpc-presets", "--no-xpl", dest="xpl", action="store_false",
                    help="only produce AURIXON .aurixon presets / wavetables; do not generate MPC .xpl files")
    ap.add_argument("--no-wavetables", action="store_true", help="do not convert .wav wavetables")
    args = ap.parse_args(argv)
    log = lambda m: print(m, flush=True)
    r = convert(args.inputs, args.out, args.xpl_start, args.xpl, not args.no_wavetables, log,
                direction=args.direction, target=args.target)
    log("Done: %(presets)d presets" % r + ("" if args.direction == "from-aurixon" else ", %(wavetables)d wavetables, %(xpl)d XPL" % r) + "; zip=%(zip)s" % r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
