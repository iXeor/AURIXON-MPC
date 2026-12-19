# AURIXON for MPC

This MPC plugin embeds AURIXON's original Vital-derived `HeadlessSynth` and
`SoundEngine`; it is not a replacement oscillator or a separate MPC-native
sound engine. The adapter exposes the engine's controls as MPC parameters,
routes MIDI through AURIXON's MIDI manager (including MPE zones), and packages
the original Factory library. The touchscreen pages use AURIXON's dark violet
and teal palette.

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
native, ARMv7, and ARM64 artifacts, packages the Factory content, generates MPC
presets and Plugin Skins, and runs SDK validation. `Content/Factory` links to
the repository's `factory/` directory; keep that link intact so builds include
the original content.

To render the UI separately:

```sh
python3 /path/to/mpc-plugin-builder-sdk/tools/preview_ui.py \
  ./mpc-plugin/AURIXON
```

The SDK host simulator can exercise the native plugin before installation.

## CI and releases

GitHub Actions builds and tests the native, ARMv7, and ARM64 variants on pull
requests and pushes to `main`. To publish an MPC release, push a tag matching
`mpc-v*` (for example, `mpc-v1.0.0`). The workflow packages the plugin and
creates or updates the GitHub release with the ZIP artifact. The SDK checkout
is pinned to version `v1.2`.

## Install on MPC One

MPC One requires MPC OS 3.10.1 or later. In **Preferences → Enhancements
(Beta)**, enable **Enable Enhancements** and **External Plugin Support**.
Copy the generated `AURIXON - VST - AURIXON` folder into `VST2 Plugins` on a
USB drive or SD card. This project does not install files directly on the MPC.

## License

This plugin and the AURIXON engine are covered by
[GNU GPL version 3](../../LICENSE). Bundled dependencies retain
their own licenses and notices.
