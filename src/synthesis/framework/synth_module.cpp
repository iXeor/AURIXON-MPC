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

#include "synth_module.h"

#include "feedback.h"
#include "synth_constants.h"
#include "smooth_value.h"
#include "value_switch.h"
#include "operators.h"

#include <set>

namespace vital {

  namespace {
    // Set while a lazily constructed DSP module adopts the controls recorded
    // by its control-only host. Only one module init runs at a time, and the
    // whole init (including nested submodule inits) shares this context.
    thread_local std::shared_ptr<ModuleData> g_adopted_controls;

    ModuleData* adoptedModuleData() {
      return g_adopted_controls.get();
    }
  }

  void SynthModule::beginControlAdoption(const std::shared_ptr<ModuleData>& adopted) {
    g_adopted_controls = adopted;
  }

  void SynthModule::endControlAdoption() {
    g_adopted_controls.reset();
  }

  bool SynthModule::adoptingControls() {
    return g_adopted_controls != nullptr;
  }

  Value* SynthModule::createBaseControl(std::string name, bool audio_rate, bool smooth_value) {
    name = instanceName(name);
    if (ModuleData* adopted = adoptedModuleData()) {
      auto existing = adopted->controls.find(name);
      if (existing != adopted->controls.end() && existing->second != nullptr) {
        data_->controls[name] = existing->second;
        return existing->second;
      }
    }
    mono_float default_value = Parameters::getDetails(name).default_value;

    Value* val = nullptr;
    if (audio_rate) {
      if (smooth_value) {
        val = new SmoothValue(default_value);
        addMonoProcessor(val, false);
      }
      else {
        val = new Value(default_value);
        addIdleMonoProcessor(val);
      }
    }
    else {
      if (smooth_value) {
        val = new cr::SmoothValue(default_value);
        addMonoProcessor(val, false);
      }
      else {
        val = new cr::Value(default_value);
        addIdleMonoProcessor(val);
      }
    }

    data_->controls[name] = val;
    data_->control_processors.push_back(val);
    return val;
  }

  Output* SynthModule::createBaseModControl(std::string name, bool audio_rate,
                                            bool smooth_value, Output* internal_modulation) {
    name = instanceName(name);
    if (ModuleData* adopted = adoptedModuleData()) {
      auto existing = adopted->base_mod_outputs.find(name);
      if (existing != adopted->base_mod_outputs.end())
        return existing->second;
    }
    Processor* base_val = createBaseControl(name, audio_rate, smooth_value);

    Processor* mono_total = nullptr;
    if (audio_rate)
      mono_total = new ModulationSum();
    else
      mono_total = new cr::VariableAdd();

    mono_total->plugNext(base_val);
    addMonoProcessor(mono_total, false);
    data_->control_processors.push_back(mono_total);
    data_->mono_mod_destinations[name] = mono_total;
    data_->mono_modulation_readout[name] = mono_total->output();

    ValueSwitch* control_switch = new ValueSwitch(0.0f);
    control_switch->plugNext(base_val);
    control_switch->plugNext(mono_total);

    if (internal_modulation)
      mono_total->plugNext(internal_modulation);
    else
      control_switch->addProcessor(mono_total);

    addIdleMonoProcessor(control_switch);
    data_->control_processors.push_back(control_switch);
    if (smooth_value || internal_modulation)
      control_switch->set(1);
    else
      control_switch->set(0);
    data_->mono_modulation_switches[name] = control_switch;

    Output* result = control_switch->output(ValueSwitch::kSwitch);
    data_->base_mod_outputs[name] = result;
    return result;
  }

