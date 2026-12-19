#include "mpc_plugin.h"
#include "mpc_resources.h"

#include "synth_base.h"
#include "load_save.h"
#include "sound_engine.h"
#include "synth_constants.h"
#include "synth_parameters.h"
#include "synth_strings.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <iterator>
#include <memory>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {

struct FactoryPreset
{
    const char* name;
    const char* path;
};

constexpr FactoryPreset kFactoryPresets[] = {
    {"Init", "Factory/Init/default.aurixon"},
    {"Faded Chord", "Factory/Presets/Alan Walker -  Faded Chord.aurixon"},
    {"Faded Lead", "Factory/Presets/Alan Walker - Faded LEAD.aurixon"},
    {"Soul Lead Pluck", "Factory/Presets/Alan Walker - Soul Lead Pluck.aurixon"},
    {"Soul Lead", "Factory/Presets/Alan Walker - Soul Lead.aurixon"},
    {"Levels Lead", "Factory/Presets/Avicii - Levels LEAD.aurixon"},
    {"Better Off Alone", "Factory/Presets/Better off alone.aurixon"},
    {"Animal Fire Lead", "Factory/Presets/Garrix matrix - Animal fire lead.aurixon"},
    {"Animal Pluck", "Factory/Presets/Garrix matrix - Animal pluck.aurixon"},
    {"Animal", "Factory/Presets/Garrix matrix - Animal.aurixon"},
    {"Alone Bass", "Factory/Presets/MarshMallow - Alone bass.aurixon"},
    {"Saw", "Factory/Presets/Saw.aurixon"},
    {"Sine", "Factory/Presets/Sine.aurixon"},
    {"Square", "Factory/Presets/Square.aurixon"},
    {"Triangle", "Factory/Presets/Triangle.aurixon"},
};

size_t stringTableSize(const std::string* table)
{
#define MPC_STRING_TABLE_SIZE(name) \
    if (table == strings::name) return sizeof(strings::name) / sizeof(strings::name[0])
    MPC_STRING_TABLE_SIZE(kOffOnNames);
    MPC_STRING_TABLE_SIZE(kWavetableDimensionNames);
    MPC_STRING_TABLE_SIZE(kOversamplingNames);
    MPC_STRING_TABLE_SIZE(kDelayStyleNames);
    MPC_STRING_TABLE_SIZE(kCompressorBandNames);
    MPC_STRING_TABLE_SIZE(kCompressorBandShortNames);
    MPC_STRING_TABLE_SIZE(kPresetStyleNames);
    MPC_STRING_TABLE_SIZE(kUnisonStackNames);
    MPC_STRING_TABLE_SIZE(kFilterStyleNames);
    MPC_STRING_TABLE_SIZE(kDiodeStyleNames);
    MPC_STRING_TABLE_SIZE(kCombStyleNames);
    MPC_STRING_TABLE_SIZE(kFrequencySyncNames);
    MPC_STRING_TABLE_SIZE(kDistortionTypeShortNames);
    MPC_STRING_TABLE_SIZE(kDistortionTypeNames);
    MPC_STRING_TABLE_SIZE(kDistortionFilterOrderNames);
    MPC_STRING_TABLE_SIZE(kFilterModelNames);
    MPC_STRING_TABLE_SIZE(kPredefinedWaveformNames);
    MPC_STRING_TABLE_SIZE(kEffectOrder);
    MPC_STRING_TABLE_SIZE(kRackTypeNames);
    MPC_STRING_TABLE_SIZE(kArpShapeNames);
    MPC_STRING_TABLE_SIZE(kArpRateNames);
    MPC_STRING_TABLE_SIZE(kScaleNames);
    MPC_STRING_TABLE_SIZE(kSyncedFrequencyNames);
    MPC_STRING_TABLE_SIZE(kSmoothModeNames);
    MPC_STRING_TABLE_SIZE(kSyncShortNames);
    MPC_STRING_TABLE_SIZE(kSyncNames);
    MPC_STRING_TABLE_SIZE(kRandomShortNames);
    MPC_STRING_TABLE_SIZE(kRandomNames);
    MPC_STRING_TABLE_SIZE(kPaintPatternNames);
    MPC_STRING_TABLE_SIZE(kVoicePriorityNames);
    MPC_STRING_TABLE_SIZE(kVoiceOverrideNames);
    MPC_STRING_TABLE_SIZE(kEqHighModeNames);
    MPC_STRING_TABLE_SIZE(kEqBandModeNames);
    MPC_STRING_TABLE_SIZE(kEqLowModeNames);
    MPC_STRING_TABLE_SIZE(kPhaseDistortionNames);
    MPC_STRING_TABLE_SIZE(kSpectralMorphNames);
#undef MPC_STRING_TABLE_SIZE
    return 0;
}

