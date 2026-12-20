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
 * along with this program.  If not, see <http://www.gnu.org/licenses/>.
 */

#pragma once

#include "synth_module.h"

#include "synth_constants.h"

#include <utility>
#include <vector>

namespace vital {

  class StereoMemory;

  // Holds every effect instance the rack can use. The chain itself is an ordered
  // list of slots stored in the effect_slot_N controls; a slot holds one instance
  // of one effect type, and each instance has its own parameter set, so any
  // number of copies of the same effect can run side by side.
  //
  // All parameter/control state is built eagerly (so the host parameter layout
  // and the modulation routing never change), but the heavy DSP processors of
  // an instance are only constructed while the slot is needed:
  //  - referenced by the chain, or
  //  - its <effect>_on switch is on, or
  //  - at least one of its controls differs from the default value.
  // When the condition stops being true the DSP processors are released again;
  // the controls stay alive and keep their values.
  class ReorderableEffectChain : public SynthModule {
    public:
      enum {
        kAudio,
        kOrder,
        kNumInputs
      };

      ReorderableEffectChain(const Output* beats_per_second, const Output* keytrack);
      virtual ~ReorderableEffectChain();

      virtual void process(int num_samples) override;
      virtual void hardReset() override;
      virtual void processWithInput(const poly_float* audio_in, int num_samples) override;
      virtual Processor* clone() const override { return new ReorderableEffectChain(*this); }

      virtual void correctToTime(double seconds) override;
      virtual void setSampleRate(int sample_rate) override;
      virtual void setOversampleAmount(int oversample) override;

      // Returns the live DSP module when the instance is realized, otherwise
      // the control-only host (the module that owns the instance's controls).
      SynthModule* getEffect(constants::Effect effect, int instance = 0) {
        int slot = instance * constants::kNumEffects + effect;
        return effects_[slot] ? effects_[slot] : carriers_[slot];
      }
      SynthModule* getActiveEffect(constants::Effect effect, int instance = 0) {
        return effects_[instance * constants::kNumEffects + effect];
      }
      const StereoMemory* getEqualizerMemory(int instance = 0) {
        return equalizer_memory_[instance];
      }

      // Returns (effect type, instance) for every slot whose live DSP module
      // changed since the last call, so status outputs can be rebound.
      void takeEffectStatusChanges(std::vector<std::pair<int, int>>& changes);

      static std::string effectName(int index);
      static std::string effectOnControl(int index, int instance);

    protected:
      SynthModule* createEffectModule(int index, int instance);

      bool slotHasNonDefaultControls(int slot) const;
      bool realizeEffect(int slot);
      void releaseEffect(int slot);
      void notifyStatusChanged(int slot);

      const StereoMemory* equalizer_memory_[constants::kMaxEffectInstances];
      const Output* beats_per_second_;
      const Output* keytrack_;
      SynthModule* effects_[constants::kMaxEffectSlots];
      // Control-only hosts: one per pool slot, alive for the chain's lifetime.
      SynthModule* carriers_[constants::kMaxEffectSlots];
      Value* effects_on_[constants::kMaxEffectSlots];
      Value* chain_slots_[constants::kMaxEffectSlots];
      Value* chain_mix_;
      Value* chain_bypass_;
      std::vector<std::pair<Value*, mono_float>> control_defaults_[constants::kMaxEffectSlots];
      std::vector<std::pair<int, int>> status_changes_;
      double last_corrected_seconds_ = 0.0;
      // Click-free enable/disable: each slot crossfades between the dry chain
      // signal and the effect output over a short ramp instead of switching
      // abruptly. slot_fade is 0 = dry (bypassed), 1 = fully processed.
      float slot_fade_[constants::kMaxEffectSlots] = {};
      // The chain is processed at its oversampled rate: up to
      // kMaxBufferSize * kMaxOversample samples per block.
      poly_float fade_buffer_[kMaxBufferSize * kMaxOversample];

      JUCE_LEAK_DETECTOR(ReorderableEffectChain)
  };
} // namespace vital