  Output* SynthModule::createMonoModControl(std::string name, bool audio_rate,
                                            bool smooth_value, Output* internal_modulation) {
    name = instanceName(name);
    if (ModuleData* adopted = adoptedModuleData()) {
      auto existing = adopted->mono_control_outputs.find(name);
      if (existing != adopted->mono_control_outputs.end())
        return existing->second;
    }
    ValueDetails details = Parameters::getDetails(name);
    Output* control_rate_total = createBaseModControl(name, audio_rate, smooth_value, internal_modulation);
    if (audio_rate) {
      data_->mono_control_outputs[name] = control_rate_total;
      return control_rate_total;
    }

    if (details.value_scale == ValueDetails::kQuadratic) {
      Processor* scale = nullptr;
      if (details.post_offset)
        scale = new cr::Quadratic(details.post_offset);
      else
        scale = new cr::Square();

      scale->plug(control_rate_total);
      addMonoProcessor(scale);
      data_->control_processors.push_back(scale);
      control_rate_total = scale->output();
    }
    else if (details.value_scale == ValueDetails::kCubic) {
      Processor* scale = nullptr;
      VITAL_ASSERT(details.post_offset == 0.0f);
      if (details.post_offset)
        scale = new cr::Cubic(details.post_offset);
      else
        scale = new cr::Cube();

      scale->plug(control_rate_total);
      addMonoProcessor(scale);
      data_->control_processors.push_back(scale);
      control_rate_total = scale->output();
    }
    else if (details.value_scale == ValueDetails::kQuartic) {
      Processor* scale = nullptr;
      VITAL_ASSERT(details.post_offset == 0.0f);
      if (details.post_offset)
        scale = new cr::Quartic(details.post_offset);
      else
        scale = new cr::Quart();

      scale->plug(control_rate_total);
      addMonoProcessor(scale);
      data_->control_processors.push_back(scale);
      control_rate_total = scale->output();
    }
    else if (details.value_scale == ValueDetails::kExponential) {
      cr::ExponentialScale* exponential = new cr::ExponentialScale(details.min, details.max, 2.0f);
      exponential->plug(control_rate_total);
      addMonoProcessor(exponential);
      data_->control_processors.push_back(exponential);
      control_rate_total = exponential->output();
    }
    else if (details.value_scale == ValueDetails::kSquareRoot) {
      cr::Root* root = new cr::Root(details.post_offset);
      root->plug(control_rate_total);
      addMonoProcessor(root);
      data_->control_processors.push_back(root);
      control_rate_total = root->output();
    }

    data_->mono_control_outputs[name] = control_rate_total;
    return control_rate_total;
  }

