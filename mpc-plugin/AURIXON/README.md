# AURIXON for MPC

This plugin embeds AURIXON's original Vital-derived `HeadlessSynth` and
`SoundEngine`; it is not a replacement oscillator or a separate MPC-native
sound engine. The adapter exposes the engine controls as MPC parameters, routes
MIDI through AURIXON's MIDI manager (including MPE zones), and packages the
original Factory library.

## Interface

The touch skin is the design-strict 1280 x 628 layout from `AURIXON-Design`, with
only the background and palette changed: the user's anime artwork
(`ui-background.png`) sits behind the panels and the image-derived cyan/violet
palette is kept (BG `#080d12`, panels `#0f1a21` / `#0b1319` semi-transparent,
edge `#273b45`, accent `#63e6df`, secondary `#b9a7ff`, text `#eef6f8`, muted
`#9bb0ba`). Hard rectangles, 16 px page margins and a 56 px shared header
(logo, six equal nav cells, native PRESET, the real MASTER value bound to
`volume`, and the page Q-LINK MAP range).

| Tab | Design page | Q-LINK MAP |
| --- | --- | --- |
| VOICE | OSCILLATOR 834 px + ENVELOPE / LFO 398 px columns: OSC 1-4 plus `+` (a compact 5-tab strip only when all five oscillators exist), live wavetable, Frame slider and 8 knobs; ENV 1-3 ADSR plot and 6 knobs; LFO 1-4 / RAND 1-2 plot and 4 knobs | 01-10 |
| EFFECTS | 8-slot effect chain plus Compressor / Reverb / EQ / Delay / Distortion / Chorus cards | 01-12 |
| MATRIX | routing table (lanes 01-08: source, polarity, amount, destination, bypass) and LFO/RAND + Macro monitors; MOD REMAP and the lane-bank pager expose every lane's parameters | 01-16 |
| ADVANCE | Filter 1 / Filter 2 response, Voice Level, Pitch & Glide, Voice Allocation | 01-13 |
| LEGACY | the 15 real factory preset cards in a 5 x 3 grid with category tabs; FILE ACTIONS keeps the file browser | 01 |
| MPE | MPE Zone, Pressure & Slide, Note Expression timeline, Expression Mapping | 01-08 |

`Q-Links.json` has exactly 10 / 12 / 16 / 13 / 1 / 8 useful Q-Link assignments
for VOICE / EFFECTS / MATRIX / ADVANCE / LEGACY / MPE; the header string is
generated from the same table, so the two cannot drift.

Every control on a design page binds an existing parameter id or a real local
tab / panel selector; nothing decorative is touchable. Native labels use the
SDK's 22 px minimum (Titillium Web) and every touch target is at least
48 x 48 px, so `validate.py --strict` reports 0 errors and 0 warnings. Section
captions, axis labels and illustrative graphs are drawn into the page SVG.

### Navigation and preserved parameter access

The old detailed parameter pages remain as secondary panels, so no parameter
access was lost (the new TUI references the same parameter set as before, and
all 64 modulation lanes are now paged):

- **VOICE**: the wavetable tap, `OSC PARAMS >` and the ENVELOPE / LFO titles
  open the old OSC 1-5 detail pages (MAIN/PITCH/SHAPE), the Wavetable Editor,
  the six ENV detail pages and the four LFO detail pages; CLOSE returns home.
- **EFFECTS**: card `EDIT` targets and chain-row names open the old effect
  pages (Chorus, Compressor, Delay, EQ, FX Filter, Distortion, Flanger, Phaser,
  Reverb); `+ ADD EFFECT` opens FX Filter.
- **ADVANCE**: `ALL PARAMETERS >` opens the old module index (Filter 1-4, ENV
  pairs, LFO pairs, Random LFO, Arpeggiator, Sampler 1-3, LFO Shape Editor,
  Files/Tuning); each tile opens its full parameter page.
- **LEGACY**: `FILE ACTIONS >` opens the file-based preset browser (PRESET,
  File Action, file page) with the existing SAVE / SAVE AS NEW / DELETE /
  RESCAN actions.
- **MATRIX**: `ROUTING` is the design routing table for lanes 01-08. `MOD
  REMAP` shows power, amount, bipolar, stereo and bypass for lanes 01-08; the
  lane-bank pager (01-08 ... 57-64) shows the same five controls for lanes
  09-64. Every lane's real `modulation_N_*` parameters are reachable.
- **Wavetable Editor**: the OSC box selects the edited oscillator (double-tap
  for the menu), SMOOTH binds the selected oscillator's
  `osc_N_smooth_interpolation`, the SHAPE / WAVETABLE boxes are the old
  `ui_wt_shape` / `ui_wt_file` pickers, FRAME is `ui_wt_frame`, and the 16
  point editors are `ui_wt_point_1..16`.

