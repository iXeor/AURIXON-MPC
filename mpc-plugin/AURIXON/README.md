# AURIXON for MPC

This plugin embeds AURIXON's original Vital-derived `HeadlessSynth` and
`SoundEngine`; it is not a replacement oscillator or a separate MPC-native
sound engine. The adapter exposes the engine controls as MPC parameters, routes
MIDI through AURIXON's MIDI manager (including MPE zones), and packages the
original Factory library.

## Interface

The touch interface is a 32-tab, six function-key layout. Press a function key
again to cycle through its sub-pages.

The first page follows the original desktop AURIXON **Voice** screen: an
8-macro rail on the left, the live OSC 1 wavetable card in the centre, and
ENV 1 / LFO 1 / voice controls in the right-hand column. The remaining pages
are organised as original-style module pages (a waveform/response or envelope
graph on top, then its controls). The uniform "every parameter in a 4 × 4 box"
layout of the first MPC build has been replaced.

Every page still fits inside the safe area left of the Q-Link sidebar. The
static green "highlight" strip that appeared left of every control box has been
**removed**. Tab-local selectors (e.g. `MAIN / PITCH / SHAPE` on an oscillator
or `ADSR / CURVE` on an envelope) are drawn as tabs at the top right of the
page; they are real local UI controls, not Q-Link highlights.

| Function key | Sub-pages |
| --- | --- |
| **VOICE** | `VOICE` (original-style performance dashboard), `OSC 1`–`OSC 5`, `MPE` |
| **FILTER** | `FLT 1`–`FLT 4` (each has `MAIN` / `ROUTE` local tabs) |
| **MOD** | `ENV 1-2`, `ENV 3-4`, `ENV 5-6`, `LFO 1-2`, `LFO 3-4`, `LFO 5-6`, `LFO 7-8` |
| **PLAY** | `RND` (RND 1-2 / RND 3-4), `ARP` (ARP / CHORD), `SMP 1` (SMP 1 / SOUNDFONT), `SMP 2`, `SMP 3`, `MATRIX` |
| **FX A** | `CHORUS`, `COMP` (MAIN / GAINS), `DELAY`, `EQ`, `FXFLT` |
| **FX B** | `DISTFLNG` (DISTORT / FLANGER), `PHASER`, `REVERB` |

`MPE` is the last sub-page of **VOICE**. Pressing the VOICE function key cycles
through the oscillator pages to it. The MPE page is the SDK's standard MPE
settings page: MPE on/off, zone, member channels, bend range and locks, plus the
Press/Slide switches. The lower-level press/slide destinations remain the
AURIXON aftertouch and slide modulation sources (and the existing presets route
those as they always did).

### Local tabs (advanced controls)

Advanced parameters are reached through page-local tabs instead of more main
tabs, so the original module grouping is kept and the 32-tab limit is not
exceeded:

- **OSC 1–5:** `MAIN` (power, level, pan, tune, transpose, frame, unison,
  distortion/morph type), `PITCH` (transpose quantization, phase/random phase,
  FM/RM destination/source/soundfont, RAND AMP pattern, MIDI tracking, smooth
  interpolation, view 2D, unison blend, stack style), `SHAPE` (detune power/range,
  spectral unison, frame/stereo/distortion/morph spreads, distortion phase).
- **FLT 1–4:** `MAIN` (all 15 filter controls) and `ROUTE` (the three
  filter-to-filter routing inputs plus the filter controls for context).
- **ENV pairs:** `ADSR` (delay, attack, hold, decay, sustain, release) and
  `CURVE` (attack/decay/release curve powers, plus the envelope times).
- **LFO pairs:** `MAIN` (rate, sync, tempo, fade, phase, stereo) and `MORE`
  (delay, sync type, smoothing mode/time, keytrack transpose/tune).
- **RND:** `RND 1-2` and `RND 3-4`; each view shows two complete random LFOs.
- **ARP:** `ARP` and `CHORD` (Chord + Scale); 16 controls in each view.
- **SMP 1:** `SMP 1` and `SOUNDFONT`; the SoundFont view also shows the five
  core sampler controls for context.
