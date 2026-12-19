# AURIXON for MPC

This MPC plugin embeds AURIXON's original Vital-derived `HeadlessSynth` and
`SoundEngine`; it is not a replacement oscillator or a separate MPC-native
sound engine. The adapter exposes the engine's controls as MPC parameters,
routes MIDI through AURIXON's MIDI manager (including MPE zones), and packages
the original Factory library. The touchscreen pages use a near-black, fine-grid
layout with white typography, neon-green accents, square-corner panels, and
skinned controls. Double-tap an oscillator waveform to open its expanded
editor: the 2D view plots the selected live wavetable frame, the 3D view stacks
five live frame slices, and Sample view presents the same frame against a
denser sample grid. The shared frame slider edits the oscillator's actual frame
selection. The envelope graph is bound to the active ADSR values, and each LFO
graph renders the selected AURIXON curve as a live rolling preview. The master
Volume control is displayed as a linear gain ratio (`0x` to `2x`) rather than
exposing the engine's internal dB-scaled value.
The VOICE page shows one oscillator at a time: four direct tabs select
Oscillators 1–4, and the `+` tab opens the engine's fifth oscillator slot.
Macro labels follow the names stored in the loaded AURIXON preset. The selected
preset is shown in the header, in the space formerly occupied by the duplicate
logo. The custom pages omit the piano-key strip; on-screen spatial tabs switch
among the three envelopes, four LFOs, and two random LFOs without duplicating
their modules. Each page header also shows the Q-Link slot range assigned to
that page, generated directly from its Q-Link map.

The port targets MPC One and other MPC Plugin SDK hosts. It includes the
synthesis, modulation, effects, and factory sounds provided by the headless
engine, subject to MPC's plugin and host limits. It does not include the
desktop JUCE editor, desktop library browser, theme manager, online updater, or
other desktop-only services.

## Build

Clone the [MPC Plugin Builder SDK](https://github.com/inmusic-software/mpc-plugin-builder-sdk)
next to this repository, then run:

```sh
./mpc-plugin/AURIXON/build_mpc.sh
```

By default the helper expects the SDK at `../mpc-plugin-builder-sdk`. Set
`MPC_PLUGIN_BUILDER_SDK` if it is checked out elsewhere. The build creates
native, ARMv7, and ARM64 artifacts, packages the Factory content, copies the
custom Plugin Skins, and runs SDK validation. `Content/Factory` links to the
repository's `factory/` directory; keep that link intact so builds include the
original content.

To render the UI separately:

```sh
python3 /path/to/mpc-plugin-builder-sdk/tools/preview_ui.py \
  ./mpc-plugin/AURIXON
```

The checked-in skin artwork and layouts can be regenerated with
`python3 mpc-plugin/AURIXON/skins/generate_skin.py --render`; this requires
Google Chrome or Chromium. The regular plugin build uses the generated assets
already in `skins/`.

The SDK host simulator can exercise the native plugin before installation.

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
