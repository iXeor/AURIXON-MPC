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

#include "reorderable_effect_chain.h"

#include "chorus_module.h"
#include "compressor_module.h"
#include "delay_module.h"
#include "distortion_module.h"
#include "equalizer_module.h"
#include "flanger_module.h"
#include "filter_module.h"
#include "phaser_module.h"
#include "reverb_module.h"
#include "synth_parameters.h"
#include "synth_strings.h"

#include <algorithm>
#include <cmath>
#include <new>

namespace vital {

  class FilterFxModule : public SynthModule {
    public:
      enum {
        kAudio,
        kKeytrack,
        kNumInputs
      };

      FilterFxModule(const Output* keytrack, const std::string& prefix) : SynthModule(kNumInputs, 1) {
        filter_ = new FilterModule(prefix);
        filter_->setCreateOnValue(false);
        filter_->setMono(true);
        addSubmodule(filter_);
        addProcessor(filter_);
        filter_->useOutput(output());
        filter_->plug(&input_, FilterModule::kAudio);
        filter_->plug(keytrack, FilterModule::kKeytrack);
      }

      void processWithInput(const poly_float* audio_in, int num_samples) override {
        utils::copyBuffer(input_.buffer, audio_in, num_samples);
        filter_->process(num_samples);
      }

      void setOversampleAmount(int oversampling) override {
        input_.ensureBufferSize(kMaxBufferSize * oversampling);
        SynthModule::setOversampleAmount(oversampling);
      }

    private:
      FilterModule* filter_;
      Output input_;
  };

  std::string ReorderableEffectChain::effectName(int index) {
    return strings::kEffectOrder[index];
  }

  std::string ReorderableEffectChain::effectOnControl(int index, int instance) {
    return controlInstanceName(strings::kEffectOrder[index] + "_on", instance);
  }

  ReorderableEffectChain::ReorderableEffectChain(const Output* beats_per_second, const Output* keytrack) :
      vital::SynthModule(kNumInputs, 1), beats_per_second_(beats_per_second), keytrack_(keytrack) {
    for (int instance = 0; instance < constants::kMaxEffectInstances; ++instance)
      equalizer_memory_[instance] = nullptr;

    for (int slot = 0; slot < constants::kMaxEffectSlots; ++slot) {
      effects_[slot] = nullptr;
      carriers_[slot] = nullptr;
      effects_on_[slot] = nullptr;
      chain_slots_[slot] = nullptr;
    }

    for (int instance = 0; instance < constants::kMaxEffectInstances; ++instance) {
      for (int i = 0; i < constants::kNumEffects; ++i) {
        int slot = instance * constants::kNumEffects + i;
        SynthModule* host = createEffectModule(i, instance);
        VITAL_ASSERT(host);
        if (host == nullptr)
          continue;

        host->setInstance(instance);
        // Build the control graph (and, temporarily, the DSP wiring) for one
        // instance at a time. The heavy DSP processors are released again
        // immediately; only the control/modulation graph is kept alive. This
        // keeps the full host parameter layout and the modulation routes while
        // the peak memory is one instance instead of the whole pool.
        host->init();
        host->releaseDspProcessors();
        carriers_[slot] = host;
        absorbControlData(host);

        control_map controls = host->getControls();
        std::vector<std::pair<Value*, mono_float>>& defaults = control_defaults_[slot];
        defaults.reserve(controls.size());
        for (auto& entry : controls) {
          if (!Parameters::isParameter(entry.first))
            continue;
          defaults.emplace_back(entry.second, Parameters::getDetails(entry.first).default_value);
        }

        effects_on_[slot] = createBaseControl(effectOnControl(i, instance));
      }
    }

    for (int i = 0; i < constants::kMaxEffectSlots; ++i)
      chain_slots_[i] = createBaseControl(constants::effectSlotControlName(i));

    chain_mix_ = createBaseControl("effect_chain_mix");
    chain_bypass_ = createBaseControl("effect_chain_bypass");
  }

  ReorderableEffectChain::~ReorderableEffectChain() {
    for (int slot = 0; slot < constants::kMaxEffectSlots; ++slot) {
      delete carriers_[slot];
      carriers_[slot] = nullptr;
    }
  }

  SynthModule* ReorderableEffectChain::createEffectModule(int index, int instance) {
    switch(index) {
      case constants::kChorus:
        return new ChorusModule(beats_per_second_);
      case constants::kCompressor:
        return new CompressorModule();
      case constants::kDelay:
        return new DelayModule(beats_per_second_);
      case constants::kDistortion:
        return new DistortionModule();
      case constants::kEq: {
        EqualizerModule* eq = new EqualizerModule();
        equalizer_memory_[instance] = eq->getAudioMemory();
        return eq;
      }
      case constants::kFlanger:
        return new FlangerModule(beats_per_second_);
      case constants::kFilterFx: {
        // The filter names its controls after the prefix it is handed, so every
        // copy past the first takes a numbered prefix instead of a module-wide map.
        std::string prefix = instance == 0 ? "filter_fx" : "filter_fx_" + std::to_string(instance + 1);
        return new FilterFxModule(keytrack_, prefix);
      }
      case constants::kPhaser:
        return new PhaserModule(beats_per_second_);
      case constants::kReverb:
        return new ReverbModule();
      default:
        return nullptr;
    }
  }

