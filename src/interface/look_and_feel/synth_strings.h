/* Copyright 2013-2019 Matt Tytel
 *
 * vital is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * vital is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with vital.  If not, see <http://www.gnu.org/licenses/>.
 */

#pragma once

#include <string>
#include "synth_constants.h"

namespace strings {
  inline const std::string kOffOnNames[] = {
    "Off",
    "On"
  };

  inline const std::string kWavetableDimensionNames[] = {
    "3D",
    "2D",
    "SP"
  };

  inline const std::string kOversamplingNames[] = {
    "1x",
    "2x",
    "4x",
    "8x"
  };

  inline const std::string kDelayStyleNames[] = {
    "Mono",
    "Stereo",
    "Ping Pong",
    "Mid Ping Pong",
  };

  inline const std::string kCompressorBandNames[] = {
    "Multiband",
    "Low Band",
    "High Band",
    "Single Band"
  };

  inline const std::string kCompressorBandShortNames[] = {
    "Multiband",
    "Low Band",
    "High Band",
    "Single"
  };

  inline const std::string kPresetStyleNames[] = {
    "Bass",
    "Lead",
    "Keys",
    "Pad",
    "Percussion",
    "Sequence",
    "Experiment",
    "SFX",
    "Template",
  };

  inline const std::string kUnisonStackNames[] = {
    "Unison",
    "Center Drop 12",
    "Center Drop 24",
    "Octave",
    "2x Octave",
    "Power Chord",
    "2x Power Chord",
    "Major Chord",
    "Minor Chord",
    "Harmonics",
    "Odd Harmonics",
  };

  inline const std::string kFilterStyleNames[] = {
    "12dB",
    "24dB",
    "Notch Blend",
    "Notch Spread",
    "B/P/N"
  };

  inline const std::string kDiodeStyleNames[] = {
    "Low Shelf",
    "Low Cut"
  };

  inline const std::string kCombStyleNames[] = {
    "Low High Comb",
    "Low High Flange+",
    "Low High Flange-",
    "Band Spread Comb",
    "Band Spread Flange+",
    "Band Spread Flange-"
  };

  inline const std::string kFrequencySyncNames[] = {
    "Seconds",
    "Tempo",
    "Tempo Dotted",
    "Tempo Triplets",
    "Keytrack"
  };

  inline const std::string kDistortionTypeShortNames[] = {
    "Soft Clip",
    "Hard Clip",
    "Lin Fold",
    "Sine Fold",
    "Bit Crush",
    "Down Samp",
  };

  inline const std::string kDistortionTypeNames[] = {
    "Soft Clip",
    "Hard Clip",
    "Linear Fold",
    "Sine Fold",
    "Bit Crush",
    "Down Sample",
  };

  inline const std::string kDistortionFilterOrderNames[] = {
    "None",
    "Pre",
    "Post",
  };

  inline const std::string kFilterModelNames[] = {
    "Analog",
    "Dirty",
    "Ladder",
    "Digital",
    "Diode",
    "Formant",
    "Comb",
    "Phaser",
  };

  inline const std::string kPredefinedWaveformNames[] = {
    "Sin",
    "Saturated Sin",
    "Triangle",
    "Square",
    "Pulse",
    "Saw",
  };

  inline const std::string kEffectOrder[] = {
    "chorus",
    "compressor",
    "delay",
    "distortion",
    "eq",
    "filter_fx",
    "flanger",
    "phaser",
    "reverb"
  };

  inline const std::string kRackTypeNames[] = {
    "No Effect",
    "Ring Mod",
    "Freq Shift",
    "Stereo Image",
    "Waveshaper"
  };

  inline const std::string kArpShapeNames[] = {
    "Up",
    "Down",
    "Up Down",
    "Down Up",
    "Random",
    "As Played"
  };

  inline const std::string kArpRateNames[] = {
    "1/4",
    "1/8",
    "1/16",
    "1/32",
    "1/8 T",
    "1/16 T"
  };

  inline const std::string kNoteNames[12] = {
    "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"
  };

