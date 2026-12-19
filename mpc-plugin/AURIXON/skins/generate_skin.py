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
ACCENT = "#b5ff3b"
TEXT = "#eef2ed"
MUTED = "#a8b1a8"
DIM = "#879287"
PANEL = "#101410"
PANEL_DARK = "#0c0f0c"
EDGE = "#283128"
FONT = "Roboto, Arial, sans-serif"

SCREEN_W, SCREEN_H = 1280, 628
COL_X = [24, 272, 520, 768]
ROW_Y = [98, 222, 346, 470]
SLOT_W, SLOT_H = 232, 116

FUNCTION_KEYS = ["VOICE", "FILTER", "MOD", "PLAY", "FX A", "FX B"]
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
    return page("ARP", "ARPEGGIATOR & CHORD", [arp, chord])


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
        parts.append(svg_line(x, yy, x + w, yy, "#1d241d"))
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
    cell = (right - left) / len(FUNCTION_KEYS)
    for i, name in enumerate(FUNCTION_KEYS):
        x = left + cell * (i + 0.5)
        color = ACCENT if i == fn else MUTED
        parts.append(svg_text("%.1f" % x, 36, name, 22, color, 700, "middle", 0.8))
        if i == fn:
            width = len(name) * 12 + 8
            parts.append(svg_rect("%.1f" % (x - width / 2), 50, width, 4, ACCENT, radius=2))
    parts.append(svg_text(716, 36, "PRESET", 22, MUTED, 600, spacing=0.8))
    parts.append(svg_line(708, 12, 708, 44, EDGE))
    parts.append(svg_text(24, 84, page["title"], 26, TEXT, 700, spacing=0.6))


def local_tab_labels(parts, page):
    if not page.get("local_tabs"):
        return
    for i, ((x, y, w, h), label) in enumerate(zip(local_tab_positions(len(page["local_tabs"])), page["local_tabs"])):
        parts.append(svg_text(x + w / 2, y + 31, label, 22, "#d6ddd6" if i == 0 else "#aab3aa", 600, "middle"))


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
        svg_rect(0, 0, 1280, 628, "#090b09"),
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
            parts.append(svg_rect(gx + 6, gy + 30, gw - 12, gh - 36, "#0a0d0a", "#1d241d", 1, 4))
    parts.append("</svg>")
    return "".join(parts)


def voice_background(page):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
        svg_rect(0, 0, 1280, 628, "#090b09"),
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
        angle = math.radians(-135 + frame / (frame_count - 1) * 270)
        pointer_x = cx + math.cos(angle) * (size * 0.25)
        pointer_y = cy + math.sin(angle) * (size * 0.25) + yoff
        parts.extend([
            '<circle cx="%s" cy="%s" r="%s" fill="#12151a" stroke="#39423a" stroke-width="2"/>'
            % (cx, cy + yoff, radius + 2),
            '<circle cx="%s" cy="%s" r="%s" fill="#1b211b" stroke="#4c584c" stroke-width="1.5"/>'
            % (cx, cy + yoff, radius - 3),
            '<path d="M%s %s A%s %s 0 0 1 %s %s" fill="none" stroke="%s" stroke-width="2.5" opacity=".85"/>'
            % (cx, cy - radius + 2 + yoff, radius - 2, radius - 2,
               cx + (radius - 2) * math.cos(math.radians(45)),
               cy + (radius - 2) * math.sin(math.radians(45)) + yoff, ACCENT),
            '<circle cx="%.1f" cy="%.1f" r="2.6" fill="#eef2ed"/>' % (pointer_x, pointer_y),
        ])
    parts.append("</svg>")
    return "".join(parts)


def switch_svg(on):
    color = ACCENT if on else "#737b73"
    x = 58 if on else 18
    text_x = 26 if on else 62
    label = "ON" if on else "OFF"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="88" height="48" viewBox="0 0 88 48">'
        '<rect x="1" y="1" width="86" height="46" rx="23" fill="#171b17" stroke="#3b453b" stroke-width="2"/>'
        '<circle cx="%d" cy="24" r="14" fill="%s"/>' % (x, color)
        + '<text x="%d" y="30" fill="#eef2ed" font-family="%s" font-size="18" font-weight="700" '
          'text-anchor="middle">%s</text>' % (text_x, FONT, label)
        + '</svg>'
    )