float volumeRatioFromEngine(float value, const vital::ValueDetails& details)
{
    const float scaled = std::sqrt(std::max(value, 0.0f));
    const float decibels = scaled * details.display_multiply + details.post_offset;
    return std::pow(10.0f, decibels / 20.0f);
}

float engineVolumeFromRatio(float ratio, const vital::ValueDetails& details)
{
    const float minimumRatio = std::pow(10.0f, details.post_offset / 20.0f);
    const float decibels = 20.0f * std::log10(std::max(ratio, minimumRatio));
    const float scaled = std::max((decibels - details.post_offset) / details.display_multiply, 0.0f);
    return mpc::clamp(scaled * scaled, details.min, details.max);
}

class MpcHeadlessSynth final : public HeadlessSynth
{
public:
    MpcHeadlessSynth() : HeadlessSynth(false) {}

    json saveStateForMpc()
    {
        return saveToJson();
    }

    bool loadStateForMpc(const std::string& data)
    {
        return loadFromJson(json::parse(data));
    }

    bool loadFactoryInit(const std::string& path, std::string& error)
    {
        return loadFromFile(File(path), error);
    }

    void dispatchMidi(const mpc::MidiEvent& event, int sampleOffset)
    {
        MidiMessage message(event.data, event.size, 0.0);
        midi_manager_->processMidiMessage(message, sampleOffset);
    }

    void setMpcMpe(const mpc::MpeSettings& settings)
    {
        midi_manager_->setMpeSettings(
            settings.enabled,
            settings.zone == mpc::MpeZone::Upper,
            settings.clampedChannels());
    }

    void updateModulationChanges()
    {
        processModulationChanges();
    }
};

mpc::Param makeParameter(const std::string& id, const vital::ValueDetails& details,
                         float currentValue, std::string displayName)
{
    if (id == "volume")
    {
        const float maximumRatio = volumeRatioFromEngine(details.max, details);
        const float defaultRatio = mpc::clamp(volumeRatioFromEngine(currentValue, details), 0.0f, maximumRatio);
        return mpc::floatParam(id.c_str(), displayName.c_str(), 0.0f, maximumRatio,
                               defaultRatio, "x", 2);
    }

    const float minimum = details.min;
    const float maximum = std::max(details.max, minimum + 0.0001f);
    const float defaultValue = mpc::clamp(currentValue, minimum, maximum);

    if (details.string_lookup != nullptr && minimum >= 0.0f &&
        maximum - minimum >= 1.0f &&
        static_cast<size_t>(std::lround(maximum)) < stringTableSize(details.string_lookup))
    {
        std::vector<std::string> choices;
        const int first = static_cast<int>(std::lround(minimum));
        const int last = static_cast<int>(std::lround(maximum));
        choices.reserve(static_cast<size_t>(last - first + 1));
        for (int i = first; i <= last; ++i)
            choices.push_back(details.string_lookup[i]);

        mpc::Param parameter = mpc::choiceParam(
            id.c_str(), displayName.c_str(), std::move(choices),
            static_cast<int>(std::lround(defaultValue - minimum)));
        return parameter;
    }

    if (details.value_scale == vital::ValueDetails::kIndexed)
        return mpc::intParam(id.c_str(), displayName.c_str(),
                             static_cast<int>(std::lround(minimum)),
                             static_cast<int>(std::lround(maximum)),
                             static_cast<int>(std::lround(defaultValue)),
                             details.display_units.c_str());

    float skew = 1.0f;
    switch (details.value_scale)
    {
        case vital::ValueDetails::kQuadratic: skew = 0.5f; break;
        case vital::ValueDetails::kCubic: skew = 1.0f / 3.0f; break;
        case vital::ValueDetails::kQuartic: skew = 0.25f; break;
        case vital::ValueDetails::kSquareRoot: skew = 2.0f; break;
        default: break;
    }

    mpc::Param parameter = mpc::floatParam(
        id.c_str(), displayName.c_str(), minimum, maximum, defaultValue,
        details.display_units.c_str(), 2, skew);
    return parameter;
}

} // namespace

