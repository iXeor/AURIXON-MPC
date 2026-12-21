#!/usr/bin/env python3
"""Generate the AURIXON MPC touch interface.

The layout follows the original AURIXON screens: a macro rail on the left, an
oscillator card in the centre and envelope/LFO modules on the right for the
VOICE page; module pages keep the waveform/response at the top and their
controls below. Local tabs (never more than a page's worth of controls)
expose the advanced parameters that the original desktop UI reaches through
expandable cards and pop-up editors.

Every binding is resolved from the parameter *ids* in parameters.json. Nothing
here hand-counts host parameter indices.
"""

import argparse
import html
import json
import math
import os
import shutil
import subprocess


ROOT = os.path.dirname(os.path.abspath(__file__))
ACCENT = "#63e6df"
LIME = "#63e6df"
TEAL = "#63e6df"
TEXT = "#eef6f8"
MUTED = "#9bb0ba"
DIM = "#6f8690"
PANEL = "#0f1a21dc"
PANEL_DARK = "#0b1319e3"
EDGE = "#273b45"
BG = "#080d12"
FONT = "Roboto, Arial, sans-serif"

SCREEN_W, SCREEN_H = 1280, 628
COL_X = [24, 272, 520, 768]
ROW_Y = [98, 222, 346, 470]
SLOT_W, SLOT_H = 232, 116

FUNCTION_KEYS = ["VOICE", "EFFECTS", "MATRIX", "ADVANCE", "LEGACY", "MPE"]
FACTORY_PRESETS = [
    "Init", "Faded Chord", "Faded Lead", "Soul Lead Pluck", "Soul Lead",
    "Levels Lead", "Better Off Alone", "Animal Fire Lead", "Animal Pluck",
    "Animal", "Alone Bass", "Saw", "Sine", "Square", "Triangle",
]

DISTORTION_TYPES = [
    "None", "Sync", "Formant", "Quantize", "Bend", "Squeeze", "Pulse",
    "FM Osc A/B", "FM Osc A/B", "FM Sample", "RM Osc A/B", "RM Osc A/B", "RM Sample",
]
SPECTRAL_MORPHS = [
    "None", "Vocode", "Formant", "Harmonic", "Inharmonic", "Smear", "Random",
    "Low Pass", "High Pass", "Disperse", "Shepard", "Time Skew",
]
STACK_STYLES = [
    "Unison", "Drop 12", "Drop 24", "Octave", "2x Octave", "Power", "2x Power",
    "Major", "Minor", "Harmonics", "Odd Harm",
]

with open(os.path.join(ROOT, "parameters.json"), "r", encoding="utf-8") as file:
    PARAM_DATA = json.load(file)
PARAMS = PARAM_DATA["parameters"]
PARAM_BY_ID = {parameter["id"]: parameter for parameter in PARAMS}


class Pairs:
    """An object whose keys are emitted in order, including duplicate keys."""

    def __init__(self, *items):
        self.items = list(items)


def param_index(param_id):
    try:
        return PARAM_BY_ID[param_id]["index"]
    except KeyError as error:
        raise SystemExit("parameters.json has no id %s (refresh it from a native build)" % param_id) from error


CHOICE_OVERRIDES = {
    "factory_preset": FACTORY_PRESETS,
}
for _n in range(1, 6):
    CHOICE_OVERRIDES["osc_%d_distortion_type" % _n] = DISTORTION_TYPES
    CHOICE_OVERRIDES["osc_%d_spectral_morph_type" % _n] = SPECTRAL_MORPHS
    CHOICE_OVERRIDES["osc_%d_stack_style" % _n] = STACK_STYLES
BOOL_IDS = {"effect_chain_bypass"}


def choice_list(param_id):
    if param_id in CHOICE_OVERRIDES:
        return CHOICE_OVERRIDES[param_id]
    if param_id in BOOL_IDS:
        return ["Off", "On"]
    parameter = PARAM_BY_ID[param_id]
    if parameter["kind"] == "bool":
        return ["Off", "On"]
    if parameter["kind"] == "choice":
        return list(parameter.get("choices") or [])
    return None


def slot_component_for(param_id, label, family):
    """Pick a widget template and its kind."""
    parameter = PARAM_BY_ID[param_id]
    choices = choice_list(param_id)
    if param_id in BOOL_IDS or parameter["kind"] == "bool":
        return family + "_switch", "switch", choices
    if choices is not None:
        return family + "_menu", "choice", choices
    if family == "grid" and parameter.get("min") is not None and parameter.get("max") is not None and \
            float(parameter["min"]) < 0.0 < float(parameter["max"]):
        return "grid_knob_bipolar", "knob", choices
    return family + "_knob", "knob", choices


# ---------------------------------------------------------------------------
# Page specifications
# ---------------------------------------------------------------------------


def page(name, title, views, graphs=None, fn=None, qlink_map=None):
    if isinstance(views, dict):
        views = [views]
    result_views = []
    for view in views:
        cols = list(view["cols"])
        while len(cols) < 4:
            cols.append([])
        result_views.append({
            "name": view.get("name", name),
            "cols": cols,
            "row_start": view.get("row_start", [0, 0, 0, 0]),
        })
    return {
        "name": name, "title": title, "fn": fn, "views": result_views,
        "graphs": graphs or [], "qlink_map": qlink_map, "layout": "grid",
    }


def osc_page(number):
    p = "osc_%d_" % number
    main = {
        "name": "MAIN",
        "row_start": [1, 1, 1, 1],
        "cols": [
            [(p + "on", "Power"), (p + "level", "Level"), (p + "pan", "Pan")],
            [(p + "tune", "Tune"), (p + "transpose", "Transpose"),
             (p + "wave_frame", "Wave Frame")],
            [(p + "unison_voices", "Unison Voices"), (p + "unison_detune", "Unison Detune"),
             (p + "distortion_type", "Distortion Type")],
            [(p + "distortion_amount", "Distort Amount"),
             (p + "spectral_morph_type", "Morph Type"),
             (p + "spectral_morph_amount", "Morph Amount")],
        ],
    }
    pitch = {
        "name": "PITCH",
        "row_start": [1, 1, 1, 1],
        "cols": [
            [(p + "transpose_quantize", "Transp Quant"), (p + "phase", "Phase"),
             (p + "random_phase", "Random Phase")],
            [(p + "destination", "Destination"), (p + "mod_source", "FM/RM Source"),
             (p + "mod_soundfont", "FM/RM SoundFont")],
            [(p + "random_amplitude_pattern", "Rand Amp Pattern"),
             (p + "midi_track", "MIDI Track"), (p + "smooth_interpolation", "Smooth Interp")],
            [(p + "view_2d", "View 2D"), (p + "unison_blend", "Unison Blend"),
             (p + "stack_style", "Stack Style")],
        ],
    }
    shape = {
        "name": "SHAPE",
        "row_start": [1, 1, 1, 1],
        "cols": [
            [(p + "detune_power", "Detune Power"), (p + "detune_range", "Detune Range"),
             (p + "stack_style", "Stack Style")],
            [(p + "spectral_unison", "Spectral Unison"), (p + "frame_spread", "Frame Spread"),
             (p + "unison_blend", "Unison Blend")],
            [(p + "stereo_spread", "Stereo Spread"), (p + "distortion_phase", "Distort Phase"),
             (p + "phase", "Phase")],
            [(p + "distortion_spread", "Distort Spread"), (p + "spectral_morph_spread", "Morph Spread"),
             (p + "transpose_quantize", "Transp Quant")],
        ],
    }
    return page("OSC %d" % number, "OSC %d / WAVETABLE" % number, [main, pitch, shape],
                graphs=[{"kind": "plot", "x": 24, "y": 98, "w": 1000, "h": 116,
                         "param": "ui_osc_wave_%d" % number,
                         "title": "LIVE WAVETABLE / FRAME %s" % number}])


def filter_route_ids(number):
    if number == 1:
        return ["filter_1_filter_input", "filter_1_filter_input_3", "filter_1_filter_input_4"]
    if number == 2:
        return ["filter_2_filter_input", "filter_2_filter_input_3", "filter_2_filter_input_4"]
    if number == 3:
        return ["filter_3_filter_input_1", "filter_3_filter_input_2", "filter_3_filter_input_4"]
    return ["filter_4_filter_input_1", "filter_4_filter_input_2", "filter_4_filter_input_3"]


def filter_page(number, fx=False):
    p = "filter_fx_" if fx else "filter_%d_" % number
    main = {
        "name": "MAIN",
        "row_start": [1, 0, 0, 0],
        "cols": [
            [(p + "on", "Power"), (p + "cutoff", "Cutoff"), (p + "resonance", "Resonance")],
            [(p + "drive", "Drive"), (p + "mix", "Mix"), (p + "keytrack", "Key Track"),
             (p + "model", "Model")],
            [(p + "style", "Style 0-9"), (p + "blend", "Blend"),
             (p + "blend_transpose", "Comb Offset"), (p + "formant_x", "Formant X")],
            [(p + "formant_y", "Formant Y"), (p + "formant_transpose", "Formant Trsp"),
             (p + "formant_resonance", "Formant Res"), (p + "formant_spread", "Formant Sprd")],
        ],
    }
    if fx:
        return page("FXFLT", "FX FILTER / RESPONSE", [main],
                    graphs=[{"kind": "plot", "x": 24, "y": 98, "w": 232, "h": 116,
                             "param": "ui_filter_fx_plot", "title": "RESPONSE"}])
    routes = filter_route_ids(number)
    route_view = {
        "name": "ROUTE",
        "row_start": [1, 0, 0, 0],
        "cols": [
            [(p + "on", "Power"), (p + "cutoff", "Cutoff"), (p + "resonance", "Resonance")],
            [(routes[0], "Filter Input"), (p + "drive", "Drive"), (p + "mix", "Mix"),
             (p + "keytrack", "Key Track")],
            [(routes[1], "Input 3"), (p + "model", "Model"), (p + "style", "Style 0-9"),
             (p + "blend", "Blend")],
            [(routes[2], "Input 4"), (p + "blend_transpose", "Comb Offset"),
             (p + "formant_x", "Formant X"), (p + "formant_y", "Formant Y")],
        ],
    }
    return page("FLT %d" % number, "FILTER %d / RESPONSE" % number, [main, route_view],
                graphs=[{"kind": "plot", "x": 24, "y": 98, "w": 232, "h": 116,
                         "param": "ui_filter_plot_%d" % number, "title": "RESPONSE"}])


def envelope_page(first):
    a, b = first, first + 1

    def cols_for(which, view):
        prefix = "env_%d_" % which
        if view == "ADSR":
            return [
                [(prefix + "delay", "Delay"), (prefix + "attack", "Attack"), (prefix + "hold", "Hold")],
                [(prefix + "decay", "Decay"), (prefix + "sustain", "Sustain"), (prefix + "release", "Release")],
            ]
        return [
            [(prefix + "attack_power", "Attack Curve")],
            [(prefix + "decay_power", "Decay Curve")],
            [(prefix + "release_power", "Release Curve")],
        ]

    main = {"name": "ADSR", "row_start": [1, 1, 1, 1],
            "cols": cols_for(a, "ADSR") + cols_for(b, "ADSR")}
    curve = {
        "name": "CURVE", "row_start": [1, 1, 1, 1],
        "cols": [
            [("env_%d_attack_power" % a, "Attack Curve"),
             ("env_%d_decay_power" % a, "Decay Curve"),
             ("env_%d_release_power" % a, "Release Curve")],
            [("env_%d_attack_power" % b, "Attack Curve"),
             ("env_%d_decay_power" % b, "Decay Curve"),
             ("env_%d_release_power" % b, "Release Curve")],
            [("env_%d_attack" % a, "Attack"), ("env_%d_decay" % a, "Decay"),
             ("env_%d_release" % a, "Release")],
            [("env_%d_attack" % b, "Attack"), ("env_%d_decay" % b, "Decay"),
             ("env_%d_release" % b, "Release")],
        ],
    }
    return page("ENV %d-%d" % (a, b), "ENVELOPES %d & %d" % (a, b), [main, curve],
                graphs=[
                    {"kind": "envelope", "x": 24, "y": 98, "w": 480, "h": 116,
                     "handles": ["env_%d_%s" % (a, s) for s in ("attack", "decay", "sustain", "release")],
                     "title": "ENV %d / ADSR" % a},
                    {"kind": "envelope", "x": 520, "y": 98, "w": 480, "h": 116,
                     "handles": ["env_%d_%s" % (b, s) for s in ("attack", "decay", "sustain", "release")],
                     "title": "ENV %d / ADSR" % b},
                ])


def lfo_page(first):
    a, b = first, first + 1

    def cols_for(which, more):
        p = "lfo_%d_" % which
        if not more:
            return [
                [(p + "frequency", "Rate"), (p + "sync", "Sync"), (p + "tempo", "Tempo")],
                [(p + "fade_time", "Fade In"), (p + "phase", "Phase"), (p + "stereo", "Stereo")],
            ]
        return [
            [(p + "delay_time", "Delay"), (p + "sync_type", "Sync Type"),
             (p + "smooth_mode", "Smooth On")],
            [(p + "smooth_time", "Smooth Time"), (p + "keytrack_transpose", "Key Transp"),
             (p + "keytrack_tune", "Key Tune")],
        ]

    main = {"name": "MAIN", "row_start": [1, 1, 1, 1],
            "cols": cols_for(a, False) + cols_for(b, False)}
    more = {"name": "MORE", "row_start": [1, 1, 1, 1],
            "cols": cols_for(a, True) + cols_for(b, True)}
    return page("LFO %d-%d" % (a, b), "LFO %d & %d" % (a, b), [main, more],
                graphs=[
                    {"kind": "plot", "x": 24, "y": 98, "w": 480, "h": 116,
                     "param": "ui_lfo_plot_%d" % a, "title": "LFO %d / SHAPE" % a},
                    {"kind": "plot", "x": 520, "y": 98, "w": 480, "h": 116,
                     "param": "ui_lfo_plot_%d" % b, "title": "LFO %d / SHAPE" % b},
                ])


def random_views():
    views = []
    for first in (1, 3):
        cols = []
        for index in (first, first + 1):
            p = "random_%d_" % index
            cols.extend([
                [(p + "frequency", "Rate"), (p + "sync", "Sync"),
                 (p + "tempo", "Tempo"), (p + "style", "Style")],
                [(p + "stereo", "Stereo"), (p + "sync_type", "Sync Type"),
                 (p + "keytrack_transpose", "Key Transp"), (p + "keytrack_tune", "Key Tune")],
            ])
        views.append({
            "name": "RND %d-%d" % (first, first + 1),
            "row_start": [0, 0, 0, 0],
            "cols": cols,
        })
    return page("RND", "RANDOM LFO 1-4", views)


def arp_views():
    arp = {
        "name": "ARP",
        "row_start": [0, 0, 0, 0],
        "cols": [
            [("arp_1_on", "Arp On"), ("arp_1_note_0", "Note 1"),
             ("arp_1_note_4", "Note 5"), ("arp_1_note_8", "Note 9")],
            [("arp_1_shape", "Shape"), ("arp_1_note_1", "Note 2"),
             ("arp_1_note_5", "Note 6"), ("arp_1_note_9", "Note 10")],
            [("arp_1_octaves", "Octaves"), ("arp_1_note_2", "Note 3"),
             ("arp_1_note_6", "Note 7"), ("arp_1_note_10", "Note 11")],
            [("arp_1_tempo", "Rate Div"), ("arp_1_note_3", "Note 4"),
             ("arp_1_note_7", "Note 8"), ("arp_1_note_11", "Note 12")],
        ],
    }
    chord = {
        "name": "CHORD",
        "row_start": [0, 0, 0, 0],
        "cols": [
            [("chord_1_on", "Chord On"), ("chord_1_note_0", "Note 1"),
             ("chord_1_note_4", "Note 5"), ("chord_1_note_8", "Note 9")],
            [("scale_1_on", "Scale On"), ("chord_1_note_1", "Note 2"),
             ("chord_1_note_5", "Note 6"), ("chord_1_note_9", "Note 10")],
            [("scale_1_root", "Scale Root"), ("chord_1_note_2", "Note 3"),
             ("chord_1_note_6", "Note 7"), ("chord_1_note_10", "Note 11")],
            [("scale_1_type", "Scale Type"), ("chord_1_note_3", "Note 4"),
             ("chord_1_note_7", "Note 8"), ("chord_1_note_11", "Note 12")],
        ],
    }
    # Full ARP parameter set: gate, free rate, rate mode and key tracking are
    # on this second ARP tab so every arp_* host parameter is reachable.
    arp_ctrl = {
        "name": "ARP CTRL",
        "row_start": [0, 0, 0, 0],
        "cols": [
            [("arp_1_gate", "Gate"), ("arp_1_rate", "Rate"), ("arp_1_sync", "Rate Mode"),
             ("arp_1_keytrack_transpose", "Key Transpose")],
            [("arp_1_keytrack_tune", "Key Tune")],
        ],
    }
    return page("ARP", "ARPEGGIATOR & CHORD", [arp, chord, arp_ctrl])