  bool ReorderableEffectChain::slotHasNonDefaultControls(int slot) const {
    for (const auto& entry : control_defaults_[slot]) {
      if (std::abs(entry.first->value() - entry.second) > 1.0e-4f)
        return true;
    }
    return false;
  }

  void ReorderableEffectChain::notifyStatusChanged(int slot) {
    int type = slot % constants::kNumEffects;
    int instance = slot / constants::kNumEffects;
    status_changes_.emplace_back(type, instance);
  }

  void ReorderableEffectChain::takeEffectStatusChanges(std::vector<std::pair<int, int>>& changes) {
    changes.insert(changes.end(), status_changes_.begin(), status_changes_.end());
    status_changes_.clear();
  }

  bool ReorderableEffectChain::realizeEffect(int slot) {
    if (effects_[slot] != nullptr || carriers_[slot] == nullptr)
      return effects_[slot] != nullptr;

    const int instance = slot / constants::kNumEffects;
    const int type = slot % constants::kNumEffects;

    SynthModule* module = nullptr;
    try {
      module = createEffectModule(type, instance);
    }
    catch (...) {
      module = nullptr;
    }
    if (module == nullptr)
      return false;

    module->setInstance(instance);
    bool initialized = false;
    try {
      // Return the controls recorded by the control-only host instead of
      // building a second parameter graph. The DSP plugs into the same
      // outputs the host parameter/value objects keep alive.
      // data_ holds the aggregated control/modulation bookkeeping of every
      // carrier (including nested FX filter / Formant modules).
      SynthModule::beginControlAdoption(data_);
      module->init();
      SynthModule::endControlAdoption();
      initialized = true;
    }
    catch (...) {
      SynthModule::endControlAdoption();
      initialized = false;
    }
    if (!initialized) {
      delete module;
      return false;
    }

    addProcessor(module);
    const int oversample = std::max(1, getOversampleAmount());
    module->setSampleRate(getSampleRate() / oversample);
    module->setOversampleAmount(oversample);
    // The chain has already been told the current time for this block, before
    // the instance existed. Bring the fresh module to the same timeline as
    // the other effects (phase-locked chorus/flanger/phaser).
    module->correctToTime(last_corrected_seconds_);
    // A module that has been alive since engine construction would have been
    // reset by the engine's initial allSoundsOff(); do the same for a freshly
    // realized instance so its transient state matches a long-lived one.
    module->hardReset();

    effects_[slot] = module;
    slot_fade_[slot] = 0.0f;
    if (type == constants::kEq)
      equalizer_memory_[instance] = static_cast<EqualizerModule*>(module)->getAudioMemory();
    notifyStatusChanged(slot);
    return true;
  }

  void ReorderableEffectChain::releaseEffect(int slot) {
    SynthModule* module = effects_[slot];
    if (module == nullptr)
      return;

    effects_[slot] = nullptr;
    slot_fade_[slot] = 0.0f;
    const int instance = slot / constants::kNumEffects;
    const int type = slot % constants::kNumEffects;
    if (type == constants::kEq)
      equalizer_memory_[instance] = nullptr;

    // removeProcessor() only detaches (and releases ownership of) the
    // processor, so delete it explicitly to return its DSP buffers.
    removeProcessor(module);
    delete module;
    notifyStatusChanged(slot);
  }

  void ReorderableEffectChain::setSampleRate(int sample_rate) {
    SynthModule::setSampleRate(sample_rate);
    for (int slot = 0; slot < constants::kMaxEffectSlots; ++slot) {
      if (carriers_[slot] != nullptr)
        carriers_[slot]->ProcessorRouter::setSampleRate(sample_rate);
    }
  }

  void ReorderableEffectChain::setOversampleAmount(int oversample) {
    SynthModule::setOversampleAmount(oversample);
    for (int slot = 0; slot < constants::kMaxEffectSlots; ++slot) {
      if (carriers_[slot] != nullptr)
        carriers_[slot]->ProcessorRouter::setOversampleAmount(oversample);
    }
  }

  void ReorderableEffectChain::process(int num_samples) {
    const poly_float* audio_in = input(kAudio)->source->buffer;
    processWithInput(audio_in, num_samples);
  }

