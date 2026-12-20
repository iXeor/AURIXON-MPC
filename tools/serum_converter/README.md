# AURIXON Preset Converter

Local, offline converter for **Serum 1 (`.fxp`)**, **Serum 2 (`.SerumPreset`)**, **Vital (`.vital`)**
and **Serum wavetables (`.wav`)**. It produces ready-to-copy **AURIXON user presets**,
**full-frame `.aurixontable` wavetables**, **MPC `.xpl` preset-list entries** and a ZIP package.

No presets from the conversion test packs are committed to this repository: only the converter,
its vendored conversion engine and launcher scripts live here.

## Standalone binaries (Windows / macOS / Linux — no Python needed)

Download the matching release archive from the GitHub Releases page:

- `AURIXON-Preset-Converter-<version>-windows.zip` — single `AURIXON-Preset-Converter.exe` (windowed GUI, no console; CLI when given arguments)
- `AURIXON-Preset-Converter-<version>-macos.tar.gz` — `AURIXON-Preset-Converter.app` (CLI via `...app/Contents/MacOS/AURIXON-Preset-Converter <args>`)
- `AURIXON-Preset-Converter-<version>-linux.tar.gz` — single `AURIXON-Preset-Converter` binary (GUI / CLI)

The executable bundles the GUI, CLI, conversion engine, runtime and plugin metadata. The GUI uses the AURIXON logo and window icon, a flat MPC-style toggle (no Tk checkbutton/spinbox chrome), the window title **AURIXON Preset Converter**, and a **中文 / 日本語 / English** language switch in the header.
Double-click (or run with no arguments) to open the GUI. On macOS, right-click → Open the first
time because the CI binary is unsigned. No Python install is required.

MPC preset switch:

- **ON** (GUI checkbox `CONVERT TO MPC PRESETS (XPL)`; CLI `--mpc-presets`, default): produces
  `.aurixon` presets, `.aurixontable` wavetables **and** `Presets/*.xpl` entries for the MPC
  built-in preset list.
- **OFF** (uncheck the box; CLI `--no-mpc-presets`): only AURIXON `.aurixon` presets and wavetables.
  No `.xpl` files are generated, the MPC preset-list mount is skipped, and stale `.xpl` files from
  a previous run in the same output folder are removed. `INSTALL.txt` explains the Content-only copy.

CLI inside a binary archive (same executable as the GUI):

```powershell
AURIXON-Preset-Converter.exe "<source folder>" --out "<output folder>" --mpc-presets
AURIXON-Preset-Converter.exe "<source folder>" --out "<output folder>" --no-mpc-presets
AURIXON-Preset-Converter.exe "<source folder>" --out "<output folder>" --direction from-aurixon --target vital
AURIXON-Preset-Converter.exe "<source folder>" --out "<output folder>" --direction from-aurixon --target serum2
AURIXON-Preset-Converter.exe "<source folder>" --out "<output folder>" --direction from-aurixon --target serum
AURIXON-Preset-Converter.exe --help
```

On macOS/Linux use `./AURIXON-Preset-Converter ...`. Support for `--direction from-aurixon` / `--target` is also available in the GUI (DIRECTION / TARGET selectors).

## Start the GUI from source (MPC-style dark / cyan / violet)

```powershell
cd tools\serum_converter
python -m pip install -r requirements.txt      # first time: zstandard, cbor2
python gui.py
```

or double-click `run_gui.bat`.

- Pick a **source folder** (recursively finds `.SerumPreset`, `.fxp`, `.vital`, and full-frame wavetable `.wav`)
  or select individual preset files.
- Pick an **output folder** (default `../../converted_presets`, next to the repository).
- Press **CONVERT + PACKAGE**. Output is written to the folder and a sibling `<folder>.zip`.
- **XPL start #** is the first MPC preset number; the shipped base plugin uses `001–015`, so `16` is the default.
  Increase it when converting another pack if you already copied previous converted XPLs.

## CLI

```powershell
python converter.py "D:\path\to\pack" --out "D:\path\to\converted_presets" --xpl-start 16
# options: --no-xpl   --no-wavetables
```

## What gets produced

```
<out>/
  Content/User/Presets/*.aurixon          AURIXON user presets (PRESET menu + FILE ACTIONS)
  Content/User/Wavetables/*.aurixontable  wavetables, every source frame preserved
  Presets/NNN-<Folder>-<Name>.xpl         MPC preset-list entries (grouped Bass/Chord/Lead/Pad/Pluck/FX)
  INSTALL.txt
<out>.zip                                 same tree, for copying to the MPC
```

Copy the ZIP contents over the installed plugin folder on the MPC (merge folders):
`Presets/` into `<plugin>/Presets/`, `Content/User/...` into `<plugin>/Content/User/...`.
Restart the MPC or re-insert the plugin. See `INSTALL.txt` inside the package for details.

## Metadata rules

- The converter **keeps the original preset metadata unchanged**: preset name, author, comments,
  style/macros, LFO labels and wavetable names are passed through from the source. Nothing is
  renamed, stripped or credited with an extra suffix by this tool.