class AurixonPlugin final : public mpc::Plugin
{
public:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo info;
        info.name = "AURIXON";
        info.vendor = "AURIXON";
        info.uniqueId = MPC_FOURCC('A', 'H', 'G', 'n');
        info.version = 1000;
        info.isInstrument = true;
        info.numInputs = 0;
        info.numOutputs = 2;
        return info;
    }

    AurixonPlugin() : mpc::Plugin(makeInfo())
    {
        const File contentDirectory(mpc::contentFolder());
        LoadSave::setDataDirectoryOverride(contentDirectory);
        synth_ = std::make_unique<MpcHeadlessSynth>();
        synth_->initEngine();
        try
        {
            std::string error;
            if (!synth_->loadFactoryInit(
                    mpc::contentPath("Factory/Init/default.aurixon"), error))
                mpc::log("AURIXON: factory initialization state unavailable: %s", error.c_str());
        }
        catch (const std::bad_alloc&)
        {
            mpc::log("AURIXON: factory initialization state exceeded available memory; using engine defaults.");
            synth_->initEngine();
        }
        declareEngineParameters();
        updateMacroParameterNames(*synth_);
        declareFactoryPresetParameter();
        enableMpe();
        declareVisualizationParameters();
        factoryStateDirty_.store(false, std::memory_order_relaxed);
        factoryPresetRequested_.store(false, std::memory_order_relaxed);
    }

    void prepare(double sampleRate, int) override
    {
        sampleRate_ = std::max(1.0, sampleRate);
        applyEngineRate(*synth_);
        if (stagedSynth_)
            applyEngineRate(*stagedSynth_);
    }

    void reset() override
    {
        if (stagedSynth_)
        {
            const bool restoredFactoryState = pendingFactoryState_;
            retiredSynths_.push_back(std::move(synth_));
            synth_ = std::move(stagedSynth_);
            applyEngineRate(*synth_);
            synchronizeParameters();
            factoryStateDirty_.store(!restoredFactoryState, std::memory_order_relaxed);
            factoryPresetRequested_.store(false, std::memory_order_relaxed);
            pendingFactoryState_ = false;
        }

        synth_->getEngine()->allSoundsOff();
        synth_->setMpcMpe(mpe());
        synth_->getEngine()->updateAllModulationSwitches();
        if (macroNamesNeedDisplayUpdate_.exchange(false, std::memory_order_acq_rel))
            requestDisplayUpdate();
        engineTime_ = 0.0;
        nextGraphUpdate_ = 0.1;
    }

    void parameterChanged(int index, float plainValue) override
    {
        if (index == factoryPresetParam_)
        {
            selectedFactoryPreset_.store(
                mpc::clamp(static_cast<int>(std::lround(plainValue)), 0,
                           static_cast<int>(std::size(kFactoryPresets)) - 1),
                std::memory_order_relaxed);
            factoryPresetRequested_.store(true, std::memory_order_relaxed);
            return;
        }

        if (index >= 0 && static_cast<size_t>(index) < controlNames_.size())
        {
            synth_->valueChanged(controlNames_[static_cast<size_t>(index)], toEngineValue(index, plainValue));
            factoryPresetRequested_.store(false, std::memory_order_relaxed);
            factoryStateDirty_.store(true, std::memory_order_relaxed);
        }
    }

    void process(mpc::ProcessContext& context) override
    {
        vital::SoundEngine* engine = synth_->getEngine();
        synth_->setMpcMpe(mpe());
        synth_->updateModulationChanges();

        if (context.transport.tempoValid && context.transport.bpm > 0.0)
            engine->setBpm(static_cast<float>(context.transport.bpm));

        int eventIndex = 0;
        int blockOffset = 0;
        while (blockOffset < context.numFrames)
        {
            const int count = std::min(vital::kMaxBufferSize, context.numFrames - blockOffset);
            while (eventIndex < context.numMidiEvents &&
                   context.midi[eventIndex].sampleOffset < blockOffset + count)
            {
                const mpc::MidiEvent& event = context.midi[eventIndex++];
                if (event.sampleOffset >= blockOffset)
                    synth_->dispatchMidi(event, event.sampleOffset - blockOffset);
            }

            engine->correctToTime(engineTime_);
            engine->process(count);
            copyOutput(context, blockOffset, count, engine);

            engineTime_ += count / sampleRate_;
            updateGraphParameters();
            blockOffset += count;
        }
    }

    void saveExtraState(std::vector<uint8_t>& out) override
    {
        retiredSynths_.clear();
        const int factoryPreset = selectedFactoryPreset_.load(std::memory_order_relaxed);
        if (factoryPresetRequested_.load(std::memory_order_relaxed) ||
            !factoryStateDirty_.load(std::memory_order_relaxed))
        {
            if (writeFactoryPresetState(factoryPreset, out))
                return;
            mpc::log("AURIXON: factory preset content is missing; saving the current engine state.");
        }

        const std::string state = synth_->saveStateForMpc().dump();
        out.assign(state.begin(), state.end());
    }

    void loadExtraState(const uint8_t* data, size_t size) override
    {
        if (data == nullptr || size == 0)
            return;

        retiredSynths_.clear();
        retiredSynths_.reserve(retiredSynths_.size() + 1);
        const std::string state(reinterpret_cast<const char*>(data), size);
        auto candidate = std::make_unique<MpcHeadlessSynth>();
        try
        {
            if (!candidate->loadStateForMpc(state))
            {
                mpc::log("AURIXON: saved engine state is not compatible; keeping the current sound.");
                return;
            }
        }
        catch (const std::exception& error)
        {
            mpc::log("AURIXON: could not restore engine state: %s", error.what());
            return;
        }

        applyEngineRate(*candidate);
        pendingFactoryState_ = isFactoryPresetState(selectedFactoryPreset_.load(std::memory_order_relaxed), state);
        updateMacroParameterNames(*candidate);
        stagedSynth_ = std::move(candidate);
    }

