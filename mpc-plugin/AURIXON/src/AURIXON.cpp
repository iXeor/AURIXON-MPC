#include "mpc_plugin.h"
#include "mpc_resources.h"

#include "synth_base.h"
#include "load_save.h"
#include "sound_engine.h"
#include "synth_constants.h"
#include "synth_parameters.h"
#include "synth_strings.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <bitset>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iterator>
#include <memory>
#include <string>
#include <thread>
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

constexpr double kGraphPeriod = 2.0;
constexpr double kGraphRate = 30.0;
constexpr int kEffectTypes = vital::constants::kNumEffects;
constexpr int kMaxEffectSlots = vital::constants::kMaxEffectSlots;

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
    MPC_STRING_TABLE_SIZE(kNoteNames);
    MPC_STRING_TABLE_SIZE(kScaleNames);
    MPC_STRING_TABLE_SIZE(kSyncedFrequencyNames);
    MPC_STRING_TABLE_SIZE(kStereoModeNames);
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
    MPC_STRING_TABLE_SIZE(kDestinationNames);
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

std::string tidyText(const std::string& text, size_t limit)
{
    std::string out;
    bool pendingSpace = false;
    for (unsigned char character : text)
    {
        if (std::isspace(character))
        {
            pendingSpace = !out.empty();
            continue;
        }
        if (character < 32 || character == 127)
            continue;
        if (pendingSpace && out.size() < limit)
        {
            out.push_back(' ');
            pendingSpace = false;
        }
        if (out.size() < limit)
            out.push_back(static_cast<char>(character));
    }
    return out;
}

std::string macroNameOrDefault(const std::string& raw, int index)
{
    std::string name = tidyText(raw, 15);
    if (name.empty())
        name = "MACRO " + std::to_string(index + 1);
    return name;
}

std::string compactUnits(const std::string& units)
{
    // The MPC preview gives a value about 146 px beside its knob.  "semitones"
    // is the only engine unit that does not fit; "st" is the conventional
    // abbreviation and keeps the value readable at 22 px.
    if (units == " semitones")
        return " st";
    if (units == " secs")
        return " s";
    if (units == " cents")
        return " ct";
    return units;
}

std::string friendlyModName(const std::string& raw)
{
    struct Prefix { const char* from; const char* to; };
    static const Prefix prefixes[] = {
        {"macro_control_", "Macro "}, {"note_in_octave", "Note Octave"},
        {"filter_", "Flt "}, {"oscillator_", "Osc "}, {"osc_", "Osc "},
        {"sample_", "Smp "}, {"random_", "Rand "}, {"mod_wheel", "Mod Wheel"},
        {"pitch_wheel", "Pitch Wheel"}, {"aftertouch", "Aftertouch"},
        {"distortion_", "Dist "}, {"compressor_", "Comp "},
        {"flanger_", "Flanger "}, {"phaser_", "Phaser "},
        {"chorus_", "Chorus "}, {"reverb_", "Reverb "}, {"delay_", "Delay "},
        {"voice_", "Voice "}, {"portamento_", "Porta "}, {"soundfont_", "SF "},
        {"arp_1_", "Arp "}, {"eq_", "EQ "}, {"lfo_", "LFO "}, {"env_", "Env "},
    };
    std::string text = raw;
    for (const Prefix& prefix : prefixes)
    {
        const size_t length = std::strlen(prefix.from);
        if (text.compare(0, length, prefix.from) == 0)
        {
            text = std::string(prefix.to) + text.substr(length);
            break;
        }
    }
    for (char& character : text)
    {
        if (character == '_')
            character = ' ';
    }
    bool startOfWord = true;
    for (char& character : text)
    {
        if (character == ' ')
        {
            startOfWord = true;
            continue;
        }
        if (startOfWord && character >= 'a' && character <= 'z')
            character = static_cast<char>(character - ('a' - 'A'));
        startOfWord = false;
    }
    return text;
}

void traceLog(const char* format, ...)
{
    static const bool enabled = std::getenv("AURIXON_TRACE") != nullptr;
    if (!enabled)
        return;
    const auto now = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
    std::fprintf(stderr, "[AURIXON %lld] ", static_cast<long long>(now));
    va_list args;
    va_start(args, format);
    std::vfprintf(stderr, format, args);
    va_end(args);
    std::fprintf(stderr, "\n");
}

class MpcHeadlessSynth final : public HeadlessSynth
{
public:
    MpcHeadlessSynth() : HeadlessSynth(false)
    {
        auto control = getControls().find("pitch_bend_range");
        if (control != getControls().end())
            pitchBendRange_ = control->second;
    }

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
        if (mpeEnabled_)
        {
            const uint8_t status = event.data[0] & 0xF0;
            if (status == 0xD0 && !pressOn_)
                return;
            if (status == 0xB0 && event.data[1] == 74 && !slideOn_)
                return;
        }
        MidiMessage message(event.data, event.size, 0.0);
        midi_manager_->processMidiMessage(message, sampleOffset);
    }

    void setMpcMpe(const mpc::MpeSettings& settings, const mpc::MpePerformance& performance,
                   float normalBendRange)
    {
        mpeEnabled_ = settings.enabled;
        pressOn_ = performance.pressOn;
        slideOn_ = performance.slideOn;
        midi_manager_->setMpeSettings(
            settings.enabled, settings.zone == mpc::MpeZone::Upper,
            settings.clampedChannels(), settings.bendRange);

        const float wantedRange = settings.enabled ? static_cast<float>(settings.bendRange)
                                                   : normalBendRange;
        if (pitchBendRange_ != nullptr && std::abs(lastBendRange_ - wantedRange) > 0.001f)
        {
            pitchBendRange_->set(wantedRange);
            lastBendRange_ = wantedRange;
        }
    }

    void updateModulationChanges()
    {
        processModulationChanges();
    }

    // The headless synth has no GUI. SynthBase's MIDI listener methods otherwise
    // allocate and post GUI callback messages from the audio thread.
    void pitchWheelMidiChanged(vital::mono_float) override { }
    void modWheelMidiChanged(vital::mono_float) override { }
    void valueChangedThroughMidi(const std::string&, vital::mono_float) override { }
    void presetChangedThroughMidi(File) override { }