- **MATRIX:** `ROWS 1-4`, `ROWS 5-8`, `SHAPE 1-4`, `SHAPE 5-8`.
- **COMP:** `MAIN` and `GAINS` (enabled bands and the three band gains, plus
  the threshold/ratio controls).

### Q-Links

Each page has a 4 × 4 Q-Link mapping. The physical MPC grid is column-major:
column 1 is Q-Links 13, 9, 5, 1 from top to bottom; column 2 is 14, 10, 6, 2;
column 3 is 15, 11, 7, 3; column 4 is 16, 12, 8, 4. On a four-knob MPC One the
bank selector therefore selects one column at a time. Touching any control
attaches the `Q-Link` action, so it selects the bank containing that control.
All pages use `Bank Direction: "Column"`.

The old `qlinkBoundsData` highlight rectangles have been removed (the field is
empty on every tab), along with the non-working static accent strips. Q-Link
bank selection and knob editing still work; only the highlight was dropped.

The **VOICE** dashboard is not a 4 × 4 grid, so its banks are mapped explicitly:

- Bank 1: MACRO 1–4
- Bank 2: MACRO 5–8
- Bank 3: OSC 1 Level / Pan / Tune / Frame
- Bank 4: ENV 1 Attack / Decay / Sustain / Release

Preset, Volume, FX Bypass/Mix, LFO 1 and the voice strip are touch controls on
this dashboard (Program-mode Q-Links and their own sub-pages cover them).

On pages with local tabs, the published Q-Link map follows the **default local
view** (`MAIN`, `ADSR`, `RND 1-2`, `ROWS 1-4`, `DISTORT`, etc.). The Q-Link map
cannot follow a page-local tab in the MPC SDK, so the additional local views are
touch/top-bar controls. A touch on an advanced control still selects its
physical column bank, but the four hardware knobs keep editing the default view.
Use the default view for hardware-knob editing, or the dedicated OSC/ENV/LFO
sub-pages for the same parameters.

Program/Track Q-Link mode maps Q-Link 1–8 to MACRO 1–8, followed by volume,
voice amplitude, polyphony, transposition/tune, the FX chain bypass/mix and the
preset selector.

### Factory presets

Select **Preset** in the centre of the VOICE dashboard (double-tap/Enter opens
the preset list; a Q-Link or touch drag steps through the 15 presets). Selecting
a preset loads the original `.aurixon` state on a background thread and swaps it
in at a block boundary, so no file I/O or allocation happens on the audio
thread. The swap updates the MPC parameters and the eight macro names; the
display is refreshed when the names differ. In particular:

- *Soul Lead Pluck* shows `ATTACK`, `REVERB`, `FILTER`, `LEAD` and `MACRO 5–8`.
- *Alone Bass* shows `HIGHPASS` and `MACRO 2–8`.
- All other factory presets show `MACRO 1–8`.

The generated files in `Presets/*.xpl` are built from the original preset files
too. A normal project save always serialises the live engine state, never an
unapplied preset selection.

### Live curves

- **OSC 1–5 / LIVE WAVETABLE** plots the currently selected frame of the
  oscillator's current wavetable. It reads the engine's current wavetable data
  (`getAllData()`), not the audio thread's short-lived active pointer. The graph
  stays visible across the `MAIN / PITCH / SHAPE` views.
- **LFO 1–8 / MODULATION SHAPE** plots the selected LFO's rendered
  `LineGenerator` curve using the audio-rate interpolation buffer, unipolar
  0..1, with no extra half-height offset or inversion.
- **FILTER 1–4 / LIVE RESPONSE** and **FX FLT / RESPONSE** sweep frequency
  logarithmically and draw a response derived from cutoff, resonance, model and
  style. It is a guide to the controls (the engine's filter shaders remain the
  source of truth for the exact response).
- **ENV 1–6 / ADSR** are the MPC's native Envelope widgets, bound directly to
  the attack, decay, sustain and release parameters; delay and hold each have
  their own control next to the graph.

Curves animate while a note is held or the host transport is playing, and for
three seconds after any control change or factory preset switch. When nothing
is playing the last trace remains visible, which avoids pointless host UI work.
The Plotter history spans two seconds and is fed at 30 Hz, so an LFO/wavetable
cycle is traced with about 60 samples.