  void ReorderableEffectChain::processWithInput(const poly_float* audio_in, int num_samples) {
    bool referenced[constants::kMaxEffectSlots] = {};
    for (int chain_index = 0; chain_index < constants::kMaxEffectSlots; ++chain_index) {
      int slot_id = (int)std::round(chain_slots_[chain_index]->value());
      if (slot_id > 0 && slot_id <= constants::kMaxEffectSlots)
        referenced[slot_id - 1] = true;
    }

    auto needed = [&](int slot) {
      return referenced[slot] || effects_on_[slot]->value() >= 0.5f ||
             slot_fade_[slot] > 0.0f || slotHasNonDefaultControls(slot);
    };

    // Realize what this block needs and advance the control graphs of all live
    // instances (the DSP modules only contain processors, not controls).
    for (int slot = 0; slot < constants::kMaxEffectSlots; ++slot) {
      if (effects_[slot] == nullptr && needed(slot))
        realizeEffect(slot);
      if (effects_[slot] != nullptr)
        carriers_[slot]->processControlGraph(num_samples);
    }

    const poly_float* dry = audio_in;
    const poly_float* wet = audio_in;
    bool visited[constants::kMaxEffectSlots] = {};
    static constexpr float kToggleFadeSamples = 512.0f;

    if (chain_bypass_->value() <= 0.5f) {
      for (int chain_index = 0; chain_index < constants::kMaxEffectSlots; ++chain_index) {
        int slot_id = (int)std::round(chain_slots_[chain_index]->value());
        if (slot_id <= 0 || slot_id > constants::kMaxEffectSlots)
          continue;

        int slot = slot_id - 1;
        SynthModule* effect = effects_[slot];
        if (effect == nullptr)
          continue;
        bool on = effects_on_[slot]->value() >= 0.5f;
        float current = slot_fade_[slot];
        float target = on ? 1.0f : 0.0f;
        if (current <= 0.0f && target <= 0.0f) {
          if (effect->enabled())
            effect->enable(false);
          continue;
        }
        visited[slot] = true;
        if (on && !effect->enabled())
          effect->enable(true);

        effect->processWithInput(wet, num_samples);
        const poly_float* effect_out = effect->output(0)->buffer;
        if (current >= 1.0f && target >= 1.0f) {
          wet = effect_out;
          continue;
        }

        // Crossfade dry (previous chain signal) and the effect output over a
        // short ramp. This makes toggling the switch a fade instead of an
        // abrupt dry/wet jump (and keeps the dry signal continuous while the
        // wet side fades in or out).
        const int count = std::max(1, num_samples);
        float g = current;
        float step = (target > current ? 1.0f : -1.0f) / kToggleFadeSamples;
        poly_float* blended = fade_buffer_;
        for (int i = 0; i < count; ++i) {
          g += step;
          if ((step > 0.0f && g > target) || (step < 0.0f && g < target))
            g = target;
          poly_float gain(g);
          blended[i] = wet[i] * (poly_float(1.0f) - gain) + effect_out[i] * gain;
        }
        slot_fade_[slot] = g;
        wet = blended;
        if (target <= 0.0f && g <= 0.0f) {
          slot_fade_[slot] = 0.0f;
          effect->enable(false);
        }
      }
    }

    // A slot that left the chain while its fade-out was running cannot be
    // blended any more; finish the bypass immediately.
    for (int slot = 0; slot < constants::kMaxEffectSlots; ++slot) {
      if (visited[slot] || slot_fade_[slot] <= 0.0f)
        continue;
      slot_fade_[slot] = 0.0f;
      if (effects_[slot] != nullptr && effects_[slot]->enabled())
        effects_[slot]->enable(false);
    }

    // The chain-wide mix sits on top of each effect's own mix. A bypassed chain
    // hands the dry signal back untouched, so the individual switches keep their
    // state for when it is released.
    poly_float mix = chain_mix_->value();
    poly_float* output_buffer = output()->buffer;
    if (mix[0] >= 1.0f || dry == wet)
      utils::copyBuffer(output_buffer, wet, num_samples);
    else {
      poly_float dry_gain = poly_float(1.0f) - mix;
      for (int i = 0; i < num_samples; ++i)
        output_buffer[i] = dry[i] * dry_gain + wet[i] * mix;
    }

    VITAL_ASSERT(utils::isFinite(output_buffer, num_samples));

    // Give the DSP buffers of instances that are no longer needed back. Their
    // controls stay in the host and keep their values for the next preset.
    for (int slot = 0; slot < constants::kMaxEffectSlots; ++slot) {
      if (effects_[slot] != nullptr && !needed(slot))
        releaseEffect(slot);
    }
  }

  void ReorderableEffectChain::hardReset() {
    for (int i = 0; i < constants::kMaxEffectSlots; ++i) {
      if (effects_[i] != nullptr)
        effects_[i]->hardReset();
    }
  }

  void ReorderableEffectChain::correctToTime(double seconds) {
    last_corrected_seconds_ = seconds;
    for (int i = 0; i < constants::kMaxEffectSlots; ++i) {
      if (effects_[i] != nullptr)
        effects_[i]->correctToTime(seconds);
    }
  }
} // namespace vital