private:
    vital::Value* pitchBendRange_ = nullptr;
    float lastBendRange_ = -1000.0f;
    bool mpeEnabled_ = false;
    bool pressOn_ = true;
    bool slideOn_ = true;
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

        return mpc::choiceParam(id.c_str(), displayName.c_str(), std::move(choices),
                                static_cast<int>(std::lround(defaultValue - minimum)));
    }

    if (details.value_scale == vital::ValueDetails::kIndexed)
        return mpc::intParam(id.c_str(), displayName.c_str(),
                             static_cast<int>(std::lround(minimum)),
                             static_cast<int>(std::lround(maximum)),
                             static_cast<int>(std::lround(defaultValue)),
                             compactUnits(details.display_units).c_str());

    float skew = 1.0f;
    switch (details.value_scale)
    {
        case vital::ValueDetails::kQuadratic: skew = 0.5f; break;
        case vital::ValueDetails::kCubic: skew = 1.0f / 3.0f; break;
        case vital::ValueDetails::kQuartic: skew = 0.25f; break;
        case vital::ValueDetails::kSquareRoot: skew = 2.0f; break;
        default: break;
    }

    return mpc::floatParam(
        id.c_str(), displayName.c_str(), minimum, maximum, defaultValue,
        compactUnits(details.display_units).c_str(), 2, skew);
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
        for (auto& slot : retiredSynths_)
            slot.store(nullptr, std::memory_order_relaxed);

        const File contentDirectory(mpc::contentFolder());
        LoadSave::setDataDirectoryOverride(contentDirectory);
        factoryPaths_.reserve(std::size(kFactoryPresets));
        for (const FactoryPreset& preset : kFactoryPresets)
            factoryPaths_.push_back(mpc::contentPath(preset.path));

        try
        {
            synth_ = std::make_unique<MpcHeadlessSynth>();
            synth_->initEngine();
        }
        catch (const std::bad_alloc&)
        {
            mpc::log("AURIXON: no memory for the synthesis engine.");
            return;
        }

        try
        {
            std::string error;
            if (!synth_->loadFactoryInit(factoryPaths_[0], error))
                mpc::log("AURIXON: factory initialization state unavailable: %s", error.c_str());
        }
        catch (const std::bad_alloc&)
        {
            mpc::log("AURIXON: factory initialization state exceeded available memory; using engine defaults.");
            try { synth_->initEngine(); } catch (const std::bad_alloc&) { }
        }
        catch (const std::exception& error)
        {
            mpc::log("AURIXON: could not initialize factory state: %s", error.what());
        }

        declareEngineParameters();
        buildControlCaches();
        updateMacroParameterNames(*synth_);
        declareFactoryPresetParameter();
        declareVisualizationParameters();
        declareMatrixParameters();
        synchronizeMatrixParamsFromSynth();
        // MPE parameters must stay last: the MPC's MPE extension and the
        // generated MPE settings page look for them after all other parameters.
        enableMpe();

        lastNotified_.resize(static_cast<size_t>(numParams()));
        for (int i = 0; i < numParams(); ++i)
            lastNotified_[static_cast<size_t>(i)] = getNormalised(i);

        writeManifestIfRequested();

        loaderThread_ = std::thread([this] { loaderLoop(); });
        traceLog("constructor done address=%p stop=%d", static_cast<void*>(this),
                 loaderStop_.load(std::memory_order_relaxed) ? 1 : 0);
    }

    ~AurixonPlugin() override
    {
        traceLog("destructor address=%p", static_cast<void*>(this));
        loaderStop_.store(true, std::memory_order_release);
        if (loaderThread_.joinable())
            loaderThread_.join();

        drainRetired();
        if (MpcHeadlessSynth* incoming = incomingSynth_.exchange(nullptr, std::memory_order_acq_rel))
            delete incoming;
        synth_.reset();
    }

    void prepare(double sampleRate, int) override
    {
        sampleRate_.store(std::max(1.0, sampleRate), std::memory_order_relaxed);
        applyEngineRate(*synth_);
    }

    void reset() override
    {
        applyIncomingSynth();
        if (!synth_)
            return;

        synth_->getEngine()->allSoundsOff();
        synth_->setMpcMpe(mpe(), mpePerformance(), currentPitchBendRange());
        synth_->getEngine()->updateAllModulationSwitches();
        engineTime_ = 0.0;
        graphTime_ = 0.0;
        nextGraphUpdate_ = 0.0;
    }

    void parameterChanged(int index, float plainValue) override
    {
        if (index == factoryPresetParam_)
        {
            if (syncing_.load(std::memory_order_acquire))
                return;
            const int preset = mpc::clamp(
                static_cast<int>(std::lround(plainValue)), 0,
                static_cast<int>(std::size(kFactoryPresets)) - 1);
            factoryRawPending_.store(true, std::memory_order_relaxed);
            factoryRawIndex_.store(preset, std::memory_order_relaxed);
            requestFactoryPreset(preset);
            return;
        }

        for (int row = 0; row < kMatrixRows &&
                         static_cast<size_t>(row) < matrixSourceParams_.size(); ++row)
        {
            if (index == matrixSourceParams_[static_cast<size_t>(row)] ||
                index == matrixDestinationParams_[static_cast<size_t>(row)])
            {
                if (!syncing_.load(std::memory_order_acquire))
                    applyMatrixRow(row);
                return;
            }
        }

        if (syncing_.load(std::memory_order_acquire) || !synth_ ||
            index < 0 || static_cast<size_t>(index) >= controlNames_.size())
            return;

        parameterEpoch_.fetch_add(1, std::memory_order_release);
        factoryRawPending_.store(false, std::memory_order_relaxed);
        synth_->valueChanged(controlNames_[static_cast<size_t>(index)], toEngineValue(index, plainValue));
        refreshRequested_.store(true, std::memory_order_relaxed);

        if (static_cast<size_t>(index) < effectOnSlotIds_.size())
        {
            const int slotId = effectOnSlotIds_[static_cast<size_t>(index)];
            if (slotId > 0 && plainValue >= 0.5f)
                ensureEffectInChain(slotId);
        }
    }

    void process(mpc::ProcessContext& context) override
    {
        applyIncomingSynth();
        if (!synth_)
            return;

        vital::SoundEngine* engine = synth_->getEngine();
        synth_->setMpcMpe(mpe(), mpePerformance(), currentPitchBendRange());
        synth_->updateModulationChanges();

        if (context.transport.tempoValid && context.transport.bpm > 0.0)
            engine->setBpm(static_cast<float>(context.transport.bpm));

        const bool transportDriven = context.transport.valid && context.transport.playing &&
                                     context.transport.ppqValid && context.transport.bpm > 0.0;
        if (transportDriven)
            engineTime_ = context.transport.ppqPos * 60.0 / context.transport.bpm;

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
                {
                    updateActiveNotes(event);
                    synth_->dispatchMidi(event, event.sampleOffset - blockOffset);
                }
            }

            engine->correctToTime(engineTime_);
            engine->process(count);
            copyOutput(context, blockOffset, count, engine);

            const double seconds = count / sampleRate_.load(std::memory_order_relaxed);
            engineTime_ += seconds;
            graphTime_ += seconds;
            blockOffset += count;
        }

        const bool graphActive = context.transport.playing || activeNotes_.any();
        if (refreshRequested_.exchange(false, std::memory_order_relaxed))
            refreshRemaining_ = 3.0;
        else if (graphActive)
            refreshRemaining_ = std::max(refreshRemaining_, 0.5);

        if (graphActive || refreshRemaining_ > 0.0)
            updateGraphParameters();
        refreshRemaining_ = std::max(0.0, refreshRemaining_ -
            context.numFrames / sampleRate_.load(std::memory_order_relaxed));
    }

    void saveExtraState(std::vector<uint8_t>& out) override
    {
        if (!synth_)
        {
            out.clear();
            return;
        }
        try
        {
            // The MPC preset builder sets every parameter to its default and
            // then selects a factory preset, without running audio. In that
            // one case write the original preset file into the chunk so the
            // preset picks up the complete original sound (not only parameter
            // values). Normal project saves always serialise the live engine.
            const int rawIndex = factoryRawIndex_.load(std::memory_order_relaxed);
            if (factoryRawPending_.load(std::memory_order_relaxed) &&
                rawIndex >= 0 && rawIndex < static_cast<int>(factoryPaths_.size()) &&
                controlsAreAtDefaults())
            {
                std::vector<uint8_t> raw;
                if (mpc::readFile(factoryPaths_[static_cast<size_t>(rawIndex)], raw))
                {
                    out = std::move(raw);
                    return;
                }
            }

            // Always save the sound that is actually loaded. The previous
            // implementation wrote raw preset bytes before applying the preset,
            // so a save could restore a different sound from the one on screen.
            const std::string state = synth_->saveStateForMpc().dump();
            out.assign(state.begin(), state.end());
        }
        catch (const std::exception& error)
        {
            mpc::log("AURIXON: could not save engine state: %s", error.what());
            out.clear();
        }
    }

    void loadExtraState(const uint8_t* data, size_t size) override
    {
        if (data == nullptr || size == 0)
            return;

        std::unique_ptr<MpcHeadlessSynth> candidate;
        try
        {
            candidate = std::make_unique<MpcHeadlessSynth>();
            const std::string state(reinterpret_cast<const char*>(data), size);
            if (!candidate->loadStateForMpc(state))
            {
                mpc::log("AURIXON: saved engine state is not compatible; keeping the current sound.");
                return;
            }
            applyEngineRate(*candidate);
        }
        catch (const std::exception& error)
        {
            mpc::log("AURIXON: could not restore engine state: %s", error.what());
            return;
        }

        // This callback is made on the host's UI thread. Update the macro
        // parameter names here, before the audio thread swaps the synth in.
        const std::array<std::string, vital::kNumMacros> names = readMacroNames(*candidate);
        const bool namesChanged = applyMacroNames(names);
        if (namesChanged || factoryRawPending_.load(std::memory_order_relaxed))
            requestDisplayUpdate();

        cancelFactoryLoad();
        publishIncoming(std::move(candidate));
    }