  Output* SynthModule::createPolyModControl(std::string name, bool audio_rate,
                                            bool smooth_value, Output* internal_modulation, Input* reset) {
    name = instanceName(name);
    if (ModuleData* adopted = adoptedModuleData()) {
      auto existing = adopted->poly_control_outputs.find(name);
      if (existing != adopted->poly_control_outputs.end())
        return existing->second;
    }
    ValueDetails details = Parameters::getDetails(name);
    Output* base_control = createBaseModControl(name, audio_rate, smooth_value);

    Processor* poly_total;
    if (audio_rate) {
      poly_total = new ModulationSum();
      if (reset)
        poly_total->useInput(reset, ModulationSum::kReset);
    }
    else
      poly_total = new cr::VariableAdd();
    addProcessor(poly_total);
    data_->control_processors.push_back(poly_total);
    data_->poly_mod_destinations[name] = poly_total;

    Processor* modulation_total;
    if (audio_rate)
      modulation_total = new Add();
    else
      modulation_total = new cr::Add();

    modulation_total->plug(base_control, 0);
    modulation_total->plug(poly_total, 1);
    addProcessor(modulation_total);
    data_->control_processors.push_back(modulation_total);

    data_->poly_modulation_readout[name] = poly_total->output();

    ValueSwitch* control_switch = new ValueSwitch(0.0f);
    control_switch->plugNext(base_control);
    control_switch->plugNext(modulation_total);

    if (internal_modulation) {
      poly_total->plugNext(internal_modulation);
      control_switch->set(1);
    }
    else {
      control_switch->addProcessor(poly_total);
      control_switch->addProcessor(modulation_total);
      control_switch->set(0);
    }
    addIdleProcessor(control_switch);
    data_->control_processors.push_back(control_switch);
    data_->poly_modulation_switches[name] = control_switch;

    Output* control_rate_total = control_switch->output(ValueSwitch::kSwitch);
    if (audio_rate) {
      data_->poly_control_outputs[name] = control_rate_total;
      return control_rate_total;
    }

    if (details.value_scale == ValueDetails::kQuadratic) {
      Processor* scale = nullptr;
      if (details.post_offset)
        scale = new cr::Quadratic(details.post_offset);
      else
        scale = new cr::Square();

      scale->plug(control_rate_total);
      addProcessor(scale);
      data_->control_processors.push_back(scale);
      control_rate_total = scale->output();
    }
    else if (details.value_scale == ValueDetails::kCubic) {
      Processor* scale = nullptr;
      VITAL_ASSERT(details.post_offset == 0.0f);
      if (details.post_offset)
        scale = new cr::Cubic(details.post_offset);
      else
        scale = new cr::Cube();

      scale->plug(control_rate_total);
      addProcessor(scale);
      data_->control_processors.push_back(scale);
      control_rate_total = scale->output();
    }
    else if (details.value_scale == ValueDetails::kQuartic) {
      Processor* scale = nullptr;
      VITAL_ASSERT(details.post_offset == 0.0f);
      if (details.post_offset)
        scale = new cr::Quartic(details.post_offset);
      else
        scale = new cr::Quart();

      scale->plug(control_rate_total);
      addProcessor(scale);
      data_->control_processors.push_back(scale);
      control_rate_total = scale->output();
    }
    else if (details.value_scale == ValueDetails::kExponential) {      
      Processor* exponential = new cr::ExponentialScale(details.min, details.max, 2.0f, details.post_offset);
      exponential->plug(control_rate_total);
      addProcessor(exponential);
      data_->control_processors.push_back(exponential);
      control_rate_total = exponential->output();
    }
    else if (details.value_scale == ValueDetails::kSquareRoot) {      
      cr::Root* root = new cr::Root(details.post_offset);
      root->plug(control_rate_total);
      addProcessor(root);
      data_->control_processors.push_back(root);
      control_rate_total = root->output();
    }

    data_->poly_control_outputs[name] = control_rate_total;
    return control_rate_total;
  }

  Output* SynthModule::createTempoSyncSwitch(std::string name, Processor* frequency,
                                             const Output* beats_per_second, bool poly, Input* midi) {
    name = instanceName(name);
    if (ModuleData* adopted = adoptedModuleData()) {
      auto existing = adopted->tempo_control_outputs.find(name);
      if (existing != adopted->tempo_control_outputs.end())
        return existing->second;
    }
    Output* tempo = nullptr;
    if (poly)
      tempo = createPolyModControl(name + "_tempo");
    else
      tempo = createMonoModControl(name + "_tempo");

    cr::Value* sync = new cr::Value(1.0f);
    data_->controls[name + "_sync"] = sync;
    data_->control_processors.push_back(sync);
    addIdleProcessor(sync);

    TempoChooser* tempo_chooser = new TempoChooser();
    tempo_chooser->plug(sync, TempoChooser::kSync);
    tempo_chooser->plug(tempo, TempoChooser::kTempoIndex);
    tempo_chooser->plug(frequency, TempoChooser::kFrequency);
    tempo_chooser->plug(beats_per_second, TempoChooser::kBeatsPerSecond);

    if (midi) {
      Output* keytrack_transpose = nullptr;
      Output* keytrack_tune = nullptr;
      if (poly) {
        keytrack_transpose = createPolyModControl(name + "_keytrack_transpose");
        keytrack_tune = createPolyModControl(name + "_keytrack_tune");
      }
      else {
        keytrack_transpose = createMonoModControl(name + "_keytrack_transpose");
        keytrack_tune = createMonoModControl(name + "_keytrack_tune");
      }

      tempo_chooser->plug(keytrack_transpose, TempoChooser::kKeytrackTranspose);
      tempo_chooser->plug(keytrack_tune, TempoChooser::kKeytrackTune);
      tempo_chooser->useInput(midi, TempoChooser::kMidi);
    }

    if (poly)
      addProcessor(tempo_chooser);
    else
      addMonoProcessor(tempo_chooser);
    data_->control_processors.push_back(tempo_chooser);

    Output* result = tempo_chooser->output();
    data_->tempo_control_outputs[name] = result;
    return result;
  }

