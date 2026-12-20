#include "mpc_plugin.h"
#include "mpc_resources.h"

#include "synth_base.h"
#include "load_save.h"
#include "sound_engine.h"
#include "synth_constants.h"
#include "synth_parameters.h"
#include "synth_strings.h"
#include "JuceHeader.h"
#include "wavetable_creator.h"
#include "wave_frame.h"
#include "sample_source.h"
#include "soundfont_module.h"
#include "line_generator.h"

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
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>
#include <mutex>
#include <memory>
#include <string>
#include <thread>
#include <unordered_map>
#include <utility>
#include <vector>

#if defined(__GLIBC__)
#include <malloc.h>
#endif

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
// After the last note/parameter change the engine keeps producing release and
// effect tails for a short while.  Then processing is bypassed completely so an
// idle mounted plugin costs virtually no CPU.
constexpr double kIdleTailSeconds = 2.0;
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
        const uint8_t atStatus = event.data[0] & 0xF0;
        if (atStatus == 0xD0 && event.size >= 2) {
            aftertouch_ = event.data[1] / 127.0f;
            aftertouchFromPoly_ = false;
        } else if (atStatus == 0xA0 && event.size >= 3) {
            lastPolyNote_ = event.data[1];
            aftertouch_ = event.data[2] / 127.0f;
            aftertouchFromPoly_ = true;
        } else if ((atStatus == 0x80 || (atStatus == 0x90 && event.data[2] == 0)) &&
                   aftertouchFromPoly_ && event.size >= 2 && event.data[1] == lastPolyNote_) {
            aftertouch_ = 0.0f;
            aftertouchFromPoly_ = false;
        }
        mpc::MidiEvent routed = event;
        if (mpeEnabled_)
        {
            const uint8_t status = event.data[0] & 0xF0;
            if (status == 0xD0 && !pressOn_)
                return;
            if (status == 0xB0 && event.data[1] == 74 && !slideOn_)
                return;
            // Many hosts send ordinary channel-1 notes even after MPE is
            // enabled.  In MPE that is the master channel, and the Vital
            // engine does not start voices on master-channel notes -> the
            // instrument goes silent.  Route master-channel notes to the
            // first member channel; real per-note member-channel MPE events
            // pass through untouched.
            if ((status == 0x90 || status == 0x80) &&
                (event.data[0] & 0x0F) == mpeMasterChannel_)
            {
                routed.data[0] = static_cast<uint8_t>((event.data[0] & 0xF0) | mpeFirstMemberChannel_);
            }
        }
        MidiMessage message(routed.data, routed.size, 0.0);
        midi_manager_->processMidiMessage(message, sampleOffset);
    }

    void setMpcMpe(const mpc::MpeSettings& settings, const mpc::MpePerformance& performance,
                   float normalBendRange)
    {
        mpeEnabled_ = settings.enabled;
        pressOn_ = performance.pressOn;
        slideOn_ = performance.slideOn;
        const bool upper = settings.zone == mpc::MpeZone::Upper;
        const int channels = settings.clampedChannels();
        const int range = settings.bendRange;
        mpeMasterChannel_ = upper ? 15 : 0;
        mpeFirstMemberChannel_ = upper ? 0 : 1;
        // Re-applying setMpeSettings every audio block resets the MPE zone
        // layout (and can kill the timbre / held notes).  Only update on change.
        if (!mpeLayoutValid_ || mpeLayoutEnabled_ != settings.enabled || mpeLayoutUpper_ != upper ||
            mpeLayoutChannels_ != channels || mpeLayoutRange_ != range)
        {
            midi_manager_->setMpeSettings(settings.enabled, upper, channels, range);
            mpeLayoutValid_ = true;
            mpeLayoutEnabled_ = settings.enabled;
            mpeLayoutUpper_ = upper;
            mpeLayoutChannels_ = channels;
            mpeLayoutRange_ = range;
        }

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

    float aftertouch() const { return aftertouch_; }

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
    float aftertouch_ = 0.0f;
    bool aftertouchFromPoly_ = false;
    uint8_t lastPolyNote_ = 0;
    uint8_t mpeMasterChannel_ = 0;
    uint8_t mpeFirstMemberChannel_ = 1;
    bool mpeLayoutValid_ = false;
    bool mpeLayoutEnabled_ = false;
    bool mpeLayoutUpper_ = false;
    int mpeLayoutChannels_ = 0;
    int mpeLayoutRange_ = 0;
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
        traceLog("constructor start");
#if defined(__GLIBC__)
        // One malloc arena: engines are built on the host UI thread but freed on
        // worker threads; per-thread arenas otherwise keep freed pages mapped,
        // so RSS stayed at the two-engine peak after preset switches.
        mallopt(M_ARENA_MAX, 1);
        mallopt(M_MMAP_THRESHOLD, 128 * 1024);
        mallopt(M_TRIM_THRESHOLD, 128 * 1024);
#endif
        for (auto& slot : retiredSynths_)
            slot.store(nullptr, std::memory_order_relaxed);

        const File contentDirectory(mpc::contentFolder());
        LoadSave::setDataDirectoryOverride(contentDirectory);
        rescanPresetFiles(false);

        try
        {
            synth_ = std::make_unique<MpcHeadlessSynth>();
            synth_->initEngine();
            traceLog("synth init");
        }
        catch (const std::bad_alloc&)
        {
            mpc::log("AURIXON: no memory for the synthesis engine.");
            return;
        }

        try
        {
            std::string error;
            traceLog("loading factory init %s", factoryPaths_[0].c_str());
            if (!synth_->loadFactoryInit(factoryPaths_[0], error))
                mpc::log("AURIXON: factory initialization state unavailable: %s", error.c_str());
            traceLog("factory init done");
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
        traceLog("engine params");
        buildControlCaches();
        traceLog("caches");
        updateMacroParameterNames(*synth_);
        declareFactoryPresetParameter();
        traceLog("declaring visualization");
        declareVisualizationParameters();
        traceLog("declaring matrix");
        declareMatrixParameters();
        synchronizeMatrixParamsFromSynth();
        traceLog("declaring tools");
        declareToolParameters();
        traceLog("tools ready");
        synchronizeOscCountFromSynth();
        // MPE support is disabled for now; aftertouch has its own config page.

        lastNotified_.resize(static_cast<size_t>(numParams()));
        for (int i = 0; i < numParams(); ++i)
            lastNotified_[static_cast<size_t>(i)] = getNormalised(i);

        writeManifestIfRequested();

        // Populate the LEGACY dynamic preset cards from the real file list.
        refreshPresetCards();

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
        idleSeconds_ = 0.0;
        engineIdle_ = false;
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
        idleSeconds_ = 0.0;
        engineIdle_ = false;
    }

    void parameterChanged(int index, float plainValue) override
    {
        // Any real UI/automation change enables lightweight idle graph drawing.
        if (!syncing_.load(std::memory_order_acquire)) {
            uiTouched_.store(true, std::memory_order_relaxed);
            refreshRemaining_ = std::max(refreshRemaining_, 3.0);
        }
        if (!syncing_.load(std::memory_order_acquire) && index != presetActionParam_)
            pendingPresetAction_.store(0, std::memory_order_relaxed);
        if (!syncing_.load(std::memory_order_acquire) &&
            index != oscAddParam_ && index != oscDeleteParam_)
            pendingOscAction_.store(0, std::memory_order_relaxed);
        // LEGACY dynamic preset cards: page navigation, pick-to-load, read-only labels.
        if (index == cardPickParam_ || index == cardPageParam_ || index == cardPrevParam_ ||
            index == cardNextParam_ || std::find(cardLabelParams_.begin(), cardLabelParams_.end(), index) != cardLabelParams_.end())
        {
            if (syncing_.load(std::memory_order_acquire))
                return;
            std::vector<std::string> names;
            { std::lock_guard<std::mutex> lock(factoryMutex_); names = factoryNames_; }
            const int pages = std::max(1, (static_cast<int>(names.size()) + 14) / 15);
            if (index == cardPrevParam_) {
                if (plainValue >= 0.5f) { cardPage_ = (cardPage_ + pages - 1) % pages; refreshPresetCards(); }
                const bool was = syncing_.exchange(true, std::memory_order_acq_rel);
                set(index, 0.0f); syncing_.store(was, std::memory_order_release);
                return;
            }
            if (index == cardNextParam_) {
                if (plainValue >= 0.5f) { cardPage_ = (cardPage_ + 1) % pages; refreshPresetCards(); }
                const bool was = syncing_.exchange(true, std::memory_order_acq_rel);
                set(index, 0.0f); syncing_.store(was, std::memory_order_release);
                return;
            }
            if (index == cardPageParam_) {
                cardPage_ = mpc::clamp(static_cast<int>(std::lround(plainValue)), 0, pages - 1);
                refreshPresetCards();
                return;
            }
            if (index == cardPickParam_) {
                const int slot = static_cast<int>(std::lround(plainValue)) - 1;
                if (slot < 0) return;
                const int preset = cardPage_ * 15 + mpc::clamp(slot, 0, 14);
                if (preset >= 0 && preset < static_cast<int>(names.size())) {
                    drawnWavetableFrames_.clear();
                    const bool was = syncing_.exchange(true, std::memory_order_acq_rel);
                    set(factoryPresetParam_, static_cast<float>(preset));
                    syncing_.store(was, std::memory_order_release);
                    factoryRawPending_.store(true, std::memory_order_relaxed);
                    factoryRawIndex_.store(preset, std::memory_order_relaxed);
                    requestFactoryPreset(preset);
                    const bool was2 = syncing_.exchange(true, std::memory_order_acq_rel);
                    set(cardPickParam_, 0.0f);
                    syncing_.store(was2, std::memory_order_release);
                }
                return;
            }
            return;
        }
        if (index == factoryPresetParam_)
        {
            if (syncing_.load(std::memory_order_acquire))
                return;
            drawnWavetableFrames_.clear();
            const int preset = mpc::clamp(
                static_cast<int>(std::lround(plainValue)), 0,
                std::max(0, static_cast<int>(factoryNames_.size()) - 1));
            const auto restoreNowMs = std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now().time_since_epoch()).count();
            if (restoreNowMs - lastStateLoadMs_.load(std::memory_order_acquire) < 1500)
                return;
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

        // Touch-editor parameters are adapter-side. They never map to an
        // engine control directly, so they are handled before the guard below.
        if (index == voicePanelParam_)
        {
            if (!syncing_.load(std::memory_order_acquire) &&
                std::lround(plainValue) == 6)
                syncWtFrameFromEngine();
            return;
        }
        if (index == oscCountParam_)
            return;
        if (index == oscAddParam_)
        {
            if (!syncing_.load(std::memory_order_acquire) && plainValue >= 0.5f)
            {
                pendingOscAction_.store(1, std::memory_order_release);
                pendingOscDueMs_.store(std::chrono::duration_cast<std::chrono::milliseconds>(
                    std::chrono::steady_clock::now().time_since_epoch()).count() + 400,
                    std::memory_order_release);
            }
            return;
        }
        if (index == oscDeleteParam_)
        {
            if (!syncing_.load(std::memory_order_acquire) && plainValue >= 0.5f)
            {
                pendingOscAction_.store(2, std::memory_order_release);
                pendingOscDueMs_.store(std::chrono::duration_cast<std::chrono::milliseconds>(
                    std::chrono::steady_clock::now().time_since_epoch()).count() + 400,
                    std::memory_order_release);
            }
            return;
        }
        if (index == advancePanelParam_)
        {
            if (!syncing_.load(std::memory_order_acquire) &&
                std::lround(plainValue) == 17)
                syncLfoPointsFromCurrent();
            return;
        }
        if (index == wtOscParam_ || index == lfoEditorLfoParam_)
        {
            if (!syncing_.load(std::memory_order_acquire))
            {
                if (index == wtOscParam_ && voiceEditorOpen())
                    syncWtFrameFromEngine();
                else if (index == lfoEditorLfoParam_ && lfoEditorOpen())
                    syncLfoPointsFromCurrent();
            }
            return;
        }
        if (index == wtFrameParam_)
        {
            if (!syncing_.load(std::memory_order_acquire) && !updatingEditor_ && voiceEditorOpen())
            {
                const int target = mpc::clamp(static_cast<int>(std::lround(get(wtOscParam_))), 0, kNumOscillators - 1);
                const std::string name = "osc_" + std::to_string(target + 1) + "_wave_frame";
                auto found = controlIndex_.find(name);
                if (found != controlIndex_.end())
                    set(found->second, plainValue);
                syncWtPointsFromFrame();
                refreshRequested_.store(true, std::memory_order_relaxed);
                refreshRemaining_ = 3.0;
            }
            return;
        }
        if (index == wtShapeParam_)
        {
            if (!syncing_.load(std::memory_order_acquire) && voiceEditorOpen())
                drawWavetableFromPoints(true);
            return;
        }
        for (int point = 0; point < 16 &&
                            static_cast<size_t>(point) < wtPointParams_.size() &&
                            static_cast<size_t>(point) < lfoPointParams_.size(); ++point)
        {
            if (index == wtPointParams_[static_cast<size_t>(point)])
            {
                if (!syncing_.load(std::memory_order_acquire) && !updatingEditor_ && voiceEditorOpen())
                {
                    updatingEditor_ = true;
                    set(wtShapeParam_, 5.0f);
                    updatingEditor_ = false;
                    drawWavetableFromPoints(false);
                }
                return;
            }
            if (index == lfoPointParams_[static_cast<size_t>(point)])
            {
                if (!syncing_.load(std::memory_order_acquire) && !updatingEditor_ && lfoEditorOpen())
                {
                    updatingEditor_ = true;
                    set(lfoShapeParam_, 5.0f);
                    updatingEditor_ = false;
                    applyLfoShape(false);
                }
                return;
            }
        }
        if (index == lfoShapeParam_)
        {
            if (!syncing_.load(std::memory_order_acquire) && lfoEditorOpen())
                applyLfoShape(true);
            return;
        }
        if (index == wtFileParam_)
        {
            if (!syncing_.load(std::memory_order_acquire) && voiceEditorOpen())
            {
                const int choice = static_cast<int>(std::lround(plainValue)) - 1;
                if (choice >= 0 && static_cast<size_t>(choice) < wtFilePaths_.size())
                {
                    if (loadWavetableFile(wtFilePaths_[static_cast<size_t>(choice)]))
                    {
                        syncWtFrameFromEngine();
                        refreshRequested_.store(true, std::memory_order_relaxed);
                        refreshRemaining_ = 3.0;
                    }
                }
            }
            return;
        }
        if (index == lfoFileParam_)
        {
            if (!syncing_.load(std::memory_order_acquire) && lfoEditorOpen())
            {
                const int choice = static_cast<int>(std::lround(plainValue)) - 1;
                if (choice >= 0 && static_cast<size_t>(choice) < lfoFilePaths_.size())
                    loadLfoFile(lfoFilePaths_[static_cast<size_t>(choice)]);
            }
            return;
        }
        if (index == sampleFileParam_)
        {
            if (!syncing_.load(std::memory_order_acquire))
            {
                const int choice = static_cast<int>(std::lround(plainValue)) - 1;
                if (choice >= 0 && static_cast<size_t>(choice) < sampleFilePaths_.size())
                    loadSampleFile(sampleFilePaths_[static_cast<size_t>(choice)]);
            }
            return;
        }
        if (index == sfFileParam_)
        {
            if (!syncing_.load(std::memory_order_acquire))
            {
                const int choice = static_cast<int>(std::lround(plainValue)) - 1;
                if (choice >= 0 && static_cast<size_t>(choice) < sfFilePaths_.size())
                    loadSoundFontFile(sfFilePaths_[static_cast<size_t>(choice)]);
            }
            return;
        }
        if (index == tuningFileParam_)
        {
            if (!syncing_.load(std::memory_order_acquire))
            {
                const int choice = static_cast<int>(std::lround(plainValue)) - 1;
                if (choice >= 0 && static_cast<size_t>(choice) < tuningFilePaths_.size())
                    loadTuningFile(tuningFilePaths_[static_cast<size_t>(choice)]);
            }
            return;
        }
        if (index == presetActionParam_)
        {
            if (!syncing_.load(std::memory_order_acquire))
            {
                const int action = static_cast<int>(std::lround(plainValue));
                if (action > 0)
                {
                    pendingPresetAction_.store(action, std::memory_order_release);
                    pendingPresetDueMs_.store(
                        std::chrono::duration_cast<std::chrono::milliseconds>(
                            std::chrono::steady_clock::now().time_since_epoch()).count() + 550,
                        std::memory_order_release);
                }
            }
            return;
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
        lastProcessMs_.store(steadyNowMs(), std::memory_order_relaxed);
        if (releaseRequested_.exchange(false, std::memory_order_acq_rel)) {
            if (synth_) {
                MpcHeadlessSynth* old = synth_.release();
                retireSynth(old);
            }
            activeNotes_.reset();
            atActive_ = false;
            atSnapControl_.fill(-1);
            atSnapDest_.fill(-1);
            atSnapGet_.fill(-1);
            engineIdle_ = false;
            idleSeconds_ = 0.0;
            synthReleased_.store(true, std::memory_order_release);
            copySilence(context);
            return;
        }
        applyIncomingSynth();
        if (!synth_) {
            copySilence(context);
            return;
        }

        if (pendingPresetAction_.load(std::memory_order_acquire) > 0)
        {
            const auto now = std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now().time_since_epoch()).count();
            if (now >= pendingPresetDueMs_.load(std::memory_order_acquire))
            {
                const int action = pendingPresetAction_.exchange(0, std::memory_order_acq_rel);
                if (action > 1) // rescan is safe anywhere; file writes only on quiet input
                    handlePresetAction(action);
                else
                    handlePresetAction(action);
            }
        }
        if (pendingOscAction_.load(std::memory_order_acquire) > 0)
        {
            const auto now = std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now().time_since_epoch()).count();
            if (now >= pendingOscDueMs_.load(std::memory_order_acquire))
            {
                const int action = pendingOscAction_.exchange(0, std::memory_order_acq_rel);
                if (action == 1)
                    addOscillator();
                else if (action == 2)
                    deleteOscillator();
            }
        }

        // Idle bypass: once no key is held and the release/effect tail has
        // decayed, skip the whole synthesis graph.  This is the big CPU saving
        // for an idle mounted plugin; the engine is woken by MIDI, a parameter
        // change or a freshly loaded preset.
        const bool hadMidi = context.numMidiEvents > 0;
        const bool refreshed = refreshRequested_.exchange(false, std::memory_order_relaxed);
        const bool noteActive = activeNotes_.any() || sustainDown_;
        const double sr = sampleRate_.load(std::memory_order_relaxed);
        if (hadMidi || refreshed || noteActive)
            idleSeconds_ = 0.0;
        else
            idleSeconds_ += context.numFrames / sr;
        if (!hadMidi && !refreshed && !noteActive && idleSeconds_ > kIdleTailSeconds)
        {
            if (!engineIdle_)
            {
                synth_->getEngine()->allSoundsOff();
                engineIdle_ = true;
            }
            copySilence(context);
            // Draw the LFO / wavetable / filter Plotters even while the synth
            // DSP is bypassed, once the user has interacted (opened the editor,
            // moved a control, loaded a factory preset).  No DSP is run here;
            // only the 30 Hz graph math runs.  A pure host state restore leaves
            // uiTouched_ false so its saved parameter values stay intact.
            if (uiTouched_.load(std::memory_order_relaxed) && refreshRemaining_ > 0.0) {
                graphTime_ += context.numFrames / sr;
                updateGraphParameters();
            }
            if (refreshRemaining_ > 0.0)
                refreshRemaining_ = std::max(0.0, refreshRemaining_ - context.numFrames / sr);
            idleSeconds_ = kIdleTailSeconds;
            return;
        }
        engineIdle_ = false;

        vital::SoundEngine* engine = synth_->getEngine();
        synth_->setMpcMpe(mpe(), mpePerformance(), currentPitchBendRange());
        synth_->updateModulationChanges();
        // Aftertouch overlay must be applied AFTER Vital's modulation pass,
        // otherwise processModulationChanges() overwrites the engine controls.
        applyAftertouch();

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
        if (refreshed)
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
            int rawIndex = factoryRawIndex_.load(std::memory_order_relaxed);
            if (rawIndex <= 0 && factoryPresetParam_ >= 0 && factoryPresetParam_ < numParams())
                rawIndex = static_cast<int>(std::lround(get(factoryPresetParam_)));
            if (controlsAreAtDefaults() && rawIndex > 0 && rawIndex < static_cast<int>(factoryPaths_.size()))
            {
                std::vector<uint8_t> raw;
                std::string rawPath;
                {
                    std::lock_guard<std::mutex> lock(factoryMutex_);
                    if (rawIndex < static_cast<int>(factoryPaths_.size()))
                        rawPath = factoryPaths_[static_cast<size_t>(rawIndex)];
                }
                try
                {
                    auto candidate = std::make_unique<MpcHeadlessSynth>();
                    std::string error;
                    if (candidate->loadFactoryInit(rawPath, error))
                    {
                        const json preset_state = candidate->saveStateForMpc();
                        const std::string preset_json = preset_state.dump();
                        out.assign(preset_json.begin(), preset_json.end());
                        return;
                    }
                    mpc::log("AURIXON: could not snapshot factory preset: %s", error.c_str());
                }
                catch (const std::exception& error)
                {
                    mpc::log("AURIXON: could not snapshot factory preset: %s", error.what());
                }
            }

            // Always save the sound that is actually loaded. The previous
            // implementation wrote raw preset bytes before applying the preset,
            // so a save could restore a different sound from the one on screen.
            json state_json = synth_->saveStateForMpc();
            if (!drawnWavetableFrames_.empty())
            {
                json frames = json::object();
                for (const auto& entry : drawnWavetableFrames_)
                {
                    const std::string key = std::to_string(entry.first.first) + ":" +
                                            std::to_string(entry.first.second);
                    frames[key] = entry.second;
                }
                state_json["mpc_editor_wavetable_frames"] = frames;
            }
            {
                json snap = json::array();
                for (int i = 0; i < numParams(); ++i)
                    snap.push_back(get(i));
                state_json["mpc_param_snapshot"] = std::move(snap);
            }
            const std::string state = state_json.dump();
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

        // Release the active engine first (brief silence), reclaim it, then
        // allocate the new candidate.  Peak memory stays at ~one engine.
        releaseSynthForReload();
        drainRetired();

        std::unique_ptr<MpcHeadlessSynth> candidate;
        std::map<std::pair<int, int>, std::vector<float>> loaded_frames;
        std::vector<float> host_snapshot;
        try
        {
            candidate = std::make_unique<MpcHeadlessSynth>();
            const std::string state(reinterpret_cast<const char*>(data), size);
            bool stateLoaded = candidate->loadStateForMpc(state);
            if (!stateLoaded)
            {
                // MPC preset files built from the original AURIXON presets carry the
                // original preset JSON (wavetables + settings) as their extra state.
                try
                {
                    const json raw = json::parse(state);
                    if (raw.is_object() && raw.find("author") != raw.end() && raw.find("settings") != raw.end())
                    {
                        const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
                        const auto tmp = std::filesystem::temp_directory_path() /
                            ("aurixon_raw_preset_" + std::to_string(stamp) + ".json");
                        {
                            std::ofstream out(tmp, std::ios::binary | std::ios::trunc);
                            out.write(state.data(), static_cast<std::streamsize>(state.size()));
                        }
                        std::string error;
                        stateLoaded = candidate->loadFactoryInit(tmp.string(), error);
                        std::error_code ignored;
                        std::filesystem::remove(tmp, ignored);
                    }
                }
                catch (...) { stateLoaded = false; }
            }
            if (!stateLoaded)
            {
                mpc::log("AURIXON: saved state is not compatible; keeping the current sound.");
                return;
            }
            lastStateLoadMs_.store(std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now().time_since_epoch()).count(), std::memory_order_release);
            try
            {
                const json parsed = json::parse(state);
                auto snapIt = parsed.find("mpc_param_snapshot");
                if (snapIt != parsed.end() && snapIt->is_array() && static_cast<int>(snapIt->size()) == numParams())
                {
                    host_snapshot.reserve(static_cast<size_t>(numParams()));
                    for (int i = 0; i < numParams(); ++i)
                        host_snapshot.push_back((*snapIt)[static_cast<size_t>(i)].get<float>());
                }
                auto frames = parsed.find("mpc_editor_wavetable_frames");
                if (frames != parsed.end() && frames->is_object())
                {
                    for (auto it = frames->begin(); it != frames->end(); ++it)
                    {
                        const size_t separator = it.key().find(':');
                        if (separator == std::string::npos || !it.value().is_array())
                            continue;
                        const int target = std::stoi(it.key().substr(0, separator));
                        const int frameIndex = std::stoi(it.key().substr(separator + 1));
                        vital::Wavetable* wavetable = candidate->getWavetable(target);
                        if (wavetable == nullptr || it.value().size() != vital::WaveFrame::kWaveformSize)
                            continue;
                        vital::WaveFrame wave_frame;
                        for (int i = 0; i < vital::WaveFrame::kWaveformSize; ++i)
                            wave_frame.time_domain[i] = it.value()[i].get<float>();
                        wave_frame.toFrequencyDomain();
                        wavetable->loadWaveFrame(&wave_frame,
                            mpc::clamp(frameIndex, 0, std::max(0, wavetable->numFrames() - 1)));
                        wavetable->bumpVersion();
                        std::vector<float> copy(vital::WaveFrame::kWaveformSize);
                        for (int i = 0; i < vital::WaveFrame::kWaveformSize; ++i)
                            copy[static_cast<size_t>(i)] = wave_frame.time_domain[i];
                        loaded_frames[{target, frameIndex}] = std::move(copy);
                    }
                }
            }
            catch (...) { loaded_frames.clear(); }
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
        if (MpcHeadlessSynth* stale = incomingSynth_.exchange(nullptr, std::memory_order_acq_rel))
            delete stale;
        drawnWavetableFrames_ = std::move(loaded_frames);
        {
            std::lock_guard<std::mutex> lock(restoreSnapshotMutex_);
            pendingRestoreSnapshot_ = std::move(host_snapshot);
        }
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
        std::vector<std::string> names = factoryNames_;
        if (names.empty())
        {
            for (const FactoryPreset& preset : kFactoryPresets)
                names.emplace_back(preset.name);
        }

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

        wtPlotParameter_ = addVisualizationParameter(
            "ui_wt_plot", "Wavetable Editor Wave");
        for (int slice = 0; slice < 5; ++slice)
        {
            wtSliceParameters_.push_back(addVisualizationParameter(
                "ui_wt_slice_" + std::to_string(slice + 1),
                "Wavetable Slice " + std::to_string(slice + 1)));
        }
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

    static std::string lowerExtension(const File& file)
    {
        return file.getFileExtension().toLowerCase().toStdString();
    }

    static void scanAssetFolders(const std::vector<std::string>& folders,
                                 const std::vector<std::string>& extensions,
                                 const std::string& prefix,
                                 std::vector<std::string>& labels,
                                 std::vector<std::string>& paths)
    {
        for (const std::string& folder : folders)
        {
            File directory = File(LoadSave::getDataDirectory()).getChildFile(folder.c_str());
            if (!directory.isDirectory())
                continue;
            Array<File> files;
            directory.findChildFiles(files, File::findFiles, false, "*");
            std::sort(files.begin(), files.end(), [](const File& left, const File& right) {
                return left.getFullPathName() < right.getFullPathName();
            });
            for (const File& file : files)
            {
                const std::string extension = lowerExtension(file);
                if (std::find(extensions.begin(), extensions.end(), extension) == extensions.end())
                    continue;
                labels.push_back(prefix + file.getFileNameWithoutExtension().toStdString());
                paths.push_back(file.getFullPathName().toStdString());
            }
        }
    }

    int addToolChoice(const char* id, const char* name, std::vector<std::string> choices)
    {
        mpc::Param parameter = mpc::choiceParam(id, name, std::move(choices), 0);
        parameter.automatable = false;
        return addParam(parameter);
    }

    int addToolFloat(const char* id, const char* name, float minimum, float maximum, float defaultValue)
    {
        mpc::Param parameter = mpc::floatParam(id, name, minimum, maximum, defaultValue, "", 2);
        parameter.automatable = false;
        return addParam(parameter);
    }

    void declareToolParameters()
    {
        std::vector<std::string> voicePanels = {
            "Home", "Osc 1", "Osc 2", "Osc 3", "Osc 4", "Osc 5", "Wavetable",
            "Env 1", "Env 2", "Env 3", "Env 4", "Env 5", "Env 6",
            "Lfo 1", "Lfo 2", "Lfo 3", "Lfo 4",
        };
        voicePanelParam_ = addToolChoice("ui_voice_panel", "Voice Panel", voicePanels);

        std::vector<std::string> effectPanels = {
            "Home", "Chorus", "Compressor", "Delay", "EQ", "FX Filter",
            "Distortion", "Flanger", "Phaser", "Reverb",
        };
        effectsPanelParam_ = addToolChoice("ui_effects_panel", "Effects Panel", effectPanels);

        std::vector<std::string> advancePanels = {
            "Home", "Filter 1", "Filter 2", "Filter 3", "Filter 4",
            "Env 1-2", "Env 3-4", "Env 5-6",
            "Lfo 1-2", "Lfo 3-4", "Lfo 5-6", "Lfo 7-8",
            "Random LFO", "Arpeggiator", "Sampler 1", "Sampler 2", "Sampler 3",
            "LFO Editor", "Tuning",
        };
        advancePanelParam_ = addToolChoice("ui_advance_panel", "Advance Panel", advancePanels);

        // Wavetable editor
        wtOscParam_ = addToolChoice("ui_wt_osc", "Wavetable Oscillator",
                                    {"Osc 1", "Osc 2", "Osc 3", "Osc 4", "Osc 5"});
        wtShapeParam_ = addToolChoice("ui_wt_shape", "Wavetable Shape",
                                     {"Sine", "Saw", "Square", "Triangle", "Noise", "Custom"});
        wtFrameParam_ = addToolFloat("ui_wt_frame", "Wavetable Frame", 0.0f, 255.0f, 0.0f);
        wtFileLabels_ = {"Current"};
        wtFilePaths_.clear();
        scanAssetFolders({"Factory/Wavetables", "User/Wavetables"},
                         {".aurixontable", ".wav", ".json"}, "Factory / ",
                         wtFileLabels_, wtFilePaths_);
        // User files do not need the factory prefix, but the label difference is
        // cosmetic only; the path list carries the real source.
        wtFileParam_ = addToolChoice("ui_wt_file", "Import Wavetable", wtFileLabels_);
        for (int point = 0; point < 16; ++point)
            wtPointParams_.push_back(addToolFloat(
                ("ui_wt_point_" + std::to_string(point + 1)).c_str(),
                ("Wavetable Point " + std::to_string(point + 1)).c_str(), -1.0f, 1.0f, 0.0f));
        oscCountParam_ = addToolChoice("ui_osc_count", "OSC Count",
                                       {"1 Osc", "2 Osc", "3 Osc", "4 Osc", "5 Osc"});
        oscAddParam_ = addToolChoice("ui_osc_add", "Add OSC", {"Idle", "Add OSC"});
        oscDeleteParam_ = addToolChoice("ui_osc_delete", "Delete OSC", {"Idle", "Delete OSC"});

        // LFO shape editor
        lfoEditorLfoParam_ = addToolChoice("ui_lfo_editor_lfo", "LFO Editor Target",
                                           {"LFO 1", "LFO 2", "LFO 3", "LFO 4",
                                            "LFO 5", "LFO 6", "LFO 7", "LFO 8"});
        lfoShapeParam_ = addToolChoice("ui_lfo_shape", "LFO Shape",
                                       {"Sine", "Triangle", "Square", "Saw Up", "Saw Down", "Custom"});
        lfoFileLabels_ = {"Current"};
        lfoFilePaths_.clear();
        scanAssetFolders({"Factory/LFOs", "User/LFOs"}, {".aurixonlfo", ".json"}, "Factory / ",
                         lfoFileLabels_, lfoFilePaths_);
        lfoFileParam_ = addToolChoice("ui_lfo_file", "Import LFO Shape", lfoFileLabels_);
        for (int point = 0; point < 16; ++point)
            lfoPointParams_.push_back(addToolFloat(
                ("ui_lfo_point_" + std::to_string(point + 1)).c_str(),
                ("LFO Point " + std::to_string(point + 1)).c_str(), 0.0f, 1.0f, 0.5f));

        // Sample / SoundFont / tuning file pickers. Only user folders are
        // scanned for samples so a random host parameter sweep cannot spend
        // seconds decoding the bundled factory library.
        sampleTargetParam_ = addToolChoice("ui_sample_target", "Sample Target",
                                           {"Sampler 1", "Sampler 2", "Sampler 3"});
        sampleFileLabels_ = {"None"};
        sampleFilePaths_.clear();
        scanAssetFolders({"User/Samples"}, {".wav"}, "", sampleFileLabels_, sampleFilePaths_);
        sampleFileParam_ = addToolChoice("ui_sample_file", "Load Sample", sampleFileLabels_);

        sfFileLabels_ = {"None"};
        sfFilePaths_.clear();
        scanAssetFolders({"User/Soundfonts"}, {".sf2"}, "", sfFileLabels_, sfFilePaths_);
        sfFileParam_ = addToolChoice("ui_sf_file", "Load SoundFont", sfFileLabels_);

        tuningFileLabels_ = {"None"};
        tuningFilePaths_.clear();
        scanAssetFolders({"User/Tuning"}, {".scl", ".kbm", ".tun"}, "", tuningFileLabels_, tuningFilePaths_);
        tuningFileParam_ = addToolChoice("ui_tuning_file", "Load Tuning", tuningFileLabels_);

        // File-based preset library: the PRESET menu lists real .aurixon files
        // in Factory/Presets and User/Presets; these actions write/delete them.
        addToolChoice("ui_preset_page", "Preset File Page", {"All files"});
        presetActionParam_ = addToolChoice("ui_preset_action", "User Preset Action",
                                           {"Idle", "Save File", "Save As New", "Delete File", "Rescan Files"});
        // Dynamic preset cards (LEGACY).  The 15 card labels are refreshed from
        // the real factory + user .aurixon file list on every rescan.
        cardPageParam_ = addToolChoice("ui_card_page", "Preset Card Page", {"Page 1"});
        {
            std::vector<std::string> picks = {"Idle"};
            for (int i = 0; i < 15; ++i)
                picks.push_back("Card " + std::to_string(i + 1));
            cardPickParam_ = addToolChoice("ui_card_pick", "Preset Card Pick", picks);
        }
        cardPrevParam_ = addToolChoice("ui_card_prev", "Preset Card Prev", {"Idle", "Prev"});
        cardNextParam_ = addToolChoice("ui_card_next", "Preset Card Next", {"Idle", "Next"});
        for (int i = 0; i < 15; ++i) {
            const std::string id = "ui_card_label_" + std::to_string(i + 1);
            const std::string name = "Preset Card " + std::to_string(i + 1);
            cardLabelParams_.push_back(addToolChoice(id.c_str(), name.c_str(), {"-"}));
        }
        // Aftertouch configuration (replaces the removed MPE page).
        atOnParam_ = addToolChoice("ui_at_on", "Aftertouch Enable", {"Off", "On"});
        const std::vector<std::string> atDest = {"Off", "Filter 1 Cutoff", "Filter 1 Resonance",
            "Filter 1 Drive", "Osc 1 Level", "Osc 1 Wave Frame", "Osc 1 Tune"};
        for (int i = 0; i < 3; ++i) {
            const std::string dId = "ui_at_" + std::to_string(i + 1) + "_dest";
            const std::string aId = "ui_at_" + std::to_string(i + 1) + "_amount";
            atDestParams_[static_cast<size_t>(i)] = addToolChoice(dId.c_str(), ("Aftertouch Route " + std::to_string(i + 1) + " Destination").c_str(), atDest);
            atAmountParams_[static_cast<size_t>(i)] = addToolFloat(aId.c_str(), ("Aftertouch Route " + std::to_string(i + 1) + " Amount").c_str(), -100.0f, 100.0f, 0.0f);
        }
    }

    File userPresetFile(int slot) const
    {
        return File(LoadSave::getDataDirectory()).getChildFile(
            ("User/Presets/User " + std::to_string(slot + 1) + ".aurixon").c_str());
    }

    File userPresetDirectory() const
    {
        return File(LoadSave::getDataDirectory()).getChildFile("User/Presets");
    }

    static std::string sanitizePresetName(std::string name)
    {
        if (name.empty())
            name = "Preset";
        for (char& character : name)
        {
            if (character == '/' || character == '\\' || character == ':' ||
                character == '*' || character == '?' || character == '"' ||
                character == '<' || character == '>' || character == '|')
                character = '_';
        }
        return name;
    }

    void refreshPresetCards()
    {
        if (cardPageParam_ < 0 || cardPickParam_ < 0 || cardLabelParams_.empty())
            return;
        std::vector<std::string> names;
        {
            std::lock_guard<std::mutex> lock(factoryMutex_);
            names = factoryNames_;
        }
        const int pages = std::max(1, (static_cast<int>(names.size()) + 14) / 15);
        cardPage_ = mpc::clamp(cardPage_, 0, pages - 1);
        std::vector<std::string> pageChoices;
        for (int p = 0; p < pages; ++p)
            pageChoices.push_back("Page " + std::to_string(p + 1) + " / " + std::to_string(pages));
        params_[static_cast<size_t>(cardPageParam_)].choices = pageChoices;
        {
            const bool was = syncing_.exchange(true, std::memory_order_acq_rel);
            set(cardPageParam_, static_cast<float>(cardPage_));
            for (int i = 0; i < 15 && i < static_cast<int>(cardLabelParams_.size()); ++i) {
                const int index = cardPage_ * 15 + i;
                std::string text = index < static_cast<int>(names.size()) ? names[static_cast<size_t>(index)] : std::string("-");
                params_[static_cast<size_t>(cardLabelParams_[static_cast<size_t>(i)])].choices = { text };
                set(cardLabelParams_[static_cast<size_t>(i)], 0.0f);
            }
            syncing_.store(was, std::memory_order_release);
        }
        // Choice labels are cached by the host; notify explicitly so freshly
        // scanned preset names and page names replace the initial "-" labels.
        notifyHostParameterChanged(cardPageParam_);
        for (int idx : cardLabelParams_)
            notifyHostParameterChanged(idx);
        requestDisplayUpdate();
    }

    void rescanPresetFiles(bool notify)
    {
        std::vector<std::string> paths;
        std::vector<std::string> names;
        paths.reserve(std::size(kFactoryPresets) + 32);
        names.reserve(std::size(kFactoryPresets) + 32);
        for (const FactoryPreset& preset : kFactoryPresets)
        {
            names.emplace_back(preset.name);
            paths.push_back(mpc::contentPath(preset.path));
        }

        File directory = userPresetDirectory();
        if (directory.isDirectory())
        {
            Array<File> files;
            directory.findChildFiles(files, File::findFiles, false, "*.aurixon");
            std::sort(files.begin(), files.end(), [](const File& left, const File& right) {
                return left.getFileName().compareNatural(right.getFileName()) < 0;
            });
            for (const File& file : files)
            {
                names.push_back("User: " + file.getFileNameWithoutExtension().toStdString());
                paths.push_back(file.getFullPathName().toStdString());
            }
        }

        {
            std::lock_guard<std::mutex> lock(factoryMutex_);
            factoryPaths_ = std::move(paths);
            factoryNames_ = std::move(names);
        }
        if (factoryPresetParam_ >= 0 && factoryPresetParam_ < numParams())
        {
            std::vector<std::string> choices = factoryNames_;
            if (choices.empty())
                choices.emplace_back("Init");
            params_[static_cast<size_t>(factoryPresetParam_)].choices = choices;
        }
        refreshPresetCards();
        if (notify)
            requestDisplayUpdate();
    }

    void selectPresetFile(int index, bool notify)
    {
        if (factoryPresetParam_ < 0 || syncing_.load(std::memory_order_acquire))
            return;
        const bool wasSyncing = syncing_.exchange(true, std::memory_order_acq_rel);
        set(factoryPresetParam_, static_cast<float>(index));
        syncing_.store(wasSyncing, std::memory_order_release);
        if (notify)
            requestDisplayUpdate();
    }

    bool voiceEditorOpen() const
    {
        return voicePanelParam_ >= 0 && std::lround(get(voicePanelParam_)) == 6;
    }

    bool lfoEditorOpen() const
    {
        return advancePanelParam_ >= 0 && std::lround(get(advancePanelParam_)) == 17;
    }

    int oscCount() const
    {
        return mpc::clamp(static_cast<int>(std::lround(get(oscCountParam_))), 0, kNumOscillators - 1) + 1;
    }

    void synchronizeOscCountFromSynth()
    {
        if (!synth_ || oscCountParam_ < 0)
            return;
        int count = 1;
        for (int osc = 0; osc < kNumOscillators; ++osc)
        {
            auto found = controlIndex_.find("osc_" + std::to_string(osc + 1) + "_on");
            if (found != controlIndex_.end() && static_cast<size_t>(found->second) < controlPointers_.size() &&
                controlPointers_[static_cast<size_t>(found->second)] != nullptr &&
                controlPointers_[static_cast<size_t>(found->second)]->value() >= 0.5f)
                count = osc + 1;
        }
        const bool wasSyncing = syncing_.exchange(true, std::memory_order_acq_rel);
        set(oscCountParam_, static_cast<float>(count - 1));
        int selected = mpc::clamp(static_cast<int>(std::lround(get(wtOscParam_))), 0, count - 1);
        set(wtOscParam_, static_cast<float>(selected));
        syncing_.store(wasSyncing, std::memory_order_release);
    }

    void addOscillator()
    {
        if (!synth_ || oscCountParam_ < 0)
            return;
        const int count = oscCount();
        if (count >= kNumOscillators)
            return;
        const int added = count; // 0-based index of the new module
        const std::string onName = "osc_" + std::to_string(added + 1) + "_on";
        auto found = controlIndex_.find(onName);
        if (found != controlIndex_.end() && found->second >= 0)
            set(found->second, 1.0f);
        const bool wasSyncing = syncing_.exchange(true, std::memory_order_acq_rel);
        set(oscCountParam_, static_cast<float>(count)); // count + 1 - 1
        set(wtOscParam_, static_cast<float>(added));
        set(oscAddParam_, 0.0f);
        syncing_.store(wasSyncing, std::memory_order_release);
        syncWtFrameFromEngine();
        refreshRequested_.store(true, std::memory_order_relaxed);
        requestDisplayUpdate();
    }

    void deleteOscillator()
    {
        if (!synth_ || oscCountParam_ < 0)
            return;
        const int count = oscCount();
        if (count <= 1)
            return;
        int selected = mpc::clamp(static_cast<int>(std::lround(get(wtOscParam_))), 0, count - 1);
        const bool wasSyncing = syncing_.exchange(true, std::memory_order_acq_rel);
        // Compact the rack: shift every later oscillator down one slot so the
        // remaining tabs stay consecutive. Oscillators share parameter names,
        // so this is a suffix-by-suffix copy of both controls and wavetable.
        for (int slot = selected; slot < count - 1; ++slot)
        {
            const std::string fromPrefix = "osc_" + std::to_string(slot + 2) + "_";
            const std::string toPrefix = "osc_" + std::to_string(slot + 1) + "_";
            std::vector<std::pair<int, int>> copied;
            for (const auto& entry : controlIndex_)
            {
                if (entry.first.compare(0, fromPrefix.size(), fromPrefix) != 0)
                    continue;
                const std::string targetName = toPrefix + entry.first.substr(fromPrefix.size());
                auto target = controlIndex_.find(targetName);
                if (target == controlIndex_.end() || target->second < 0)
                    continue;
                float value = 0.0f;
                if (static_cast<size_t>(entry.second) < controlPointers_.size() &&
                    controlPointers_[static_cast<size_t>(entry.second)] != nullptr)
                    value = controlPointers_[static_cast<size_t>(entry.second)]->value();
                synth_->valueChanged(targetName, value);
                copied.emplace_back(target->second, entry.second);
            }
            WavetableCreator* source = synth_->getWavetableCreator(slot + 1);
            WavetableCreator* destination = synth_->getWavetableCreator(slot);
            if (source != nullptr && destination != nullptr)
            {
                try
                {
                    destination->jsonToState(source->stateToJson());
                    destination->render();
                }
                catch (...) { }
            }
            for (const auto& pair : copied)
            {
                float value = 0.0f;
                if (static_cast<size_t>(pair.second) < controlPointers_.size() &&
                    controlPointers_[static_cast<size_t>(pair.second)] != nullptr)
                    value = controlPointers_[static_cast<size_t>(pair.second)]->value();
                set(pair.first, parameterValueFromEngine(pair.first, value));
            }
        }
        // Turn off the now-duplicate last oscillator and hide it.
        const int last = count - 1;
        auto lastOn = controlIndex_.find("osc_" + std::to_string(last + 1) + "_on");
        if (lastOn != controlIndex_.end() && lastOn->second >= 0)
        {
            synth_->valueChanged("osc_" + std::to_string(last + 1) + "_on", 0.0f);
            set(lastOn->second, 0.0f);
        }
        const int newCount = count - 1;
        set(oscCountParam_, static_cast<float>(newCount - 1));
        set(wtOscParam_, static_cast<float>(std::min(selected, newCount - 1)));
        set(oscDeleteParam_, 0.0f);
        syncing_.store(wasSyncing, std::memory_order_release);
        syncWtFrameFromEngine();
        refreshRequested_.store(true, std::memory_order_relaxed);
        requestDisplayUpdate();
    }

    void syncWtFrameFromEngine()
    {
        if (!synth_ || wtOscParam_ < 0 || wtFrameParam_ < 0)
            return;
        const int target = mpc::clamp(static_cast<int>(std::lround(get(wtOscParam_))), 0, kNumOscillators - 1);
        vital::Wavetable* wavetable = synth_->getWavetable(target);
        if (wavetable == nullptr)
            return;
        const std::string frameName = "osc_" + std::to_string(target + 1) + "_wave_frame";
        float frame = 0.0f;
        auto found = controlIndex_.find(frameName);
        if (found != controlIndex_.end() &&
            static_cast<size_t>(found->second) < controlPointers_.size() &&
            controlPointers_[static_cast<size_t>(found->second)] != nullptr)
        {
            frame = controlPointers_[static_cast<size_t>(found->second)]->value();
        }
        const float maximum = std::max(0.0f, static_cast<float>(wavetable->numFrames() - 1));
        const bool wasUpdating = updatingEditor_;
        updatingEditor_ = true;
        set(wtFrameParam_, mpc::clamp(frame, 0.0f, maximum));
        updatingEditor_ = wasUpdating;
        syncWtPointsFromFrame();
    }

    void syncWtPointsFromFrame()
    {
        if (!synth_ || wtOscParam_ < 0 || wtPointParams_.empty() || updatingEditor_)
            return;
        const int target = mpc::clamp(static_cast<int>(std::lround(get(wtOscParam_))), 0, kNumOscillators - 1);
        vital::Wavetable* wavetable = synth_->getWavetable(target);
        if (wavetable == nullptr)
            return;
        const vital::Wavetable::WavetableData* data = wavetable->getAllData();
        if (data == nullptr)
            return;
        const int frame = mpc::clamp(static_cast<int>(std::lround(get(wtFrameParam_))),
                                     0, std::max(0, wavetable->numFrames() - 1));
        std::array<float, 16> samples = {};
        for (int point = 0; point < 16; ++point)
        {
            const float phase = static_cast<float>(point) / 16.0f;
            samples[static_cast<size_t>(point)] = sampleWavetable(data, frame, phase);
        }
        bool wasUpdating = updatingEditor_;
        updatingEditor_ = true;
        for (int point = 0; point < 16; ++point)
            set(wtPointParams_[static_cast<size_t>(point)],
                mpc::clamp(samples[static_cast<size_t>(point)], -1.0f, 1.0f));
        updatingEditor_ = wasUpdating;
    }

    void drawWavetableFromPoints(bool fromShape)
    {
        if (!synth_ || wtOscParam_ < 0 || updatingEditor_)
            return;
        const int target = mpc::clamp(static_cast<int>(std::lround(get(wtOscParam_))), 0, kNumOscillators - 1);
        vital::Wavetable* wavetable = synth_->getWavetable(target);
        if (wavetable == nullptr)
            return;

        std::array<float, 16> points = {};
        if (fromShape)
        {
            const int shape = mpc::clamp(static_cast<int>(std::lround(get(wtShapeParam_))), 0, 5);
            for (int point = 0; point < 16; ++point)
            {
                const float t = static_cast<float>(point) / 16.0f;
                float value = 0.0f;
                switch (shape)
                {
                    case 0: value = std::sin(t * 2.0f * 3.14159265358979323846f); break;
                    case 1: value = 1.0f - 2.0f * t; break;
                    case 2: value = point < 8 ? 1.0f : -1.0f; break;
                    case 3: value = 1.0f - 4.0f * std::abs(t - 0.5f); break;
                    case 4:
                    {
                        unsigned state = static_cast<unsigned>(point * 1103515245u + 12345u);
                        state = state * 1103515245u + 12345u;
                        value = static_cast<float>((state >> 16) & 0xffff) / 32768.0f - 1.0f;
                        break;
                    }
                    default: value = get(wtPointParams_[static_cast<size_t>(point)]); break;
                }
                points[static_cast<size_t>(point)] = mpc::clamp(value, -1.0f, 1.0f);
            }
            if (shape != 5)
            {
                const bool wasUpdating = updatingEditor_;
                updatingEditor_ = true;
                for (int point = 0; point < 16; ++point)
                    set(wtPointParams_[static_cast<size_t>(point)], points[static_cast<size_t>(point)]);
                updatingEditor_ = wasUpdating;
            }
        }
        else
        {
            for (int point = 0; point < 16; ++point)
                points[static_cast<size_t>(point)] = get(wtPointParams_[static_cast<size_t>(point)]);
        }

        vital::WaveFrame frame;
        for (int sample = 0; sample < vital::WaveFrame::kWaveformSize; ++sample)
        {
            const float phase = static_cast<float>(sample) / vital::WaveFrame::kWaveformSize * 16.0f;
            const int from = static_cast<int>(phase) & 15;
            const int to = (from + 1) & 15;
            float fraction = phase - std::floor(phase);
            fraction = 0.5f - 0.5f * std::cos(fraction * 3.14159265358979323846f);
            frame.time_domain[sample] = points[static_cast<size_t>(from)] * (1.0f - fraction) +
                                        points[static_cast<size_t>(to)] * fraction;
        }
        frame.toFrequencyDomain();
        const int frameIndex = mpc::clamp(static_cast<int>(std::lround(get(wtFrameParam_))),
                                          0, std::max(0, wavetable->numFrames() - 1));
        wavetable->loadWaveFrame(&frame, frameIndex);
        wavetable->bumpVersion();
        drawnWavetableFrames_[{target, frameIndex}].assign(
            frame.time_domain, frame.time_domain + vital::WaveFrame::kWaveformSize);
        refreshRequested_.store(true, std::memory_order_relaxed);
        refreshRemaining_ = 3.0;
        // Delay the first graph frame slightly so a host state restore (which
        // compares parameter values immediately) is not overwritten before the
        // UI has had a chance to draw a complete waveform history.
    }

    bool loadWavetableFile(const std::string& path)
    {
        if (!synth_ || wtOscParam_ < 0)
            return false;
        const int target = mpc::clamp(static_cast<int>(std::lround(get(wtOscParam_))), 0, kNumOscillators - 1);
        WavetableCreator* creator = synth_->getWavetableCreator(target);
        if (creator == nullptr)
            return false;
        const File file(path.c_str());
        if (!file.existsAsFile())
            return false;
        for (auto it = drawnWavetableFrames_.begin(); it != drawnWavetableFrames_.end();)
            it = it->first.first == target ? drawnWavetableFrames_.erase(it) : std::next(it);
        const std::string extension = lowerExtension(file);
        if (extension == ".aurixontable" || extension == ".json")
        {
            try
            {
                const json parsed = json::parse(file.loadFileAsString().toStdString());
                creator->jsonToState(parsed);
                creator->render();
                creator->setFileLoaded(path);
                creator->setName(file.getFileNameWithoutExtension().toStdString());
                return true;
            }
            catch (...) { return false; }
        }

        juce::WavAudioFormat wav;
        std::unique_ptr<juce::FileInputStream> stream(file.createInputStream());
        if (stream == nullptr)
            return false;
        std::unique_ptr<juce::AudioFormatReader> reader(wav.createReaderFor(stream.release(), true));
        if (reader == nullptr || reader->lengthInSamples <= 0)
            return false;
        const int samples = static_cast<int>(std::min<juce::int64>(reader->lengthInSamples, 44100 * 30));
        juce::AudioBuffer<float> buffer(1, samples);
        reader->read(&buffer, 0, samples, 0, true, true);
        creator->initFromAudioFile(buffer.getReadPointer(0), samples,
                                   static_cast<int>(reader->sampleRate),
                                   WavetableCreator::kWavetableSplice, FileSource::kWaveBlend);
        creator->setFileLoaded(path);
        creator->setName(file.getFileNameWithoutExtension().toStdString());
        return true;
    }

    void syncLfoPointsFromCurrent()
    {
        if (!synth_ || lfoEditorLfoParam_ < 0 || lfoPointParams_.empty() || updatingEditor_)
            return;
        const int target = mpc::clamp(static_cast<int>(std::lround(get(lfoEditorLfoParam_))), 0, kNumLfos - 1);
        LineGenerator* lfo = synth_->getLfoSource(target);
        if (lfo == nullptr)
            return;
        const bool wasUpdating = updatingEditor_;
        updatingEditor_ = true;
        for (int point = 0; point < 16; ++point)
        {
            const float value = lfo->valueAtPhase(static_cast<float>(point) / 16.0f);
            set(lfoPointParams_[static_cast<size_t>(point)], mpc::clamp(value, 0.0f, 1.0f));
        }
        updatingEditor_ = wasUpdating;
    }

    void applyLfoShape(bool fromShape)
    {
        if (!synth_ || lfoEditorLfoParam_ < 0 || updatingEditor_)
            return;
        const int target = mpc::clamp(static_cast<int>(std::lround(get(lfoEditorLfoParam_))), 0, kNumLfos - 1);
        LineGenerator* lfo = synth_->getLfoSource(target);
        if (lfo == nullptr)
            return;

        if (fromShape)
        {
            const int shape = mpc::clamp(static_cast<int>(std::lround(get(lfoShapeParam_))), 0, 5);
            switch (shape)
            {
                case 0: lfo->initSin(); break;
                case 1: lfo->initTriangle(); break;
                case 2: lfo->initSquare(); break;
                case 3: lfo->initSawUp(); break;
                case 4: lfo->initSawDown(); break;
                default: break;
            }
            if (shape != 5)
            {
                lfo->render();
                lfo->updateShapeName();
                syncLfoPointsFromCurrent();
                refreshRequested_.store(true, std::memory_order_relaxed);
                refreshRemaining_ = 3.0;
                return;
            }
        }

        lfo->setNumPoints(16);
        lfo->setSmooth(false);
        for (int point = 0; point < 16; ++point)
        {
            lfo->setPoint(point, {static_cast<float>(point) / 16.0f,
                                  mpc::clamp(get(lfoPointParams_[static_cast<size_t>(point)]), 0.0f, 1.0f)});
            lfo->setPower(point, 0.0f);
        }
        lfo->render();
        lfo->updateShapeName();
        refreshRequested_.store(true, std::memory_order_relaxed);
        refreshRemaining_ = 3.0;
    }

    bool loadLfoFile(const std::string& path)
    {
        if (!synth_ || lfoEditorLfoParam_ < 0)
            return false;
        const int target = mpc::clamp(static_cast<int>(std::lround(get(lfoEditorLfoParam_))), 0, kNumLfos - 1);
        LineGenerator* lfo = synth_->getLfoSource(target);
        const File file(path.c_str());
        if (lfo == nullptr || !file.existsAsFile())
            return false;
        try
        {
            const json parsed = json::parse(file.loadFileAsString().toStdString());
            lfo->jsonToState(parsed);
            lfo->render();
            lfo->updateShapeName();
            lfo->setLastBrowsedFile(path);
            syncLfoPointsFromCurrent();
            refreshRequested_.store(true, std::memory_order_relaxed);
            refreshRemaining_ = 3.0;
            return true;
        }
        catch (...) { return false; }
    }

    bool loadSampleFile(const std::string& path)
    {
        if (!synth_ || sampleTargetParam_ < 0)
            return false;
        const int target = mpc::clamp(static_cast<int>(std::lround(get(sampleTargetParam_))), 0, 2);
        vital::Sample* sample = synth_->getSample(target);
        const File file(path.c_str());
        if (sample == nullptr || !file.existsAsFile())
            return false;
        juce::WavAudioFormat wav;
        std::unique_ptr<juce::FileInputStream> stream(file.createInputStream());
        if (stream == nullptr)
            return false;
        std::unique_ptr<juce::AudioFormatReader> reader(wav.createReaderFor(stream.release(), true));
        if (reader == nullptr || reader->lengthInSamples <= 0)
            return false;
        const int samples = static_cast<int>(std::min<juce::int64>(reader->lengthInSamples, 44100 * 30));
        juce::AudioBuffer<float> buffer(static_cast<int>(reader->numChannels), samples);
        reader->read(&buffer, 0, samples, 0, true, true);
        if (reader->numChannels > 1)
            sample->loadSample(buffer.getReadPointer(0), buffer.getReadPointer(1), samples,
                               static_cast<int>(reader->sampleRate));
        else
            sample->loadSample(buffer.getReadPointer(0), samples, static_cast<int>(reader->sampleRate));
        sample->setName(file.getFileNameWithoutExtension().toStdString());
        sample->setLastBrowsedFile(path);
        refreshRequested_.store(true, std::memory_order_relaxed);
        return true;
    }

    bool loadSoundFontFile(const std::string& path)
    {
        if (!synth_)
            return false;
        const File file(path.c_str());
        if (!file.existsAsFile())
            return false;
        juce::String error;
        std::shared_ptr<const vital::SoundFontBank> bank = vital::SoundFontBank::load(file, error);
        if (!bank)
            return false;
        synth_->setSoundFont(bank);
        refreshRequested_.store(true, std::memory_order_relaxed);
        return true;
    }

    void loadTuningFile(const std::string& path)
    {
        if (!synth_)
            return;
        const File file(path.c_str());
        if (file.existsAsFile())
            synth_->loadTuningFile(file);
    }

    void handlePresetAction(int action)
    {
        if (!synth_ || action <= 0)
            return;
        const int baseCount = static_cast<int>(std::size(kFactoryPresets));
        int selected = mpc::clamp(static_cast<int>(std::lround(get(factoryPresetParam_))),
                                  0, std::max(0, static_cast<int>(factoryNames_.size()) - 1));
        std::string currentPath;
        {
            std::lock_guard<std::mutex> lock(factoryMutex_);
            if (selected >= 0 && static_cast<size_t>(selected) < factoryPaths_.size())
                currentPath = factoryPaths_[static_cast<size_t>(selected)];
        }
        File directory = userPresetDirectory();
        directory.createDirectory();

        if (action == 1 || action == 2)
        {
            File target;
            if (action == 1 && selected >= baseCount && !currentPath.empty())
            {
                target = File(currentPath.c_str());
            }
            else
            {
                std::string base = "Preset";
                if (selected >= 0 && static_cast<size_t>(selected) < factoryNames_.size())
                    base = factoryNames_[static_cast<size_t>(selected)];
                if (base.compare(0, 6, "User: ") == 0)
                    base = base.substr(6);
                base = sanitizePresetName(base);
                target = directory.getChildFile(base + ".aurixon");
                if (action == 2 || target.existsAsFile())
                {
                    int suffix = 2;
                    while (directory.getChildFile(base + " " + std::to_string(suffix) + ".aurixon").existsAsFile())
                        ++suffix;
                    target = directory.getChildFile(base + " " + std::to_string(suffix) + ".aurixon");
                }
            }
            try
            {
                if (synth_->saveToFile(target))
                {
                    mpc::log("AURIXON: saved preset file %s", target.getFullPathName().toStdString().c_str());
                    rescanPresetFiles(true);
                }
            }
            catch (...) { }
        }
        else if (action == 3)
        {
            if (selected >= baseCount && !currentPath.empty())
            {
                File current(currentPath.c_str());
                if (current.existsAsFile())
                    current.deleteFile();
                const bool wasSyncing = syncing_.exchange(true, std::memory_order_acq_rel);
                rescanPresetFiles(true);
                syncing_.store(wasSyncing, std::memory_order_release);
                if (selected >= static_cast<int>(factoryNames_.size()))
                    selectPresetFile(0, true);
            }
        }
        else if (action == 4)
        {
            rescanPresetFiles(true);
        }
        refreshRequested_.store(true, std::memory_order_relaxed);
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

    float controlValue(const char* name, float fallback) const
    {
        auto it = controlIndex_.find(name);
        return it == controlIndex_.end() ? fallback : get(it->second);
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

        if (wtPlotParameter_ >= 0 && wtOscParam_ >= 0)
        {
            const int target = mpc::clamp(static_cast<int>(std::lround(get(wtOscParam_))), 0, kNumOscillators - 1);
            vital::Wavetable* wavetable = synth_->getWavetable(target);
            const vital::Wavetable::WavetableData* data =
                wavetable == nullptr ? nullptr : wavetable->getAllData();
            if (data != nullptr)
            {
                const int frames = std::max(1, wavetable->numFrames());
                const int frame = mpc::clamp(static_cast<int>(std::lround(get(wtFrameParam_))), 0, frames - 1);
                updateGraphParameter(wtPlotParameter_, graphValue(sampleWavetable(data, frame, phase)));
                for (size_t slice = 0; slice < wtSliceParameters_.size(); ++slice)
                {
                    const int sliceFrame = static_cast<int>(
                        std::lround(static_cast<float>(slice) * (frames - 1) / 4.0f));
                    updateGraphParameter(wtSliceParameters_[slice],
                                         graphValue(sampleWavetable(data, sliceFrame, phase)));
                }
            }
        }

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
        synchronizeOscCountFromSynth();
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

    void endAftertouch()
    {
        for (int i = 0; i < 3; ++i) {
            const int ci = atSnapControl_[static_cast<size_t>(i)];
            if (ci >= 0 && ci < static_cast<int>(controlPointers_.size()) && controlPointers_[static_cast<size_t>(ci)])
                controlPointers_[static_cast<size_t>(ci)]->set(atSnapBase_[static_cast<size_t>(i)]);
            atSnapControl_[static_cast<size_t>(i)] = -1;
            atSnapDest_[static_cast<size_t>(i)] = -1;
            atSnapGet_[static_cast<size_t>(i)] = -1;
        }
        atActive_ = false;
    }

    void applyAftertouch()
    {
        if (!synth_ || atOnParam_ < 0)
            return;
        const bool enabled = std::lround(get(atOnParam_)) != 0;
        const float at = enabled ? mpc::clamp(synth_->aftertouch(), 0.0f, 1.0f) : 0.0f;
        bool changed = false;
        if (atActive_) {
            for (int i = 0; i < 3; ++i) {
                if (static_cast<int>(std::lround(get(atDestParams_[static_cast<size_t>(i)]))) != atSnapDest_[static_cast<size_t>(i)] ||
                    std::abs(get(atAmountParams_[static_cast<size_t>(i)]) - atSnapAmount_[static_cast<size_t>(i)]) > 0.001f)
                    changed = true;
            }
        }
        if (changed)
            endAftertouch();
        if (at <= 0.0005f) {
            if (atActive_)
                endAftertouch();
            return;
        }
        static const char* kAtNames[6] = {"filter_1_cutoff", "filter_1_resonance", "filter_1_drive",
                                          "osc_1_level", "osc_1_wave_frame", "osc_1_tune"};
        if (!atActive_) {
            for (int i = 0; i < 3; ++i) {
                atSnapDest_[static_cast<size_t>(i)] = static_cast<int>(std::lround(get(atDestParams_[static_cast<size_t>(i)])));
                atSnapAmount_[static_cast<size_t>(i)] = get(atAmountParams_[static_cast<size_t>(i)]);
                atSnapControl_[static_cast<size_t>(i)] = -1;
                atSnapGet_[static_cast<size_t>(i)] = -1;
                atSnapBase_[static_cast<size_t>(i)] = 0.0f;
                atSnapRange_[static_cast<size_t>(i)] = 0.0f;
                const int dest = atSnapDest_[static_cast<size_t>(i)];
                if (dest <= 0 || dest > 6)
                    continue;
                auto found = controlIndex_.find(kAtNames[dest - 1]);
                if (found == controlIndex_.end() || found->second < 0 || found->second >= static_cast<int>(controlPointers_.size()))
                    continue;
                const int ci = found->second;
                auto* control = controlPointers_[static_cast<size_t>(ci)];
                if (control == nullptr)
                    continue;
                atSnapControl_[static_cast<size_t>(i)] = ci;
                atSnapGet_[static_cast<size_t>(i)] = ci;
                atSnapBase_[static_cast<size_t>(i)] = control->value();
                const mpc::Param& p = param(ci);
                atSnapRange_[static_cast<size_t>(i)] = p.max - p.min;
                atSnapMin_[static_cast<size_t>(i)] = p.min;
                atSnapMax_[static_cast<size_t>(i)] = p.max;
            }
            atActive_ = true;
        }
        for (int i = 0; i < 3; ++i) {
            const int ci = atSnapControl_[static_cast<size_t>(i)];
            if (ci < 0)
                continue;
            const float amount = atSnapAmount_[static_cast<size_t>(i)] / 100.0f;
            const float target = mpc::clamp(atSnapBase_[static_cast<size_t>(i)] + atSnapRange_[static_cast<size_t>(i)] * amount * at,
                                            atSnapMin_[static_cast<size_t>(i)], atSnapMax_[static_cast<size_t>(i)]);
            controlPointers_[static_cast<size_t>(ci)]->set(target);
        }
    }

    static int64_t steadyNowMs()
    {
        return std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
    }

    // Ask the audio thread to drop the current engine and silence output, then
    // reclaim it BEFORE the new candidate is allocated.  Peak memory during a
    // preset switch is therefore one engine instead of old + new (~2x).
    // If no audio callback is running (host_sim tests / stopped transport), the
    // old engine is left alone and the normal swap path still applies.
    void releaseSynthForReload()
    {
        const int64_t now = steadyNowMs();
        const int64_t last = lastProcessMs_.load(std::memory_order_relaxed);
        if (last == 0 || now - last > 500) {
            drainRetired();
            return;
        }
        synthReleased_.store(false, std::memory_order_release);
        releaseRequested_.store(true, std::memory_order_release);
        for (int i = 0; i < 500 && !synthReleased_.load(std::memory_order_acquire); ++i)
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
        if (!synthReleased_.load(std::memory_order_acquire))
            releaseRequested_.store(false, std::memory_order_release);
        drainRetired();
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
        bool restoredFromState = false;
        {
            std::vector<float> snap;
            {
                std::lock_guard<std::mutex> lock(restoreSnapshotMutex_);
                snap.swap(pendingRestoreSnapshot_);
            }
            if (static_cast<int>(snap.size()) == numParams())
            {
                restoredFromState = true;
                const bool wasSyncing = syncing_.exchange(true, std::memory_order_acq_rel);
                for (int i = 0; i < numParams(); ++i)
                    set(i, snap[static_cast<size_t>(i)]);
                syncing_.store(wasSyncing, std::memory_order_release);
            }
        }
        synth_->getEngine()->allSoundsOff();
        synth_->setMpcMpe(mpe(), mpePerformance(), currentPitchBendRange());
        synth_->getEngine()->updateAllModulationSwitches();
        engineTime_ = 0.0;
        graphTime_ = 0.0;
        nextGraphUpdate_ = 0.0;
        idleSeconds_ = 0.0;
        engineIdle_ = false;
        activeNotes_.reset();
        refreshRequested_.store(false, std::memory_order_relaxed);
        // Factory preset loads keep the visualisation path alive so the idle
        // bypass does not stop graph writes before Plotter controls get a
        // frame. Host state restores (effSetChunk) keep restored values intact;
        // their plots refresh on the next UI interaction (parameter change).
        refreshRemaining_ = restoredFromState ? 0.0 : 3.0;
        nextGraphUpdate_ = graphTime_;
        uiTouched_.store(!restoredFromState, std::memory_order_relaxed);
        atActive_ = false;
        atSnapControl_.fill(-1);
        atSnapDest_.fill(-1);
        atSnapGet_.fill(-1);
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
        // All retirement slots are occupied (pathological burst of swaps).
        // Never leak an engine permanently: fall back to deleting it here.
        // This is rare; a short audio glitch is preferable to unbounded growth.
        delete synth;
    }

    void drainRetired()
    {
        bool freed = false;
        {
            std::lock_guard<std::mutex> lock(retiredMutex_);
            for (auto& slot : retiredSynths_)
            {
                if (MpcHeadlessSynth* synth = slot.exchange(nullptr, std::memory_order_acq_rel))
                {
                    delete synth;
                    freed = true;
                }
            }
        }
        // glibc keeps freed heap pages in its arenas.  Return them to the MPC
        // after a preset switch so memory usage drops instead of staying at the
        // peak and triggering "resource" warnings on the next load.
#if defined(__GLIBC__)
        if (freed)
            malloc_trim(0);
#endif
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
        releaseSynthForReload();
        std::string presetPath;
        {
            std::lock_guard<std::mutex> lock(factoryMutex_);
            if (preset < 0 || preset >= static_cast<int>(factoryPaths_.size()))
                return nullptr;
            presetPath = factoryPaths_[static_cast<size_t>(preset)];
        }
        try
        {
            auto candidate = std::make_unique<MpcHeadlessSynth>();
            std::string error;
            if (!candidate->loadFactoryInit(presetPath, error))
            {
                traceLog("factory load failed preset=%d path=%s error=%s", preset,
                         presetPath.c_str(), error.c_str());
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
                    {
                        const auto now_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                            std::chrono::steady_clock::now().time_since_epoch()).count();
                        if (now_ms - lastStateLoadMs_.load(std::memory_order_acquire) < 700)
                            continue;
                    }
                    std::unique_ptr<MpcHeadlessSynth> candidate = loadFactoryCandidate(preset, serial);
                    traceLog("loader candidate preset=%d ok=%d serial_now=%llu", preset, candidate ? 1 : 0,
                             static_cast<unsigned long long>(requestedSerial_.load(std::memory_order_acquire)));
                    const auto loaded_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                        std::chrono::steady_clock::now().time_since_epoch()).count();
                    if (loaded_ms - lastStateLoadMs_.load(std::memory_order_acquire) < 1500)
                        candidate.reset();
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
        else if (status == 0xB0 && event.data[1] == 64)
            sustainDown_ = event.data[2] >= 64;
        else if (status == 0xB0 && (event.data[1] == 120 || event.data[1] == 123))
        {
            activeNotes_.reset();
            sustainDown_ = false;
        }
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

    static void copySilence(mpc::ProcessContext& context)
    {
        for (int channel = 0; channel < context.numOutputs; ++channel)
        {
            if (context.outputs[channel] != nullptr)
                std::fill_n(context.outputs[channel], context.numFrames, 0.0f);
        }
    }

    std::unique_ptr<MpcHeadlessSynth> synth_;
    std::atomic<MpcHeadlessSynth*> incomingSynth_ {nullptr};
    std::array<std::atomic<MpcHeadlessSynth*>, 16> retiredSynths_;
    std::mutex retiredMutex_;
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
    int wtPlotParameter_ = -1;
    std::vector<int> wtSliceParameters_;
    int voicePanelParam_ = -1;
    int effectsPanelParam_ = -1;
    int advancePanelParam_ = -1;
    int wtOscParam_ = -1;
    int wtShapeParam_ = -1;
    int wtFrameParam_ = -1;
    int wtFileParam_ = -1;
    int oscCountParam_ = -1;
    int oscAddParam_ = -1;
    int oscDeleteParam_ = -1;
    std::vector<int> wtPointParams_;
    int lfoEditorLfoParam_ = -1;
    int lfoShapeParam_ = -1;
    int lfoFileParam_ = -1;
    std::vector<int> lfoPointParams_;
    int sampleTargetParam_ = -1;
    int sampleFileParam_ = -1;
    int sfFileParam_ = -1;
    int tuningFileParam_ = -1;
    int presetActionParam_ = -1;
    int cardPageParam_ = -1;
    int cardPickParam_ = -1;
    int cardPrevParam_ = -1;
    int cardNextParam_ = -1;
    std::vector<int> cardLabelParams_;
    int cardPage_ = 0;
    int atOnParam_ = -1;
    std::array<int, 3> atDestParams_ {-1, -1, -1};
    std::array<int, 3> atAmountParams_ {-1, -1, -1};
    bool atActive_ = false;
    std::array<int, 3> atSnapControl_ {-1, -1, -1};
    std::array<int, 3> atSnapGet_ {-1, -1, -1};
    std::array<int, 3> atSnapDest_ {-1, -1, -1};
    std::array<float, 3> atSnapAmount_ {0.0f, 0.0f, 0.0f};
    std::array<float, 3> atSnapBase_ {0.0f, 0.0f, 0.0f};
    std::array<float, 3> atSnapRange_ {0.0f, 0.0f, 0.0f};
    std::array<float, 3> atSnapMin_ {0.0f, 0.0f, 0.0f};
    std::array<float, 3> atSnapMax_ {0.0f, 0.0f, 0.0f};
    std::vector<std::string> wtFileLabels_;
    std::vector<std::string> wtFilePaths_;
    std::vector<std::string> lfoFileLabels_;
    std::vector<std::string> lfoFilePaths_;
    std::vector<std::string> sampleFileLabels_;
    std::vector<std::string> sampleFilePaths_;
    std::vector<std::string> sfFileLabels_;
    std::vector<std::string> sfFilePaths_;
    std::vector<std::string> tuningFileLabels_;
    std::vector<std::string> tuningFilePaths_;
    bool updatingEditor_ = false;
    std::map<std::pair<int, int>, std::vector<float>> drawnWavetableFrames_;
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
    std::vector<float> pendingRestoreSnapshot_;
    std::mutex restoreSnapshotMutex_;
    std::vector<std::string> factoryPaths_;
    std::vector<std::string> factoryNames_;
    mutable std::mutex factoryMutex_;

    std::atomic<bool> syncing_ {false};
    std::atomic<bool> factoryRawPending_ {false};
    std::atomic<int> factoryRawIndex_ {-1};
    std::atomic<uint64_t> parameterEpoch_ {0};
    std::atomic<bool> refreshRequested_ {false};
    std::atomic<bool> uiTouched_ {false};
    std::atomic<bool> releaseRequested_ {false};
    std::atomic<bool> synthReleased_ {false};
    std::atomic<int64_t> lastProcessMs_ {0};
    std::atomic<int> pendingPresetAction_ {0};
    std::atomic<int64_t> pendingPresetDueMs_ {0};
    std::atomic<int64_t> lastStateLoadMs_ {0};
    std::atomic<int> pendingOscAction_ {0};
    std::atomic<int64_t> pendingOscDueMs_ {0};
    std::bitset<2048> activeNotes_;
    bool sustainDown_ = false;
    double idleSeconds_ = 0.0;
    bool engineIdle_ = false;
    double refreshRemaining_ = 0.0;
    int factoryPresetParam_ = -1;
    int pitchBendRangeParameter_ = -1;
    std::atomic<double> sampleRate_ {44100.0};
    double engineTime_ = 0.0;
    double graphTime_ = 0.0;
    double nextGraphUpdate_ = 0.0;
};

MPC_PLUGIN_ENTRY(AurixonPlugin)