def sampler_page(number):
    prefix = "sample_" if number == 1 else "sample_%d_" % number
    main = {
        "name": "SMP %d" % number,
        "row_start": [0, 0, 0, 0],
        "cols": [
            [(prefix + "on", "Power"), (prefix + "level", "Level"), (prefix + "pan", "Pan"),
             (prefix + "tune", "Tune")],
            [(prefix + "transpose", "Transpose"), (prefix + "transpose_quantize", "Transp Quant"),
             (prefix + "position", "Position"), (prefix + "formant", "Formants")],
            [(prefix + "auto_root", "Auto Root"), (prefix + "keytrack", "Keytrack"),
             (prefix + "random_phase", "Random Phase"), (prefix + "loop", "Loop")],
            [(prefix + "bounce", "Bounce"), (prefix + "destination", "Destination")],
        ],
    }
    views = [main]
    if number == 1:
        views.append({
            "name": "SOUNDFONT",
            "row_start": [0, 0, 0, 0],
            "cols": [
                [("soundfont_on", "SF On"), ("soundfont_program", "Program"),
                 ("soundfont_auto_level", "Auto Level"), ("sample_level", "Sample Level")],
                [("soundfont_transpose", "Transpose"), ("soundfont_tune", "Tune"),
                 ("soundfont_level", "Level"), ("sample_pan", "Sample Pan")],
                [("soundfont_pan", "Pan"), ("soundfont_trim", "Trim"),
                 ("soundfont_destination", "Destination"), ("sample_tune", "Sample Tune")],
                [("sample_transpose", "Sample Trsp"), ("sample_loop", "Sample Loop")],
            ],
        })
    return page("SMP %d" % number,
                "SAMPLER %d" % number if number != 1 else "SAMPLER 1 / SOUNDFONT", views)


def matrix_views():
    rows_lo = {
        "name": "ROWS 1-4", "row_start": [0, 0, 0, 0],
        "cols": [[], [], [], []],
    }
    for row in range(4):
        n = row + 1
        rows_lo["cols"][0].append(("ui_matrix_source_%d" % n, "Src %d" % n))
        rows_lo["cols"][1].append(("ui_matrix_destination_%d" % n, "Dest %d" % n))
        rows_lo["cols"][2].append(("modulation_%d_amount" % n, "Amt %d" % n))
        rows_lo["cols"][3].append(("modulation_%d_bypass" % n, "Byp %d" % n))
    rows_hi = {
        "name": "ROWS 5-8", "row_start": [0, 0, 0, 0],
        "cols": [[], [], [], []],
    }
    for row in range(4, 8):
        n = row + 1
        rows_hi["cols"][0].append(("ui_matrix_source_%d" % n, "Src %d" % n))
        rows_hi["cols"][1].append(("ui_matrix_destination_%d" % n, "Dest %d" % n))
        rows_hi["cols"][2].append(("modulation_%d_amount" % n, "Amt %d" % n))
        rows_hi["cols"][3].append(("modulation_%d_bypass" % n, "Byp %d" % n))
    shape_lo = {
        "name": "SHAPE 1-4", "row_start": [0, 0, 0, 0],
        "cols": [[], [], [], []],
    }
    shape_hi = {
        "name": "SHAPE 5-8", "row_start": [0, 0, 0, 0],
        "cols": [[], [], [], []],
    }
    for target, rows in ((shape_lo, range(4)), (shape_hi, range(4, 8))):
        for row in rows:
            n = row + 1
            target["cols"][0].append(("modulation_%d_amount" % n, "Amt %d" % n))
            target["cols"][1].append(("modulation_%d_power" % n, "Power %d" % n))
            target["cols"][2].append(("modulation_%d_bipolar" % n, "Bipolar %d" % n))
            target["cols"][3].append(("modulation_%d_stereo" % n, "Stereo %d" % n))
    return page("MATRIX", "MODULATION MATRIX", [rows_lo, rows_hi, shape_lo, shape_hi])


def effect_page(name, title, main_cols, extra_views=None, base_name="MAIN"):
    views = [{"name": base_name, "row_start": [0, 0, 0, 0], "cols": main_cols}]
    for view in extra_views or []:
        views.append(view)
    return page(name, title, views)


def build_pages():
    voice = {
        "layout": "voice",
        "fn": 0,
        "name": "VOICE",
        "title": "VOICE / PERFORMANCE",
        "qlink_map": [
            "macro_control_4", "macro_control_8", "osc_1_wave_frame", "env_1_release",
            "macro_control_3", "macro_control_7", "osc_1_tune", "env_1_sustain",
            "macro_control_2", "macro_control_6", "osc_1_pan", "env_1_decay",
            "macro_control_1", "macro_control_5", "osc_1_level", "env_1_attack",
        ],
    }
    pages = [voice]
    pages.extend(osc_page(n) for n in range(1, 6))
    pages.extend(filter_page(n) for n in range(1, 5))
    pages.extend(envelope_page(n) for n in (1, 3, 5))
    pages.extend(lfo_page(n) for n in (1, 3, 5, 7))
    pages.extend([
        random_views(),
        arp_views(),
        sampler_page(1), sampler_page(2), sampler_page(3),
        matrix_views(),
    ])
    pages.extend([
        effect_page("CHORUS", "CHORUS / MODULATED VOICES", [
            [("chorus_on", "Power"), ("chorus_dry_wet", "Mix"), ("chorus_feedback", "Feedback"),
             ("chorus_cutoff", "Filter Cutoff")],
            [("chorus_spread", "Filter Spread"), ("chorus_voices", "Voices"),
             ("chorus_frequency", "Rate"), ("chorus_sync", "Sync")],
            [("chorus_tempo", "Tempo"), ("chorus_mod_depth", "Mod Depth"),
             ("chorus_delay_1", "Delay 1"), ("chorus_delay_2", "Delay 2")],
        ]),
        effect_page("COMP", "COMPRESSOR / DYNAMICS", [
            [("compressor_on", "Power"), ("compressor_attack", "Attack"),
             ("compressor_release", "Release"), ("compressor_mix", "Mix")],
            [("compressor_low_upper_threshold", "Low Hi Thresh"),
             ("compressor_low_lower_threshold", "Low Lo Thresh"),
             ("compressor_low_upper_ratio", "Low Hi Ratio"),
             ("compressor_low_lower_ratio", "Low Lo Ratio")],
            [("compressor_band_upper_threshold", "Mid Hi Thresh"),
             ("compressor_band_lower_threshold", "Mid Lo Thresh"),
             ("compressor_band_upper_ratio", "Mid Hi Ratio"),
             ("compressor_band_lower_ratio", "Mid Lo Ratio")],
            [("compressor_high_upper_threshold", "High Hi Thresh"),
             ("compressor_high_lower_threshold", "High Lo Thresh"),
             ("compressor_high_upper_ratio", "High Hi Ratio"),
             ("compressor_high_lower_ratio", "High Lo Ratio")],
        ], extra_views=[{
            "name": "GAINS", "row_start": [0, 0, 0, 0],
            "cols": [
                [("compressor_enabled_bands", "Enabled Bands"),
                 ("compressor_low_gain", "Low Gain"),
                 ("compressor_band_gain", "Mid Gain"),
                 ("compressor_high_gain", "High Gain")],
                [("compressor_low_upper_threshold", "Low Hi Thresh"),
                 ("compressor_low_lower_threshold", "Low Lo Thresh"),
                 ("compressor_low_upper_ratio", "Low Hi Ratio"),
                 ("compressor_low_lower_ratio", "Low Lo Ratio")],
                [("compressor_band_upper_threshold", "Mid Hi Thresh"),
                 ("compressor_band_lower_threshold", "Mid Lo Thresh"),
                 ("compressor_band_upper_ratio", "Mid Hi Ratio"),
                 ("compressor_band_lower_ratio", "Mid Lo Ratio")],
                [("compressor_high_upper_threshold", "High Hi Thresh"),
                 ("compressor_high_lower_threshold", "High Lo Thresh"),
                 ("compressor_high_upper_ratio", "High Hi Ratio"),
                 ("compressor_high_lower_ratio", "High Lo Ratio")],
            ],
        }]),
        effect_page("DELAY", "DELAY / STEREO & PING-PONG", [
            [("delay_on", "Power"), ("delay_dry_wet", "Mix"), ("delay_feedback", "Feedback"),
             ("delay_style", "Style")],
            [("delay_sync", "Sync"), ("delay_tempo", "Tempo"), ("delay_frequency", "Rate"),
             ("delay_aux_sync", "Sync 2")],
            [("delay_aux_tempo", "Tempo 2"), ("delay_aux_frequency", "Rate 2"),
             ("delay_filter_cutoff", "Filter Cutoff"), ("delay_filter_spread", "Filter Spread")],
        ]),
        effect_page("EQ", "EQUALIZER / LOW - MID - HIGH", [
            [("eq_on", "Power"), ("eq_low_mode", "Low Mode"), ("eq_low_cutoff", "Low Cutoff"),
             ("eq_low_gain", "Low Gain")],
            [("eq_low_resonance", "Low Res"), ("eq_band_mode", "Mid Mode"),
             ("eq_band_cutoff", "Mid Cutoff"), ("eq_band_gain", "Mid Gain")],
            [("eq_band_resonance", "Mid Res"), ("eq_high_mode", "High Mode"),
             ("eq_high_cutoff", "High Cutoff"), ("eq_high_gain", "High Gain")],
            [("eq_high_resonance", "High Res")],
        ]),
        filter_page(1, fx=True),
        effect_page("DISTFLNG", "DISTORTION & FLANGER", [
            [("distortion_on", "Dist Power"), ("distortion_type", "Dist Type"),
             ("distortion_drive", "Dist Drive"), ("distortion_mix", "Dist Mix")],
            [("distortion_filter_order", "Filter Order"), ("distortion_filter_cutoff", "Filter Cutoff"),
             ("distortion_filter_resonance", "Filter Res"), ("distortion_filter_blend", "Filter Blend")],
        ], base_name="DISTORT", extra_views=[{
            "name": "FLANGER", "row_start": [0, 0, 0, 0],
            "cols": [
                [("flanger_on", "Power"), ("flanger_dry_wet", "Mix"),
                 ("flanger_feedback", "Feedback"), ("flanger_center", "Center")],
                [("flanger_frequency", "Rate"), ("flanger_sync", "Sync"),
                 ("flanger_tempo", "Tempo"), ("flanger_mod_depth", "Mod Depth")],
                [("flanger_phase_offset", "Phase Offset")],
            ],
        }]),
        effect_page("PHASER", "PHASER / MOVING NOTCHES", [
            [("phaser_on", "Power"), ("phaser_dry_wet", "Mix"), ("phaser_feedback", "Feedback"),
             ("phaser_center", "Center")],
            [("phaser_blend", "Blend"), ("phaser_frequency", "Rate"), ("phaser_sync", "Sync"),
             ("phaser_tempo", "Tempo")],
            [("phaser_mod_depth", "Mod Depth"), ("phaser_phase_offset", "Phase Offset")],
        ]),
        effect_page("REVERB", "REVERB / SPACE & TONE", [
            [("reverb_on", "Power"), ("reverb_dry_wet", "Mix"), ("reverb_decay_time", "Decay Time"),
             ("reverb_size", "Size")],
            [("reverb_delay", "Pre Delay"), ("reverb_pre_low_cutoff", "Pre Low Cut"),
             ("reverb_pre_high_cutoff", "Pre High Cut"), ("reverb_low_shelf_cutoff", "Low Cutoff")],
            [("reverb_low_shelf_gain", "Low Gain"), ("reverb_high_shelf_cutoff", "High Cutoff"),
             ("reverb_high_shelf_gain", "High Gain"), ("reverb_chorus_amount", "Chorus Amt")],
            [("reverb_chorus_frequency", "Chorus Rate")],
        ]),
    ])
    return pages


def assign_function_keys(pages):
    for p in pages:
        if p.get("fn") is not None:
            if isinstance(p["fn"], str):
                p["fn"] = FUNCTION_KEYS.index(p["fn"])
            continue
        name = p["name"]
        if name == "VOICE" or name.startswith("OSC"):
            p["fn"] = 0
        elif name.startswith("FLT"):
            p["fn"] = 1
        elif name.startswith("ENV") or name.startswith("LFO"):
            p["fn"] = 2
        elif name.startswith("RND") or name.startswith("ARP") or name.startswith("SMP") or name == "MATRIX":
            p["fn"] = 3
        elif name in ("CHORUS", "COMP", "DELAY", "EQ", "FXFLT"):
            p["fn"] = 4
        else:
            p["fn"] = 5
    used = {}
    for p in pages:
        p["sub"] = used.get(p["fn"], 0)
        used[p["fn"]] = p["sub"] + 1
    return pages


def validate_pages(pages):
    if len(pages) > 31:
        raise SystemExit("too many main tabs before the MPE page: %d" % len(pages))
    for p in pages:
        if p["layout"] == "voice":
            continue
        if not (0 <= p["fn"] < len(FUNCTION_KEYS)):
            raise SystemExit("bad function key on %s" % p["name"])
        for view in p["views"]:
            if len(view["cols"]) != 4 or len(view["row_start"]) != 4:
                raise SystemExit("view on %s is not 4 x 4" % p["name"])
            for col, entries in enumerate(view["cols"]):
                if view["row_start"][col] + len(entries) > 4:
                    raise SystemExit("page %s view %s column %d overflows" % (p["name"], view["name"], col + 1))
                for param_id, label in entries:
                    if param_id not in PARAM_BY_ID:
                        raise SystemExit("unknown parameter %s on %s" % (param_id, p["name"]))
                    if label is not None and len(label) > 17:
                        raise SystemExit("label too long on %s: %s" % (p["name"], label))


# ---------------------------------------------------------------------------
# SVG artwork
# ---------------------------------------------------------------------------


def svg_text(x, y, value, size=22, color=TEXT, weight=500, anchor="start", spacing=0):
    return (
        '<text x="%s" y="%s" fill="%s" font-family="%s" font-size="%s" font-weight="%s" '
        'text-anchor="%s" letter-spacing="%s">%s</text>'
        % (x, y, color, FONT, size, weight, anchor, spacing, html.escape(value))
    )


def svg_rect(x, y, w, h, fill, stroke="none", width=1, radius=0):
    return (
        '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"/>'
        % (x, y, w, h, radius, fill, stroke, width)
    )


def svg_line(x1, y1, x2, y2, color=EDGE, width=1):
    return '<path d="M%s %s L%s %s" fill="none" stroke="%s" stroke-width="%s"/>' % (
        x1, y1, x2, y2, color, width)


def plot_grid(parts, x, y, w, h):
    for i in range(1, 5):
        yy = y + i * h / 5
        parts.append(svg_line(x, yy, x + w, yy, "#16252e"))
    for i in range(1, 9):
        xx = x + i * w / 9
        parts.append(svg_line(xx, y, xx, y + h, "#1a201a"))
    parts.append(svg_line(x, y + h / 2, x + w, y + h / 2, "#3a443a"))


def local_tab_positions(count):
    width, gap = 108, 8
    total = count * width + (count - 1) * gap
    start = 1000 - total
    return [(start + i * (width + gap), 48, width, 48) for i in range(count)]