### Effects

Turning on an effect's Power control inserts that effect's base instance into
the first empty slot of AURIXON's effect chain. The factory presets keep the
chain stored in their original files. The VOICE dashboard also exposes the whole
chain's **FX Bypass** and **FX Mix** controls, so the common "why is my effect
silent?" trap (switch on, but no chain slot) is fixed. Effects in use (all
parameters of the first/base instance):

- Chorus: all 12 parameters
- Compressor: all 20 parameters (main thresholds/ratios/times, enabled bands and
  low/mid/high gains)
- Delay: all 12 parameters
- Distortion: type, drive, mix, filter order/cutoff/resonance/blend
- EQ: all 13 parameters
- Flanger: all parameters, including phase offset
- Phaser: all 10 parameters
- Reverb: all 13 parameters
- **FX Filter:** all 15 parameters, with a live response plot (the ninth effect
  type, including filter-to-filter routing inputs on the voice filters)

### Modulation matrix

The **MATRIX** page edits eight connections of the engine's 64-row modulation
matrix. For each row there are:

- source: all 37 engine modulation sources
- destination: 199 useful destinations, including every destination used by the
  factory presets (oscillator, filter, sampler, envelope, effect and modulation
  amount controls)
- amount, power, bipolar, stereo and bypass

The `ROWS` views show source, destination, amount and bypass; the `SHAPE` views
show amount, power, bipolar and stereo. Changing a source or destination
updates the real `ModulationConnection` in the live synth, so it takes effect at
the next audio block without a rebuild. The adapter parameters for the eight
rows are saved with the plugin state and resynchronised from the engine when a
preset is loaded. Rows 9–64 from factory presets still load and apply normally;
they are simply not editable from the touch screen in this version.

### Other ported controls

- 8 macros, master volume, voice amplitude, polyphony, voice transpose/tune
- **5 oscillators: all 32 parameters each** (the complete per-oscillator
  set: power, level, pan, tune, transpose, frame, unison voices/detune/blend,
  stack style, detune power/range, spectral unison, frame/stereo/distortion/
  morph spreads, phase/random phase/transpose quantization, distortion and
  morph types/amounts, FM/RM destination/source/soundfont, RAND AMP pattern,
  MIDI track, smooth interpolation, view 2D)
- **4 voice filters: all 18 parameters each** (15 main controls plus the three
  filter-to-filter input selectors)
- **6 envelopes: all 9 parameters each** (delay, attack, hold, decay, sustain,
  release, attack/decay/release powers)
- **8 LFOs: all 12 parameters each** (rate, sync, tempo, fade, phase, stereo,
  delay, sync type, smoothing mode/time, keytrack transpose/tune)
- 4 random LFOs: all 8 parameters each
- 3 samplers: all 14 parameters each
- **SoundFont module:** on, program, auto level, transpose, tune, level, pan,
  trim and destination (plus the sampler controls in the same local view)
- Arpeggiator: on, 12 note switches, shape, octaves and rate division
- Chord + Scale: chord on and 12 note switches, scale on/root/type
- MPE: on/off, zone, channels, bend range, parameter/performance locks,
  Press/Slide switches

In total the touch interface directly references **664 distinct engine
controls** (out of 1,827), plus 18 visualisation controls, 16 matrix selection
controls and the 8 MPE settings. The host reports **1,870 parameters** in total.

## Not ported / scope limits

The MPC screen has 32 tabs and 16 controls per page; the following parts of the
full desktop editor are not exposed in this version:

- The 3D and Sample pseudo-views of the oscillator display. The live 2D
  wavetable strip is shown on every oscillator page, and all waveform data is
  still in the sound; only the alternative visualisations are omitted.
- Effects instances 2–8 and effect-rack reordering. The first/base instance of
  each effect type is fully editable; instances 2–8 from factory presets still
  load and sound, and remain reachable through automation/state.
- Modulation-matrix rows 9–64. Rows 1–8 are editable; only 199 curated
  destinations are offered in the touch menu (the engine accepts more).