def local_tab_svg(on):
    width, height = 108, 48
    if on:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
            '<rect x="3" y="3" width="%d" height="%d" rx="8" fill="#b5ff3b" fill-opacity="0.10"/>'
            '<rect x="10" y="43" width="%d" height="3" rx="1.5" fill="#b5ff3b"/>'
            '</svg>' % (width, height, width, height, width - 6, height - 6, width - 20)
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
        '<rect x="10" y="43" width="%d" height="3" rx="1.5" fill="#2a312a"/>'
        '</svg>' % (width, height, width, height, width - 20)
    )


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
    data = {
        "version": 2 if gate else 1,
        "acceptsHWFocus": focus,
        "showWhenDataModelInvalid": invalid,
        "whenVisible": when,
        "boundsType": "Absolute",
        "bounds": "%d %d %d %d" % (x, y, w, h),
    }
    if gate:
        data["additionalInvalidatingHandles"] = [gate]
    return data


def simple_entry(name, kind, data, bounds, focus="No", invalid="Hide", when="Always", gate=None):
    x, y, w, h = bounds
    return {
        "version": 2,
        "componentData": {"version": 1, "name": name, "type": kind, "data": data},
        "handle remapping": {"version": 1, "map": []},
        "bounds": bounds_data(x, y, w, h, focus, invalid, when, gate),
    }


def image_entry(name, filename, bounds):
    return simple_entry(name, "Image", {
        "version": 2, "imageType": "Regular", "colour": "0", "image": filename,
    }, bounds, focus="No", invalid="Show")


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
                        raw_name=False, menu=False):
    knob_x = (width - knob_size) // 2
    knob_y = 42 if height == SLOT_H else (26 if height == 110 else (4 if height == 62 else 24))
    if width == 168:
        knob_x, knob_y = 2, 4
    elif width == SLOT_W:
        knob_x, knob_y = 10, 42
    knob_bounds = (knob_x, knob_y, knob_size, knob_size)
    name_handle = "Data" if raw_name else "Label"
    children = [
        focus_entry(width, height),
        simple_entry("name", "Label", label_entry_data(name_handle, "Name", 22, "ffa8b1a8"),
                     name_bounds),
        simple_entry("value", "Label", label_entry_data("Data", "Value", 22, "ffeef2ed"),
                     value_bounds),
        simple_entry("knob", "Knob", knob_data(knob_image), knob_bounds),
    ]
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
                                          (62, 3, 104, 26), (62, 29, 104, 28), raw_name=True)),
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


def local_button_entry(index, count, x, y, w, h):
    return simple_entry("local tab %d" % (index + 1), "Button", {
        "version": 2, "onImage": "localtab-on.png", "offImage": "localtab-off.png",
        "buttonId": index, "numButtonsInGroup": count,
        "handleName": "Local/%d/view" % count, "gestureBehaviour": "Instant",
    }, (x, y, w, h), focus="Yes", invalid="Show")


def plot_entry(name, param_id, bounds):
    colour = "ffb5ff3b"
    return simple_entry(name, "Plotter", {
        "version": 2, "backgroundColour": "00000000", "drawLine": True,
        "lineDirection": "Right", "tightClip": True,
        "lineColourStart": colour, "lineColourEnd": colour, "horizLineGradient": False,
        "lineWidth": 2.4, "fillColourStart": "30b5ff3b", "fillColourEnd": "00b5ff3b",
        "horizFillGradient": False, "fillZero": 0.5,
        "dataHandle": "Parameter %d" % param_index(param_id),
        "dataMin": 0.0, "dataMax": 1.0, "drawHistory": True,
        "historyDirection": "Left", "historyColour1": colour,
        "historyColour2": "00b5ff3b", "historyTime": 2.0, "historySkipFrames": 1,
    }, bounds, focus="No", invalid="Hide")


def envelope_data(handles, name, compact=False):
    return {
        "version": 1, "envelopeType": "ADSR", "envelopeStyle": "WithoutHeader",
        "envelopeName": name, "backgroundColour": "ff0a0d0a", "scaleColour": "ff263026",
        "lineColour": "ffb5ff3b", "fillColour": "30b5ff3b", "highlightColour": "ffffffff",
        "lineWidth": 2, "handleWidth": 12 if compact else 14, "handleHeight": 9 if compact else 10,
        "handleShape": "Circle", "handleLineWidth": 2, "handleLineColour": "ffb5ff3b",
        "handleFillColour": "ff101410", "handleTextColour": "ffffffff",
        "handleLineWidthOnPressed": 2, "handleLineColourOnPressed": "ffffffff",
        "handleFillColourOnPressed": "ffb5ff3b", "handleTextColourOnPressed": "ffffffff",
        "handleArrowLineColourOnPressed": "ffffffff", "handleArrowFillColourOnPressed": "ffb5ff3b",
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
        for name in art:
            width, height = sizes[name]
            render_svg(name, width, height)
        print("rendered %d SVG assets" % len(art))


if __name__ == "__main__":
    main()