  void SynthModule::createStatusOutput(std::string name, Output* source) {
    data_->status_outputs[instanceName(name)] = std::make_unique<StatusOutput>(source);
  }

  control_map SynthModule::getControls() {
    control_map all_controls = data_->controls;
    for (SynthModule* sub_module : data_->sub_modules) {
      control_map sub_controls = sub_module->getControls();
      all_controls.insert(sub_controls.begin(), sub_controls.end());
    }

    return all_controls;
  }

  Output* SynthModule::getModulationSource(std::string name) {
    if (data_->mod_sources.count(name))
      return data_->mod_sources[name];

    for (SynthModule* sub_module : data_->sub_modules) {
      Output* source = sub_module->getModulationSource(name);
      if (source)
        return source;
    }

    return nullptr;
  }

  const StatusOutput* SynthModule::getStatusOutput(std::string name) const {
    if (data_->status_outputs.count(name))
      return data_->status_outputs.at(name).get();

    for (SynthModule* sub_module : data_->sub_modules) {
      const StatusOutput* source = sub_module->getStatusOutput(name);
      if (source)
        return source;
    }

    return nullptr;
  }

  Processor* SynthModule::getModulationDestination(std::string name, bool poly) {
    Processor* poly_destination = getPolyModulationDestination(name);

    if (poly && poly_destination)
      return poly_destination;

    return getMonoModulationDestination(name);
  }

  Processor* SynthModule::getMonoModulationDestination(std::string name) {
    if (data_->mono_mod_destinations.count(name))
      return data_->mono_mod_destinations[name];

    for (SynthModule* sub_module : data_->sub_modules) {
      Processor* destination = sub_module->getMonoModulationDestination(name);
      if (destination)
        return destination;
    }

    return nullptr;
  }

  Processor* SynthModule::getPolyModulationDestination(std::string name) {
    if (data_->poly_mod_destinations.count(name))
      return data_->poly_mod_destinations[name];

    for (SynthModule* sub_module : data_->sub_modules) {
      Processor* destination = sub_module->getPolyModulationDestination(name);
      if (destination)
        return destination;
    }

    return nullptr;
  }

  ValueSwitch* SynthModule::getModulationSwitch(std::string name, bool poly) {
    if (poly)
      return getPolyModulationSwitch(name);
    return getMonoModulationSwitch(name);
  }

  ValueSwitch* SynthModule::getMonoModulationSwitch(std::string name) {
    if (data_->mono_modulation_switches.count(name))
      return data_->mono_modulation_switches[name];

    for (SynthModule* sub_module : data_->sub_modules) {
      ValueSwitch* value_switch = sub_module->getMonoModulationSwitch(name);
      if (value_switch)
        return value_switch;
    }

    return nullptr;
  }

  ValueSwitch* SynthModule::getPolyModulationSwitch(std::string name) {
    if (data_->poly_modulation_switches.count(name))
      return data_->poly_modulation_switches[name];

    for (SynthModule* sub_module : data_->sub_modules) {
      ValueSwitch* value_switch = sub_module->getPolyModulationSwitch(name);
      if (value_switch)
        return value_switch;
    }

    return nullptr;
  }

