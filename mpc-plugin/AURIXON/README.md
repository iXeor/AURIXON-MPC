# AURIXON for MPC

This plugin embeds AURIXON's original Vital-derived `HeadlessSynth` and
`SoundEngine`; it is not a replacement oscillator or a separate MPC-native
sound engine. The adapter exposes the engine controls as MPC parameters, routes
MIDI through AURIXON's MIDI manager (including MPE zones), and packages the
original Factory library.

## Interface

The touch UI now follows the desktop AURIXON page structure:

### Visual direction (aesthetic-application + Better UI/UX pass)

The reference is the original AURIXON desktop editor, interpreted through the
catalog aesthetic *Analog-Era Test Instruments* in **contemporary revival**
mode: bounded instrument panels, calibrated readouts, close label/control
proximity, waveform displays as distinct reading zones, and selective channel
colour. Tokens applied across the SVG skin: page `#0e1015`, panel `#14161b`,
surface `#1a1d24`, raised edge `#303542`, text `#eef0f5`, muted `#9aa2b1`,
primary accent violet `#b9a7ff`, waveform teal `#63e6d2`, secondary lime
`#c8f56a`. Panels use 6–8 px radii, 4 px spatial rhythm, 22 px minimum control
legends, and no decorative motion (the only animation is the live signal
plot; reduced motion is respected by the firmware's static redraw).

The Better UI/UX pass supplied the palette/contrast discipline and component
transformation: flat neon-green cards were replaced by charcoal instrument
surfaces with violet active state, teal signal traces, restrained borders and
a single consistent knob/switch/tab component family. Layout: top tab strip,
oscillator card on the left-center (no macro rail: macros were unused and are removed),
envelope and LFO modules on the right. The VOICE home shows exactly one OSC graph at
a time; OSC 1-5, ENV E1-E6 and LFO 1-4 are touch tabs that switch the graph and its
controls in place. Tapping the OSC graph opens the editable Wavetable Editor. OSC detail
pages use local tabs for their parameter groups (`MAIN / PITCH / SHAPE`).
| Top tab | Contents |
| --- | --- |
| **VOICE** | Original-style performance home: OSCILLATOR card (one OSC at a time, OSC1-OSC5 touch tabs, live graph, 10 spread controls), ENVELOPE (E1-E6 tabs, graph, 6 knobs), LFO (LFO1-LFO4 tabs, graph, 4 knobs). No macro rail. Plus full OSC 1-5 panels and the Wavetable Editor. **MPE** is the next sub-page of VOICE. |
| **EFFECTS** | Rack hub for CHORUS, COMPRESSOR, DELAY, EQ, FX FILTER, DISTORTION, FLANGER, PHASER and REVERB. |
| **MATRIX** | Modulation matrix with routing and shape views. |
| **ADVANCE** | Filter 1–4, ENV pairs, LFO pairs, RND, ARP/CHORD, Sampler 1–3, the LFO Shape Editor and FILES / TUNING. |
| **LEGACY** | File-based preset library: PRESET lists factory and User/Presets .aurixon files; Save File, Save As New, Delete File and Rescan Files. |

`MPE` is the last sub-page of **VOICE** (press the VOICE function key again to
reach it); it is the SDK's standard MPE settings page.

### Touch paging and CLOSE

The MPC has six function keys but no more parameter-slot pressure: a tab is a
full touch surface with as many controls as it needs, and module sub-pages are
opened with **touch tabs or hub cards**. Every expanded panel shows a large
**CLOSE** button in the top-left corner, which returns to its parent page
(VOICE home, EFFECTS hub or ADVANCE hub). The wavetable and LFO editors also
have CLOSE. The top-level tabs are driven by the hardware function keys; the
page-local tabs (OSC 1–5, ENV 1–6, LFO 1–4, MAIN/PITCH/SHAPE, 2D/3D/SAMPLE)
are touch buttons.

The Q-Link map is one 4 × 4 map per top-level tab and follows the default view
(home or matrix page). Touch navigation/expanded panels do not change the
hardware Q-Link assignment. The old non-working highlight rectangles and the
static accent strips were removed; `qlinkBoundsData` is empty on every tab.

## Wavetable Editor

Open it by tapping the live wavetable graph on the VOICE home page. The editor
has:

- **2D**: the selected oscillator's live frame.
- **3D**: five stacked frame slices drawn as a frame-stack view.
- **SAMPLE**: the selected frame presented as a sample-style trace.
- **TARGET 1–5**: chooses which oscillator is edited.
- **FRAME**: frame slider (0–255, clamped to the table's real frame count).
- **SHAPE**: Sine / Saw / Square / Triangle / Noise / Custom.
- **DRAW**: sixteen bipolar point sliders; drawing them synthesises the
  current frame (cosine interpolation, 2048 samples) and writes it directly to
  the wavetable. Changed frames are saved in the project's extra state, so
  drawn frames survive a project save even though the stock wavetable creator
  only serialises its source graph.
- **IMPORT**: factory `.aurixontable` tables and user `.wav` files from
  `Content/User/Wavetables`. Choosing a table loads it into the target
  oscillator; WAV files are converted to a wavetable with the engine's
  splice loader. Import also clears any drawn-frame overrides for that
  oscillator so the imported table is what you hear.

The right/left arrows and labels follow the same dark/lime visual language as
the rest of the skin; all plots are native Plotters (the SDK exposes no
third-party canvas widget), so the 3D view is a stack of five live slices
rather than a single GPU surface.

## LFO Shape Editor

ADVANCE → **LFO EDITOR**. It offers eight LFO targets, a large live shape plot,
the six built-in shape generators (Sine, Triangle, Square, Saw Up, Saw Down),
sixteen 0..1 draw points for the Custom shape, and **IMPORT** of factory/user
`.aurixonlfo` files (`Content/User/LFOs`). Point edits write the real
`LineGenerator` used by the engine, so the change is reflected in the audio
and saved in the ordinary synth state. A target tab opens/edits LFO 1–8 without
leaving the editor.

## Files, samples and tuning

ADVANCE → **FILES / TUNING**:

- **Sample Target** (Sampler 1–3) + **Load Sample**: decodes `Content/User/Samples/*.wav`
  (mono or stereo, up to 30 s) into the selected sampler, sets its name and
  reports the loaded file.
- **Load SoundFont**: loads `Content/User/Soundfonts/*.sf2` through the
  original `SoundFontBank::load`, replacing the active bank. Use the
  SOUNDFONT view on **SMP 1** to pick the program.
- **Load Tuning**: loads `.scl`, `.kbm` and `.tun` tuning files from
  `Content/User/Tuning` through `SynthBase::loadTuningFile`; tuning state is
  part of the saved synth state.

The folder paths are relative to the plugin's `Content` directory. Files are
selected from touch menus; the MPC SDK offers no arbitrary native file dialog,
so user files are placed in these folders before loading. Factory wavetables
and LFO shapes are listed directly in the import menus; factory samples are not
listed in the sample menu (the user folder is scanned) so a random parameter
sweep cannot decode the 88 factory samples. Factory presets remain read-only.

## Preset library

Presets are real files, not fixed slots. **PRESET** is a file browser: it lists
the 15 factory `.aurixon` files plus every `.aurixon` found in
`Content/User/Presets` (sorted by name). Selecting an entry loads that file.

The LEGACY page (and any page with a PRESET selector) provides:

- **Save File**: overwrites the selected user file; if a factory file is
  selected it writes a new `Content/User/Presets/<name>.aurixon` instead and
  never touches the factory file.
- **Save As New**: writes the complete live state to a new
  `Content/User/Presets/<name> [2,3,...].aurixon` file via the engine's state
  serializer (wavetables, LFO shapes, tuning and routing included).
- **Delete File**: removes only the currently selected user file.
- **Rescan Files**: rebuilds the PRESET menu from disk, for files copied in
  from a computer while the plugin is open. `Save File`, `Save As New` and
  `Delete File` also rescan automatically; files saved this way appear in the
  PRESET menu immediately.

File actions are debounced for half a second so automated parameter sweeps
cannot accidentally write or delete files.

## Live curves and other controls

- Oscillator pages show the live wavetable (`getAllData()`), envelope pages use
  native Envelope widgets bound to ADSR, filter pages and FX FILTER show a
  derived response sweep, and LFO pages show `LineGenerator` output. Curves
  animate while a note is held, transport is playing, or for three seconds
  after a control/preset change.
- All 32 parameters per oscillator, all 9 per envelope, all 12 per LFO, all 18
  per voice filter, all 8 per random LFO, all 14 per sampler and the complete
  SoundFont and arpeggiator/chord/scale parameter sets remain exposed on the
  VOICE/ADVANCE panels.
- Effects expose every parameter of the first/base instance of all nine effect
  types, including the FX Filter response graph, Compressor band gains and
  Flanger phase offset.
- The previous low-level improvements remain: hardware-accurate Q-Link bank
  mapping, asynchronous factory preset loading, async state swap on the audio
  block boundary, automatic effect-chain insertion when an effect is switched
  on, MPE settings, corrected enum tables, and eight editable modulation
  connections in the MATRIX page (with ROUTE and SHAPE views).

## Still not ported / deliberate scope

The explicit file/editor items requested for this stage are present, with
these remaining limits:

- **Effect instances 2–8 and rack reordering** are still not editable on the
  touch screen; the base instance of each effect is complete and factory
  presets still load their multi-instance chains intact.
- **Modulation matrix** still edits the first eight of the engine's 64
  connection rows. Rows 9–64 load and apply from presets and remain available
  to automation, but are not paged on screen yet. Destination menus offer 199
  curated destinations (including every destination used by the factory
  presets).
- The 3D view is a five-slice frame stack (native Plotters); there is no
  arbitrary freehand canvas because the MPC SDK has no custom drawing widget.
  Wavetable "drawing" is the 16-point frame editor; LFO drawing is the
  16-point LineGenerator editor plus the built-in shapes.
- The desktop JUCE library browser, theme manager, updater and wavetable
  component-graph editor (adding/removing Wavetable components/keyframes) are
  not part of the MPC build.
- Sample/SoundFont/tuning loading uses the touch menus over the
  `Content/User/...` folders; there is no native file picker.
- Q-Link assignments follow the default panel of each top-level tab; expanded
  touch panels (OSC details, EFX pages, ADVANCE modules, editors) are
  touch-operated. This is a consequence of the MPC skin format's fixed
  per-tab Q-Link map.

The sound engine and all 1,827 engine parameters remain available to
automation and project state. The host reports 1,924 parameters in total.

## Build

Clone the [MPC Plugin Builder SDK](https://github.com/inmusic-software/mpc-plugin-builder-sdk)
next to this repository, then run:

```sh
./mpc-plugin/AURIXON/build_mpc.sh
```

`Content/Factory` links to the repository's `factory/` directory. On Windows a
plain Git checkout cannot follow symbolic links; materialize it as a real
directory for a local build. The skin is generated from `skins/parameters.json`
by `skins/generate_skin.py`. After changing the C++ parameter list:

1. Build natively and run the SDK host simulator's `describe` command against
   `build/native/aurixon.dll`.
2. Rebuild `skins/parameters.json` from that descriptor (it is the only
   authoritative source for large choice menus such as the matrix
   destinations and file lists).
3. Run `python3 mpc-plugin/AURIXON/skins/generate_skin.py --render`.

The checked-in TUI, Q-Links, parameter snapshot and artwork are already
generated; a normal build needs neither Chrome nor a manifest dump.

The SDK host simulator can test the native plugin before installation:

```sh
python3 ../mpc-plugin-builder-sdk/tools/build.py mpc-plugin/AURIXON --target native
../mpc-plugin-builder-sdk/.sdk-tools/host_sim \
  mpc-plugin/AURIXON/build/native/aurixon.dll test --seconds 2 --block 512
```

## Install on MPC One

MPC One requires MPC OS 3.10.1 or later. In **Preferences → Enhancements
(Beta)**, enable **Enable Enhancements** and **External Plugin Support**.
Copy the generated `AURIXON - VST - AURIXON` folder into `VST2 Plugins` on a
USB drive or SD card. This project does not install files directly on the MPC.

## License

This plugin and the AURIXON engine are covered by
[GNU GPL version 3](../../LICENSE). Bundled dependencies retain
their own licenses and notices.