- Wavetable drawing/import/resynthesis, LFO shape drawing/import, sample and
  SoundFont file loading, tuning-file loading, and the preset library/save/
  delete/bank services. SoundFont and sampler parameters are exposed, but the
  sample/SF file assets must already be part of the loaded preset.
- The `macro_all` aggregate source is not on a page (it is still available as a
  modulation source in the MATRIX source list).
- The desktop JUCE editor, library browser, theme manager and online updater.
- Local-tab views after the first view are touch-only for Q-Links; see the
  Q-Link section above. There is also no highlight indication of the selected
  Q-Link bank because the non-working highlight rectangles were removed.

These are engine/desktop limitations or deliberate scope cuts, not silent
claims of parity. The sound engine and all 1,827 engine parameters remain
available to automation and project state.

## Build

Clone the [MPC Plugin Builder SDK](https://github.com/inmusic-software/mpc-plugin-builder-sdk)
next to this repository, then run:

```sh
./mpc-plugin/AURIXON/build_mpc.sh
```

By default the helper expects the SDK at `../mpc-plugin-builder-sdk`. Set
`MPC_PLUGIN_BUILDER_SDK` if it is checked out elsewhere. The build creates
native, ARMv7 and ARM64 artifacts, packages the Factory content, copies the
custom Plugin Skins, adds the standard MPE settings sub-page, generates the
`.xpl` presets and runs SDK validation.

`Content/Factory` links to the repository's `factory/` directory; keep that
link intact so builds include the original content. On Windows a plain Git
checkout cannot follow symbolic links. Materialize `Content/Factory` as a real
directory (copy `factory/` there) for a local build, or use MSYS/Git Bash with
symlink support.

The skin is generated from `skins/parameters.json` (index, id, name, kind,
choices, min/max/default and unit for every host parameter) by
`skins/generate_skin.py`. This matters: the previous skin hard-coded parameter
numbers and Q-Link positions, so adding two visual parameters silently moved
MPE and every later index. To regenerate after changing the C++ parameter list:

1. Build natively and run the SDK host simulator's `describe` command against
   `build/native/aurixon.dll`.
2. Rebuild `skins/parameters.json` from that descriptor (`describe` reports the
   authoritative choices for every choice parameter, including the 200-entry
   matrix destination menus; `dump` is only an inference and is not reliable for
   large choice lists).
3. Run `python3 mpc-plugin/AURIXON/skins/generate_skin.py --render` (requires
   Google Chrome or Chromium to rasterize the SVG assets).

The checked-in TUI, Q-Links, `parameters.json` and artwork are already
generated, so a normal build does not need Chrome or a manifest dump. The skin
generator resolves every control from parameter IDs; `AURIXON_PARAM_MANIFEST`
is still available for debugging but is not required by the generator.

The SDK host simulator can exercise the native plugin before installation:

```sh
python3 ../mpc-plugin-builder-sdk/tools/build.py mpc-plugin/AURIXON --target native
../mpc-plugin-builder-sdk/.sdk-tools/host_sim \
  mpc-plugin/AURIXON/build/native/aurixon.dll test --seconds 2 --block 512
```

The current local host-sim compatibility build (with a POSIX `getline` shim for
Windows) lives in the SDK's `.sdk-tools` directory and was used for the
verification of this version.

## CI and releases

GitHub Actions builds and tests the native, ARMv7, and ARM64 variants on pull
requests and pushes to `main`. To publish an MPC release, push a tag matching
`mpc-v*` (for example, `mpc-v1.0.0`); the workflow creates the GitHub Release
and attaches the ZIP package directly. Publishing a release from the GitHub UI
also triggers a build and attaches the package to that release. Pull requests
and branch builds retain their ZIP as a temporary Actions artifact. The SDK
checkout is pinned to version `v1.2`.

## Install on MPC One

MPC One requires MPC OS 3.10.1 or later. In **Preferences → Enhancements
(Beta)**, enable **Enable Enhancements** and **External Plugin Support**.
Copy the generated `AURIXON - VST - AURIXON` folder into `VST2 Plugins` on a
USB drive or SD card. This project does not install files directly on the MPC.

## License

This plugin and the AURIXON engine are covered by
[GNU GPL version 3](../../LICENSE). Bundled dependencies retain
their own licenses and notices.