  // Scale lock masks. Each entry is the set of semitones above the root that
  // belong to the scale, so index 0 is the root itself.
  inline const std::string kScaleNames[] = {
    "Chromatic",
    "Major",
    "Natural Minor",
    "Harmonic Minor",
    "Dorian",
    "Phrygian",
    "Lydian",
    "Mixolydian",
    "Major Pentatonic",
    "Minor Pentatonic",
    "Blues"
  };

  inline const std::string kSyncedFrequencyNames[] = {
    "Freeze",
    "32/1",
    "16/1",
    "8/1",
    "4/1",
    "2/1",
    "1/1",
    "1/2",
    "1/4",
    "1/8",
    "1/16",
    "1/32",
    "1/64",
  };

  inline const std::string kStereoModeNames[vital::StereoEncoder::kNumStereoModes] = {
    "SPREAD",
    "ROTATE"
  };

  inline const std::string kSmoothModeNames[] = {
    "FADE IN",
    "SMOOTH"
  };

  inline const std::string kSyncShortNames[] = {
    "Trigger",
    "Sync",
    "Envelope",
    "Sustain Env",
    "Loop Point",
    "Loop Hold",
  };

  inline const std::string kSyncNames[] = {
    "Trigger",
    "Sync",
    "Envelope",
    "Sustain Envelope",
    "Loop Point",
    "Loop Hold",
  };

  inline const std::string kRandomShortNames[] = {
    "Perlin",
    "S & H",
    "Sine",
    "Lorenz",
  };

  inline const std::string kRandomNames[] = {
    "Perlin",
    "Sample & Hold",
    "Sine Interpolate",
    "Lorenz Attractor",
  };

  inline const std::string kPaintPatternNames[] = {
    "Step",
    "Half",
    "Down",
    "Up",
    "Tri",
    "Pulse",
    "Valley"
  };

  inline const std::string kVoicePriorityNames[] = {
    "Newest",
    "Oldest",
    "Highest",
    "Lowest",
    "Round Robin"
  };

  inline const std::string kVoiceOverrideNames[] = {
    "Kill",
    "Steal"
  };

  inline const std::string kEqHighModeNames[] = {
    "Shelf",
    "Low Pass"
  };

  inline const std::string kEqBandModeNames[] = {
    "Shelf",
    "Notch"
  };

  inline const std::string kEqLowModeNames[] = {
    "Shelf",
    "High Pass"
  };

  inline const std::string kDestinationNames[vital::constants::kNumVoiceDestinations] = {
    "FILTER 1",
    "FILTER 2",
    "FILTER 1+2",
    "EFFECTS",
    "DIRECT OUT",
    "CHORUS",
    "COMPRESSOR",
    "DELAY",
    "DISTORTION",
    "EQ",
    "FX FILTER",
    "FLANGER",
    "PHASER",
    "REVERB",
    "FILTER 3",
    "FILTER 4"
  };

  inline const std::string kDestinationMenuNames[vital::constants::kNumVoiceDestinations] = {
    "Filter 1",
    "Filter 2",
    "Filter 1+2",
    "Effects",
    "Direct Out",
    "Chours",
    "Compressor",
    "Delay",
    "Distortion",
    "Equalizer",
    "Effects Filter",
    "Flanger",
    "Phaser",
    "Reverb",
    "FILTER 3",
    "FILTER 4"
  };

  inline const std::string kPhaseDistortionNames[] = {
    "None",
    "Sync",
    "Formant",
    "Quantize",
    "Bend",
    "Squeeze",
    "Pulse",
    "FM <- Osc",
    "FM <- Osc",
    "FM <- Sample",
    "RM <- Osc",
    "RM <- Osc",
    "RM <- Sample"
  };

  inline const std::string kSpectralMorphNames[] = {
    "None",
    "Vocode",
    "Formant Scale",
    "Harmonic Stretch",
    "Inharmonic Stretch",
    "Smear",
    "Random Amplitudes",
    "Low Pass",
    "High Pass",
    "Phase Disperse",
    "Shepard Tone",
    "Spectral Time Skew",
  };
} // namespace strings