Long choice lists (matrix source / destination / polarity, editor OSC / shape /
wavetable) use the SDK's MenuOverlay, so they open with a double-tap (a single
tap selects the Q-Link bank), as on the old skins. The PRESET arrows in the
header are static glyphs; the native preset value is still shown and presets
load from the LEGACY cards or the file menus.

## Wavetable Editor

Open it by tapping the live wavetable graph on VOICE (or `OSC PARAMS >` for a
specific oscillator). Toolbar: `<- CLOSE`, title, 2D / 3D / SAMPLE tabs and the
editor note. Canvas: live wavetable / frame stack; right rail: large FRAME
read-out, OSC picker, EDIT row (DRAW indicator + SMOOTH switch), wavetable
metadata, SHAPE and WAVETABLE pickers; bottom FRAME slider with value; footer
hints.

- **2D**: the selected oscillator's live frame (`ui_wt_plot`) with sixteen
  point editors in a strip at the bottom of the canvas.
- **3D**: five stacked live frame slices (`ui_wt_slice_1..5`); the design's
  nine-trace depth view is represented by the five slice plotters the host
  actually exposes.
- **SAMPLE**: the live frame on the SAMPLE grid (the host has one editor plot,
  `ui_wt_plot`, so SAMPLE shares it; the grid and captions are separate).
- **OSC**: picks the target oscillator (`ui_wt_osc`). **SMOOTH** is a real
  switch bound to the selected oscillator's `osc_N_smooth_interpolation`
  (indexed on `ui_wt_osc`, so it edits whichever oscillator is selected).
- **FRAME**: `ui_wt_frame` slider plus native value. The design's `-1 / +1`
  step buttons are not present: the host exposes no frame-step parameter, so
  they were omitted rather than faked.
- **DRAW**: the active editing-mode indicator; the sixteen `ui_wt_point_1..16`
  sliders are always live and write the drawn frame (cosine interpolation,
  2048 samples) into the wavetable. Drawn frames are saved in project state.
- **SHAPE / WAVETABLE**: `ui_wt_shape` and `ui_wt_file`; the factory table /
  user `.wav` import and the shape generator work as before.
- The metadata Name is the live native preset name; Frames (256) and Frame size
  (2048) are engine constants.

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

The LEGACY page shows the 15 real factory presets as a 5 x 3 card grid. Each
card is a real `factory_preset` radio button (choice ids 0-14); tapping a card
loads that preset, the selected card gets the accent border, left bar and
SELECTED tag, and the shared header shows the current preset name. The category
tabs (ALL 15, LEADS 6, PLUCKS 2, BASS 1, WAVES 4, CHORDS 1, INIT 1) are local
filters: ALL shows every card, the other tabs show the card's own folder
category. Counts and membership come from `presets/presets.json`.

`FILE ACTIONS >` opens the file-based preset browser, which still provides:

- **Save File**: overwrites the selected user file; if a factory file is
  selected it writes a new `Content/User/Presets/<name>.aurixon` instead and
  never touches the factory file.
- **Save As New**: writes the complete live state to a new
  `Content/User/Presets/<name> [2,3,...].aurixon` file via the engine's state
  serializer (wavetables, LFO shapes, tuning and routing included).
- **Delete File**: removes only the currently selected user file.
- **Rescan Files**: rebuilds the PRESET menu from disk, for files copied in
  from a computer while the plugin is open. Save File, Save As New and Delete
  File also rescan automatically.

File actions are debounced for half a second so automated parameter sweeps
cannot accidentally write or delete files. User presets (`Content/User/Presets`)
and the 15 factory `.aurixon` files are still browsed by the native PRESET
menus / file actions; the card grid is the design's fast factory-preset view.

**35 converted user presets are shipped in `Content/User/Presets`** (13 Bass,
5 Chord, 8 Lead, 1 Pad, 8 Pluck). They appear as `User: <category> - <name>`
in the native PRESET menu (50 entries total with the 15 factory presets) and
in `FILE ACTIONS >`. Their `author` is `Futaba / HIGH28`, comments read
`AURIXON MPC fork by 39milli`, and no source-author or Serum metadata is kept.
See `../../SERUM_PRESETS.md` for the conversion method, full list and fidelity
limitations.

## Live curves and other controls

- Voice oscillator plots (`ui_osc_wave_N`), envelope widgets (ADSR), filter
  response plots (`ui_filter_plot_N`), LFO / random source plots
  (`ui_lfo_plot_N`) and the wavetable editor plots are live parameter-driven
  widgets. Mini gain-reduction / decay / response illustrations on the design
  cards and the MPE timeline are static, clearly informational diagrams.
- The detailed VOICE / EFFECTS / ADVANCE panels still expose the full engine
  parameter sets: all oscillator parameters, envelopes, LFOs, filters, effects,
  random LFOs, arpeggiator/chord/scale, samplers and SoundFont settings.
