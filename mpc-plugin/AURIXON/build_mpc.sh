#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$PROJECT_DIR/../.." && pwd)"
SDK_DIR="${MPC_PLUGIN_BUILDER_SDK:-$(dirname "$REPO_ROOT")/mpc-plugin-builder-sdk}"

if [[ ! -f "$SDK_DIR/tools/build.py" ]]; then
    printf 'MPC Plugin Builder SDK not found: %s\n' "$SDK_DIR" >&2
    printf 'Set MPC_PLUGIN_BUILDER_SDK to its checkout path.\n' >&2
    exit 1
fi

INCLUDE_DIRS=(
    "$REPO_ROOT/headless/JuceLibraryCode"
    "$REPO_ROOT/third_party/JUCE/modules"
    "$REPO_ROOT/src/common"
    "$REPO_ROOT/src/common/wavetable"
    "$REPO_ROOT/src/interface/editor_components"
    "$REPO_ROOT/src/interface/editor_sections"
    "$REPO_ROOT/src/interface/look_and_feel"
    "$REPO_ROOT/src/interface/wavetable"
    "$REPO_ROOT/src/interface/wavetable/editors"
    "$REPO_ROOT/src/interface/wavetable/overlays"
    "$REPO_ROOT/src/standalone"
    "$REPO_ROOT/src/synthesis/synth_engine"
    "$REPO_ROOT/src/synthesis/effects"
    "$REPO_ROOT/src/synthesis/filters"
    "$REPO_ROOT/src/synthesis/framework"
    "$REPO_ROOT/src/synthesis/lookups"
    "$REPO_ROOT/src/synthesis/modulators"
    "$REPO_ROOT/src/synthesis/modules"
    "$REPO_ROOT/src/synthesis/producers"
    "$REPO_ROOT/src/synthesis/utilities"
    "$REPO_ROOT/third_party"
)

include_path="$(IFS=:; printf '%s' "${INCLUDE_DIRS[*]}")"
export CPATH="$include_path${CPATH:+:$CPATH}"

exec python3 "$SDK_DIR/tools/build.py" "$PROJECT_DIR" \
    --define HEADLESS=1 \
    --define NO_AUTH=1 \
    --define LINUX=1 \
    --define JUCE_USE_CURL=0 \
    --define JUCE_DSP_USE_SHARED_FFTW=0 \
    --define '__DATE__="Jan  1 1970"' \
    --define '__TIME__="00:00:00"' \
    "$@"