  void SynthModule::updateAllModulationSwitches() {
    for (auto& mod_switch : data_->mono_modulation_switches) {
      bool enable = data_->mono_mod_destinations[mod_switch.first]->connectedInputs() > 1;
      if (data_->poly_mod_destinations.count(mod_switch.first))
        enable = enable || data_->poly_mod_destinations[mod_switch.first]->connectedInputs() > 0;
      mod_switch.second->set(enable ? 1.0f : 0.0f);
    }

    for (auto& mod_switch : data_->poly_modulation_switches)
      mod_switch.second->set(data_->poly_mod_destinations[mod_switch.first]->connectedInputs() > 0);

    for (SynthModule* sub_module : data_->sub_modules)
      sub_module->updateAllModulationSwitches();
  }

  output_map& SynthModule::getModulationSources() {
    output_map& all_sources = data_->mod_sources;
    for (SynthModule* sub_module : data_->sub_modules) {
      output_map& sub_sources = sub_module->getModulationSources();
      all_sources.insert(sub_sources.begin(), sub_sources.end());
    }

    return all_sources;
  }

  input_map& SynthModule::getMonoModulationDestinations() {
    input_map& all_destinations = data_->mono_mod_destinations;
    for (SynthModule* sub_module : data_->sub_modules) {
      input_map& sub_destinations = sub_module->getMonoModulationDestinations();
      all_destinations.insert(sub_destinations.begin(), sub_destinations.end());
    }

    return all_destinations;
  }

  input_map& SynthModule::getPolyModulationDestinations() {
    input_map& all_destinations = data_->poly_mod_destinations;
    for (SynthModule* sub_module : data_->sub_modules) {
      input_map& sub_destinations = sub_module->getPolyModulationDestinations();
      all_destinations.insert(sub_destinations.begin(), sub_destinations.end());
    }

    return all_destinations;
  }

  output_map& SynthModule::getMonoModulations() {
    output_map& all_readouts = data_->mono_modulation_readout;
    for (SynthModule* sub_module : data_->sub_modules) {
      output_map& sub_readouts = sub_module->getMonoModulations();
      all_readouts.insert(sub_readouts.begin(), sub_readouts.end());
    }

    return all_readouts;
  }

  output_map& SynthModule::getPolyModulations() {
    output_map& all_readouts = data_->poly_modulation_readout;
    for (SynthModule* sub_module : data_->sub_modules) {
      output_map& sub_readouts = sub_module->getPolyModulations();
      all_readouts.insert(sub_readouts.begin(), sub_readouts.end());
    }

    return all_readouts;
  }

  void SynthModule::enableOwnedProcessors(bool enable) {
    for (Processor* processor : data_->owned_mono_processors)
      processor->enable(enable);
    for (SynthModule* sub_module : data_->sub_modules)
      sub_module->enable(enable);
  }

  void SynthModule::enable(bool enable) {
    if (enabled() == enable)
      return;
      
    ProcessorRouter::enable(enable);
    enableOwnedProcessors(enable);
  }

  void SynthModule::addMonoProcessor(Processor* processor, bool own) {
    getMonoRouter()->addProcessor(processor);
    if (own)
      data_->owned_mono_processors.push_back(processor);
  }

  void SynthModule::addIdleMonoProcessor(Processor* processor) {
    getMonoRouter()->addIdleProcessor(processor);
  }

  Output* SynthModule::createAllMacroOffset(Output* macro_all) {
    // ALL is applied in the editor: the knob writes the eight macro controls
    // directly, so the macros already carry the turn and it is what gets saved
    // with a preset. Mirroring that turn as an engine offset as well added it a
    // second time and pinned the macros at the rail when ALL came back down.
    // Subtracting the control from itself keeps a live input on the processor
    // (a bare Value trips the mono router) and outputs a constant zero.
    cr::Subtract* offset = new cr::Subtract();
    offset->plug(macro_all, 0);
    offset->plug(macro_all, 1);
    addMonoProcessor(offset);

    cr::Clamp* clamped = new cr::Clamp(-1.0f, 1.0f);
    clamped->plug(offset);
    addMonoProcessor(clamped);

    return clamped->output();
  }

