# AURIXON for MPC

This plugin embeds AURIXON's original Vital-derived `HeadlessSynth` and
`SoundEngine`; it is not a replacement oscillator or a separate MPC-native
sound engine. The adapter exposes the engine controls as MPC parameters, routes
MIDI through AURIXON's MIDI manager (including MPE zones), and packages the
original Factory library.

## Interface

The touch interface is a 32-tab, six function-key layout. Press a function key
again to cycle through its sub-pages. All controls live in four columns of four
slots inside the safe area left of the Q-Link sidebar; the rightmost 280 px is
never used by a control.

| Function key | Sub-pages |
| --- | --- |
| **VOICE** | `VOICE` (macros, preset, global voice, FX chain), `OSC 1`–`OSC 5`, `MPE` |
| **FILTER** | `FLT 1`–`FLT 4` |
| **MOD** | `ENV 1-2`, `ENV 3-4`, `ENV 5-6`, `LFO 1-2`, `LFO 3-4`, `LFO 5-6`, `LFO 7-8` |
| **PLAY** | `RND 1-2`, `RND 3-4`, `ARP`, `CHORD` (Chord + Scale), `SMP 1`–`SMP 3` |
| **FX A** | `CHORUS`, `COMP`, `DELAY`, `EQ` |
| **FX B** | `DISTFLNG` (Distortion + Flanger), `PHASER`, `REVERB` |

`MPE` is the last sub-page of **VOICE**. Pressing the VOICE function key cycles
through the oscillator pages to it. The MPE page is the SDK's standard MPE
settings page: MPE on/off, zone, member channels, bend range and locks, plus the
Press/Slide switches. The lower-level press/slide destinations remain the
AURIXON aftertouch and slide modulation sources (and the existing presets route
those as they always did).

### Q-Links

Each page is a 4 × 4 Q-Link grid. The mapping follows the physical MPC grid:
column 1 is Q-Links 13, 9, 5, 1 from top to bottom; column 2 is 14, 10, 6, 2;
column 3 is 15, 11, 7, 3; column 4 is 16, 12, 8, 4. On a four-knob MPC One the
bank selector therefore selects one column at a time. Touching any control
attaches the `Q-Link` action, so it selects the bank containing that control.
The four column rectangles are supplied in `qlinkBoundsData`, and all pages use
`Bank Direction: "Column"`.

For example, on the VOICE page the four knobs in the first bank are MACRO 1–4,
the second bank is MACRO 5–8, and the third bank is Preset / Volume / FX Bypass
/ FX Mix.

Program/Track Q-Link mode maps Q-Link 1–8 to MACRO 1–8, followed by volume,
voice amplitude, polyphony, transposition/tune, the FX chain bypass/mix and the
preset selector.

### Factory presets

Select **Preset** on the VOICE page (double-tap/Enter opens the preset list; a
Q-Link or touch drag steps through the 15 presets). Selecting a preset loads
the original `.aurixon` state on a background thread and swaps it in at a block
boundary, so no file I/O or allocation happens on the audio thread. The swap
updates the MPC parameters and the eight macro names; the display is refreshed
when the names differ. In particular:

- *Soul Lead Pluck* shows `ATTACK`, `REVERB`, `FILTER`, `LEAD` and `MACRO 5–8`.
- *Alone Bass* shows `HIGHPASS` and `MACRO 2–8`.
- All other factory presets show `MACRO 1–8`.

The generated files in `Presets/*.xpl` are built from the original preset files
too. A normal project save always serialises the live engine state, never an
unapplied preset selection.

### Live curves

- **OSC 1–5 / LIVE WAVETABLE** plots the currently selected frame of the
  oscillator's current wavetable. It reads the engine's current wavetable data
  (`getAllData()`), not the audio thread's short-lived active pointer.
- **LFO 1–8 / MODULATION SHAPE** plots the selected LFO's rendered
  `LineGenerator` curve using the audio-rate interpolation buffer, unipolar
  0..1, with no extra half-height offset or inversion.
- **FILTER 1–4 / LIVE RESPONSE** sweeps frequency logarithmically and draws a
  response derived from cutoff, resonance, model and style. It is a guide to
  the controls (the engine's filter shaders remain the source of truth for the
  exact response).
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
chain stored in their original files. The VOICE page also exposes the whole
chain's **FX Bypass** and **FX Mix** controls, so the common "why is my effect
silent?" trap (switch on, but no chain slot) is fixed. Effects in use:

- Chorus: all 12 parameters
- Compressor: on, attack, release, mix and all 12 band threshold/ratio controls
- Delay: all 12 parameters
- Distortion: type, drive, mix, filter order/cutoff/resonance/blend
- EQ: all 13 parameters
- Flanger: all parameters except phase offset
- Phaser: all 10 parameters
- Reverb: all 13 parameters

### Other ported controls

- 8 macros, master volume, voice amplitude, polyphony, voice transpose/tune
- 5 oscillators: power, level, pan, tune, transpose, wave frame, unison
  voices/detune, distortion type/amount, spectral morph type/amount, plus the
  live wavetable view
- 4 voice filters: all 15 main parameters (power, cutoff, resonance, drive,
  mix, keytrack, model, style, blend, comb offset, formant x/y/transpose/
  resonance/spread)
- 6 envelopes: delay, attack, hold, decay, sustain, release
- 8 LFOs: rate, sync, tempo, fade in, phase, stereo
- 4 random LFOs: all 8 parameters each
- 3 samplers: all 14 parameters each (on, level, pan, tune, transpose/
  quantise, position, formants, auto root, keytrack, random phase, loop,
  bounce, destination)
- Arpeggiator: on, 12 note switches, shape, octaves and rate division
- Chord + Scale: chord on and 12 note switches, scale on/root/type
- MPE: on/off, zone, channels, bend range, parameter/performance locks,
  Press/Slide switches

## Not ported / scope limits

The MPC screen has 32 tabs and 16 controls per page; the following parts of the
full desktop editor are not exposed in this version:

- Advanced oscillator parameters not listed above: unison blend/stack style,
  frame spread, stereo spread, phase controls, distortion phase/spread, FM/RM
  source, destination, RAND AMP pattern, spectral morph spread, etc.
- The previous custom double-tap waveform overlay (2D/3D/Sample views) had no
  supported close action and mis-projected its 3D slices. It is replaced by
  the live 2D wavetable strip on every oscillator page; the 3D and Sample
  pseudo-views are not offered in this version.
- Envelope `attack_power`, `decay_power`, `release_power`
- LFO delay, smoothing, sync type and keytrack controls
- Filter-to-filter routing inputs and the 9th effect type (`filter_fx` / FX
  Filter), the SoundFont module, and multi-instance effects 2–8 / effect rack
  reordering
- Modulation-matrix connection editing (existing preset routing is still
  loaded and applied; the 64 connection rows are not editable on screen)
- Wavetable drawing/import/resynthesis, LFO shape drawing/import, sample and
  SoundFont file loading, tuning-file loading, and the preset library/save/
  delete/bank services
- The desktop JUCE editor, library browser, theme manager and online updater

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

The skin is generated from `skins/parameters.json` (index, id, name, kind and
choices for every host parameter) by `skins/generate_skin.py`. This matters:
the previous skin hard-coded parameter numbers and Q-Link positions, so adding
two visual parameters silently moved MPE and every later index. To regenerate
after changing the C++ parameter list:

1. Build natively and dump `build/params.json` with the SDK host simulator.
2. Refresh `skins/parameters.json` (keep the ids from a manifest dump; the SDK
   `dump` command provides names/kinds/choices, the plugin's
   `AURIXON_PARAM_MANIFEST` environment variable writes `index<TAB>id<TAB>name`).
3. Run `python3 mpc-plugin/AURIXON/skins/generate_skin.py --render` (requires
   Google Chrome or Chromium to rasterize the SVG assets).

The checked-in TUI, Q-Links and artwork are already generated, so a normal
build does not need Chrome.

The SDK host simulator can exercise the native plugin before installation:

```sh
python3 ../mpc-plugin-builder-sdk/tools/build.py mpc-plugin/AURIXON --target native
../mpc-plugin-builder-sdk/.sdk-tools/host_sim \
  mpc-plugin/AURIXON/build/native/aurixon.dll test --seconds 2 --block 512
```

On Windows the SDK's `host_sim.cpp` uses POSIX `getline`; use a Linux/macOS
checkout or a host-sim build with a compatibility shim for local tests there.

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