private:
    void declareEngineParameters()
    {
        const vital::control_map& controls = synth_->getControls();
        auto volume = controls.find("volume");
        if (volume != controls.end())
            addEngineParameter(volume->first, volume->second);

        for (const auto& control : controls)
        {
            if (control.first != "volume")
                addEngineParameter(control.first, control.second);
        }

        if (controlNames_.empty())
            mpc::log("AURIXON: the original engine exposed no automatable controls.");
    }

    void updateMacroParameterNames(MpcHeadlessSynth& source)
    {
        bool changed = false;
        for (int macro = 0; macro < vital::kNumMacros; ++macro)
        {
            const std::string id = "macro_control_" + std::to_string(macro + 1);
            const auto control = std::find(controlNames_.begin(), controlNames_.end(), id);
            if (control == controlNames_.end())
                continue;

            const size_t index = static_cast<size_t>(std::distance(controlNames_.begin(), control));
            const std::string name = source.getMacroName(macro).toStdString();
            if (params_[index].name != name)
            {
                params_[index].name = name;
                changed = true;
            }
        }

        if (changed)
            macroNamesNeedDisplayUpdate_.store(true, std::memory_order_release);
    }

    void declareFactoryPresetParameter()
    {
        std::vector<std::string> names;
        names.reserve(std::size(kFactoryPresets));
        for (const FactoryPreset& preset : kFactoryPresets)
            names.emplace_back(preset.name);

        mpc::Param parameter = mpc::choiceParam(
            "factory_preset", "Factory Preset", std::move(names), 0);
        parameter.automatable = false;
        factoryPresetParam_ = addParam(parameter);
    }

    int addVisualizationParameter(const std::string& id, const std::string& name)
    {
        mpc::Param parameter = mpc::floatParam(id.c_str(), name.c_str(), 0.0f, 1.0f, 0.5f);
        parameter.automatable = false;
        return addParam(parameter);
    }

    void declareVisualizationParameters()
    {
        for (int i = 0; i < 4; ++i)
            lfoPlotParameters_.push_back(addVisualizationParameter(
                "ui_lfo_plot_" + std::to_string(i + 1),
                "LFO " + std::to_string(i + 1) + " Shape"));

        constexpr int kNumOscillators = 5;
        constexpr int kSurfaceSlices = 5;
        oscWaveParameters_.reserve(kNumOscillators);
        oscFrameParameters_.reserve(kNumOscillators);
        oscSurfaceParameters_.resize(kNumOscillators);
        for (int oscillator = 0; oscillator < kNumOscillators; ++oscillator)
        {
            const std::string suffix = std::to_string(oscillator + 1);
            oscWaveParameters_.push_back(addVisualizationParameter(
                "ui_osc_wave_" + suffix, "OSC " + suffix + " Wave"));
            const std::string frameControl = "osc_" + suffix + "_wave_frame";
            const auto frame = std::find(controlNames_.begin(), controlNames_.end(), frameControl);
            oscFrameParameters_.push_back(frame == controlNames_.end()
                ? -1 : static_cast<int>(std::distance(controlNames_.begin(), frame)));

            oscSurfaceParameters_[static_cast<size_t>(oscillator)].reserve(kSurfaceSlices);
            for (int slice = 0; slice < kSurfaceSlices; ++slice)
            {
                const std::string id = "ui_osc_surface_" + suffix + "_" +
                                       std::to_string(slice + 1);
                const std::string name = "OSC " + suffix + " Surface " +
                                         std::to_string(slice + 1);
                oscSurfaceParameters_[static_cast<size_t>(oscillator)].push_back(
                    addVisualizationParameter(id, name));
            }
        }
    }

    void updateGraphParameter(int index, float value)
    {
        if (std::abs(get(index) - value) <= 0.001f)
            return;

        set(index, value);
        notifyHostParameterChanged(index);
    }

    void updateGraphParameters()
    {
        if (engineTime_ < nextGraphUpdate_)
            return;

        const float phase = static_cast<float>(std::fmod(engineTime_, 1.0));
        for (size_t i = 0; i < lfoPlotParameters_.size(); ++i)
        {
            const float value = synth_->getLfoSource(static_cast<int>(i))->getValueAtPhase(phase);
            updateGraphParameter(lfoPlotParameters_[i], graphValue(value));
        }

        for (size_t oscillator = 0; oscillator < oscWaveParameters_.size(); ++oscillator)
        {
            vital::Wavetable* wavetable = synth_->getWavetable(static_cast<int>(oscillator));
            const vital::Wavetable::WavetableData* data =
                wavetable == nullptr ? nullptr : wavetable->getAllActiveData();
            if (data == nullptr || data->num_frames <= 0)
                continue;

            const int frameParameter = oscFrameParameters_[oscillator];
            int currentFrame = 0;
            if (frameParameter >= 0)
            {
                const mpc::Param& frameParam = param(frameParameter);
                const float range = frameParam.max - frameParam.min;
                const float normalized = range > 0.0f
                    ? mpc::clamp((get(frameParameter) - frameParam.min) / range, 0.0f, 1.0f)
                    : 0.0f;
                currentFrame = static_cast<int>(std::lround(normalized * (data->num_frames - 1)));
            }

            updateGraphParameter(oscWaveParameters_[oscillator],
                                 graphValue(sampleWavetable(wavetable, currentFrame, phase)));
            for (size_t slice = 0; slice < oscSurfaceParameters_[oscillator].size(); ++slice)
            {
                const float position = static_cast<float>(slice) /
                                       (oscSurfaceParameters_[oscillator].size() - 1);
                const int surfaceFrame = static_cast<int>(
                    std::lround(position * (data->num_frames - 1)));
                updateGraphParameter(oscSurfaceParameters_[oscillator][slice],
                                     graphValue(sampleWavetable(wavetable, surfaceFrame, phase)));
            }
        }
        nextGraphUpdate_ = engineTime_ + (1.0 / 30.0);
    }

    static float sampleWavetable(vital::Wavetable* wavetable, int frame, float phase)
    {
        if (wavetable == nullptr)
            return 0.0f;

        const vital::Wavetable::WavetableData* data = wavetable->getAllActiveData();
        if (data == nullptr || data->num_frames <= 0 || !data->wave_data)
            return 0.0f;

        frame = mpc::clamp(frame, 0, data->num_frames - 1);
        const int sample = mpc::clamp(
            static_cast<int>(phase * vital::Wavetable::kWaveformSize),
            0, vital::Wavetable::kWaveformSize - 1);
        return data->wave_data[frame][sample];
    }

    static float graphValue(float value)
    {
        return mpc::clamp(value * 0.5f + 0.5f, 0.0f, 1.0f);
    }

    bool writeFactoryPresetState(int index, std::vector<uint8_t>& out) const
    {
        if (index < 0 || index >= static_cast<int>(std::size(kFactoryPresets)))
            return false;

        std::vector<uint8_t> data;
        if (!mpc::readFile(mpc::contentPath(kFactoryPresets[index].path), data))
            return false;
        out = std::move(data);
        return true;
    }

    bool isFactoryPresetState(int index, const std::string& state) const
    {
        if (index < 0 || index >= static_cast<int>(std::size(kFactoryPresets)))
            return false;

        std::vector<uint8_t> original;
        if (!mpc::readFile(mpc::contentPath(kFactoryPresets[index].path), original))
            return false;
        return state.size() == original.size() &&
               std::equal(state.begin(), state.end(), original.begin());
    }

    void addEngineParameter(const std::string& id, vital::Value* control)
    {
        const vital::ValueDetails& details = vital::Parameters::getDetails(id);
        std::string name = details.display_name.empty() ? id : details.display_name;
        static const std::unordered_map<std::string, std::string> displayNameOverrides = {
            {"arp_1_keytrack_transpose", "Arp Key Transpose"},
            {"arp_1_keytrack_tune", "Arp Key Tune"},
            {"osc_1_wave_frame", "Osc 1 Wave Frame"},
            {"osc_1_transpose", "Osc 1 Transpose"},
            {"osc_1_unison_voices", "Osc 1 Unison Voices"},
            {"osc_1_unison_detune", "Osc 1 Unison Detune"},
            {"osc_2_wave_frame", "Osc 2 Wave Frame"},
            {"osc_2_transpose", "Osc 2 Transpose"},
            {"osc_2_unison_voices", "Osc 2 Unison Voices"},
            {"osc_2_unison_detune", "Osc 2 Unison Detune"},
            {"random_1_frequency", "Rand LFO 1 Freq"},
        };
        if (const auto displayName = displayNameOverrides.find(id);
            displayName != displayNameOverrides.end())
            name = displayName->second;
        const int duplicate = displayNameCounts_[name]++;
        if (duplicate > 0)
            name += " " + std::to_string(duplicate + 1);

        const float currentValue = control->value();
        mpc::Param parameter = makeParameter(id, details, currentValue, name);
        const int index = addParam(parameter);
        controlNames_.push_back(id);
        controlMinimums_.push_back(details.min);
        if (param(index).kind == mpc::Param::Kind::Choice)
            set(index, currentValue - details.min);
        else
            set(index, parameterValueFromEngine(index, currentValue));
    }

    float parameterValueFromEngine(int index, float value) const
    {
        if (controlNames_[static_cast<size_t>(index)] == "volume")
            return volumeRatioFromEngine(value, vital::Parameters::getDetails("volume"));
        return value;
    }

    float toEngineValue(int index, float value) const
    {
        if (controlNames_[static_cast<size_t>(index)] == "volume")
            return engineVolumeFromRatio(value, vital::Parameters::getDetails("volume"));
        if (param(index).kind == mpc::Param::Kind::Choice)
            return value + controlMinimums_[static_cast<size_t>(index)];
        return value;
    }

    void synchronizeParameters()
    {
        const vital::control_map& controls = synth_->getControls();
        for (size_t i = 0; i < controlNames_.size(); ++i)
        {
            auto control = controls.find(controlNames_[i]);
            if (control != controls.end())
            {
                const float value = control->second->value();
                set(static_cast<int>(i), param(static_cast<int>(i)).kind == mpc::Param::Kind::Choice
                    ? value - controlMinimums_[i]
                    : parameterValueFromEngine(static_cast<int>(i), value));
            }
        }
    }

    void applyEngineRate(MpcHeadlessSynth& synth)
    {
        synth.getEngine()->setSampleRate(static_cast<int>(sampleRate_));
        synth.getEngine()->setBpm(120.0f);
    }

    static void copyOutput(mpc::ProcessContext& context, int offset, int count,
                           const vital::SoundEngine* engine)
    {
        const vital::mono_float* samples =
            reinterpret_cast<const vital::mono_float*>(engine->output(0)->buffer);
        constexpr int stride = vital::poly_float::kSize;
        for (int i = 0; i < count; ++i)
        {
        const float left = std::abs(samples[stride * i]) < 1.0e-30f
            ? 0.0f : samples[stride * i];
        const float right = std::abs(samples[stride * i + 1]) < 1.0e-30f
            ? 0.0f : samples[stride * i + 1];
            if (context.numOutputs > 0)
            context.outputs[0][offset + i] = left;
            if (context.numOutputs > 1)
            context.outputs[1][offset + i] = right;
        }
    }

    std::unique_ptr<MpcHeadlessSynth> synth_;
    std::unique_ptr<MpcHeadlessSynth> stagedSynth_;
    std::vector<std::unique_ptr<MpcHeadlessSynth>> retiredSynths_;
    std::vector<std::string> controlNames_;
    std::vector<float> controlMinimums_;
    std::vector<int> lfoPlotParameters_;
    std::vector<int> oscWaveParameters_;
    std::vector<int> oscFrameParameters_;
    std::vector<std::vector<int>> oscSurfaceParameters_;
    std::unordered_map<std::string, int> displayNameCounts_;
    int factoryPresetParam_ = -1;
    std::atomic<int> selectedFactoryPreset_ { 0 };
    std::atomic<bool> factoryPresetRequested_ { false };
    std::atomic<bool> factoryStateDirty_ { false };
    std::atomic<bool> macroNamesNeedDisplayUpdate_ { false };
    bool pendingFactoryState_ = false;
    double sampleRate_ = 44100.0;
    double engineTime_ = 0.0;
    double nextGraphUpdate_ = 0.0;
};

MPC_PLUGIN_ENTRY(AurixonPlugin)