  Output* SynthModule::addAllMacroOffset(Output* macro, Output* all_offset) {
    cr::Add* sum = new cr::Add();
    sum->plug(macro, 0);
    sum->plug(all_offset, 1);
    addMonoProcessor(sum);

    cr::Clamp* clamped = new cr::Clamp(0.0f, 1.0f);
    clamped->plug(sum);
    addMonoProcessor(clamped);

    return clamped->output();
  }

  void SynthModule::absorbControlData(SynthModule* source) {
    if (source == nullptr || source == this)
      return;

    // The getters merge submodule maps into the source's own maps and return
    // references; copy the aggregated entries into our own data.
    control_map controls = source->getControls();
    data_->controls.insert(controls.begin(), controls.end());

    output_map sources = source->getModulationSources();
    data_->mod_sources.insert(sources.begin(), sources.end());

    input_map mono_destinations = source->getMonoModulationDestinations();
    data_->mono_mod_destinations.insert(mono_destinations.begin(), mono_destinations.end());
    input_map poly_destinations = source->getPolyModulationDestinations();
    data_->poly_mod_destinations.insert(poly_destinations.begin(), poly_destinations.end());

    output_map mono_readouts = source->getMonoModulations();
    data_->mono_modulation_readout.insert(mono_readouts.begin(), mono_readouts.end());
    output_map poly_readouts = source->getPolyModulations();
    data_->poly_modulation_readout.insert(poly_readouts.begin(), poly_readouts.end());

    // The create*Control bookkeeping is not part of the getter maps above.
    // Pull it from the whole subtree so a nested module (the FX filter and its
    // Formant child) can adopt its existing controls as well. The modulation
    // switches need the same treatment: there is no getter that aggregates
    // them, and a missing switch makes connectModulation() dereference null.
    std::vector<SynthModule*> pending;
    pending.push_back(source);
    while (!pending.empty()) {
      SynthModule* current = pending.back();
      pending.pop_back();
      ModuleData& from = *current->data_;
      data_->base_mod_outputs.insert(from.base_mod_outputs.begin(), from.base_mod_outputs.end());
      data_->mono_control_outputs.insert(from.mono_control_outputs.begin(),
                                         from.mono_control_outputs.end());
      data_->poly_control_outputs.insert(from.poly_control_outputs.begin(),
                                         from.poly_control_outputs.end());
      data_->tempo_control_outputs.insert(from.tempo_control_outputs.begin(),
                                          from.tempo_control_outputs.end());
      data_->mono_modulation_switches.insert(from.mono_modulation_switches.begin(),
                                             from.mono_modulation_switches.end());
      data_->poly_modulation_switches.insert(from.poly_modulation_switches.begin(),
                                             from.poly_modulation_switches.end());
      data_->control_processors.insert(data_->control_processors.end(),
                                       from.control_processors.begin(),
                                       from.control_processors.end());
      for (SynthModule* sub_module : from.sub_modules)
        pending.push_back(sub_module);
    }
  }