def header_svg(parts, page):
    fn = page["fn"]
    parts.extend([
        svg_rect(0, 0, 1280, 58, "#111411"),
        svg_line(0, 57, 1280, 57, "#2a302b"),
        '<image href="aurixon-wordmark.png" x="14" y="7" width="104" height="32" preserveAspectRatio="xMidYMid meet"/>',
        svg_line(126, 8, 126, 48, EDGE),
    ])
    left, right = 132, 712
    names = [name for name in FUNCTION_KEYS if name]
    cell = (right - left) / len(names)
    for i, name in enumerate(names):
        x = left + cell * (i + 0.5)
        color = ACCENT if i == fn else MUTED
        parts.append(svg_text("%.1f" % x, 36, name, 18, color, 700, "middle", 0.7))
        if i == fn:
            width = len(name) * 12 + 8
            parts.append(svg_rect("%.1f" % (x - width / 2), 50, width, 4, ACCENT, radius=2))
    parts.append(svg_rect(718, 7, 288, 42, "#0f1a21", EDGE, 1, 8))
    parts.append(svg_text(734, 37, "‹", 26, MUTED, 600, "middle"))
    parts.append(svg_text(992, 37, "›", 26, MUTED, 600, "middle"))
    parts.append(svg_text(754, 24, "PRESET", 15, MUTED, 600, spacing=0.8))
    parts.append(svg_line(708, 12, 708, 44, EDGE))
    if page.get("panel_index", 0) > 0:
        parts.append(svg_rect(24, 46, 96, 48, "#1c241c", "#2e4652", 1, 8))
        parts.append(svg_text(72, 77, "CLOSE", 22, ACCENT, 700, "middle"))
        parts.append(svg_text(132, 84, page["title"], 26, TEXT, 700, spacing=0.6))
    else:
        parts.append(svg_text(24, 84, page["title"], 26, TEXT, 700, spacing=0.6))


def local_tab_labels(parts, page):
    if not page.get("local_tabs"):
        return
    for i, ((x, y, w, h), label) in enumerate(zip(local_tab_positions(len(page["local_tabs"])), page["local_tabs"])):
        parts.append(svg_text(x + w / 2, y + 31, label, 22, "#e4e7ee" if i == 0 else "#9bb0ba", 600, "middle"))


def view_slot_cells(page):
    cells = set()
    for view in page.get("views", []):
        for col, entries in enumerate(view["cols"]):
            start = view["row_start"][col]
            for offset in range(len(entries)):
                cells.add((start + offset, col))
    return sorted(cells)


def page_background(page):
    if page["layout"] == "voice":
        return voice_background(page)
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
        svg_rect(0, 0, 1280, 628, "#080d12"),
    ]
    header_svg(parts, page)
    local_tab_labels(parts, page)
    for row, col in view_slot_cells(page):
        parts.append(svg_rect(COL_X[col], ROW_Y[row], SLOT_W, SLOT_H, PANEL, EDGE, 1, 6))
    for graph in page.get("graphs", []):
        gx, gy, gw, gh = graph["x"], graph["y"], graph["w"], graph["h"]
        parts.append(svg_rect(gx, gy, gw, gh, PANEL_DARK, EDGE, 1, 6))
        parts.append(svg_text(gx + 10, gy + 22, graph["title"], 22, MUTED, 600, spacing=0.6))
        if graph["kind"] == "plot":
            plot_grid(parts, gx + 6, gy + 30, gw - 12, gh - 36)
        else:
            parts.append(svg_rect(gx + 6, gy + 30, gw - 12, gh - 36, "#15181e", "#16252e", 1, 4))
    parts.append("</svg>")
    return "".join(parts)


def voice_background(page):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
        svg_rect(0, 0, 1280, 628, "#080d12"),
    ]
    header_svg(parts, page)
    # The original Voice screen: macro rail | synth/oscillator card | envelope and LFO column.
    parts.extend([
        svg_rect(12, 90, 176, 504, PANEL_DARK, EDGE, 1, 8),
        svg_rect(192, 90, 472, 492, PANEL_DARK, EDGE, 1, 8),
        svg_rect(664, 90, 336, 202, PANEL_DARK, EDGE, 1, 8),
        svg_rect(664, 298, 336, 188, PANEL_DARK, EDGE, 1, 8),
        svg_rect(664, 492, 336, 112, PANEL_DARK, EDGE, 1, 8),
        svg_rect(200, 124, 456, 112, PANEL, EDGE, 1, 6),
        svg_text(208, 116, "OSC 1 / LIVE WAVETABLE", 22, MUTED, 600, spacing=0.6),
        svg_rect(670, 114, 324, 66, PANEL, EDGE, 1, 5),
        svg_text(682, 110, "ENV 1 / ADSR", 22, MUTED, 600, spacing=0.6),
        svg_rect(670, 320, 324, 58, PANEL, EDGE, 1, 5),
        svg_text(682, 316, "LFO 1 / SHAPE", 22, MUTED, 600, spacing=0.6),
    ])
    plot_grid(parts, 206, 148, 436, 76)
    plot_grid(parts, 670, 320, 324, 58)
    parts.append("</svg>")
    return "".join(parts)


def knob_svg(frame_count=64, size=64):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
        % (size, size * frame_count, size, size * frame_count)
    ]
    cx = cy = size / 2
    radius = size * 0.43
    for frame in range(frame_count):
        yoff = frame * size
        start_angle = math.radians(-135)
        angle = start_angle + frame / (frame_count - 1) * math.radians(270)
        pointer_x = cx + math.cos(angle) * (size * 0.25)
        pointer_y = cy + math.sin(angle) * (size * 0.25) + yoff
        parts.extend([
            '<circle cx="%s" cy="%s" r="%s" fill="#0a141b" stroke="#2e4652" stroke-width="2"/>'
            % (cx, cy + yoff, radius + 2),
            '<circle cx="%s" cy="%s" r="%s" fill="#12212b" stroke="#3a5868" stroke-width="1.5"/>'
            % (cx, cy + yoff, radius - 3),
        ])
        if frame > 0:
            arc_radius = radius - 4
            sx = cx + math.cos(start_angle) * arc_radius
            sy = cy + math.sin(start_angle) * arc_radius + yoff
            ex = cx + math.cos(angle) * arc_radius
            ey = cy + math.sin(angle) * arc_radius + yoff
            large = 1 if angle - start_angle > math.pi else 0
            parts.append(
                '<path d="M%.2f %.2f A%.2f %.2f 0 %d 1 %.2f %.2f" fill="none" stroke="%s" '
                'stroke-width="3.2" stroke-linecap="round" opacity=".95"/>'
                % (sx, sy, arc_radius, arc_radius, large, ex, ey, ACCENT))
        parts.append('<circle cx="%.1f" cy="%.1f" r="2.6" fill="#eef6f8"/>' % (pointer_x, pointer_y))
    parts.append("</svg>")
    return "".join(parts)


def switch_svg(on):
    color = ACCENT if on else "#8790a3"
    x = 58 if on else 18
    text_x = 26 if on else 62
    label = "ON" if on else "OFF"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="88" height="48" viewBox="0 0 88 48">'
        '<rect x="1" y="1" width="86" height="46" rx="23" fill="#0f1a21" stroke="#2e4652" stroke-width="2"/>'
        '<circle cx="%d" cy="24" r="14" fill="%s"/>' % (x, color)
        + '<text x="%d" y="30" fill="#eef6f8" font-family="%s" font-size="18" font-weight="700" '
          'text-anchor="middle">%s</text>' % (text_x, FONT, label)
        + '</svg>'
    )


def local_tab_svg(on):
    width, height = 108, 48
    if on:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
            '<rect x="3" y="3" width="%d" height="%d" rx="8" fill="#63e6df" fill-opacity="0.10"/>'
            '<rect x="10" y="43" width="%d" height="3" rx="1.5" fill="#63e6df"/>'
            '</svg>' % (width, height, width, height, width - 6, height - 6, width - 20)
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
        '<rect x="10" y="43" width="%d" height="3" rx="1.5" fill="#273b45"/>'
        '</svg>' % (width, height, width, height, width - 20)
    )


def param_tab_svg(on):
    if on:
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
                '<rect x="3" y="3" width="42" height="42" rx="8" fill="#63e6df" fill-opacity="0.10"/>'
                '<rect x="5" y="43" width="38" height="3" rx="1.5" fill="#63e6df"/></svg>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
            '<rect x="5" y="43" width="38" height="3" rx="1.5" fill="#273b45"/></svg>')


def write_svg(name, content):
    with open(os.path.join(ROOT, name), "w", encoding="utf-8", newline="\n") as file:
        file.write(content)