- Effects expose every parameter of the base instance of all nine effect types
  (including FX Filter, Compressor band gains and Flanger phase offset).
- Hardware Q-Link banks follow the per-page maps in `Q-Links.json` (VOICE 10,
  EFFECTS 12, MATRIX 16, ADVANCE 13, LEGACY 1, MPE 8); touching a control
  selects its bank as before.
- All 64 modulation lanes are reachable: lanes 01-08 in the ROUTING table plus
  MOD REMAP, and lanes 09-64 in the eight lane-bank views. The host only has
  `ui_matrix_source_1..8` / `ui_matrix_destination_1..8` pickers, so the
  source and destination menus are present for lanes 01-08; lanes 09-64 expose
  power, amount, bipolar, stereo and bypass.
- The engine improvements from earlier passes remain: asynchronous factory
  preset loading, async state swap on the audio block boundary, automatic
  effect-chain insertion when an effect is switched on, MPE settings, corrected
  enum tables, and the 64 editable modulation connections.

## Still not ported / deliberate scope

The design draft screens are migrated. The remaining limits are honest gaps of
the fixed host parameter list / MPC skin format, not missing pages:

- **Wavetable FRAME `-1 / +1` step buttons** are omitted (the host has no
  frame-step parameter; the slider, native value and 16 point editors are
  live). **DRAW** is the active mode indicator, not a separate toggle.
- **3D view** is the five real slice plotters (`ui_wt_slice_1..5`); SAMPLE
  shares the single `ui_wt_plot` frame plot. The design's illustrative nine
  traces and sample stems are not fabricated; the grid/captions match.
- **MATRIX summary / tags**: there is no "active route count" or per-source
  routed flag in the host, so the ROUTING SUMMARY shows the static 64-lane /
  8-bank structure instead of a live count, and the source tags read LFO/RAND
  (type) rather than a live ROUTED state. LFO/RAND rate values and the eight
  macro values are real native read-outs. Sparklines are illustrative shapes.
- **Macro sources** are read-only value read-outs (plus the real
  `macro_control_N` parameters on the detail panels); the design's macro source
  rows are not sliders on the matrix page.
- **ADVANCE** exposes the engine's one symmetric `pitch_bend_range` as the Bend
  knob plus a PITCH BEND RANGE slider (the design's Up/Down rows would be two
  controls for one parameter). **Voice Allocation** shows the real polyphony
  value/slider, the real `legato` POLY/LEGATO radio and the real `mpe_on`
  switch; the eight voice-slot rectangles are an allocation illustration (the
  host has no per-slot enable parameter), and MONO is derived from polyphony 1
  (captioned "MONO = POLYPHONY 1").
- **MPE** live Pressure/Slide meters and the three-note timeline are
  illustrative; all eight real MPE parameters (enable, zone, member channels,
  bend range, press/slide, parameter locks) are bound. Master channel is fixed
  at 1 in the engine.
- **LEGACY** category tabs filter the 15 factory cards locally; the full file
  browser is the FILE ACTIONS view (native PRESET + File Action menus).
- **Header**: the PRESET arrows are static glyphs (presets load from the cards
  or the file menus); MASTER shows the real `volume` value; the Q-LINK MAP
  string is generated to match `Q-Links.json`.
- **Typography**: native labels are 22 px Titillium Web because the SDK design
  rules (and `validate.py --strict`) require >= 22 px on the touch screen; the
  draft's 11-15 px type is kept for the SVG section captions / axis labels.
  Touch controls are >= 48 x 48 px, so the design's 70 x 28 switches keep their
  70 x 28 image inside a 70 x 48 tap area.
- **Effect instances 2-8 and rack reordering** remain unavailable on the touch
  screen; the base instance of each effect is complete and factory presets
  load their multi-instance chains intact.
- **3D / freehand** drawing: the MPC SDK has no custom drawing widget, so
  wavetable drawing is the 16-point frame editor and LFO drawing is the
  16-point LineGenerator editor plus the built-in shapes.
- **Preset** loading from the LEGACY cards sets `factory_preset` (and the
  plugin loads that factory file as before); user presets are still file-based
  through the FILE ACTIONS menus.
- The desktop JUCE library browser, theme manager, updater and wavetable
  component-graph editor (adding/removing Wavetable components/keyframes) are
  not part of the MPC build.
- Sample / SoundFont / tuning loading uses the touch menus over
  `Content/User/...`; there is no native file picker.
- Q-Link assignments follow the default panel of each top-level tab; expanded
  touch panels and editors are touch-operated (the MPC skin format has one
  fixed Q-Link map per tab).

The sound engine and all 1,927 host parameters remain available to automation
and project state.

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