private:
    static constexpr int kNumOscillators = vital::kNumOscillators;
    static constexpr int kNumLfos = vital::kNumLfos;
    static constexpr int kNumFilters = vital::kNumFilters;
    static constexpr int kMatrixRows = 8;

    struct FilterGraphIndices
    {
        int cutoff = -1;
        int resonance = -1;
        int model = -1;
        int style = -1;
    };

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

    void buildControlCaches()
    {
        for (size_t i = 0; i < controlNames_.size(); ++i)
            controlIndex_[controlNames_[i]] = static_cast<int>(i);

        const vital::control_map& controls = synth_->getControls();
        effectSlotControls_.reserve(kMaxEffectSlots);
        for (int slot = 0; slot < kMaxEffectSlots; ++slot)
        {
            auto control = controls.find(vital::constants::effectSlotControlName(slot));
            effectSlotControls_.push_back(control == controls.end() ? nullptr : control->second);
        }

        effectOnSlotIds_.assign(controlNames_.size(), 0);
        for (int type = 0; type < kEffectTypes; ++type)
        {
            const std::string id = std::string(strings::kEffectOrder[type]) + "_on";
            auto index = controlIndex_.find(id);
            if (index != controlIndex_.end())
                effectOnSlotIds_[static_cast<size_t>(index->second)] = type + 1;
        }

        pitchBendRangeParameter_ = controlIndexOr("-1", "pitch_bend_range");
        oscFrameParameters_.reserve(kNumOscillators);
        for (int oscillator = 0; oscillator < kNumOscillators; ++oscillator)
        {
            const std::string frame = "osc_" + std::to_string(oscillator + 1) + "_wave_frame";
            oscFrameParameters_.push_back(controlIndexOr("-1", frame.c_str()));
        }

        filterGraphs_.reserve(kNumFilters);
        for (int filter = 0; filter < kNumFilters; ++filter)
        {
            const std::string prefix = "filter_" + std::to_string(filter + 1) + "_";
            FilterGraphIndices graph;
            graph.cutoff = controlIndexOr("-1", (prefix + "cutoff").c_str());
            graph.resonance = controlIndexOr("-1", (prefix + "resonance").c_str());
            graph.model = controlIndexOr("-1", (prefix + "model").c_str());
            graph.style = controlIndexOr("-1", (prefix + "style").c_str());
            filterGraphs_.push_back(graph);
        }

        {
            const std::string prefix = "filter_fx_";
            FilterGraphIndices graph;
            graph.cutoff = controlIndexOr("filter_fx_cutoff", "filter_fx_cutoff");
            graph.resonance = controlIndexOr("filter_fx_resonance", "filter_fx_resonance");
            graph.model = controlIndexOr("filter_fx_model", "filter_fx_model");
            graph.style = controlIndexOr("filter_fx_style", "filter_fx_style");
            filterFxGraph_ = graph;
        }

        for (int macro = 0; macro < vital::kNumMacros; ++macro)
        {
            const std::string id = "macro_control_" + std::to_string(macro + 1);
            macroParamIndices_.push_back(controlIndexOr("-1", id.c_str()));
        }
    }

    int controlIndexOr(const char* fallback, const char* id) const
    {
        auto found = controlIndex_.find(id);
        if (found == controlIndex_.end())
        {
            std::fprintf(stderr, "AURIXON: missing engine control %s\n", fallback);
            return -1;
        }
        return found->second;
    }

    float currentPitchBendRange() const
    {
        return pitchBendRangeParameter_ >= 0 ? get(pitchBendRangeParameter_) : 2.0f;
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
        controlPointers_.push_back(control);
        controlMinimums_.push_back(details.min);
        if (param(index).kind == mpc::Param::Kind::Choice)
            set(index, currentValue - details.min);
        else
            set(index, parameterValueFromEngine(index, currentValue));
    }

    std::array<std::string, vital::kNumMacros> readMacroNames(MpcHeadlessSynth& source) const
    {
        std::array<std::string, vital::kNumMacros> names;
        for (int macro = 0; macro < vital::kNumMacros; ++macro)
            names[static_cast<size_t>(macro)] =
                macroNameOrDefault(source.getMacroName(macro).toStdString(), macro);
        return names;
    }

    bool applyMacroNames(const std::array<std::string, vital::kNumMacros>& names)
    {
        bool changed = false;
        for (int macro = 0; macro < vital::kNumMacros; ++macro)
        {
            const int index = macroParamIndices_[static_cast<size_t>(macro)];
            if (index < 0 || static_cast<size_t>(index) >= params_.size())
                continue;
            if (params_[static_cast<size_t>(index)].name != names[static_cast<size_t>(macro)])
            {
                params_[static_cast<size_t>(index)].name = names[static_cast<size_t>(macro)];
                changed = true;
            }
        }
        return changed;
    }

    void updateMacroParameterNames(MpcHeadlessSynth& source)
    {
        applyMacroNames(readMacroNames(source));
    }

    void declareFactoryPresetParameter()
    {
        std::vector<std::string> names;
        names.reserve(std::size(kFactoryPresets));
        for (const FactoryPreset& preset : kFactoryPresets)
            names.emplace_back(preset.name);

        mpc::Param parameter = mpc::choiceParam(
            "factory_preset", "Preset", std::move(names), 0);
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
        for (int i = 0; i < kNumLfos; ++i)
        {
            lfoPlotParameters_.push_back(addVisualizationParameter(
                "ui_lfo_plot_" + std::to_string(i + 1),
                "LFO " + std::to_string(i + 1) + " Shape"));
        }

        for (int oscillator = 0; oscillator < kNumOscillators; ++oscillator)
        {
            oscWaveParameters_.push_back(addVisualizationParameter(
                "ui_osc_wave_" + std::to_string(oscillator + 1),
                "OSC " + std::to_string(oscillator + 1) + " Wave"));
        }

        for (int filter = 0; filter < kNumFilters; ++filter)
        {
            filterPlotParameters_.push_back(addVisualizationParameter(
                "ui_filter_plot_" + std::to_string(filter + 1),
                "Filter " + std::to_string(filter + 1) + " Response"));
        }

        filterFxPlotParameter_ = addVisualizationParameter(
            "ui_filter_fx_plot", "FX Filter Response");
    }

    void declareMatrixParameters()
    {
        modSourceNames_.clear();
        modSourceLabels_.clear();
        modDestinationNames_.clear();
        modDestinationLabels_.clear();
        modSourceLabels_.push_back("Off");
        modDestinationLabels_.push_back("Off");

        vital::SoundEngine* engine = synth_->getEngine();
        for (const auto& source : engine->getModulationSources())
        {
            modSourceNames_.push_back(source.first);
            modSourceLabels_.push_back(friendlyModName(source.first));
        }
        const vital::output_map& destinations = engine->getMonoModulations();
        std::vector<std::string> wanted = {
            "volume", "voice_amplitude", "voice_tune", "voice_transpose",
            "arp_1_gate", "arp_1_octaves",
            "chorus_dry_wet", "chorus_frequency", "chorus_feedback",
            "delay_dry_wet", "delay_feedback", "delay_frequency", "delay_filter_cutoff",
            "reverb_dry_wet", "reverb_decay_time", "reverb_size",
            "distortion_drive", "distortion_mix", "distortion_filter_cutoff",
            "phaser_dry_wet", "phaser_frequency", "phaser_mod_depth", "phaser_center",
            "flanger_dry_wet", "flanger_frequency", "flanger_mod_depth", "flanger_center",
            "eq_low_gain", "eq_band_gain", "eq_high_gain",
            "compressor_mix", "compressor_attack", "compressor_release", "compressor_high_gain",
        };
        for (int number = 1; number <= kNumOscillators; ++number)
        {
            const std::string prefix = "osc_" + std::to_string(number) + "_";
            for (const char* suffix : {"level", "pan", "tune", "transpose", "wave_frame",
                                       "phase", "unison_detune", "distortion_amount",
                                       "spectral_morph_amount"})
                wanted.push_back(prefix + suffix);
        }
        for (int number = 1; number <= kNumFilters; ++number)
        {
            const std::string prefix = "filter_" + std::to_string(number) + "_";
            for (const char* suffix : {"cutoff", "resonance", "drive", "mix", "blend"})
                wanted.push_back(prefix + suffix);
        }
        for (int number = 1; number <= vital::kNumSamplers; ++number)
        {
            const std::string prefix = number == 1 ? "sample_" : "sample_" + std::to_string(number) + "_";
            for (const char* suffix : {"level", "pan", "tune", "position"})
                wanted.push_back(prefix + suffix);
        }
        for (int number = 1; number <= vital::kNumEnvelopes; ++number)
        {
            const std::string prefix = "env_" + std::to_string(number) + "_";
            for (const char* suffix : {"attack", "decay", "sustain", "release"})
                wanted.push_back(prefix + suffix);
        }
        for (int number = 1; number <= vital::kMaxModulationConnections; ++number)
            wanted.push_back("modulation_" + std::to_string(number) + "_amount");

        for (const std::string& id : wanted)
        {
            if (destinations.count(id) != 0 && choiceIndex(modDestinationNames_, id) < 0)
            {
                modDestinationNames_.push_back(id);
                modDestinationLabels_.push_back(friendlyModName(id));
            }
        }

        matrixSourceParams_.clear();
        matrixDestinationParams_.clear();
        for (int row = 0; row < kMatrixRows; ++row)
        {
            const std::string rowNumber = std::to_string(row + 1);
            mpc::Param source = mpc::choiceParam(
                ("ui_matrix_source_" + rowNumber).c_str(),
                ("Mod " + rowNumber + " Source").c_str(), modSourceLabels_, 0);
            source.automatable = false;
            matrixSourceParams_.push_back(addParam(source));

            mpc::Param destination = mpc::choiceParam(
                ("ui_matrix_destination_" + rowNumber).c_str(),
                ("Mod " + rowNumber + " Destination").c_str(), modDestinationLabels_, 0);
            destination.automatable = false;
            matrixDestinationParams_.push_back(addParam(destination));
        }
    }

    void synchronizeMatrixParamsFromSynth()
    {
        if (!synth_ || matrixSourceParams_.empty())
            return;
        const bool wasSyncing = syncing_.exchange(true, std::memory_order_acq_rel);
        vital::ModulationConnectionBank& bank = synth_->getModulationBank();
        for (int row = 0; row < kMatrixRows; ++row)
        {
            vital::ModulationConnection* connection = bank.atIndex(row);
            // Only a complete, actual connection overwrites the adapter's
            // selection.  A half-made selection (source but no destination,
            // or the reverse) is legal UI state and must survive a save/load.
            if (connection != nullptr &&
                !connection->source_name.empty() && !connection->destination_name.empty())
            {
                const int sourceChoice = choiceIndex(modSourceNames_, connection->source_name) + 1;
                const int destinationChoice = choiceIndex(modDestinationNames_, connection->destination_name) + 1;
                set(matrixSourceParams_[static_cast<size_t>(row)], static_cast<float>(sourceChoice));
                set(matrixDestinationParams_[static_cast<size_t>(row)], static_cast<float>(destinationChoice));
            }
        }
        syncing_.store(wasSyncing, std::memory_order_release);
    }

    static int choiceIndex(const std::vector<std::string>& names, const std::string& value)
    {
        auto found = std::find(names.begin(), names.end(), value);
        return found == names.end() ? -1 : static_cast<int>(found - names.begin());
    }

    void applyMatrixRow(int row)
    {
        if (!synth_ || row < 0 || row >= kMatrixRows)
            return;

        const int sourceChoice = mpc::clamp(
            static_cast<int>(std::lround(get(matrixSourceParams_[static_cast<size_t>(row)]))),
            0, static_cast<int>(modSourceNames_.size()));
        const int destinationChoice = mpc::clamp(
            static_cast<int>(std::lround(get(matrixDestinationParams_[static_cast<size_t>(row)]))),
            0, static_cast<int>(modDestinationNames_.size()));
        const std::string source = sourceChoice > 0 ? modSourceNames_[static_cast<size_t>(sourceChoice - 1)] : "";
        const std::string destination = destinationChoice > 0
            ? modDestinationNames_[static_cast<size_t>(destinationChoice - 1)] : "";

        vital::ModulationConnectionBank& bank = synth_->getModulationBank();
        vital::ModulationConnection* connection = bank.atIndex(row);
        if (connection == nullptr)
            return;

        const bool wasConnected = !connection->source_name.empty() && !connection->destination_name.empty();
        if (wasConnected)
            synth_->disconnectModulation(connection);

        if (!source.empty() && !destination.empty() &&
            synth_->getEngine()->getModulationSource(source) != nullptr &&
            synth_->getEngine()->getMonoModulationDestination(destination) != nullptr)
        {
            connection->source_name = source;
            connection->destination_name = destination;
            synth_->connectModulation(connection);
        }
        else
        {
            connection->source_name.clear();
            connection->destination_name.clear();
        }
    }

    void ensureEffectInChain(int slotId)
    {
        for (vital::Value* slot : effectSlotControls_)
        {
            if (slot != nullptr && std::lround(slot->value()) == slotId)
                return;
        }
        for (vital::Value* slot : effectSlotControls_)
        {
            if (slot == nullptr)
                continue;
            if (std::lround(slot->value()) <= 0)
            {
                slot->set(static_cast<float>(slotId));
                return;
            }
        }
    }

    void updateGraphParameter(int index, float value)
    {
        if (index < 0)
            return;
        if (std::abs(get(index) - value) <= 0.0005f)
            return;

        set(index, value);
        notifyHostParameterChanged(index);
    }

    void updateGraphParameters()
    {
        if (graphTime_ < nextGraphUpdate_)
            return;

        const float phase = static_cast<float>(std::fmod(graphTime_ / kGraphPeriod, 1.0));
        for (size_t i = 0; i < lfoPlotParameters_.size(); ++i)
        {
            LineGenerator* lfo = synth_->getLfoSource(static_cast<int>(i));
            const float value = lfo == nullptr ? 0.0f : lfo->valueAtPhase(phase);
            updateGraphParameter(lfoPlotParameters_[i], mpc::clamp(value, 0.0f, 1.0f));
        }

        for (size_t oscillator = 0; oscillator < oscWaveParameters_.size(); ++oscillator)
        {
            vital::Wavetable* wavetable = synth_->getWavetable(static_cast<int>(oscillator));
            const vital::Wavetable::WavetableData* data =
                wavetable == nullptr ? nullptr : wavetable->getAllData();
            if (data == nullptr || data->num_frames <= 0 || !data->wave_data)
                continue;

            int currentFrame = 0;
            const int frameParameter = oscFrameParameters_[oscillator];
            if (frameParameter >= 0)
            {
                const mpc::Param& frame = param(frameParameter);
                currentFrame = static_cast<int>(std::lround(mpc::clamp(get(frameParameter), frame.min, frame.max)));
            }
            updateGraphParameter(oscWaveParameters_[oscillator],
                                 graphValue(sampleWavetable(data, currentFrame, phase)));
        }

        for (size_t filter = 0; filter < filterPlotParameters_.size(); ++filter)
            updateGraphParameter(filterPlotParameters_[filter],
                                 filterResponseValue(filterGraphs_[filter], phase));
        if (filterFxPlotParameter_ >= 0)
            updateGraphParameter(filterFxPlotParameter_,
                                 filterResponseValue(filterFxGraph_, phase));

        nextGraphUpdate_ = graphTime_ + 1.0 / kGraphRate;
    }

    static float sampleWavetable(const vital::Wavetable::WavetableData* data, int frame, float phase)
    {
        if (data == nullptr || data->num_frames <= 0 || !data->wave_data)
            return 0.0f;

        frame = mpc::clamp(frame, 0, data->num_frames - 1);
        const int sample = mpc::clamp(
            static_cast<int>(phase * vital::Wavetable::kWaveformSize),
            0, vital::Wavetable::kWaveformSize - 1);
        return data->wave_data[frame][sample];
    }

    float filterResponseValue(const FilterGraphIndices& graph, float phase) const
    {
        const float cutoff = graph.cutoff >= 0 ? get(graph.cutoff) : 60.0f;
        const float resonance = graph.resonance >= 0 ? get(graph.resonance) : 0.5f;
        const int model = graph.model >= 0 ? static_cast<int>(std::lround(get(graph.model))) : 0;
        const int style = graph.style >= 0 ? static_cast<int>(std::lround(get(graph.style))) : 0;
        // Sweep the frequency axis logarithmically over the same two seconds
        // as the Plotter history, giving a scrolling filter response curve.
        const float frequency = 20.0f * std::pow(1000.0f, phase);
        const float cutoffHz = 440.0f * std::pow(2.0f, (cutoff - 69.0f) / 12.0f);
        const float w = frequency / std::max(cutoffHz, 20.0f);
        const float w2 = w * w;
        const float q = 0.55f + 9.0f * resonance * resonance;
        const float denominator = std::sqrt((1.0f - w2) * (1.0f - w2) + (w / q) * (w / q));
        float magnitude = 1.0f;

        if (model == 6) // comb: soft periodic ripple around the cutoff
            magnitude = 0.5f + 0.5f / (1.0f + w2) + 0.25f * std::cos(w * 2.5f);
        else if (model == 7) // phaser: notches that track cutoff
            magnitude = std::abs(1.0f - w2) / std::max(denominator, 0.001f);
        else if (style == 2 || style == 3) // notch blend / notch spread
            magnitude = std::abs(1.0f - w2) / std::max(denominator, 0.001f);
        else if (style == 4) // band-pass / notch blend
            magnitude = (w / q) / std::max(denominator, 0.001f);
        else
        {
            magnitude = 1.0f / std::max(denominator, 0.001f);
            if (style == 1)
                magnitude *= magnitude;
        }
        const float decibels = 20.0f * std::log10(std::max(magnitude, 0.0001f));
        return mpc::clamp(0.5f + decibels / 60.0f, 0.0f, 1.0f);
    }

    static float graphValue(float value)
    {
        return mpc::clamp(value * 0.5f + 0.5f, 0.0f, 1.0f);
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

    void synchronizeFromSynth()
    {
        if (!synth_)
            return;
        syncing_.store(true, std::memory_order_release);
        for (size_t i = 0; i < controlPointers_.size(); ++i)
        {
            const vital::Value* control = controlPointers_[i];
            if (control == nullptr)
                continue;
            const float value = control->value();
            const mpc::Param& p = param(static_cast<int>(i));
            set(static_cast<int>(i), p.kind == mpc::Param::Kind::Choice
                ? value - controlMinimums_[i]
                : parameterValueFromEngine(static_cast<int>(i), value));
        }
        synchronizeMatrixParamsFromSynth();
        syncing_.store(false, std::memory_order_release);
    }

    void rebindControls()
    {
        const vital::control_map& controls = synth_->getControls();
        for (size_t i = 0; i < controlNames_.size(); ++i)
        {
            auto control = controls.find(controlNames_[i]);
            controlPointers_[i] = control == controls.end() ? nullptr : control->second;
        }
        for (int slot = 0; slot < kMaxEffectSlots; ++slot)
        {
            auto control = controls.find(vital::constants::effectSlotControlName(slot));
            effectSlotControls_[static_cast<size_t>(slot)] = control == controls.end() ? nullptr : control->second;
        }
    }

    void applyIncomingSynth()
    {
        MpcHeadlessSynth* incoming = incomingSynth_.exchange(nullptr, std::memory_order_acq_rel);
        if (incoming == nullptr)
            return;

        MpcHeadlessSynth* old = synth_.release();
        synth_.reset(incoming);
        rebindControls();
        applyEngineRate(*synth_);
        synchronizeFromSynth();
        synth_->getEngine()->allSoundsOff();
        synth_->setMpcMpe(mpe(), mpePerformance(), currentPitchBendRange());
        synth_->getEngine()->updateAllModulationSwitches();
        engineTime_ = 0.0;
        graphTime_ = 0.0;
        nextGraphUpdate_ = 0.0;
        activeNotes_.reset();
        refreshRequested_.store(false, std::memory_order_relaxed);
        refreshRemaining_ = 0.0;
        factoryRawPending_.store(false, std::memory_order_relaxed);
        appliedSerial_.store(requestedSerial_.load(std::memory_order_acquire), std::memory_order_release);
        retireSynth(old);
    }

    void publishIncoming(std::unique_ptr<MpcHeadlessSynth> candidate)
    {
        MpcHeadlessSynth* raw = candidate.release();
        MpcHeadlessSynth* old = incomingSynth_.exchange(raw, std::memory_order_acq_rel);
        delete old;
    }

    void retireSynth(MpcHeadlessSynth* synth)
    {
        if (synth == nullptr)
            return;
        for (auto& slot : retiredSynths_)
        {
            MpcHeadlessSynth* expected = nullptr;
            if (slot.compare_exchange_strong(expected, synth, std::memory_order_acq_rel))
                return;
        }
        // All retirement slots are occupied. Leaking an old engine is better
        // than freeing it on the audio thread; the next drain will catch up.
    }

    void drainRetired()
    {
        for (auto& slot : retiredSynths_)
        {
            MpcHeadlessSynth* synth = slot.exchange(nullptr, std::memory_order_acq_rel);
            delete synth;
        }
    }

    void requestFactoryPreset(int preset)
    {
        traceLog("request preset=%d epoch=%llu", preset,
                 static_cast<unsigned long long>(parameterEpoch_.load(std::memory_order_acquire)));
        requestedFactory_.store(preset, std::memory_order_relaxed);
        requestedSerial_.fetch_add(1, std::memory_order_release);
    }

    void cancelFactoryLoad()
    {
        requestedFactory_.store(-1, std::memory_order_relaxed);
        requestedSerial_.fetch_add(1, std::memory_order_release);
    }

    std::unique_ptr<MpcHeadlessSynth> loadFactoryCandidate(int preset, uint64_t serial)
    {
        if (preset < 0 || preset >= static_cast<int>(factoryPaths_.size()))
            return nullptr;
        try
        {
            auto candidate = std::make_unique<MpcHeadlessSynth>();
            std::string error;
            if (!candidate->loadFactoryInit(factoryPaths_[static_cast<size_t>(preset)], error))
            {
                traceLog("factory load failed preset=%d path=%s error=%s", preset,
                         factoryPaths_[static_cast<size_t>(preset)].c_str(), error.c_str());
                mpc::log("AURIXON: factory preset %d unavailable: %s", preset, error.c_str());
                return nullptr;
            }
            if (requestedSerial_.load(std::memory_order_acquire) != serial)
                return nullptr;
            applyEngineRate(*candidate);
            return candidate;
        }
        catch (const std::exception& error)
        {
            traceLog("factory load exception preset=%d error=%s", preset, error.what());
            mpc::log("AURIXON: could not load factory preset %d: %s", preset, error.what());
            return nullptr;
        }
    }

    void loaderLoop()
    {
        uint64_t lastSerial = 0;
        while (!loaderStop_.load(std::memory_order_acquire))
        {
            drainRetired();

            const uint64_t serial = requestedSerial_.load(std::memory_order_acquire);
            if (serial != lastSerial)
            {
                lastSerial = serial;
                const int preset = requestedFactory_.load(std::memory_order_relaxed);
                if (preset >= 0)
                {
                    // A real preset choice changes only this selector. A host
                    // that is loading a chunk or sweeping parameters changes
                    // other controls immediately; do not race it by loading a
                    // factory preset underneath that state.
                    const uint64_t epoch = parameterEpoch_.load(std::memory_order_acquire);
                    traceLog("loader sleep preset=%d serial=%llu epoch=%llu", preset,
                             static_cast<unsigned long long>(serial),
                             static_cast<unsigned long long>(epoch));
                    std::this_thread::sleep_for(std::chrono::milliseconds(140));
                    if (loaderStop_.load(std::memory_order_acquire) ||
                        requestedSerial_.load(std::memory_order_acquire) != serial ||
                        parameterEpoch_.load(std::memory_order_acquire) != epoch)
                    {
                        traceLog("loader aborted preset=%d stop=%d serial=now %llu epoch=now %llu", preset,
                                 loaderStop_.load(std::memory_order_relaxed) ? 1 : 0,
                                 static_cast<unsigned long long>(requestedSerial_.load(std::memory_order_acquire)),
                                 static_cast<unsigned long long>(parameterEpoch_.load(std::memory_order_acquire)));
                        continue;
                    }
                    std::unique_ptr<MpcHeadlessSynth> candidate = loadFactoryCandidate(preset, serial);
                    traceLog("loader candidate preset=%d ok=%d serial_now=%llu", preset, candidate ? 1 : 0,
                             static_cast<unsigned long long>(requestedSerial_.load(std::memory_order_acquire)));
                    if (candidate && requestedSerial_.load(std::memory_order_acquire) == serial)
                    {
                        const std::array<std::string, vital::kNumMacros> names = readMacroNames(*candidate);
                        pendingNames_ = names;
                        publishIncoming(std::move(candidate));

                        // Wait until the audio thread has swapped the engine in
                        // and synchronised the host parameters.
                        for (int wait = 0; wait < 400 && !loaderStop_.load(std::memory_order_acquire); ++wait)
                        {
                            if (appliedSerial_.load(std::memory_order_acquire) == serial)
                                break;
                            std::this_thread::sleep_for(std::chrono::milliseconds(5));
                        }

                        if (appliedSerial_.load(std::memory_order_acquire) == serial)
                        {
                            traceLog("loader applied preset=%d", preset);
                            const bool namesChanged = applyMacroNames(pendingNames_);
                            notifyHostAfterLoad();
                            refreshRequested_.store(true, std::memory_order_relaxed);
                            if (namesChanged)
                                requestDisplayUpdate();
                        }
                        else
                            traceLog("loader not applied preset=%d applied=%llu", preset,
                                     static_cast<unsigned long long>(appliedSerial_.load(std::memory_order_acquire)));
                    }
                }
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(12));
        }
    }

    void notifyHostAfterLoad()
    {
        // The engine swap replaced all values in one step. Tell the host once
        // about every parameter whose value differs from what it last saw.
        const int count = std::min(numParams(), static_cast<int>(controlNames_.size()));
        for (int i = 0; i < count; ++i)
        {
            const float normalised = getNormalised(i);
            if (std::abs(normalised - lastNotified_[static_cast<size_t>(i)]) > 0.00001f)
            {
                notifyHostParameterChanged(i);
                lastNotified_[static_cast<size_t>(i)] = normalised;
            }
        }
    }

    bool controlsAreAtDefaults() const
    {
        const int count = std::min(numParams(), static_cast<int>(controlNames_.size()));
        for (int i = 0; i < count; ++i)
        {
            const mpc::Param& p = param(i);
            if (std::abs(get(i) - p.def) > 1.0e-4f)
                return false;
        }
        return true;
    }

    void updateActiveNotes(const mpc::MidiEvent& event)
    {
        const uint8_t status = event.data[0] & 0xF0;
        const int channel = event.data[0] & 0x0F;
        const int note = event.data[1] & 0x7F;
        if (status == 0x90 && event.data[2] != 0)
            activeNotes_.set(static_cast<size_t>(channel * 128 + note));
        else if (status == 0x80 || (status == 0x90 && event.data[2] == 0))
            activeNotes_.reset(static_cast<size_t>(channel * 128 + note));
        else if (status == 0xB0 && (event.data[1] == 120 || event.data[1] == 123))
            activeNotes_.reset();
    }

    void applyEngineRate(MpcHeadlessSynth& synth)
    {
        synth.getEngine()->setSampleRate(static_cast<int>(sampleRate_.load(std::memory_order_relaxed)));
        synth.getEngine()->setBpm(120.0f);
    }

    void writeManifestIfRequested()
    {
        if (const char* manifestPath = std::getenv("AURIXON_PARAM_MANIFEST"))
        {
            if (FILE* manifest = std::fopen(manifestPath, "w"))
            {
                for (size_t i = 0; i < params_.size(); ++i)
                    std::fprintf(manifest, "%zu\t%s\t%s\n", i, params_[i].id.c_str(),
                                 params_[i].name.c_str());
                std::fclose(manifest);
            }
        }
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
    std::atomic<MpcHeadlessSynth*> incomingSynth_ {nullptr};
    std::array<std::atomic<MpcHeadlessSynth*>, 8> retiredSynths_;
    std::thread loaderThread_;
    std::atomic<bool> loaderStop_ {false};
    std::atomic<int> requestedFactory_ {-1};
    std::atomic<uint64_t> requestedSerial_ {0};
    std::atomic<uint64_t> appliedSerial_ {0};
    std::array<std::string, vital::kNumMacros> pendingNames_;

    std::vector<std::string> controlNames_;
    std::vector<vital::Value*> controlPointers_;
    std::vector<float> controlMinimums_;
    std::vector<int> lfoPlotParameters_;
    std::vector<int> oscWaveParameters_;
    std::vector<int> filterPlotParameters_;
    std::vector<int> oscFrameParameters_;
    std::vector<FilterGraphIndices> filterGraphs_;
    FilterGraphIndices filterFxGraph_;
    int filterFxPlotParameter_ = -1;
    std::vector<int> macroParamIndices_;
    std::vector<int> matrixSourceParams_;
    std::vector<int> matrixDestinationParams_;
    std::vector<std::string> modSourceNames_;
    std::vector<std::string> modSourceLabels_;
    std::vector<std::string> modDestinationNames_;
    std::vector<std::string> modDestinationLabels_;
    std::vector<int> effectOnSlotIds_;
    std::vector<vital::Value*> effectSlotControls_;
    std::unordered_map<std::string, int> controlIndex_;
    std::unordered_map<std::string, int> displayNameCounts_;
    std::vector<float> lastNotified_;
    std::vector<std::string> factoryPaths_;

    std::atomic<bool> syncing_ {false};
    std::atomic<bool> factoryRawPending_ {false};
    std::atomic<int> factoryRawIndex_ {-1};
    std::atomic<uint64_t> parameterEpoch_ {0};
    std::atomic<bool> refreshRequested_ {false};
    std::bitset<2048> activeNotes_;
    double refreshRemaining_ = 0.0;
    int factoryPresetParam_ = -1;
    int pitchBendRangeParameter_ = -1;
    std::atomic<double> sampleRate_ {44100.0};
    double engineTime_ = 0.0;
    double graphTime_ = 0.0;
    double nextGraphUpdate_ = 0.0;
};

MPC_PLUGIN_ENTRY(AurixonPlugin)