  void SynthModule::releaseDspProcessors() {
    if (dsp_released_)
      return;
    dsp_released_ = true;

    // Keep every processor that computes a control / modulation value, plus
    // anything those processors read from (an internal modulation helper such
    // as the filter's keytrack multiplier is only reachable through inputs).
    std::set<const Processor*> keep;
    std::vector<const Processor*> work;
    auto keep_if_owned = [&](const Processor* processor) {
      if (processor == nullptr || keep.count(processor) != 0)
        return;
      if (processors_.count(processor) == 0 && idle_processors_.count(processor) == 0)
        return;
      keep.insert(processor);
      work.push_back(processor);
    };

    for (Processor* processor : data_->control_processors)
      keep_if_owned(processor);
    for (auto& control : data_->controls)
      keep_if_owned(control.second);
    for (auto& entry : data_->mono_modulation_switches)
      keep_if_owned(entry.second);
    for (auto& entry : data_->poly_modulation_switches)
      keep_if_owned(entry.second);
    for (auto& entry : data_->mono_mod_destinations)
      keep_if_owned(entry.second);
    for (auto& entry : data_->poly_mod_destinations)
      keep_if_owned(entry.second);
    // Submodule modules are owned by this router (the FX filter's FilterModule
    // and its Comb/Formant children). Keep the module objects and let each of
    // them strip its own DSP.
    for (SynthModule* sub_module : data_->sub_modules)
      keep_if_owned(sub_module);

    while (!work.empty()) {
      const Processor* processor = work.back();
      work.pop_back();
      for (int i = 0; i < processor->numInputs(); ++i) {
        const Output* source = processor->input(i)->source;
        if (source != nullptr && source->owner != nullptr)
          keep_if_owned(source->owner);
      }
    }

    std::vector<Processor*> to_remove;
    for (auto& entry : processors_) {
      if (keep.count(entry.first) == 0)
        to_remove.push_back(const_cast<Processor*>(entry.first));
    }
    // Detach every input of the processors that are about to go first:
    // removeProcessor() consults the source owner, which may already have
    // been deleted if the DSP graph has chains of its own.
    for (Processor* processor : to_remove) {
      for (int i = 0; i < processor->numInputs(); ++i)
        processor->input(i)->source = &Processor::null_source_;
    }
    for (Processor* processor : to_remove) {
      removeProcessor(processor);
      delete processor;
    }

    to_remove.clear();
    for (auto& entry : idle_processors_) {
      if (keep.count(entry.first) == 0)
        to_remove.push_back(const_cast<Processor*>(entry.first));
    }
    for (Processor* processor : to_remove) {
      processor->router(nullptr);
      idle_processors_.erase(processor);
    }

    for (SynthModule* sub_module : data_->sub_modules)
      sub_module->releaseDspProcessors();
  }

  void SynthModule::processControlGraph(int num_samples) {
    if (shouldUpdate())
      updateAllProcessors();

    int num_feedbacks = static_cast<int>(local_feedback_order_.size());
    for (int i = 0; i < num_feedbacks; ++i)
      local_feedback_order_[i]->refreshOutput(num_samples);

    std::set<const Processor*> submodule_hosts;
    for (SynthModule* sub_module : data_->sub_modules)
      submodule_hosts.insert(sub_module);
    std::set<const Processor*> processed_hosts;

    int normal_samples = std::max(1, num_samples / getOversampleAmount());
    for (Processor* processor : local_order_) {
      if (submodule_hosts.count(processor) != 0) {
        static_cast<SynthModule*>(processor)->processControlGraph(num_samples);
        processed_hosts.insert(processor);
        continue;
      }
      int processor_samples = normal_samples * processor->getOversampleAmount();
      VITAL_ASSERT(processor->checkInputAndOutputSize(processor_samples));
      processor->process(processor_samples);
      VITAL_ASSERT(utils::isFinite(processor->output()->buffer, processor->isControlRate() ? 0 : processor_samples));
    }

    // A host may have been registered as a submodule without being added to
    // this router's processing order; its control graph still has to run.
    for (SynthModule* sub_module : data_->sub_modules) {
      if (processed_hosts.count(sub_module) == 0)
        sub_module->processControlGraph(num_samples);
    }

    for (int i = 0; i < num_feedbacks; ++i) {
      if (global_feedback_order_->at(i)->enabled())
        local_feedback_order_[i]->process(num_samples);
    }
  }
} // namespace vital