CHROME_CANDIDATES = [
    shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chrome"),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_chrome():
    for candidate in CHROME_CANDIDATES:
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def render_svg(name, width, height):
    chrome = find_chrome()
    if chrome is None:
        raise SystemExit("Install Google Chrome or Chromium to rasterize the skin SVG assets.")
    source = os.path.join(ROOT, name)
    target = os.path.join(ROOT, name[:-4] + ".png")
    command = [
        chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
        "--disable-dev-shm-usage", "--default-background-color=00000000",
        "--window-size=%d,%d" % (width, height), "--screenshot=" + target,
        "file:///" + source.replace("\\", "/"),
    ]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------------------
# TUI construction
# ---------------------------------------------------------------------------


def text_style(font_size, colour, justification="left verticallyCentred", case="Original"):
    return {
        "version": 1,
        "font": {"version": 1, "name": "Roboto", "style": "Regular", "height": float(font_size)},
        "colour": colour,
        "justification": justification,
        "case": case,
    }


def label_entry_data(handle, label_type, font_size, colour, justification="left verticallyCentred",
                     case="Original"):
    return {"version": 1, "textStyle": text_style(font_size, colour, justification, case),
            "type": label_type, "handleName": handle}


def bounds_data(x, y, w, h, focus="Yes", invalid="Hide", when="Always", gate=None):
    gates = [] if gate is None else ([gate] if isinstance(gate, str) else list(gate))
    data = {
        "version": 2 if gates else 1,
        "acceptsHWFocus": focus,
        "showWhenDataModelInvalid": invalid,
        "whenVisible": when,
        "boundsType": "Absolute",
        "bounds": "%d %d %d %d" % (x, y, w, h),
    }
    if gates:
        data["additionalInvalidatingHandles"] = gates
    return data


def simple_entry(name, kind, data, bounds, focus="No", invalid="Hide", when="Always", gate=None):
    x, y, w, h = bounds
    return {
        "version": 2,
        "componentData": {"version": 1, "name": name, "type": kind, "data": data},
        "handle remapping": {"version": 1, "map": []},
        "bounds": bounds_data(x, y, w, h, focus, invalid, when, gate),
    }


def image_entry(name, filename, bounds, gate=None):
    return simple_entry(name, "Image", {
        "version": 2, "imageType": "Regular", "colour": "0", "image": filename,
    }, bounds, focus="No", invalid="Show", gate=gate)


def focus_entry(w, h):
    return simple_entry("focus", "Focus", {
        "version": 1,
        "backgroundColour": "19ffffff",
        "outlineColour": "ffb5ff3b",
        "backgroundInset": 4.0,
        "outlineThickness": 1.5,
    }, (0, 0, w, h), focus="No", invalid="Show", when="WhenFocussed")


def knob_data(image, frames=64):
    return {
        "version": 3, "knobType": "FilmStrip", "filmStrip": image, "numFrames": frames,
        "invert": False, "dragOrientation": "Vertical", "handleName": "Data",
    }


def action(on_action, handler, handle="Data", extra=""):
    return {"version": 1, "onAction": on_action, "handler": handler,
            "handleName": handle, "additionalData": extra}


def component(actions, children):
    return {
        "version": 2,
        "actions": actions,
        "backgroundData": {
            "version": 1,
            "focussed": {"version": 1, "colour": "0", "image": ""},
            "unfocussed": {"version": 1, "colour": "0", "image": ""},
        },
        "ignoreMousePresses": False,
        "disableCoarseDataWheel": False,
        "componentsData": children,
    }


def qlink_action():
    return action("Mouse Down", "Q-Link")


def overlay_actions(overlay):
    return [qlink_action(),
            action("Double Click", "Show Overlay", "Data", overlay),
            action("Enter Pressed", "Show Overlay", "Data", overlay)]


def make_knob_component(width, height, knob_size, knob_image, name_bounds, value_bounds,
                        raw_name=False, menu=False, show_value=True):
    knob_x = (width - knob_size) // 2
    knob_y = 42 if height == SLOT_H else (26 if height == 110 else (4 if height == 62 else (22 if height == 92 else 24)))
    if width == 168:
        knob_x, knob_y = 108, 3
    elif width == SLOT_W:
        knob_x, knob_y = 10, 42
    knob_bounds = (knob_x, knob_y, knob_size, knob_size)
    name_handle = "Data" if raw_name else "Label"
    children = [
        focus_entry(width, height),
        simple_entry("name", "Label", label_entry_data(name_handle, "Name", 22, "ffa8b1a8"),
                     name_bounds),
        simple_entry("knob", "Knob", knob_data(knob_image), knob_bounds),
    ]
    if show_value:
        children.insert(2, simple_entry("value", "Label", label_entry_data("Data", "Value", 22, "ffeef2ed"),
                                        value_bounds))
    return component(overlay_actions("menu_overlay" if menu else "knob_overlay"), children)


def make_switch_component(width, height, name_bounds, value_bounds, button_bounds):
    return component([qlink_action()], [
        focus_entry(width, height),
        simple_entry("name", "Label", label_entry_data("Label", "Name", 22, "ffa8b1a8"), name_bounds),
        simple_entry("value", "Label", label_entry_data("Data", "Value", 22, "ffeef2ed"), value_bounds),
        simple_entry("toggle", "Button", {
            "version": 2, "onImage": "switch-on.png", "offImage": "switch-off.png",
            "buttonId": 1, "numButtonsInGroup": 1, "handleName": "Data",
            "gestureBehaviour": "Instant",
        }, button_bounds),
    ])


def slot_definitions():
    return [
        # 4 x 4 module grid
        ("grid_knob", make_knob_component(232, 116, 64, "aurixon-knob.png",
                                          (8, 3, 216, 30), (80, 52, 146, 36))),
        ("grid_knob_bipolar", make_knob_component(232, 116, 64, "aurixon-knob.png",
                                                  (8, 3, 216, 30), (80, 52, 146, 36))),
        ("grid_menu", make_knob_component(232, 116, 64, "aurixon-knob.png",
                                          (8, 3, 216, 30), (80, 52, 146, 36), menu=True)),
        ("grid_switch", make_switch_component(232, 116, (8, 3, 216, 30), (108, 52, 114, 36),
                                              (10, 46, 88, 48))),
        # Original macro rail
        ("rail_knob", make_knob_component(168, 62, 56, "aurixon-knob-56.png",
                                          (2, 4, 102, 26), (2, 30, 102, 28), raw_name=True)),
        # Centre oscillator card
        ("compact_knob", make_knob_component(108, 110, 56, "aurixon-knob-56.png",
                                             (2, 0, 104, 26), (2, 82, 104, 26))),
        ("compact_menu", make_knob_component(108, 110, 56, "aurixon-knob-56.png",
                                             (2, 0, 104, 26), (2, 82, 104, 26), menu=True)),
        ("compact_switch", make_switch_component(108, 110, (2, 0, 104, 26), (2, 82, 104, 26),
                                                 (10, 32, 88, 48))),
        # Right hand envelope / LFO / voice strip
        ("mini_knob", make_knob_component(80, 94, 48, "aurixon-knob-48.png",
                                          (1, 0, 78, 24), (0, 72, 80, 22))),
        ("mini_menu", make_knob_component(80, 94, 48, "aurixon-knob-48.png",
                                          (1, 0, 78, 24), (0, 72, 80, 22), menu=True)),
    ]


def overlay_definitions():
    focus_lost = action("Focus Lost", "Focus Lost", "Focus Lost")
    background = {
        "version": 1,
        "focussed": {"version": 1, "colour": "ff090b09", "image": ""},
        "unfocussed": {"version": 1, "colour": "ff090b09", "image": ""},
    }
    defs = []
    for name, polarity in (("knob_overlay", "Unipolar"), ("knob_overlay_bipolar", "Bipolar")):
        defs.append((name, {
            "version": 2, "actions": [], "backgroundData": background,
            "ignoreMousePresses": True, "disableCoarseDataWheel": False,
            "componentsData": [simple_entry("overlay", "KnobOverlay", Pairs(
                ("version", 2), ("version", 1), ("actions", [focus_lost]),
                ("overlayType", "Knob With Header"), ("scaleType", "Linear"),
                ("polarityType", polarity), ("showMinusSign", True), ("handleName", "Data"),
            ), (0, 0, 1280, 800), focus="No", invalid="Show")],
        }))
    defs.append(("menu_overlay", {
        "version": 2, "actions": [], "backgroundData": background,
        "ignoreMousePresses": True, "disableCoarseDataWheel": False,
        "componentsData": [simple_entry("overlay", "MenuOverlay", Pairs(
            ("version", 1), ("version", 1), ("actions", [focus_lost]),
            ("withNumbers", False), ("handleName", "Data"),
        ), (0, 0, 1280, 800), focus="No", invalid="Show")],
    }))
    return defs


def slot_entry(param_id, label, x, y, w, h, family="grid", raw_name=False, gate=None):
    component_name, kind, _choices = slot_component_for(param_id, label, family)
    index = param_index(param_id)
    remap = [{"key": "Data", "value": "Parameter %d" % index}]
    if not raw_name:
        remap.append({"key": "Label", "value": "WithName[%s]/Parameter %d" % (label, index)})
    return {
        "version": 2,
        "componentData": {"version": 1, "name": "slot-%s" % param_id,
                          "type": component_name, "data": {"version": 1, "handleName": "Data"}},
        "handle remapping": {"version": 1, "map": remap},
        "bounds": bounds_data(x, y, w, h, "Yes", "Hide", "Always", gate),
    }


def local_button_entry(index, count, x, y, w, h, gate=None):
    return simple_entry("local tab %d" % (index + 1), "Button", {
        "version": 2, "onImage": "localtab-on.png", "offImage": "localtab-off.png",
        "buttonId": index, "numButtonsInGroup": count,
        "handleName": "Local/%d/view" % count, "gestureBehaviour": "Instant",
    }, (x, y, w, h), focus="Yes", invalid="Show", gate=gate)


def plot_entry(name, param_id, bounds, gate=None):
    colour = "ff63e6d2" if ("lfo" in name.lower() or "lfo" in param_id.lower()) else "ffb9a7ff"
    fill = "3063e6d2" if colour == "ff63e6d2" else "33b9a7ff"
    clear = "0063e6d2" if colour == "ff63e6d2" else "00b9a7ff"
    return simple_entry(name, "Plotter", {
        "version": 2, "backgroundColour": "00000000", "drawLine": True,
        "lineDirection": "Right", "tightClip": True,
        "lineColourStart": colour, "lineColourEnd": colour, "horizLineGradient": False,
        "lineWidth": 2.4, "fillColourStart": fill, "fillColourEnd": clear,
        "horizFillGradient": False, "fillZero": 0.5,
        "dataHandle": "Parameter %d" % param_index(param_id),
        "dataMin": 0.0, "dataMax": 1.0, "drawHistory": True,
        "historyDirection": "Left", "historyColour1": colour,
        "historyColour2": clear, "historyTime": 2.0, "historySkipFrames": 1,
    }, bounds, focus="No", invalid="Hide", gate=gate)


def envelope_data(handles, name, compact=False):
    return {
        "version": 1, "envelopeType": "ADSR", "envelopeStyle": "WithoutHeader",
        "envelopeName": name, "backgroundColour": "ff15181e", "scaleColour": "ff2c303b",
        "lineColour": "ff63e6d2", "fillColour": "3063e6d2", "highlightColour": "ffffffff",
        "lineWidth": 2, "handleWidth": 12 if compact else 14, "handleHeight": 9 if compact else 10,
        "handleShape": "Circle", "handleLineWidth": 2, "handleLineColour": "ff63e6d2",
        "handleFillColour": "ff15181e", "handleTextColour": "ffffffff",
        "handleLineWidthOnPressed": 2, "handleLineColourOnPressed": "ffffffff",
        "handleFillColourOnPressed": "ff63e6d2", "handleTextColourOnPressed": "ffffffff",
        "handleArrowLineColourOnPressed": "ffffffff", "handleArrowFillColourOnPressed": "ff63e6d2",
        "attackHandle": "Parameter %d" % param_index(handles[0]),
        "decayHandle": "Parameter %d" % param_index(handles[1]),
        "sustainHandle": "Parameter %d" % param_index(handles[2]),
        "releaseHandle": "Parameter %d" % param_index(handles[3]),
        "attackShapeHandle": "Invalid", "decayShapeHandle": "Invalid",
        "releaseShapeHandle": "Invalid", "forceHideShapeHandles": True,
        "forceCurveShape": 0.5, "curveType": "Quadratic",
    }


def page_qlinks(page):
    qmap = {"Q-Link %d" % i: -1 for i in range(1, 17)}
    if page.get("qlink_map"):
        for qlink, param_id in enumerate(page["qlink_map"], start=1):
            qmap["Q-Link %d" % qlink] = param_index(param_id)
        return qmap
    base = page["views"][0]
    for col, entries in enumerate(base["cols"]):
        start = base["row_start"][col]
        for offset, (param_id, _label) in enumerate(entries):
            row = start + offset
            qlink = 13 + col - 4 * row
            if 1 <= qlink <= 16:
                qmap["Q-Link %d" % qlink] = param_index(param_id)
    return qmap


def voice_entries_and_bg(page):
    controls = []
    controls.append(image_entry("skin-background", "bg-%d-%d.png" % (page["fn"], page["sub"]),
                                (0, 0, 1280, 628)))
    controls.append(simple_entry("preset-display", "Label", {
        "version": 1, "textStyle": text_style(22, "ffeef2ed"), "type": "Value",
        "handleName": "Parameter %d" % param_index("factory_preset"),
    }, (814, 12, 186, 32)))

    def add(param_id, label, x, y, w, h, family):
        controls.append(slot_entry(param_id, label, x, y, w, h, family=family))

    # Left macro rail (the original macro strip).
    for i in range(8):
        add("macro_control_%d" % (i + 1), None, 16, 96 + i * 62, 168, 62, "rail")

    # Centre oscillator card: live wavetable + primary controls + preset/chain.
    controls.append(plot_entry("graph-osc1", "ui_osc_wave_1", (206, 148, 436, 76)))
    center = [
        [("osc_1_level", "Level"), ("osc_1_pan", "Pan"), ("osc_1_tune", "Tune"),
         ("osc_1_wave_frame", "Frame")],
        [("osc_1_unison_voices", "Unison"), ("osc_1_unison_detune", "Detune"),
         ("osc_1_distortion_amount", "Distort"), ("osc_1_spectral_morph_amount", "Morph")],
        [("factory_preset", "Preset"), ("volume", "Volume"),
         ("effect_chain_bypass", "FX Bypass"), ("effect_chain_mix", "FX Mix")],
    ]
    for row, entries in enumerate(center):
        for col, (param_id, label) in enumerate(entries):
            add(param_id, label, 200 + col * 116, 238 + row * 112, 108, 110, "compact")

    # Right column: envelope, LFO and voice strip, as on the original Voice page.
    controls.append(simple_entry("graph-env1", "Envelope",
                                 envelope_data(["env_1_attack", "env_1_decay", "env_1_sustain",
                                                "env_1_release"], "ENV 1 / ADSR", compact=True),
                                 (670, 114, 324, 66), focus="Yes", invalid="Hide"))
    controls.append(plot_entry("graph-lfo1", "ui_lfo_plot_1", (670, 320, 324, 58)))
    right_rows = [
        (184, [("env_1_attack", "Attack"), ("env_1_decay", "Decay"),
               ("env_1_sustain", "Sustain"), ("env_1_release", "Release")]),
        (382, [("lfo_1_frequency", "Rate"), ("lfo_1_sync", "Sync"),
               ("lfo_1_tempo", "Tempo"), ("lfo_1_fade_time", "Fade In")]),
        (510, [("voice_amplitude", "Amp"), ("polyphony", "Voices"),
               ("voice_transpose", "Transp"), ("voice_tune", "Tune")]),
    ]
    for y, entries in right_rows:
        for col, (param_id, label) in enumerate(entries):
            add(param_id, label, 668 + col * 84, y, 80, 94, "mini")
    return controls


def build():
    # ---- original-style VOICE home (no macro rail; one OSC/ENV/LFO at a time)
    def voice_home_bg():
        pg = {"fn": 0, "title": "VOICE / PERFORMANCE", "panel_index": 0}
        parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
                 svg_rect(0, 0, 1280, 628, BG)]
        header_svg(parts, pg)
        parts.extend([
            svg_rect(24, 90, 600, 504, PANEL_DARK, EDGE, 1, 8),
            svg_rect(640, 90, 360, 302, PANEL_DARK, EDGE, 1, 8),
            svg_rect(640, 398, 360, 200, PANEL_DARK, EDGE, 1, 8),
            svg_text(40, 124, "OSCILLATOR", 24, TEXT, 700, spacing=0.8),
            svg_text(654, 124, "ENV", 24, TEXT, 700, spacing=0.8),
            svg_text(654, 430, "LFO", 24, TEXT, 700, spacing=0.8),
            svg_rect(40, 148, 568, 170, PANEL, EDGE, 1, 6),
            svg_rect(648, 146, 344, 108, PANEL, EDGE, 1, 6),
            svg_rect(648, 448, 344, 60, PANEL, EDGE, 1, 6),
            svg_text(410, 304, "TAP GRAPH TO EDIT WAVETABLE", 22, MUTED, 600, "middle"),
        ])
        plot_grid(parts, 40, 152, 568, 166)
        plot_grid(parts, 650, 450, 340, 56)
        for index in range(5):
            parts.append(svg_text(360 + index * 52 + 26, 130, "OSC%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
        for index in range(6):
            parts.append(svg_text(712 + index * 48 + 24, 126, "E%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
        for index in range(4):
            parts.append(svg_text(786 + index * 52 + 26, 432, "LFO%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
        parts.append("</svg>")
        return "".join(parts)

    def voice_home_controls(handle, idx, count, gate):
        controls = [image_entry("skin-background", "bg-%d-%d.png" % (0, idx), (0, 0, 1280, 628), gate=gate),
                    simple_entry("preset-display", "Label", {
                        "version": 1, "textStyle": text_style(22, "ffeef0f5"), "type": "Value",
                        "handleName": param_handle("factory_preset"),
                    }, (814, 12, 186, 32), gate=gate)]
        for index in range(5):
            controls.append(param_tab_button(360 + index * 52, 96, 52, 48, "ui_wt_osc", index, 5, gate))
        controls.append(hit_button(40, 148, 568, 170, handle, 6, count, gate, "graph edit"))
        layout = [
            [("osc_%d_level" % n, "Level"), ("osc_%d_pan" % n, "Pan"), ("osc_%d_tune" % n, "Tune"),
             ("osc_%d_transpose" % n, "Transpose"), ("osc_%d_on" % n, "Power")] for n in range(1, 6)
        ]
        for index, entries in enumerate(layout):
            osc_gate = [gate, "IndexedEnabling/%d/5/%s" % (index, param_handle("ui_wt_osc"))]
            controls.append(plot_entry("home-osc-%d" % (index + 1), "ui_osc_wave_%d" % (index + 1),
                                       (40, 152, 568, 166), gate=osc_gate))
            row2 = [
                ("osc_%d_wave_frame" % (index + 1), "Frame"),
                ("osc_%d_unison_voices" % (index + 1), "Unison"),
                ("osc_%d_unison_detune" % (index + 1), "Detune"),
                ("osc_%d_distortion_amount" % (index + 1), "Distort"),
                ("osc_%d_spectral_morph_amount" % (index + 1), "Morph"),
            ]
            for row, row_entries in enumerate([entries, row2]):
                for col, (param_id, label) in enumerate(row_entries):
                    controls.append(slot_entry(param_id, label, 36 + col * 116, 330 + row * 114,
                                               108, 110, family="compact", gate=osc_gate))
        env_labels = ["Dly", "Hld", "Atk", "Dec", "Sus", "Rel"]
        env_keys = ["delay", "hold", "attack", "decay", "sustain", "release"]
        for index in range(6):
            env_gate = [gate, "IndexedEnabling/%d/6/Local/6/envTab" % index]
            controls.append(hit_button(712 + index * 48, 94, 48, 48, "Local/6/envTab", index, 6, gate, "env tab"))
            controls.append(simple_entry("home-env-%d" % (index + 1), "Envelope",
                                         envelope_data(["env_%d_%s" % (index + 1, k) for k in ("attack", "decay", "sustain", "release")],
                                                       "ENV %d" % (index + 1), compact=True),
                                         (650, 148, 340, 104), focus="Yes", invalid="Hide", gate=env_gate))
            for knob, (key, label) in enumerate(zip(env_keys, env_labels)):
                controls.append(slot_entry("env_%d_%s" % (index + 1, key), label,
                                           640 + knob * 60, 260, 60, 92, family="tiny", gate=env_gate))
        for index in range(4):
            lfo_gate = [gate, "IndexedEnabling/%d/4/Local/4/lfoTab" % index]
            controls.append(hit_button(786 + index * 52, 400, 52, 48, "Local/4/lfoTab", index, 4, gate, "lfo tab"))
            controls.append(plot_entry("home-lfo-%d" % (index + 1), "ui_lfo_plot_%d" % (index + 1),
                                       (650, 450, 340, 56), gate=lfo_gate))
            for knob, (param_id, label) in enumerate([
                    ("lfo_%d_frequency" % (index + 1), "Rate"), ("lfo_%d_sync" % (index + 1), "Sync"),
                    ("lfo_%d_tempo" % (index + 1), "Tempo"), ("lfo_%d_fade_time" % (index + 1), "Fade In")]):
                controls.append(slot_entry(param_id, label, 654 + knob * 84, 508, 80, 94,
                                           family="mini", gate=lfo_gate))
        return controls

    # Extend the local component library with 60 px ENV knobs and a top master.
    base_slots = slot_definitions
    def slot_definitions():
        defs = base_slots()
        defs.append(("tiny_knob", make_knob_component(60, 92, 48, "aurixon-knob-48.png",
                                                       (0, 0, 60, 22), (0, 70, 60, 22), show_value=False)))
        defs.append(("tiny_menu", make_knob_component(60, 92, 48, "aurixon-knob-48.png",
                                                       (0, 0, 60, 22), (0, 70, 60, 22), menu=True, show_value=False)))
        return defs

    pages = assign_function_keys(build_pages())
    validate_pages(pages)

    local_defs = [{"key": key, "value": value} for key, value in slot_definitions()]
    local_defs += [{"key": key, "value": value} for key, value in overlay_definitions()]

    tabs = []
    replacement_strings = {}
    for page in pages:
        if page["layout"] == "voice":
            controls = voice_entries_and_bg(page)
        else:
            controls = [image_entry("skin-background", "bg-%d-%d.png" % (page["fn"], page["sub"]),
                                    (0, 0, 1280, 628))]
            controls.append(simple_entry("preset-display", "Label", {
                "version": 1, "textStyle": text_style(22, "ffeef2ed"), "type": "Value",
                "handleName": "Parameter %d" % param_index("factory_preset"),
            }, (814, 12, 186, 32)))

            local_tabs = page.get("local_tabs") or []
            if not local_tabs and len(page["views"]) > 1:
                local_tabs = [view["name"] for view in page["views"]]
            if len(page["views"]) > 1:
                local_tabs = [view["name"] for view in page["views"]]
                page["local_tabs"] = local_tabs
                count = len(page["views"])
                for index, (x, y, w, h) in enumerate(local_tab_positions(count)):
                    controls.append(local_button_entry(index, count, x, y, w, h))

            for graph in page.get("graphs", []):
                gx, gy, gw, gh = graph["x"], graph["y"], graph["w"], graph["h"]
                if graph["kind"] == "plot":
                    controls.append(plot_entry("graph-%s" % graph["param"], graph["param"],
                                               (gx + 6, gy + 30, gw - 12, gh - 36)))
                else:
                    controls.append(simple_entry("graph-envelope-%s" % graph["title"], "Envelope",
                                                 envelope_data(graph["handles"], graph["title"]),
                                                 (gx + 6, gy + 32, gw - 12, gh - 38),
                                                 focus="Yes", invalid="Hide"))

            count = len(page["views"])
            for view_index, view in enumerate(page["views"]):
                gate = ("IndexedEnabling/%d/%d/Local/%d/view" % (view_index, count, count)) \
                    if count > 1 else None
                for col, entries in enumerate(view["cols"]):
                    start = view["row_start"][col]
                    for offset, (param_id, label) in enumerate(entries):
                        row = start + offset
                        controls.append(slot_entry(param_id, label, COL_X[col], ROW_Y[row],
                                                   SLOT_W, SLOT_H, family="grid", gate=gate))
                        choices = choice_list(param_id)
                        if choices is not None:
                            replacement_strings[param_index(param_id)] = list(choices)

        # Replacement strings are also collected for page layouts built above.
        for graph in page.get("graphs", []):
            if graph["kind"] == "envelope":
                for handle in graph["handles"]:
                    _ = handle
        tabs.append({
            "version": 1, "tabName": page["name"], "fnKeyIndex": page["fn"],
            "fnKeySubIndex": page["sub"], "qlinkBoundsData": [],
            "componentDefinition": {
                "version": 2, "actions": [],
                "backgroundData": {
                    "version": 1,
                    "focussed": {"version": 1, "colour": "0", "image": ""},
                    "unfocussed": {"version": 1, "colour": "0", "image": ""},
                },
                "ignoreMousePresses": False, "disableCoarseDataWheel": False,
                "componentsData": controls,
            },
        })

    # Collect replacement strings from every page's slots (all views).
    for page in pages:
        if page["layout"] == "voice":
            param_ids = ["macro_control_%d" % i for i in range(1, 9)]
            param_ids += ["osc_1_level", "osc_1_pan", "osc_1_tune", "osc_1_wave_frame",
                          "osc_1_unison_voices", "osc_1_unison_detune", "osc_1_distortion_amount",
                          "osc_1_spectral_morph_amount", "factory_preset", "volume",
                          "effect_chain_bypass", "effect_chain_mix", "env_1_attack",
                          "env_1_decay", "env_1_sustain", "env_1_release", "lfo_1_frequency",
                          "lfo_1_sync", "lfo_1_tempo", "lfo_1_fade_time", "voice_amplitude",
                          "polyphony", "voice_transpose", "voice_tune"]
        else:
            param_ids = []
            for view in page["views"]:
                for entries in view["cols"]:
                    param_ids.extend(param_id for param_id, _label in entries)
        for param_id in param_ids:
            choices = choice_list(param_id)
            if choices is not None:
                replacement_strings[param_index(param_id)] = list(choices)

    tui = {"pageData": {
        "version": 1,
        "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": local_defs},
        "replacementStrings": [
            {"key": "Parameter %d" % index, "value": strings}
            for index, strings in sorted(replacement_strings.items())
        ],
        "info": {"version": 1, "type": "CompleteDescription"},
        "tabs": tabs,
    }}

    screen_maps = []
    for page in pages:
        screen_maps.append({
            "Tab": page["fn"] + 1, "SubTab": page["sub"] + 1,
            "Bank Direction": "Column", "Q-Links": page_qlinks(page),
        })
    program_qlinks = [param_index(pid) for pid in (
        "macro_control_1", "macro_control_2", "macro_control_3", "macro_control_4",
        "macro_control_5", "macro_control_6", "macro_control_7", "macro_control_8",
        "volume", "voice_amplitude", "polyphony", "voice_transpose", "voice_tune",
        "effect_chain_bypass", "effect_chain_mix", "factory_preset",
    )]
    qlinks = {
        "version": 4, "info": {"version": 1, "type": "CompleteDescription"},
        "Screen Mode Q-Links": {"version": 4, "map": screen_maps},
        "Program Mode Q-Links": {"Q-Link %d" % (i + 1): value
                                 for i, value in enumerate(program_qlinks)},
    }

    with open(os.path.join(ROOT, "TUI.json"), "w", encoding="utf-8", newline="\n") as file:
        file.write(dump_json(tui) + "\n")
    with open(os.path.join(ROOT, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as file:
        file.write(dump_json(qlinks) + "\n")

    art = {
        "aurixon-knob.svg": knob_svg(64, 64),
        "aurixon-knob-56.svg": knob_svg(64, 56),
        "aurixon-knob-48.svg": knob_svg(64, 48),
        "switch-on.svg": switch_svg(True), "switch-off.svg": switch_svg(False),
        "localtab-on.svg": local_tab_svg(True), "localtab-off.svg": local_tab_svg(False),
    }
    sizes = {
        "aurixon-knob.svg": (64, 64 * 64),
        "aurixon-knob-56.svg": (56, 56 * 64),
        "aurixon-knob-48.svg": (48, 48 * 64),
        "switch-on.svg": (88, 48), "switch-off.svg": (88, 48),
        "localtab-on.svg": (108, 48), "localtab-off.svg": (108, 48),
    }
    for page in pages:
        name = "bg-%d-%d.svg" % (page["fn"], page["sub"])
        art[name] = page_background(page)
        sizes[name] = (1280, 628)
    for name, svg in art.items():
        write_svg(name, svg)
    return pages, art, sizes


# ===========================================================================
# Touch paged control surface (VOICE / EFFECTS / MATRIX / ADVANCE / LEGACY)
# ===========================================================================


def param_handle(param_id):
    return "Parameter %d" % param_index(param_id)


def panel_gate(handle, index, count):
    return "IndexedEnabling/%d/%d/%s" % (index, count, handle)


def hit_button(x, y, w, h, handle, button_id, count, gate=None, name="hit"):
    return simple_entry(name, "Button", {
        "version": 2, "onImage": "hit.png", "offImage": "hit.png",
        "buttonId": button_id, "numButtonsInGroup": count,
        "handleName": handle, "gestureBehaviour": "Instant",
    }, (x, y, w, h), focus="Yes", invalid="Hide", gate=gate)


def param_tab_button(x, y, w, h, param_id, button_id, count, gate=None):
    return simple_entry("param tab", "Button", {
        "version": 2, "onImage": "ptab-on.png", "offImage": "ptab-off.png",
        "buttonId": button_id, "numButtonsInGroup": count,
        "handleName": param_handle(param_id), "gestureBehaviour": "Instant",
    }, (x, y, w, h), focus="Yes", invalid="Hide", gate=gate)


def slider_entry(name, param_id, bounds, gate=None, bipolar=False, vertical=True):
    return simple_entry(name, "Slider", {
        "version": 2, "sliderType": "ColourBar",
        "direction": "Vertical" if vertical else "Horizontal",
        "backgroundColour": "ff151a15", "outlineColour": "ff3a473a",
        "valueColour": "ffb5ff3b", "isBipolar": bipolar,
        "handleName": param_handle(param_id),
    }, bounds, focus="Yes", invalid="Hide", gate=gate)


def close_button(handle, count, gate):
    return hit_button(24, 46, 96, 48, handle, 0, count, gate=gate, name="close")


def single_env_page(number):
    p = "env_%d_" % number
    main = {"name": "ADSR", "row_start": [1, 1, 1, 1], "cols": [
        [(p + "delay", "Delay"), (p + "attack", "Attack"), (p + "hold", "Hold")],
        [(p + "decay", "Decay"), (p + "sustain", "Sustain"), (p + "release", "Release")],
        [], [],
    ]}
    curve = {"name": "CURVE", "row_start": [1, 1, 1, 1], "cols": [
        [(p + "attack_power", "Attack Curve"), (p + "decay_power", "Decay Curve"),
         (p + "release_power", "Release Curve")],
        [(p + "attack", "Attack"), (p + "decay", "Decay"), (p + "release", "Release")],
        [], [],
    ]}
    return page("ENV %d" % number, "ENV %d / ENVELOPE" % number, [main, curve], graphs=[
        {"kind": "envelope", "x": 24, "y": 98, "w": 1000, "h": 116,
         "handles": [p + s for s in ("attack", "decay", "sustain", "release")],
         "title": "ENV %d / ADSR" % number},
    ])


def single_lfo_page(number):
    p = "lfo_%d_" % number
    return page("LFO %d" % number, "LFO %d / SHAPE" % number, [{
        "name": "MAIN", "row_start": [1, 1, 1, 1],
        "cols": [
            [(p + "frequency", "Rate"), (p + "sync", "Sync"), (p + "tempo", "Tempo")],
            [(p + "fade_time", "Fade In"), (p + "phase", "Phase"), (p + "stereo", "Stereo")],
            [(p + "delay_time", "Delay"), (p + "sync_type", "Sync Type"), (p + "smooth_mode", "Smooth On")],
            [(p + "smooth_time", "Smooth Time"), (p + "keytrack_transpose", "Key Transp"),
             (p + "keytrack_tune", "Key Tune")],
        ],
    }], graphs=[{"kind": "plot", "x": 24, "y": 98, "w": 1000, "h": 116,
                 "param": "ui_lfo_plot_%d" % number, "title": "LFO %d / SHAPE" % number}])


def wt_editor_bg():
    pg = {"fn": 0, "title": "WAVETABLE EDITOR", "panel_index": 1,
          "local_tabs": ["2D", "3D", "SAMPLE"]}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
             svg_rect(0, 0, 1280, 628, "#080d12")]
    header_svg(parts, pg)
    local_tab_labels(parts, pg)
    parts.extend([
        svg_rect(40, 112, 712, 342, PANEL_DARK, EDGE, 1, 8),
        svg_text(54, 140, "FRAME STACK / WAVETABLE", 22, MUTED, 600, spacing=0.6),
        svg_rect(768, 98, 232, 116, PANEL, EDGE, 1, 6),
        svg_rect(768, 222, 232, 116, PANEL, EDGE, 1, 6),
        svg_text(786, 360, "TARGET", 22, MUTED, 600),
        svg_rect(46, 470, 700, 48, PANEL, EDGE, 1, 6),
        svg_text(54, 500, "FRAME", 22, MUTED, 600),
    ])
    for index in range(5):
        x = 766 + index * 46 + 24
        parts.append(svg_text(x, 396, "%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
    for slice in range(5):
        parts.append(svg_rect(96, 156 + slice * 56, 640, 46, PANEL, "#16252e", 1, 4))
    parts.append(svg_text(54, 464, "FRAME", 22, MUTED, 600))
    parts.append("</svg>")
    return "".join(parts)


def lfo_editor_bg():
    pg = {"fn": 3, "title": "LFO SHAPE EDITOR", "panel_index": 1}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
             svg_rect(0, 0, 1280, 628, "#080d12")]
    header_svg(parts, pg)
    parts.extend([
        svg_rect(40, 126, 712, 300, PANEL_DARK, EDGE, 1, 8),
        svg_text(54, 152, "LIVE LFO SHAPE", 22, MUTED, 600, spacing=0.6),
        svg_rect(768, 98, 232, 116, PANEL, EDGE, 1, 6),
        svg_rect(768, 222, 232, 116, PANEL, EDGE, 1, 6),
        svg_text(24, 458, "DRAW LFO / 16 POINTS", 22, MUTED, 600, spacing=0.6),
    ])
    for index in range(8):
        x = 560 + index * 55
        parts.append(svg_text(x + 27, 82, "L%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
    parts.append("</svg>")
    return "".join(parts)


def simple_home_bg(fn, title, cards, subtitle=""):
    """Hub background. cards = [(x,y,w,h,label,small), ...]"""
    pg = {"fn": fn, "title": title, "panel_index": 0}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
             svg_rect(0, 0, 1280, 628, "#080d12")]
    header_svg(parts, pg)
    if subtitle:
        parts.append(svg_text(24, 130, subtitle, 22, MUTED, 500))
    for x, y, w, h, label, small in cards:
        parts.append(svg_rect(x, y, w, h, PANEL, EDGE, 1, 8))
        parts.append(svg_text(x + 18, y + 34, label, 26, TEXT, 700, spacing=0.5))
        if small:
            parts.append(svg_text(x + 18, y + 62, small, 22, MUTED, 500))
    parts.append("</svg>")
    return "".join(parts)


def library_bg():
    pg = {"fn": 4, "title": "LEGACY / PRESET LIBRARY", "panel_index": 0}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
             svg_rect(0, 0, 1280, 628, "#080d12")]
    header_svg(parts, pg)
    parts.extend([
        svg_text(24, 124, "PRESET is a file browser: it lists the 15 factory .aurixon files plus every .aurixon in Content/User/Presets.", 22, MUTED),
        svg_text(24, 154, "Choose a file to load it. SAVE overwrites the selected user file (factory files are never touched).", 22, MUTED),
        svg_text(24, 198, "SAVE AS NEW writes a new User/Presets/<name>.aurixon with an unused suffix and selects it;", 22, MUTED),
        svg_text(24, 228, "DELETE removes the selected user file. RESCAN rebuilds the menu after copying files from a computer.", 22, MUTED),
        svg_text(24, 286, "There are no fixed preset slots: file names come from the actual files on disk.", 22, MUTED),
        svg_text(24, 338, "Imported wavetables, LFO shapes, samples, SoundFonts and tunings are loaded from", 22, MUTED),
        svg_text(24, 368, "Content/User/Wavetables, LFOs, Samples, Soundfonts and Tuning respectively.", 22, MUTED),
        svg_text(24, 420, "WAVETABLE EDITOR: VOICE > tap the live wavetable graph.", 22, ACCENT, 600),
        svg_text(24, 452, "LFO SHAPE EDITOR & FILES/TUNING: ADVANCE hub > near the bottom.", 22, ACCENT, 600),
    ])
    parts.append("</svg>")
    return "".join(parts)


def voice_home_bg():
    pg = {"fn": 0, "title": "VOICE / PERFORMANCE", "panel_index": 0}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
             svg_rect(0, 0, 1280, 628, "#080d12")]
    header_svg(parts, pg)
    parts.extend([
        svg_rect(12, 90, 176, 504, PANEL_DARK, EDGE, 1, 8),
        svg_rect(192, 90, 472, 500, PANEL_DARK, EDGE, 1, 8),
        svg_rect(664, 90, 336, 214, PANEL_DARK, EDGE, 1, 8),
        svg_rect(664, 310, 336, 206, PANEL_DARK, EDGE, 1, 8),
        svg_rect(200, 144, 456, 96, PANEL, EDGE, 1, 6),
        svg_text(208, 116, "OSC 1 / LIVE WAVETABLE", 22, MUTED, 600, spacing=0.6),
        svg_rect(670, 144, 324, 58, PANEL, EDGE, 1, 5),
        svg_rect(670, 360, 324, 54, PANEL, EDGE, 1, 5),
        svg_text(450, 136, "TAP GRAPH TO EDIT", 22, MUTED, 500),
    ])
    plot_grid(parts, 206, 162, 436, 64)
    plot_grid(parts, 670, 360, 324, 54)
    for index in range(5):
        x = 354 + index * 60
        parts.append(svg_text(x + 29, 82, "OSC%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
    for index in range(6):
        x = 668 + index * 55
        parts.append(svg_text(x + 26, 126, "E%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
    for index in range(4):
        x = 668 + index * 82
        parts.append(svg_text(x + 40, 344, "LFO %d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
    parts.append("</svg>")
    return "".join(parts)


def effects_home_bg():
    cards = []
    names = ["CHORUS", "COMPRESSOR", "DELAY", "EQ", "FX FILTER", "DISTORTION", "FLANGER", "PHASER", "REVERB"]
    for index, name in enumerate(names):
        col, row = index % 3, index // 3
        cards.append((24 + col * 328, 112 + row * 146, 312, 128, name, "Tap to edit all parameters"))
    return simple_home_bg(1, "EFFECTS / RACK", cards, "")


def advance_home_bg():
    cards = []
    names = ["FILTER 1", "FILTER 2", "FILTER 3", "FILTER 4",
             "ENV 1-2", "ENV 3-4", "ENV 5-6",
             "LFO 1-2", "LFO 3-4", "LFO 5-6", "LFO 7-8",
             "RANDOM LFO", "ARPEGGIATOR", "SAMPLER 1", "SAMPLER 2", "SAMPLER 3",
             "LFO EDITOR", "FILES / TUNING"]
    for index, name in enumerate(names):
        col, row = index % 3, index // 3
        cards.append((24 + col * 328, 96 + row * 84, 312, 72, name, ""))
    return simple_home_bg(3, "ADVANCE / MODULES", cards, "")


def voice_home_controls(handle, idx, count, gate):
    controls = [image_entry("skin-background", "bg-%d-%d.png" % (0, idx), (0, 0, 1280, 628), gate=gate)]
    controls.append(simple_entry("preset-display", "Label", {
        "version": 1, "textStyle": text_style(22, "ffeef2ed"), "type": "Value",
        "handleName": param_handle("factory_preset"),
    }, (814, 12, 186, 32), gate=gate))
    def add(param_id, label, x, y, w, h, family):
        controls.append(slot_entry(param_id, label, x, y, w, h, family=family, gate=gate))
    for i in range(8):
        add("macro_control_%d" % (i + 1), None, 16, 96 + i * 62, 168, 62, "rail")
    controls.append(plot_entry("home-osc1", "ui_osc_wave_1", (206, 162, 436, 64), gate=gate))
    controls.append(hit_button(206, 150, 436, 84, handle, 6, count, gate))
    center = [
        [("osc_1_level", "Level"), ("osc_1_pan", "Pan"), ("osc_1_tune", "Tune"), ("osc_1_wave_frame", "Frame")],
        [("osc_1_unison_voices", "Unison"), ("osc_1_unison_detune", "Detune"),
         ("osc_1_distortion_amount", "Distort"), ("osc_1_spectral_morph_amount", "Morph")],
        [("factory_preset", "Preset"), ("volume", "Volume"),
         ("effect_chain_bypass", "FX Bypass"), ("effect_chain_mix", "FX Mix")],
    ]
    for row, entries in enumerate(center):
        for col, (param_id, label) in enumerate(entries):
            add(param_id, label, 200 + col * 116, 246 + row * 112, 108, 110, "compact")
    controls.append(simple_entry("home-env1", "Envelope",
                                 envelope_data(["env_1_attack", "env_1_decay", "env_1_sustain", "env_1_release"],
                                               "ENV 1", compact=True),
                                 (670, 144, 324, 58), focus="Yes", invalid="Hide", gate=gate))
    controls.append(plot_entry("home-lfo1", "ui_lfo_plot_1", (670, 360, 324, 54), gate=gate))
    for col, (param_id, label) in enumerate([
            ("env_1_attack", "Attack"), ("env_1_decay", "Decay"),
            ("env_1_sustain", "Sustain"), ("env_1_release", "Release")]):
        add(param_id, label, 668 + col * 84, 208, 80, 94, "mini")
    for col, (param_id, label) in enumerate([
            ("lfo_1_frequency", "Rate"), ("lfo_1_sync", "Sync"),
            ("lfo_1_tempo", "Tempo"), ("lfo_1_fade_time", "Fade In")]):
        add(param_id, label, 668 + col * 84, 420, 80, 94, "mini")
    for index in range(5):
        controls.append(hit_button(354 + index * 60, 50, 60, 48, handle, 1 + index, count, gate, "osc tab"))
    for index in range(6):
        controls.append(hit_button(668 + index * 55, 92, 55, 48, handle, 7 + index, count, gate, "env tab"))
    for index in range(4):
        controls.append(hit_button(668 + index * 82, 310, 82, 48, handle, 13 + index, count, gate, "lfo tab"))
    return controls


def advance_home_controls(handle, idx, count, gate):
    controls = [image_entry("skin-background", "bg-%d-%d.png" % (3, idx), (0, 0, 1280, 628), gate=gate),
                simple_entry("preset-display", "Label", {
                    "version": 1, "textStyle": text_style(22, "ffeef2ed"), "type": "Value",
                    "handleName": param_handle("factory_preset"),
                }, (814, 12, 186, 32), gate=gate)]
    for index in range(18):
        col, row = index % 3, index // 3
        controls.append(hit_button(24 + col * 328, 96 + row * 84, 312, 72, handle, index + 1, count, gate, "advance card"))
    return controls


def effects_home_controls(handle, idx, count, gate):
    controls = [image_entry("skin-background", "bg-%d-%d.png" % (1, idx), (0, 0, 1280, 628), gate=gate),
                simple_entry("preset-display", "Label", {
                    "version": 1, "textStyle": text_style(22, "ffeef2ed"), "type": "Value",
                    "handleName": param_handle("factory_preset"),
                }, (814, 12, 186, 32), gate=gate)]
    for index in range(9):
        col, row = index % 3, index // 3
        controls.append(hit_button(24 + col * 328, 112 + row * 146, 312, 128, handle, index + 1, count, gate, "effect card"))
    return controls


def wt_editor_controls(handle, idx, count, gate):
    controls = [image_entry("skin-background", "bg-%d-%d.png" % (0, idx), (0, 0, 1280, 628), gate=gate)]
    for view_index in range(3):
        x, y, w, h = local_tab_positions(3)[view_index]
        controls.append(local_button_entry(view_index, 3, x, y, w, h, gate=gate))
    controls.append(close_button(handle, count, gate))
    view_gates = [panel_gate(handle, idx, count), "IndexedEnabling/0/3/Local/3/view"]
    gate3d = [panel_gate(handle, idx, count), "IndexedEnabling/1/3/Local/3/view"]
    gate2d = [panel_gate(handle, idx, count), "IndexedEnabling/0/3/Local/3/view"]
    gateS = [panel_gate(handle, idx, count), "IndexedEnabling/2/3/Local/3/view"]
    controls.append(plot_entry("wt-2d", "ui_wt_plot", (58, 162, 680, 250), gate=gate2d))
    controls.append(plot_entry("wt-sample", "ui_wt_plot", (58, 162, 680, 250), gate=gateS))
    for slice in range(5):
        controls.append(plot_entry("wt-slice-%d" % slice, "ui_wt_slice_%d" % (slice + 1),
                                   (98, 158 + slice * 56, 636, 42), gate=gate3d))
    controls.append(slot_entry("ui_wt_file", "Import", 768, 98, 232, 116, gate=gate))
    controls.append(slot_entry("ui_wt_shape", "Shape", 768, 222, 232, 116, gate=gate))
    controls.append(slider_entry("wt-frame", "ui_wt_frame", (48, 470, 698, 48), gate=gate, vertical=False))
    for point in range(16):
        controls.append(slider_entry("wt-p%d" % point, "ui_wt_point_%d" % (point + 1),
                                     (24 + (point % 8) * 52, 520 + (point // 8) * 56, 48, 48),
                                     gate=gate, bipolar=True))
    for index in range(5):
        controls.append(param_tab_button(766 + index * 46, 364, 48, 48, "ui_wt_osc", index, 5, gate))
    return controls


def lfo_editor_controls(handle, idx, count, gate):
    controls = [image_entry("skin-background", "bg-%d-%d.png" % (3, idx), (0, 0, 1280, 628), gate=gate),
                close_button(handle, count, gate)]
    for index in range(8):
        controls.append(param_tab_button(560 + index * 55, 50, 55, 48, "ui_lfo_editor_lfo", index, 8, gate))
        controls.append(plot_entry("lfo-edit-%d" % index, "ui_lfo_plot_%d" % (index + 1),
                                   (58, 154, 680, 250),
                                   gate=[panel_gate(handle, idx, count),
                                         "IndexedEnabling/%d/8/%s" % (index, param_handle("ui_lfo_editor_lfo"))]))
    controls.append(slot_entry("ui_lfo_file", "Import", 768, 98, 232, 116, gate=gate))
    controls.append(slot_entry("ui_lfo_shape", "Shape", 768, 222, 232, 116, gate=gate))
    for point in range(16):
        controls.append(slider_entry("lfo-p%d" % point, "ui_lfo_point_%d" % (point + 1),
                                     (24 + (point % 8) * 52, 484 + (point // 8) * 56, 48, 48), gate=gate))
    return controls


def files_bg():
    pg = {"fn": 3, "title": "FILES / TUNING", "panel_index": 1}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
             svg_rect(0, 0, 1280, 628, "#080d12")]
    header_svg(parts, pg)
    notes = [
        "Copy your files into the plugin's Content/User folders, then choose them here.",
        "Samples: Content/User/Samples (.wav)      SoundFonts: Content/User/Soundfonts (.sf2)",
        "Tunings: Content/User/Tuning (.scl .kbm .tun)",
        "Samples load into the selected sampler; SoundFont replaces the active bank;",
        "tuning is saved with the project. Use the SoundFont module on the SMP 1 page to choose a program.",
        "Wavetables and LFO shapes have their own editors on the VOICE and ADVANCE pages.",
    ]
    for i, note in enumerate(notes):
        parts.append(svg_text(24, 250 + i * 40, note, 22, MUTED if i else TEXT, 500))
    parts.append("</svg>")
    return "".join(parts)


def files_controls(handle, idx, count, gate):
    controls = [image_entry("skin-background", "bg-%d-%d.png" % (3, idx), (0, 0, 1280, 628), gate=gate),
                close_button(handle, count, gate)]
    for i, (pid, label) in enumerate([
            ("ui_sample_target", "Sample Target"), ("ui_sample_file", "Load Sample"),
            ("ui_sf_file", "Load SoundFont"), ("ui_tuning_file", "Load Tuning")]):
        controls.append(slot_entry(pid, label, 24 + i * 248, 98, 232, 116, gate=gate))
    return controls


def library_controls(gate=None):
    controls = [image_entry("skin-background", "bg-4-0.png", (0, 0, 1280, 628), gate=gate),
                simple_entry("preset-display", "Label", {
                    "version": 1, "textStyle": text_style(22, "ffeef2ed"), "type": "Value",
                    "handleName": param_handle("factory_preset"),
                }, (814, 12, 186, 32), gate=gate)]
    for i, (pid, label) in enumerate([
            ("factory_preset", "Preset File"), ("ui_preset_action", "File Action")]):
        controls.append(slot_entry(pid, label, 24 + i * 248, 500, 232, 116, gate=gate))
    return controls


def standard_panel_components(p, handle, idx, count):
    gate = panel_gate(handle, idx, count)
    page_gate = gate
    controls = [image_entry("skin-background", "bg-%d-%d.png" % (p["fn"], p["sub"]), (0, 0, 1280, 628), gate=page_gate)]
    controls.append(simple_entry("preset-display", "Label", {
        "version": 1, "textStyle": text_style(22, "ffeef2ed"), "type": "Value",
        "handleName": param_handle("factory_preset"),
    }, (814, 12, 186, 32), gate=page_gate))
    if idx > 0:
        controls.append(close_button(handle, count, gate))
    view_count = len(p["views"])
    for view_index, (x, y, w, h) in enumerate(local_tab_positions(view_count)):
        if view_count > 1:
            controls.append(local_button_entry(view_index, view_count, x, y, w, h, gate=page_gate))
    for graph in p.get("graphs", []):
        gx, gy, gw, gh = graph["x"], graph["y"], graph["w"], graph["h"]
        if graph["kind"] == "plot":
            controls.append(plot_entry("graph-%s" % graph["param"], graph["param"],
                                       (gx + 6, gy + 30, gw - 12, gh - 36), gate=page_gate))
        else:
            controls.append(simple_entry("graph-envelope-%s" % graph["title"], "Envelope",
                                         envelope_data(graph["handles"], graph["title"]),
                                         (gx + 6, gy + 32, gw - 12, gh - 38),
                                         focus="Yes", invalid="Hide", gate=page_gate))
    for view_index, view in enumerate(p["views"]):
        gates = [page_gate]
        if view_count > 1:
            gates.append("IndexedEnabling/%d/%d/Local/%d/view" % (view_index, view_count, view_count))
        for col, entries in enumerate(view["cols"]):
            start = view["row_start"][col]
            for offset, (param_id, label) in enumerate(entries):
                row = start + offset
                controls.append(slot_entry(param_id, label, COL_X[col], ROW_Y[row],
                                           SLOT_W, SLOT_H, family="grid", gate=gates))
    return controls


# ---- original-style VOICE home (no macro rail; one OSC/ENV/LFO at a time)
def voice_home_bg():
    pg = {"fn": 0, "title": "VOICE / PERFORMANCE", "panel_index": 0}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
             svg_rect(0, 0, 1280, 628, BG)]
    header_svg(parts, pg)
    parts.extend([
        svg_rect(24, 90, 600, 504, PANEL_DARK, EDGE, 1, 8),
        svg_rect(640, 90, 360, 302, PANEL_DARK, EDGE, 1, 8),
        svg_rect(640, 398, 360, 200, PANEL_DARK, EDGE, 1, 8),
        svg_text(40, 124, "OSCILLATOR", 24, TEXT, 700, spacing=0.8),
        svg_text(654, 124, "ENV", 24, TEXT, 700, spacing=0.8),
        svg_text(654, 430, "LFO", 24, TEXT, 700, spacing=0.8),
        svg_rect(40, 148, 568, 170, PANEL, EDGE, 1, 6),
        svg_rect(648, 146, 344, 108, PANEL, EDGE, 1, 6),
        svg_rect(648, 448, 344, 60, PANEL, EDGE, 1, 6),
        svg_text(410, 304, "TAP GRAPH TO EDIT WAVETABLE", 22, MUTED, 600, "middle"),
    ])
    plot_grid(parts, 40, 152, 568, 166)
    plot_grid(parts, 650, 450, 340, 56)
    for index in range(5):
        parts.append(svg_text(360 + index * 52 + 26, 130, "%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
    for index in range(6):
        parts.append(svg_text(712 + index * 48 + 24, 126, "E%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
    for index in range(4):
        parts.append(svg_text(786 + index * 52 + 26, 432, "%d" % (index + 1), 22, "#e4e7ee", 600, "middle"))
    parts.append("</svg>")
    return "".join(parts)

def voice_home_controls(handle, idx, count, gate):
    controls = [image_entry("skin-background", "bg-%d-%d.png" % (0, idx), (0, 0, 1280, 628), gate=gate),
                simple_entry("preset-display", "Label", {
                    "version": 1, "textStyle": text_style(22, "ffeef0f5"), "type": "Value",
                    "handleName": param_handle("factory_preset"),
                }, (814, 12, 186, 32), gate=gate)]
    for index in range(5):
        controls.append(param_tab_button(360 + index * 52, 96, 52, 48, "ui_wt_osc", index, 5, gate))
    controls.append(hit_button(40, 148, 568, 170, handle, 6, count, gate, "graph edit"))
    layout = [
        [("osc_%d_level" % n, "Level"), ("osc_%d_pan" % n, "Pan"), ("osc_%d_tune" % n, "Tune"),
         ("osc_%d_transpose" % n, "Transpose"), ("osc_%d_on" % n, "Power")] for n in range(1, 6)
    ]
    for index, entries in enumerate(layout):
        osc_gate = [gate, "IndexedEnabling/%d/5/%s" % (index, param_handle("ui_wt_osc"))]
        controls.append(plot_entry("home-osc-%d" % (index + 1), "ui_osc_wave_%d" % (index + 1),
                                   (40, 152, 568, 166), gate=osc_gate))
        row2 = [
            ("osc_%d_wave_frame" % (index + 1), "Frame"),
            ("osc_%d_unison_voices" % (index + 1), "Unison"),
            ("osc_%d_unison_detune" % (index + 1), "Detune"),
            ("osc_%d_distortion_amount" % (index + 1), "Distort"),
            ("osc_%d_spectral_morph_amount" % (index + 1), "Morph"),
        ]
        for row, row_entries in enumerate([entries, row2]):
            for col, (param_id, label) in enumerate(row_entries):
                controls.append(slot_entry(param_id, label, 36 + col * 116, 330 + row * 114,
                                           108, 110, family="compact", gate=osc_gate))
    env_labels = ["Dly", "Hld", "Atk", "Dec", "Sus", "Rel"]
    env_keys = ["delay", "hold", "attack", "decay", "sustain", "release"]
    for index in range(6):
        env_gate = [gate, "IndexedEnabling/%d/6/Local/6/envTab" % index]
        controls.append(hit_button(712 + index * 48, 94, 48, 48, "Local/6/envTab", index, 6, gate, "env tab"))
        controls.append(simple_entry("home-env-%d" % (index + 1), "Envelope",
                                     envelope_data(["env_%d_%s" % (index + 1, k) for k in ("attack", "decay", "sustain", "release")],
                                                   "ENV %d" % (index + 1), compact=True),
                                     (650, 148, 340, 104), focus="Yes", invalid="Hide", gate=env_gate))
        for knob, (key, label) in enumerate(zip(env_keys, env_labels)):
            controls.append(slot_entry("env_%d_%s" % (index + 1, key), label,
                                       640 + knob * 60, 260, 60, 92, family="tiny", gate=env_gate))
    for index in range(4):
        lfo_gate = [gate, "IndexedEnabling/%d/4/Local/4/lfoTab" % index]
        controls.append(hit_button(786 + index * 52, 400, 52, 48, "Local/4/lfoTab", index, 4, gate, "lfo tab"))
        controls.append(plot_entry("home-lfo-%d" % (index + 1), "ui_lfo_plot_%d" % (index + 1),
                                   (650, 450, 340, 56), gate=lfo_gate))
        for knob, (param_id, label) in enumerate([
                ("lfo_%d_frequency" % (index + 1), "Rate"), ("lfo_%d_sync" % (index + 1), "Sync"),
                ("lfo_%d_tempo" % (index + 1), "Tempo"), ("lfo_%d_fade_time" % (index + 1), "Fade In")]):
            controls.append(slot_entry(param_id, label, 654 + knob * 84, 508, 80, 94,
                                       family="mini", gate=lfo_gate))
    return controls

# Extend the local component library with 60 px ENV knobs and a top master.
base_slots = slot_definitions
def slot_definitions():
    defs = base_slots()
    defs.append(("tiny_knob", make_knob_component(60, 92, 48, "aurixon-knob-48.png",
                                                   (0, 0, 60, 22), (0, 70, 60, 22), show_value=False)))
    defs.append(("tiny_menu", make_knob_component(60, 92, 48, "aurixon-knob-48.png",
                                                   (0, 0, 60, 22), (0, 70, 60, 22), menu=True, show_value=False)))
    return defs




def _bare_knob_component(menu=False):
    return component(overlay_actions("menu_overlay" if menu else "knob_overlay"), [
        focus_entry(64, 64),
        simple_entry("knob", "Knob", knob_data("aurixon-knob.png"), (0, 0, 64, 64)),
    ])


_base_slots_for_bare = slot_definitions
def slot_definitions():
    defs = _base_slots_for_bare()
    defs.append(("bare_knob", _bare_knob_component(False)))
    defs.append(("bare_menu", _bare_knob_component(True)))
    return defs


def voice_home_bg():
    pg = {"fn": 0, "title": "VOICE / PERFORMANCE", "panel_index": 0}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
             svg_rect(0, 0, 1280, 628, BG)]
    header_svg(parts, pg)
    parts.extend([
        svg_rect(24, 90, 776, 504, PANEL_DARK, EDGE, 1, 8),
        svg_rect(816, 90, 440, 260, PANEL_DARK, EDGE, 1, 8),
        svg_rect(816, 362, 440, 232, PANEL_DARK, EDGE, 1, 8),
        svg_text(44, 124, "OSCILLATOR", 24, TEXT, 700, spacing=0.8),
        svg_text(836, 124, "ENVELOPE", 24, TEXT, 700, spacing=0.8),
        svg_text(836, 396, "LFO", 24, TEXT, 700, spacing=0.8),
        svg_rect(40, 148, 744, 154, PANEL, EDGE, 1, 6),
        svg_rect(832, 148, 408, 94, PANEL, EDGE, 1, 6),
        svg_rect(832, 424, 408, 78, PANEL, EDGE, 1, 6),
    ])
    plot_grid(parts, 40, 152, 744, 150)
    plot_grid(parts, 832, 426, 408, 74)
    for index in range(3):
        parts.append(svg_text(1044 + index * 64 + 32, 130, "ENV %d" % (index + 1), 20, "#e4e7ee", 600, "middle"))
    for index in range(4):
        parts.append(svg_text(1000 + index * 60 + 30, 400, "LFO %d" % (index + 1), 20, "#e4e7ee", 600, "middle"))
    for index, label in enumerate(["DELAY", "HOLD", "ATTACK", "DECAY", "SUSTAIN", "RELEASE"]):
        parts.append(svg_text(844 + index * 66 + 32, 338, label, 14, MUTED, 600, "middle"))
    for index, label in enumerate(["RATE", "SYNC", "TEMPO", "FADE"]):
        parts.append(svg_text(912 + index * 90 + 32, 590, label, 14, MUTED, 600, "middle"))
    parts.append("</svg>")
    return "".join(parts)


def voice_home_controls(handle, idx, count, gate):
    controls = [image_entry("skin-background", "bg-%d-%d.png" % (0, idx), (0, 0, 1280, 628), gate=gate),
                simple_entry("preset-display", "Label", {
                    "version": 1, "textStyle": text_style(22, "ffeef0f5"), "type": "Value",
                    "handleName": param_handle("factory_preset"),
                }, (814, 12, 186, 32), gate=gate)]
    count_handle = param_handle("ui_osc_count")
    for index in range(5):
        tab_x = 448 + index * 48
        tab_gate = [gate, "RangedEnabling/%d/4/5/%s" % (index, count_handle)]
        controls.append(image_entry("osc-tab-label-%d" % index, "osctab-%d.png" % (index + 1), (tab_x, 96, 48, 48), gate=tab_gate))
        controls.append(param_tab_button(tab_x, 96, 48, 48, "ui_wt_osc", index, 5, tab_gate))
    plus_gate = [gate, "RangedEnabling/0/3/5/%s" % count_handle]
    controls.append(image_entry("osc-add-label", "osctab-plus.png", (688, 96, 48, 48), gate=plus_gate))
    controls.append(hit_button(688, 96, 48, 48, param_handle("ui_osc_add"), 1, 1, plus_gate, "osc add"))
    minus_gate = [gate, "RangedEnabling/1/4/5/%s" % count_handle]
    controls.append(image_entry("osc-del-label", "osctab-minus.png", (736, 96, 48, 48), gate=minus_gate))
    controls.append(hit_button(736, 96, 48, 48, param_handle("ui_osc_delete"), 1, 1, minus_gate, "osc delete"))
    controls.append(hit_button(40, 148, 744, 154, handle, 6, count, gate, "graph edit"))
    for index in range(5):
        osc_gate = [gate, "IndexedEnabling/%d/5/%s" % (index, param_handle("ui_wt_osc"))]
        n = index + 1
        controls.append(plot_entry("home-osc-%d" % n, "ui_osc_wave_%d" % n, (40, 152, 744, 150), gate=osc_gate))
        row1 = [("osc_%d_level" % n, "Level"), ("osc_%d_pan" % n, "Pan"), ("osc_%d_tune" % n, "Tune"),
                ("osc_%d_transpose" % n, "Transpose"), ("osc_%d_on" % n, "Power")]
        row2 = [("osc_%d_wave_frame" % n, "Frame"), ("osc_%d_unison_voices" % n, "Unison"),
                ("osc_%d_unison_detune" % n, "Detune"), ("osc_%d_distortion_amount" % n, "Distort")]
        for col, (param_id, label) in enumerate(row1):
            controls.append(slot_entry(param_id, label, 40 + col * 148, 320, 108, 110,
                                       family="compact", gate=osc_gate))
        for col, (param_id, label) in enumerate(row2):
            controls.append(slot_entry(param_id, label, 184 + col * 116, 450, 108, 110,
                                       family="compact", gate=osc_gate))
    for index in range(3):
        env_gate = [gate, "IndexedEnabling/%d/3/Local/3/envTab" % index]
        controls.append(hit_button(1044 + index * 64, 96, 64, 48, "Local/3/envTab", index, 3, gate, "env tab"))
        n = index + 1
        controls.append(simple_entry("home-env-%d" % n, "Envelope",
                                     envelope_data(["env_%d_%s" % (n, k) for k in ("attack", "decay", "sustain", "release")],
                                                   "ENV %d" % n, compact=True),
                                     (832, 148, 408, 94), focus="Yes", invalid="Hide", gate=env_gate))
        for knob, key in enumerate(["delay", "hold", "attack", "decay", "sustain", "release"]):
            controls.append(slot_entry("env_%d_%s" % (n, key), "", 844 + knob * 66, 254, 64, 64,
                                       family="bare", gate=env_gate))
    for index in range(4):
        lfo_gate = [gate, "IndexedEnabling/%d/4/Local/4/lfoTab" % index]
        controls.append(hit_button(744 + index * 60, 366, 60, 48, "Local/4/lfoTab", index, 4, gate, "lfo tab"))
        n = index + 1
        controls.append(plot_entry("home-lfo-%d" % n, "ui_lfo_plot_%d" % n, (832, 426, 408, 74), gate=lfo_gate))
        for knob, (param_id, label) in enumerate([
                ("lfo_%d_frequency" % n, "Rate"), ("lfo_%d_sync" % n, "Sync"),
                ("lfo_%d_tempo" % n, "Tempo"), ("lfo_%d_fade_time" % n, "Fade In")]):
            controls.append(slot_entry(param_id, "", 912 + knob * 90, 510, 64, 64,
                                       family="bare", gate=lfo_gate))
    return controls



def mpe_bg():
    pg = {"fn": 5, "title": "", "panel_index": 0}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
             svg_rect(0, 0, 1280, 628, BG)]
    header_svg(parts, pg)
    parts.extend([
        svg_rect(16, 68, 452, 288, PANEL_DARK, EDGE, 1, 0),
        svg_rect(16, 368, 452, 244, PANEL_DARK, EDGE, 1, 0),
        svg_rect(484, 68, 780, 406, PANEL_DARK, EDGE, 1, 0),
        svg_rect(484, 486, 780, 126, PANEL_DARK, EDGE, 1, 0),
        svg_text(34, 98, "MPE ZONE", 22, TEXT, 700, spacing=1.2),
        svg_text(34, 398, "PRESSURE & SLIDE", 22, TEXT, 700, spacing=1.2),
        svg_text(502, 98, "NOTE EXPRESSION", 22, TEXT, 700, spacing=1.2),
        svg_text(502, 516, "EXPRESSION MAPPING", 18, MUTED, 600, spacing=1.0),
    ])
    # timeline: notes and expression lanes (static overview, parameter lanes are on the live engine side)
    for i,(x,w,label,row) in enumerate([(92,168,"C3",0),(300,208,"E3",1),(476,190,"G3",0)]):
        parts.append(svg_rect(484+x, 136+row*26, w, 20, "#15200d" if i==2 else "#101410", ACCENT if i==2 else "#5c6a5d", 1, 0))
        parts.append(svg_text(484+x+8, 151+row*26, label, 12, ACCENT if i==2 else "#c6cec6", 600))
    for i,(label) in enumerate(["PITCH BEND","PRESSURE","SLIDE / CC74"]):
        top=214+i*72
        parts.append(svg_line(484,top,1264,top,"#1c231c"))
        parts.append(svg_text(500,top+26,label,12,"#c6cec6",600,spacing=0.8))
        pts=[]
        vals=[[0.5,0.56,0.67,0.82,0.7,0.55,0.4,0.46,0.58,0.72,0.74,0.64,0.52,0.5],
              [0.18,0.3,0.62,0.82,0.7,0.58,0.42,0.55,0.74,0.88,0.72,0.48,0.3,0.16],
              [0.35,0.38,0.46,0.55,0.62,0.72,0.64,0.54,0.6,0.7,0.78,0.7,0.6,0.52]][i]
        for j,v in enumerate(vals):
            pts.append((584+j/(len(vals)-1)*656, top+10+(1-v)*42))
        parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2" stroke-linejoin="round"/>' % (" ".join("%.1f,%.1f"%p for p in pts), ACCENT if i<2 else "#aab2ab"))
        parts.append(svg_line(584+0.62*656,top+6,584+0.62*656,top+58,"#5f6a60"))
    parts.append(svg_text(584, 452, "MEMBER EXPRESSION OVERVIEW", 16, DIM, 500, spacing=1.0))
    # mapping cells
    for i,(a,b,sub) in enumerate([("PITCH","±48 st BEND","PER NOTE"),("PRESSURE","AFTERTOUCH","PER NOTE"),("SLIDE","CC74 TIMBRE","PER NOTE"),("ZONE","LOWER 1–15","MASTER CH 1")]):
        x=500+i*186
        parts.append(svg_rect(x, 534, 176, 62, "#0b0e0b", "#1c231c", 1, 0))
        parts.append(svg_text(x+10, 562, a, 12, MUTED, 600, spacing=1.0))
        parts.append(svg_text(x+10, 580, b, 14, TEXT, 600, spacing=0.8))
        parts.append(svg_text(x+10, 592, sub, 9, DIM, 500, spacing=1.0))
    parts.append("</svg>")
    return "".join(parts)


def mpe_controls(gate=None):
    controls = [image_entry("skin-background", "bg-5-0.png", (0, 0, 1280, 628), gate=gate),
                simple_entry("preset-display", "Label", {"version": 1, "textStyle": text_style(22, "ffeef6f8"), "type": "Value",
                "handleName": param_handle("factory_preset")}, (814, 12, 186, 32), gate=gate)]
    for i,(pid,label) in enumerate([("mpe_on","MPE On"),("mpe_zone","Zone"),("mpe_bend_range","Bend Range"),
                                    ("mpe_channels","Channels"),("mpe_lock","Param Lock"),("mpe_perf_lock","Perf Lock")]):
        r,c = divmod(i,3)
        controls.append(slot_entry(pid, label, 36+c*124, 126+r*108, 108, 110, family="compact", gate=gate))
    for i,(pid,label) in enumerate([("mpe_press_on","Press On"),("mpe_slide_on","Slide On")]):
        controls.append(slot_entry(pid, label, 36+i*124, 440, 108, 110, family="compact", gate=gate))
    return controls


def build():

    # ---- panel inventory ------------------------------------------------
    voice_panels = [{"kind": "voice_home", "fn": 0, "sub": 0, "title": "VOICE / PERFORMANCE"}]
    for number in range(1, 6):
        p = osc_page(number); p["fn"] = 0; p["sub"] = number
        voice_panels.append({"kind": "standard", "fn": 0, "sub": number, "spec": p})
    voice_panels.append({"kind": "wt_editor", "fn": 0, "sub": 6, "title": "WAVETABLE EDITOR"})
    for number in range(1, 7):
        p = single_env_page(number); p["fn"] = 0; p["sub"] = 6 + number
        voice_panels.append({"kind": "standard", "fn": 0, "sub": 6 + number, "spec": p})
    for number in range(1, 5):
        p = single_lfo_page(number); p["fn"] = 0; p["sub"] = 12 + number
        voice_panels.append({"kind": "standard", "fn": 0, "sub": 12 + number, "spec": p})

    all_effects = build_pages()
    by_name = {p["name"]: p for p in all_effects}
    dist_pages = [p for p in all_effects if p["name"] == "DISTFLNG"]
    dist_view = dist_pages[0]["views"][0] if dist_pages else None
    flanger_view = dist_pages[0]["views"][1] if dist_pages and len(dist_pages[0]["views"]) > 1 else None
    effects_specs = [
        ("CHORUS", by_name["CHORUS"]), ("COMP", by_name["COMP"]), ("DELAY", by_name["DELAY"]),
        ("EQ", by_name["EQ"]), ("FXFLT", by_name["FXFLT"]),
        ("DISTORTION", page("DISTORTION", "DISTORTION / DRIVE & FILTER", [dist_view])),
        ("FLANGER", page("FLANGER", "FLANGER / MODULATION", [flanger_view])),
        ("PHASER", by_name["PHASER"]), ("REVERB", by_name["REVERB"]),
    ]
    effects_panels = [{"kind": "effects_home", "fn": 1, "sub": 0, "title": "EFFECTS / RACK"}]
    for index, (name, p) in enumerate(effects_specs):
        p = dict(p); p["fn"] = 1; p["sub"] = index + 1
        effects_panels.append({"kind": "standard", "fn": 1, "sub": index + 1, "spec": p})

    advance_panels = [{"kind": "advance_home", "fn": 3, "sub": 0, "title": "ADVANCE / MODULES"}]
    adv_specs = []
    adv_specs.extend(filter_page(n) for n in range(1, 5))
    adv_specs.extend(envelope_page(n) for n in (1, 3, 5))
    adv_specs.extend(lfo_page(n) for n in (1, 3, 5, 7))
    adv_specs.append(random_views())
    adv_specs.append(arp_views())
    adv_specs.extend(sampler_page(n) for n in (1, 2, 3))
    for index, p in enumerate(adv_specs):
        p = dict(p); p["fn"] = 3; p["sub"] = index + 1
        advance_panels.append({"kind": "standard", "fn": 3, "sub": index + 1, "spec": p})
    advance_panels.append({"kind": "lfo_editor", "fn": 3, "sub": 17, "title": "LFO SHAPE EDITOR"})
    advance_panels.append({"kind": "files", "fn": 3, "sub": 18, "title": "FILES / TUNING"})

    matrix_p = matrix_views(); matrix_p["fn"] = 2; matrix_p["sub"] = 0
    matrix_p["title"] = "MODULATION MATRIX"

    tab_defs = [
        {"fn": 0, "name": "VOICE", "title": "VOICE", "handle": "ui_voice_panel", "panels": voice_panels},
        {"fn": 1, "name": "EFFECTS", "title": "EFFECTS", "handle": "ui_effects_panel", "panels": effects_panels},
        {"fn": 2, "name": "MATRIX", "title": "MATRIX", "handle": None,
         "panels": [{"kind": "matrix", "fn": 2, "sub": 0, "title": "MODULATION MATRIX"}]},
        {"fn": 3, "name": "ADVANCE", "title": "ADVANCE", "handle": "ui_advance_panel", "panels": advance_panels},
        {"fn": 4, "name": "AFTERTOUCH", "title": "AFTERTOUCH", "handle": None,
         "panels": [{"kind": "aftertouch", "fn": 4, "sub": 0, "title": "AFTERTOUCH"}]},
        {"fn": 5, "name": "ABOUT", "title": "ABOUT", "handle": None,
         "panels": [{"kind": "about", "fn": 5, "sub": 0, "title": "ABOUT"}]},
    ]
    qlink_maps = {
        0: ["osc_1_level", "osc_1_pan", "osc_1_tune", "osc_1_transpose",
            "osc_1_on", "osc_1_unison_voices", "osc_1_unison_detune", "osc_1_distortion_amount",
            "env_1_attack", "env_1_decay"],
        1: ["compressor_mix", "compressor_attack", "compressor_release", "compressor_high_gain",
            "reverb_dry_wet", "reverb_decay_time", "reverb_size", "reverb_delay",
            "eq_low_gain", "eq_band_gain", "eq_high_gain", "delay_dry_wet"],
        2: [("modulation_%d_amount" % (i + 1)) for i in range(8)] +
           [("modulation_%d_bypass" % (i + 1)) for i in range(8)],
        4: ["ui_at_on", "ui_at_1_dest", "ui_at_1_amount", "ui_at_2_dest", "ui_at_2_amount",
            "ui_at_3_dest", "ui_at_3_amount"],
        3: ["filter_1_cutoff", "filter_1_resonance", "filter_1_drive", "filter_1_on",
            "filter_2_cutoff", "filter_2_resonance", "filter_2_drive", "filter_2_on",
            "voice_amplitude", "volume", "effect_chain_mix", "effect_chain_bypass",
            "pitch_bend_range"],
        5: [],
    }
    matrix_p["qlink_map"] = [p for p in qlink_maps[2][:16]]

    art = {
        "aurixon-knob.svg": knob_svg(64, 64),
        "aurixon-knob-56.svg": knob_svg(64, 56),
        "aurixon-knob-48.svg": knob_svg(64, 48),
        "switch-on.svg": switch_svg(True), "switch-off.svg": switch_svg(False),
        "localtab-on.svg": local_tab_svg(True), "localtab-off.svg": local_tab_svg(False),
        "ptab-on.svg": param_tab_svg(True),
        "ptab-off.svg": param_tab_svg(False),
        "hit.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"></svg>',
        "osctab-1.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><text x="24" y="32" fill="#e4e7ee" font-family="Roboto, Arial" font-size="22" font-weight="600" text-anchor="middle">1</text></svg>',
        "osctab-2.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><text x="24" y="32" fill="#e4e7ee" font-family="Roboto, Arial" font-size="22" font-weight="600" text-anchor="middle">2</text></svg>',
        "osctab-3.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><text x="24" y="32" fill="#e4e7ee" font-family="Roboto, Arial" font-size="22" font-weight="600" text-anchor="middle">3</text></svg>',
        "osctab-4.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><text x="24" y="32" fill="#e4e7ee" font-family="Roboto, Arial" font-size="22" font-weight="600" text-anchor="middle">4</text></svg>',
        "osctab-5.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><text x="24" y="32" fill="#e4e7ee" font-family="Roboto, Arial" font-size="22" font-weight="600" text-anchor="middle">5</text></svg>',
        "osctab-plus.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><text x="24" y="34" fill="#e4e7ee" font-family="Roboto, Arial" font-size="28" font-weight="600" text-anchor="middle">+</text></svg>',
        "osctab-minus.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><text x="24" y="34" fill="#63e6df" font-family="Roboto, Arial" font-size="28" font-weight="600" text-anchor="middle">-</text></svg>',
    }
    sizes = {
        "aurixon-knob.svg": (64, 64 * 64),
        "aurixon-knob-56.svg": (56, 56 * 64),
        "aurixon-knob-48.svg": (48, 48 * 64),
        "switch-on.svg": (88, 48), "switch-off.svg": (88, 48),
        "localtab-on.svg": (108, 48), "localtab-off.svg": (108, 48),
        "ptab-on.svg": (48, 48), "ptab-off.svg": (48, 48),
        "hit.svg": (16, 16),
        "osctab-1.svg": (48, 48), "osctab-2.svg": (48, 48), "osctab-3.svg": (48, 48),
        "osctab-4.svg": (48, 48), "osctab-5.svg": (48, 48),
        "osctab-plus.svg": (48, 48), "osctab-minus.svg": (48, 48),
    }
    art, sizes = design_ui.extra_art(art, sizes)
    tabs = []
    replacement_strings = {}
    for tab in tab_defs:
        controls = []
        handle = param_handle(tab["handle"]) if tab["handle"] else None
        count = len(tab["panels"])
        if handle:
            controls.append(image_entry("skin-background", "bg-%d-0.png" % tab["fn"], (0, 0, 1280, 628), gate=panel_gate(handle, 0, count)))
        for idx, panel in enumerate(tab["panels"]):
            kind = panel["kind"]
            if kind == "voice_home":
                bg = voice_home_bg()
                art["bg-0-0.svg"] = bg; sizes["bg-0-0.svg"] = (1280, 628)
                controls.extend(voice_home_controls(handle, idx, count, panel_gate(handle, idx, count)))
            elif kind == "advance_home":
                bg = advance_home_bg()
                art["bg-3-0.svg"] = bg; sizes["bg-3-0.svg"] = (1280, 628)
                controls.extend(advance_home_controls(handle, idx, count, panel_gate(handle, idx, count)))
            elif kind == "effects_home":
                bg = effects_home_bg()
                art["bg-1-0.svg"] = bg; sizes["bg-1-0.svg"] = (1280, 628)
                controls.extend(effects_home_controls(handle, idx, count, panel_gate(handle, idx, count)))
            elif kind == "wt_editor":
                art["bg-0-6.svg"] = wt_editor_bg(); sizes["bg-0-6.svg"] = (1280, 628)
                controls.extend(wt_editor_controls(handle, idx, count, panel_gate(handle, idx, count)))
            elif kind == "lfo_editor":
                art["bg-3-17.svg"] = lfo_editor_bg(); sizes["bg-3-17.svg"] = (1280, 628)
                controls.extend(lfo_editor_controls(handle, idx, count, panel_gate(handle, idx, count)))
            elif kind == "files":
                art["bg-3-18.svg"] = files_bg(); sizes["bg-3-18.svg"] = (1280, 628)
                controls.extend(files_controls(handle, idx, count, panel_gate(handle, idx, count)))
            elif kind == "library":
                art["bg-4-0.svg"] = library_bg(); sizes["bg-4-0.svg"] = (1280, 628)
                controls.extend(library_controls(None))
            elif kind == "mpe":
                art["bg-5-0.svg"] = mpe_bg(); sizes["bg-5-0.svg"] = (1280, 628)
                controls.extend(mpe_controls(None))
            elif kind == "aftertouch":
                art["bg-4-0.svg"] = design_ui.aftertouch_bg(); sizes["bg-4-0.svg"] = (1280, 628)
                controls.extend(design_ui.aftertouch_controls(None))
            elif kind == "about":
                art["bg-5-0.svg"] = design_ui.about_bg(); sizes["bg-5-0.svg"] = (1280, 628)
                controls.extend(design_ui.about_controls(None))
            elif kind == "matrix":
                controls.extend(design_ui.matrix_controls())
            elif kind == "standard_nogate":
                p = panel["spec"]
                p["panel_index"] = 0
                p["local_tabs"] = [v["name"] for v in p["views"]] if len(p["views"]) > 1 else []
                # Build without a panel gate.
                art["bg-%d-%d.svg" % (p["fn"], p["sub"])] = page_background(p)
                sizes["bg-%d-%d.svg" % (p["fn"], p["sub"])] = (1280, 628)
                controls.extend(standard_panel_components(p, None, 0, 1)) if False else None
                controls.append(image_entry("skin-background", "bg-%d-%d.png" % (p["fn"], p["sub"]), (0, 0, 1280, 628)))
                controls.append(simple_entry("preset-display", "Label", {
                    "version": 1, "textStyle": text_style(22, "ffeef2ed"), "type": "Value",
                    "handleName": param_handle("factory_preset"),
                }, (814, 12, 186, 32)))
                vc = len(p["views"])
                for vi, (x, y, w, h) in enumerate(local_tab_positions(vc)):
                    if vc > 1:
                        controls.append(local_button_entry(vi, vc, x, y, w, h))
                for vi, view in enumerate(p["views"]):
                    for col, entries in enumerate(view["cols"]):
                        start = view["row_start"][col]
                        for off, (pid, label) in enumerate(entries):
                            controls.append(slot_entry(pid, label, COL_X[col], ROW_Y[start + off], SLOT_W, SLOT_H,
                                                       family="grid",
                                                       gate=("IndexedEnabling/%d/%d/Local/%d/view" % (vi, vc, vc)) if vc > 1 else None))
            else:
                p = panel["spec"]
                p = dict(p); p["fn"] = panel["fn"]; p["sub"] = panel["sub"]; p["panel_index"] = idx
                if "title" in panel:
                    p["title"] = panel["title"]
                p["local_tabs"] = [v["name"] for v in p["views"]] if len(p["views"]) > 1 else []
                art["bg-%d-%d.svg" % (p["fn"], p["sub"])] = page_background(p)
                sizes["bg-%d-%d.svg" % (p["fn"], p["sub"])] = (1280, 628)
                controls.extend(standard_panel_components(p, handle, idx, count))
        tabs.append({
            "version": 1, "tabName": tab["name"], "fnKeyIndex": tab["fn"], "fnKeySubIndex": 0,
            "qlinkBoundsData": [], "componentDefinition": {
                "version": 2, "actions": [],
                "backgroundData": {"version": 1,
                                   "focussed": {"version": 1, "colour": "0", "image": ""},
                                   "unfocussed": {"version": 1, "colour": "0", "image": ""}},
                "ignoreMousePresses": False, "disableCoarseDataWheel": False,
                "componentsData": controls,
            },
        })
        # Replacement strings: walk all parameter handles referenced in this tab.
        import re
        seen = set()
        for match in re.finditer(r"Parameter (\d+)", json.dumps(tabs[-1])):
            index = int(match.group(1))
            if index in seen:
                continue
            seen.add(index)
            choices = choice_list(PARAMS[index]["id"])
            if choices is not None:
                replacement_strings[index] = list(choices)

    for p in [matrix_p]:
        choices = choice_list("factory_preset")
        replacement_strings[param_index("factory_preset")] = list(choices)

    local_defs = [{"key": key, "value": value} for key, value in slot_definitions()]
    local_defs += [{"key": key, "value": value} for key, value in overlay_definitions()]
    tui = {"pageData": {
        "version": 1,
        "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": local_defs},
        "replacementStrings": [{"key": "Parameter %d" % i, "value": s} for i, s in sorted(replacement_strings.items())],
        "info": {"version": 1, "type": "CompleteDescription"},
        "tabs": tabs,
    }}
    screen_maps = []
    for tab_index, tab in enumerate(tab_defs):
        qmap = {"Q-Link %d" % i: -1 for i in range(1, 17)}
        for qi, pid in enumerate(qlink_maps[tab_index], start=1):
            if qi <= 16 and pid in PARAM_BY_ID:
                qmap["Q-Link %d" % qi] = param_index(pid)
        screen_maps.append({"Tab": tab_index + 1, "SubTab": 1, "Bank Direction": "Column", "Q-Links": qmap})
    program_qlinks = [param_index(pid) for pid in (
        "macro_control_1", "macro_control_2", "macro_control_3", "macro_control_4",
        "macro_control_5", "macro_control_6", "macro_control_7", "macro_control_8",
        "volume", "voice_amplitude", "polyphony", "voice_transpose", "voice_tune",
        "effect_chain_bypass", "effect_chain_mix", "factory_preset")]
    qlinks = {"version": 4, "info": {"version": 1, "type": "CompleteDescription"},
              "Screen Mode Q-Links": {"version": 4, "map": screen_maps},
              "Program Mode Q-Links": {"Q-Link %d" % (i + 1): v for i, v in enumerate(program_qlinks)}}
    with open(os.path.join(ROOT, "TUI.json"), "w", encoding="utf-8", newline="\n") as file:
        file.write(dump_json(tui) + "\n")
    with open(os.path.join(ROOT, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as file:
        file.write(dump_json(qlinks) + "\n")
    import re as _re
    for name, svg in art.items():
        if name.startswith("bg-") and name.endswith(".svg"):
            svg = _re.sub(r'(<rect[^>]*width="1280"[^>]*height="628"[^>]*/>)',
                          r'\1<image href="ui-background.png" x="0" y="0" width="1280" height="628" preserveAspectRatio="xMidYMid slice" opacity="0.27"/>',
                          svg, count=1)
        write_svg(name, svg)
    return tab_defs, art, sizes


def dump_json(value, level=0):
    indent = "  " * level
    inner = "  " * (level + 1)
    if isinstance(value, Pairs):
        if not value.items:
            return "{}"
        pieces = [inner + json.dumps(key, ensure_ascii=False) + ": " + dump_json(item, level + 1)
                  for key, item in value.items]
        return "{\n" + ",\n".join(pieces) + "\n" + indent + "}"
    if isinstance(value, dict):
        if not value:
            return "{}"
        pieces = [inner + json.dumps(key, ensure_ascii=False) + ": " + dump_json(item, level + 1)
                  for key, item in value.items()]
        return "{\n" + ",\n".join(pieces) + "\n" + indent + "}"
    if isinstance(value, list):
        if not value:
            return "[]"
        pieces = [inner + dump_json(item, level + 1) for item in value]
        return "[\n" + ",\n".join(pieces) + "\n" + indent + "]"
    return json.dumps(value, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="rasterize SVG assets with Chrome/Edge")
    args = parser.parse_args()
    pages, art, sizes = build()
    print("wrote TUI.json, Q-Links.json: %d main tabs before the MPE sub-page" % len(pages))
    if args.render:
        only = os.environ.get("AURIXON_RENDER_ONLY", "").strip()
        for name in art:
            if only and not any(name.startswith(prefix) for prefix in only.split(",")):
                continue
            width, height = sizes[name]
            render_svg(name, width, height)
        print("rendered %d SVG assets" % len(art))


import design_ui  # noqa: E402  (design-strict pages; overrides the generators above)
design_ui.apply(globals())


if __name__ == "__main__":
    main()