- File names follow the source preset names; only illegal path characters are replaced.
- The Serum-to-Vital engine fills in Serum metadata (author from `presetAuthor`, preset name and
  comments) when reading Serum presets. Vital inputs keep their own fields.
- Source WAV wavetables carry no author metadata, so the generated `.aurixontable` leaves `author` empty
  instead of inventing or rewriting one. Every source frame is written as a keyframe (no frame thinning,
  up to 256 frames, 2048 float32 samples per frame).
- MPC XPL files are only an alternate way to load the same `.aurixon` state from the MPC preset
  list; they use the original preset name inside and a category folder (Bass/Chord/Lead/Pad/Pluck/FX)
  only for the file grouping.

## Requirements

- **Using a release binary: none** — the executable is self-contained.
- **Running from source:** Python 3.10+ with Tkinter and `pip install -r requirements.txt`
  (zstandard, cbor2). To build a binary: `pip install -r requirements-build.txt` (adds PyInstaller).
- For **MPC `.xpl` generation** the tool has two paths:
  - *With SDK + native build present* (`build/native/aurixon.dll`, `tools/presets.py`, `.sdk-tools/host_sim.exe`;
    looked up under `../../mpc-plugin-builder-sdk`, `MPC_PLUGIN_BUILDER_SDK`, or `D:\MPC Porting\mpc-plugin-builder-sdk`):
    XPLs embed the full engine state returned by the real plugin, exactly like the factory presets.
  - *Standalone (Windows / macOS / Linux releases, no SDK required)*: XPLs are generated with a bundled
    default parameter block and the original `.aurixon` JSON as extra state; AURIXON's raw-state loader
    loads that and the plugin syncs its controls. `vendor/plugin_meta.json` bundles the fingerprint and
    parameter defaults; `update_plugin_meta.py` refreshes it after a version/parameter change.
- `--no-xpl` forces Content-only output.

## Notes and fidelity

- Serum 2 LFOs 9–10 have no Vital counterpart and are dropped; some effects are approximated
  (Hyper/Dimension → Chorus/Flanger, compressor/reverb mapping, some distortion modes). Missing Serum
  factory noise samples fall back to white noise.
- The conversion engine is the open-source [serum-to-vital](https://github.com/iamkhalid2/serum-to-vital)
  project, vendored under `vendor/serum2vital` (GPL-3.0; see `vendor/LICENSE-serif-to-vital.txt` and
  `vendor/NOTICE-serum-to-vital.md`). This tool does not require a Serum installation.
- Converted presets are ordinary `.aurixon` files: edit, save-as and delete them from the plugin as usual.
- MPC XPL entries embed the loaded preset engine state so they work from the MPC built-in preset list.


## CI / release artifacts (Windows, macOS, Linux)

GitHub Actions (`.github/workflows/mpc-plugin.yml`) builds this tool as a **standalone PyInstaller
binary** on a 3-OS matrix and publishes the archives together with the MPC plugin on the GitHub
Release page:

- `AURIXON-Preset-Converter-<version>-windows.zip`
- `AURIXON-Preset-Converter-<version>-macos.tar.gz`
- `AURIXON-Preset-Converter-<version>-linux.tar.gz`
- matching `.sha256` files, plus `aurixon-<version>-mpc.zip` (plugin)

Each archive contains the windowed GUI binary (macOS `.app`), the console CLI binary, `README.md`,
`QUICKSTART.txt`, the engine licence, the OPPO Sans licence/notice and the Noto Sans CJK OFL licence — **no Python sources or
runtime need to be installed by the user**. Every change bumps `plugin.json` (`python tools/bump_version.py`); release tags are
`mpc-v<version>` and must match it. See `docs/RELEASING.md`.


## Bidirectional conversion (AURIXON export)

`--direction from-aurixon --target {vital,serum2,serum}` exports `.aurixon` files to:

- **Vital** `.vital` — full AURIXON/Vital state for the first 3 oscillators (Vital has 3 oscillators; 8 LFOs / 64 mod lanes kept).
- **Serum 2** `.SerumPreset` — template-based, maps ENV 1 ADSR, oscillator 1 level/octave/tuning/unison/table position/embedded wavetable, filter 1 enable/cutoff/resonance/drive and polyphony. Approximate: Serum-only effects/modulation are not rebuilt.
- **Serum 1** `.fxp` — template state blob with normalized parameter mapping of oscillator A level/pan/tuning/unison/WT position, ENV 1, filter cutoff/resonance/drive, polyphony/mono/legato and names. Approximate; embedded table/effects/modulation are not fully reconstructed.

GUI: choose **FROM AURIXON** under DIRECTION and pick **VITAL / SERUM 2 / SERUM** under TARGET. XPL/MPC and wavetable options are ignored in this direction.

## Binary size

The single Windows binary is ~28.6 MB; archive ~28.3 MB. The dominant item is the unmodified **OPPO Sans 4.0** TTF (21.7 MB): its licence forbids modifying/subsetting the font, so it cannot be shrunk legally. The Japanese Noto font is subset to the UI glyph set (SIL OFL 1.1) and is ~0.25 MB. Reaching <10 MB would require dropping OPPO Sans (or replacing it with an OFL font such as Noto Sans SC/JP) — the single-runtime binary already removes the former duplicate runtime.
