#!/usr/bin/env python3
"""Generate the AURIXON MPC touch interface.

The layout is built from parameter *ids* in parameters.json, never from
hand-counted host parameter indices.  It is a 32-tab, six-function-key layout:
four columns of four controls form the Q-Link grid.  On hardware with four
knobs, pressing a function key again cycles the sub-pages and touching a
control selects the column (Q-Link bank) that contains it.

The skin is deliberately free of custom full-screen overlays.  The only
overlays are the MPC's own KnobOverlay/MenuOverlay editors, opened by
double-tap/Enter and closed with the standard Focus Lost action.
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
PARAMS = [parameter for parameter in PARAM_DATA["parameters"]]
PARAM_BY_ID = {parameter["id"]: parameter for parameter in PARAMS}


class Pairs:
    """An object whose keys are emitted in order, including duplicate keys.

    The MPC's KnobOverlay and MenuOverlay data carry a duplicate "version"
    key by design; Python dicts would silently collapse it.
    """

    def __init__(self, *items):
        self.items = list(items)


def param_index(param_id):
    try:
        return PARAM_BY_ID[param_id]["index"]
    except KeyError as error:
        raise SystemExit("parameters.json has no id %s (refresh it from a native build)" % param_id) from error


def parameter_slot(param_id, label, x, y, raw_name=False):
    parameter = PARAM_BY_ID[param_id]
    index = parameter["index"]
    kind = parameter["kind"]
    choices = choice_list(param_id)
    if param_id in BOOL_IDS or kind == "bool":
        kind = "switch"
    elif choices is not None:
        kind = "choice"
    else:
        kind = "knob"

    if label is None:
        raw_name = True
    if raw_name:
        component = "slot_macro"
    elif kind == "switch":
        component = "slot_switch"
    elif kind == "choice":
        component = "slot_menu"
    elif parameter.get("min") is not None and parameter.get("max") is not None and \
            float(parameter["min"]) < 0.0 < float(parameter["max"]):
        component = "slot_knob_bipolar"
    else:
        component = "slot_knob"

    remap = [{"key": "Data", "value": "Parameter %d" % index}]
    if not raw_name:
        remap.append({"key": "Label", "value": "WithName[%s]/Parameter %d" % (label, index)})
    return {
        "version": 2,
        "componentData": {
            "version": 1,
            "name": "slot-%s" % param_id,
            "type": component,
            "data": {"version": 1, "handleName": "Data"},
        },
        "handle remapping": {"version": 1, "map": remap},
        "bounds": {
            "version": 1,
            "acceptsHWFocus": "Yes",
            "showWhenDataModelInvalid": "Hide",
            "whenVisible": "Always",
            "boundsType": "Absolute",
            "bounds": "%d %d %d %d" % (x, y, SLOT_W, SLOT_H),
        },
    }


def choice_list(param_id):
    if param_id in CHOICE_OVERRIDES:
        return CHOICE_OVERRIDES[param_id]
    if param_id in BOOL_IDS:
        return ["Off", "On"]
    parameter = PARAM_BY_ID[param_id]
    if parameter["kind"] == "bool":
        choices = parameter.get("choices") or []
        if len(choices) == 2 and choices[0] in ("0", "Off") and choices[1] in ("1", "On"):
            return ["Off", "On"]
        return ["Off", "On"]
    if parameter["kind"] == "choice":
        choices = parameter.get("choices") or []
        return list(choices) if choices else None
    if parameter.get("min") is None and param_id.endswith("_distortion_type"):
        return DISTORTION_TYPES
    return None


CHOICE_OVERRIDES = {
    "factory_preset": FACTORY_PRESETS,
}
for _n in range(1, 6):
    CHOICE_OVERRIDES["osc_%d_distortion_type" % _n] = DISTORTION_TYPES
    CHOICE_OVERRIDES["osc_%d_spectral_morph_type" % _n] = SPECTRAL_MORPHS
    CHOICE_OVERRIDES["osc_%d_stack_style" % _n] = STACK_STYLES
BOOL_IDS = {"effect_chain_bypass"}

# ---------------------------------------------------------------------------
# Page specification.  Each column lists (parameter id, short label) entries
# top to bottom.  row_start controls where a column begins (graph pages begin
# at row 1 beneath the graph strip).
# ---------------------------------------------------------------------------


def osc_page(number):
    prefix = "osc_%d_" % number
    return {
        "name": "OSC %d" % number,
        "title": "OSCILLATOR %d  /  LIVE WAVETABLE" % number,
        "row_start": [1, 1, 1, 1],
        "cols": [
            [(prefix + "on", "Power"), (prefix + "level", "Level"), (prefix + "pan", "Pan")],
            [(prefix + "tune", "Tune"), (prefix + "transpose", "Transpose"),
             (prefix + "wave_frame", "Wave Frame")],
            [(prefix + "unison_voices", "Unison Voices"), (prefix + "unison_detune", "Unison Detune"),
             (prefix + "distortion_type", "Distortion Type")],
            [(prefix + "distortion_amount", "Distort Amount"),
             (prefix + "spectral_morph_type", "Morph Type"),
             (prefix + "spectral_morph_amount", "Morph Amount")],
        ],
        "graphs": [{"kind": "plot", "x": 24, "y": 98, "w": 1000, "h": 116,
                    "param": "ui_osc_wave_%d" % number,
                    "title": "LIVE WAVETABLE  /  FRAME %s" % number}],
    }


def filter_page(number):
    p = "filter_%d_" % number
    return {
        "name": "FLT %d" % number,
        "title": "VOICE FILTER %d  /  LIVE RESPONSE" % number,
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
        "graphs": [{"kind": "plot", "x": 24, "y": 98, "w": 232, "h": 116,
                    "param": "ui_filter_plot_%d" % number,
                    "title": "RESPONSE"}],
    }


def envelope_page(first):
    a, b = first, first + 1
    cols = []
    for env in (a, b):
        prefix = "env_%d_" % env
        cols.extend([
            [(prefix + "delay", "Delay"), (prefix + "attack", "Attack"), (prefix + "hold", "Hold")],
            [(prefix + "decay", "Decay"), (prefix + "sustain", "Sustain"),
             (prefix + "release", "Release")],
        ])
    return {
        "name": "ENV %d-%d" % (a, b),
        "title": "ENVELOPES %d & %d  /  DELAY - ATTACK - HOLD - DECAY - SUSTAIN - RELEASE" % (a, b),
        "row_start": [1, 1, 1, 1],
        "cols": cols,
        "graphs": [
            {"kind": "envelope", "x": 24, "y": 98, "w": 480, "h": 116,
             "handles": ["env_%d_%s" % (a, s) for s in ("attack", "decay", "sustain", "release")],
             "title": "ENV %d  /  ADSR" % a},
            {"kind": "envelope", "x": 520, "y": 98, "w": 480, "h": 116,
             "handles": ["env_%d_%s" % (b, s) for s in ("attack", "decay", "sustain", "release")],
             "title": "ENV %d  /  ADSR" % b},
        ],
    }


def lfo_page(first):
    a, b = first, first + 1
    cols = []
    for lfo in (a, b):
        p = "lfo_%d_" % lfo
        cols.extend([
            [(p + "frequency", "Rate"), (p + "sync", "Sync"), (p + "tempo", "Tempo")],
            [(p + "fade_time", "Fade In"), (p + "phase", "Phase"), (p + "stereo", "Stereo")],
        ])
    return {
        "name": "LFO %d-%d" % (a, b),
        "title": "LFO %d & %d  /  LIVE SHAPE" % (a, b),
        "row_start": [1, 1, 1, 1],
        "cols": cols,
        "graphs": [
            {"kind": "plot", "x": 24, "y": 98, "w": 480, "h": 116,
             "param": "ui_lfo_plot_%d" % a, "title": "LFO %d  /  MODULATION SHAPE" % a},
            {"kind": "plot", "x": 520, "y": 98, "w": 480, "h": 116,
             "param": "ui_lfo_plot_%d" % b, "title": "LFO %d  /  MODULATION SHAPE" % b},
        ],
    }


def random_page(first):
    a, b = first, first + 1
    cols = []
    for index in (a, b):
        p = "random_%d_" % index
        cols.extend([
            [(p + "frequency", "Rate"), (p + "sync", "Sync"), (p + "tempo", "Tempo"),
             (p + "style", "Style")],
            [(p + "stereo", "Stereo"), (p + "sync_type", "Sync Type"),
             (p + "keytrack_transpose", "Key Transp"), (p + "keytrack_tune", "Key Tune")],
        ])
    return {
        "name": "RND %d-%d" % (a, b),
        "title": "RANDOM LFO %d & %d SYNC / STYLE / KEYTRACK" % (a, b),
        "row_start": [0, 0, 0, 0],
        "cols": cols,
        "graphs": [],
    }


def sampler_page(number):
    prefix = "sample_" if number == 1 else "sample_%d_" % number
    return {
        "name": "SMP %d" % number,
        "title": "SAMPLER %d  /  PLAYBACK & ROUTING" % number,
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
        "graphs": [],
    }


def effect_page(name, title, cols):
    cols = list(cols)
    while len(cols) < 4:
        cols.append([])
    return {"name": name, "title": title, "row_start": [0, 0, 0, 0], "cols": cols, "graphs": []}


def build_pages():
    return [
        {
            "fn": 0, "sub": 0, "name": "VOICE", "title": "MACRO & GLOBAL  /  PRESET / FX CHAIN",
            "row_start": [0, 0, 0, 0],
            "cols": [
                [("macro_control_1", None), ("macro_control_2", None),
                 ("macro_control_3", None), ("macro_control_4", None)],
                [("macro_control_5", None), ("macro_control_6", None),
                 ("macro_control_7", None), ("macro_control_8", None)],
                [("factory_preset", "Preset"), ("volume", "Volume"),
                 ("effect_chain_bypass", "FX Bypass"), ("effect_chain_mix", "FX Mix")],
                [("voice_amplitude", "Voice Amp"), ("polyphony", "Polyphony"),
                 ("voice_transpose", "Voice Transpose"), ("voice_tune", "Voice Tune")],
            ],
            "graphs": [],
        },
        *[osc_page(number) for number in range(1, 6)],
        *[filter_page(number) for number in range(1, 5)],
        *[envelope_page(first) for first in (1, 3, 5)],
        *[lfo_page(first) for first in (1, 3, 5, 7)],
        random_page(1), random_page(3),
        {
            "fn": 3, "sub": 2, "name": "ARP", "title": "ARPEGGIATOR  /  NOTES & PATTERN",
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
            "graphs": [],
        },
        {
            "fn": 3, "name": "CHORD", "title": "CHORD & SCALE  /  PERFORMANCE",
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
            "graphs": [],
        },
        sampler_page(1), sampler_page(2), sampler_page(3),
        effect_page("CHORUS", "CHORUS  /  MODULATED VOICES", [
            [("chorus_on", "Power"), ("chorus_dry_wet", "Mix"), ("chorus_feedback", "Feedback"),
             ("chorus_cutoff", "Filter Cutoff")],
            [("chorus_spread", "Filter Spread"), ("chorus_voices", "Voices"),
             ("chorus_frequency", "Rate"), ("chorus_sync", "Sync")],
            [("chorus_tempo", "Tempo"), ("chorus_mod_depth", "Mod Depth"),
             ("chorus_delay_1", "Delay 1"), ("chorus_delay_2", "Delay 2")],
        ]),
        effect_page("COMP", "COMPRESSOR  /  MULTIBAND DYNAMICS", [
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
        ]),
        effect_page("DELAY", "DELAY  /  STEREO & PING-PONG", [
            [("delay_on", "Power"), ("delay_dry_wet", "Mix"), ("delay_feedback", "Feedback"),
             ("delay_style", "Style")],
            [("delay_sync", "Sync"), ("delay_tempo", "Tempo"), ("delay_frequency", "Rate"),
             ("delay_aux_sync", "Sync 2")],
            [("delay_aux_tempo", "Tempo 2"), ("delay_aux_frequency", "Rate 2"),
             ("delay_filter_cutoff", "Filter Cutoff"), ("delay_filter_spread", "Filter Spread")],
        ]),
        effect_page("EQ", "EQUALIZER  /  LOW - MID - HIGH", [
            [("eq_on", "Power"), ("eq_low_mode", "Low Mode"), ("eq_low_cutoff", "Low Cutoff"),
             ("eq_low_gain", "Low Gain")],
            [("eq_low_resonance", "Low Res"), ("eq_band_mode", "Mid Mode"),
             ("eq_band_cutoff", "Mid Cutoff"), ("eq_band_gain", "Mid Gain")],
            [("eq_band_resonance", "Mid Res"), ("eq_high_mode", "High Mode"),
             ("eq_high_cutoff", "High Cutoff"), ("eq_high_gain", "High Gain")],
            [("eq_high_resonance", "High Res")],
        ]),
        effect_page("DISTFLNG", "DISTORTION + FLANGER  /  WAVESHAPING & MODULATED DELAY", [
            [("distortion_on", "Dist Power"), ("distortion_type", "Dist Type"),
             ("distortion_drive", "Dist Drive"), ("distortion_mix", "Dist Mix")],
            [("distortion_filter_order", "Filter Order"), ("distortion_filter_cutoff", "Filter Cutoff"),
             ("distortion_filter_resonance", "Filter Res"), ("distortion_filter_blend", "Filter Blend")],
            [("flanger_on", "Flang Power"), ("flanger_dry_wet", "Flang Mix"),
             ("flanger_feedback", "Flang Feedbk"), ("flanger_center", "Flang Center")],
            [("flanger_frequency", "Flang Rate"), ("flanger_sync", "Flang Sync"),
             ("flanger_tempo", "Flang Tempo"), ("flanger_mod_depth", "Flang Depth")],
        ]),
        effect_page("PHASER", "PHASER  /  MOVING NOTCHES", [
            [("phaser_on", "Power"), ("phaser_dry_wet", "Mix"), ("phaser_feedback", "Feedback"),
             ("phaser_center", "Center")],
            [("phaser_blend", "Blend"), ("phaser_frequency", "Rate"), ("phaser_sync", "Sync"),
             ("phaser_tempo", "Tempo")],
            [("phaser_mod_depth", "Mod Depth"), ("phaser_phase_offset", "Phase Offset")],
        ]),
        effect_page("REVERB", "REVERB  /  SPACE & TONE", [
            [("reverb_on", "Power"), ("reverb_dry_wet", "Mix"), ("reverb_decay_time", "Decay Time"),
             ("reverb_size", "Size")],
            [("reverb_delay", "Pre Delay"), ("reverb_pre_low_cutoff", "Pre Low Cut"),
             ("reverb_pre_high_cutoff", "Pre High Cut"), ("reverb_low_shelf_cutoff", "Low Cutoff")],
            [("reverb_low_shelf_gain", "Low Gain"), ("reverb_high_shelf_cutoff", "High Cutoff"),
             ("reverb_high_shelf_gain", "High Gain"), ("reverb_chorus_amount", "Chorus Amt")],
            [("reverb_chorus_frequency", "Chorus Rate")],
        ]),
    ]


def assign_function_keys(pages):
    for page in pages:
        if "fn" not in page:
            name = page["name"]
            if name == "VOICE" or name.startswith("OSC"):
                page["fn"] = 0
            elif name.startswith("FLT"):
                page["fn"] = 1
            elif name.startswith("ENV") or name.startswith("LFO"):
                page["fn"] = 2
            elif name.startswith("RND") or name.startswith("ARP") or name.startswith("SMP") or name == "CHORD":
                page["fn"] = 3
            elif name in ("CHORUS", "COMP", "DELAY", "DIST", "EQ"):
                page["fn"] = 4
            else:
                page["fn"] = 5
        elif isinstance(page["fn"], str):
            page["fn"] = FUNCTION_KEYS.index(page["fn"])
    # Assign sequential sub-tab indices within each function key.
    used = {}
    for page in pages:
        fn = page["fn"]
        page["sub"] = used.get(fn, 0)
        used[fn] = page["sub"] + 1
    return pages


def validate_pages(pages):
    total = len(pages)
    if total > 31:
        raise SystemExit("too many main tabs before the MPE page: %d" % total)
    seen = set()
    for page in pages:
        if page["fn"] < 0 or page["fn"] >= len(FUNCTION_KEYS):
            raise SystemExit("bad function key on %s" % page["name"])
        if len(page["cols"]) != 4:
            raise SystemExit("page %s does not have four columns" % page["name"])
        if len(page["row_start"]) != 4:
            raise SystemExit("page %s does not have four row starts" % page["name"])
        for col, entries in enumerate(page["cols"]):
            start = page["row_start"][col]
            if start + len(entries) > 4:
                raise SystemExit("page %s column %d overflows" % (page["name"], col + 1))
            for offset, (param_id, label) in enumerate(entries):
                if param_id not in PARAM_BY_ID:
                    raise SystemExit("unknown parameter %s on %s" % (param_id, page["name"]))
                if param_id in seen:
                    raise SystemExit("parameter %s appears on more than one page" % param_id)
                seen.add(param_id)
                if label is not None and len(label) > 17:
                    raise SystemExit("label too long on %s: %s" % (page["name"], label))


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


def page_background(page):
    fn = page["fn"]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
        svg_rect(0, 0, 1280, 628, "#090b09"),
        svg_rect(0, 0, 1280, 58, "#111411"),
        svg_line(0, 57, 1280, 57, "#2a302b"),
        '<image href="aurixon-wordmark.png" x="14" y="7" width="104" height="32" preserveAspectRatio="xMidYMid meet"/>',
        svg_line(126, 8, 126, 48, EDGE),
    ]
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

    # Cards behind every assigned slot.
    for col, entries in enumerate(page["cols"]):
        start = page["row_start"][col]
        for offset in range(len(entries)):
            row = start + offset
            parts.append(svg_rect(COL_X[col], ROW_Y[row], SLOT_W, SLOT_H, PANEL, EDGE, 1, 6))
            parts.append(svg_rect(COL_X[col], ROW_Y[row], 4, SLOT_H, "#263326", radius=2))

    # Graph panels and the grid/centre line that the live plotter draws over.
    for graph in page.get("graphs", []):
        gx, gy, gw, gh = graph["x"], graph["y"], graph["w"], graph["h"]
        parts.append(svg_rect(gx, gy, gw, gh, PANEL_DARK, EDGE, 1, 6))
        parts.append(svg_text(gx + 10, gy + 22, graph["title"], 22, MUTED, 600, spacing=0.6))
        if graph["kind"] == "plot":
            px, py, pw, ph = gx + 6, gy + 30, gw - 12, gh - 36
            for i in range(1, 5):
                yy = py + i * ph / 5
                parts.append(svg_line(px, yy, px + pw, yy, "#1d241d"))
            for i in range(1, 9):
                xx = px + i * pw / 9
                parts.append(svg_line(xx, py, xx, py + ph, "#1a201a"))
            parts.append(svg_line(px, py + ph / 2, px + pw, py + ph / 2, "#3a443a"))
        else:
            # The native Envelope widget paints its own background; leave room
            # for its title strip and give it a clear frame.
            parts.append(svg_rect(gx + 6, gy + 30, gw - 12, gh - 36, "#0a0d0a", "#1d241d", 1, 4))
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
# TUI.json construction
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
    data = {"version": 1, "textStyle": text_style(font_size, colour, justification, case),
            "type": label_type, "handleName": handle}
    return data


def simple_entry(name, kind, data, bounds, focus="No", invalid="Hide", when="Always"):
    x, y, w, h = bounds
    return {
        "version": 2,
        "componentData": {"version": 1, "name": name, "type": kind, "data": data},
        "handle remapping": {"version": 1, "map": []},
        "bounds": {
            "version": 1,
            "acceptsHWFocus": focus,
            "showWhenDataModelInvalid": invalid,
            "whenVisible": when,
            "boundsType": "Absolute",
            "bounds": "%d %d %d %d" % (x, y, w, h),
        },
    }


def image_entry(name, filename, bounds):
    return simple_entry(name, "Image", {
        "version": 2, "imageType": "Regular", "colour": "0", "image": filename,
    }, bounds, focus="No", invalid="Show")


def focus_entry():
    return simple_entry("focus", "Focus", {
        "version": 1,
        "backgroundColour": "19ffffff",
        "outlineColour": "ffb5ff3b",
        "backgroundInset": 4.0,
        "outlineThickness": 1.5,
    }, (0, 0, SLOT_W, SLOT_H), focus="No", invalid="Show", when="WhenFocussed")


def knob_data():
    return {
        "version": 3,
        "knobType": "FilmStrip",
        "filmStrip": "aurixon-knob.png",
        "numFrames": 64,
        "invert": False,
        "dragOrientation": "Vertical",
        "handleName": "Data",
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


def slot_name_entry(raw=False):
    return simple_entry("name", "Label",
                        label_entry_data("Data" if raw else "Label", "Name", 22, "ffa8b1a8"),
                        (8, 3, 216, 30))


def slot_value_entry(x=80, width=146, y=52):
    return simple_entry("value", "Label",
                        label_entry_data("Data", "Value", 22, "ffeef2ed"),
                        (x, y, width, 36))


def slot_components(control_kind, overlay, raw=False):
    knob_entry = simple_entry("knob", "Knob", knob_data(), (10, 42, 64, 64))
    if control_kind == "switch":
        button = simple_entry("toggle", "Button", {
            "version": 2, "onImage": "switch-on.png", "offImage": "switch-off.png",
            "buttonId": 1, "numButtonsInGroup": 1, "handleName": "Data",
            "gestureBehaviour": "Instant",
        }, (10, 46, 88, 48))
        actions = [action("Mouse Down", "Q-Link")]
        return actions, [focus_entry(), slot_name_entry(raw), slot_value_entry(108, 114, 52), button]
    actions = [
        action("Mouse Down", "Q-Link"),
        action("Double Click", "Show Overlay", "Data", overlay),
        action("Enter Pressed", "Show Overlay", "Data", overlay),
    ]
    return actions, [focus_entry(), slot_name_entry(raw), slot_value_entry(80, 146, 52), knob_entry]


def overlay_definitions():
    focus_lost = action("Focus Lost", "Focus Lost", "Focus Lost")
    knob_overlay = {
        "version": 2,
        "actions": [],
        "backgroundData": {
            "version": 1,
            "focussed": {"version": 1, "colour": "ff090b09", "image": ""},
            "unfocussed": {"version": 1, "colour": "ff090b09", "image": ""},
        },
        "ignoreMousePresses": True,
        "disableCoarseDataWheel": False,
        "componentsData": [simple_entry("overlay", "KnobOverlay", Pairs(
            ("version", 2), ("version", 1), ("actions", [focus_lost]),
            ("overlayType", "Knob With Header"), ("scaleType", "Linear"),
            ("polarityType", "Unipolar"), ("showMinusSign", True), ("handleName", "Data"),
        ), (0, 0, 1280, 800), focus="No", invalid="Show")],
    }
    bipolar_overlay = {
        "version": 2,
        "actions": [],
        "backgroundData": knob_overlay["backgroundData"],
        "ignoreMousePresses": True,
        "disableCoarseDataWheel": False,
        "componentsData": [simple_entry("overlay", "KnobOverlay", Pairs(
            ("version", 2), ("version", 1), ("actions", [focus_lost]),
            ("overlayType", "Knob With Header"), ("scaleType", "Linear"),
            ("polarityType", "Bipolar"), ("showMinusSign", True), ("handleName", "Data"),
        ), (0, 0, 1280, 800), focus="No", invalid="Show")],
    }
    menu_overlay = {
        "version": 2,
        "actions": [],
        "backgroundData": knob_overlay["backgroundData"],
        "ignoreMousePresses": True,
        "disableCoarseDataWheel": False,
        "componentsData": [simple_entry("overlay", "MenuOverlay", Pairs(
            ("version", 1), ("version", 1), ("actions", [focus_lost]),
            ("withNumbers", False), ("handleName", "Data"),
        ), (0, 0, 1280, 800), focus="No", invalid="Show")],
    }
    return [
        ("knob_overlay", knob_overlay),
        ("knob_overlay_bipolar", bipolar_overlay),
        ("menu_overlay", menu_overlay),
    ]


def plot_entry(name, param_id, bounds):
    colour = "ffb5ff3b"
    x, y, w, h = bounds
    return simple_entry(name, "Plotter", {
        "version": 2,
        "backgroundColour": "00000000",
        "drawLine": True,
        "lineDirection": "Right",
        "tightClip": True,
        "lineColourStart": colour,
        "lineColourEnd": colour,
        "horizLineGradient": False,
        "lineWidth": 2.4,
        "fillColourStart": "30b5ff3b",
        "fillColourEnd": "00b5ff3b",
        "horizFillGradient": False,
        "fillZero": 0.5,
        "dataHandle": "Parameter %d" % param_index(param_id),
        "dataMin": 0.0,
        "dataMax": 1.0,
        "drawHistory": True,
        "historyDirection": "Left",
        "historyColour1": colour,
        "historyColour2": "00b5ff3b",
        "historyTime": 2.0,
        "historySkipFrames": 1,
    }, bounds, focus="No", invalid="Hide")


def envelope_data(handles, name):
    return {
        "version": 1,
        "envelopeType": "ADSR",
        "envelopeStyle": "WithoutHeader",
        "envelopeName": name,
        "backgroundColour": "ff0a0d0a",
        "scaleColour": "ff263026",
        "lineColour": "ffb5ff3b",
        "fillColour": "30b5ff3b",
        "highlightColour": "ffffffff",
        "lineWidth": 2,
        "handleWidth": 14,
        "handleHeight": 10,
        "handleShape": "Circle",
        "handleLineWidth": 2,
        "handleLineColour": "ffb5ff3b",
        "handleFillColour": "ff101410",
        "handleTextColour": "ffffffff",
        "handleLineWidthOnPressed": 2,
        "handleLineColourOnPressed": "ffffffff",
        "handleFillColourOnPressed": "ffb5ff3b",
        "handleTextColourOnPressed": "ffffffff",
        "handleArrowLineColourOnPressed": "ffffffff",
        "handleArrowFillColourOnPressed": "ffb5ff3b",
        "attackHandle": "Parameter %d" % param_index(handles[0]),
        "decayHandle": "Parameter %d" % param_index(handles[1]),
        "sustainHandle": "Parameter %d" % param_index(handles[2]),
        "releaseHandle": "Parameter %d" % param_index(handles[3]),
        "attackShapeHandle": "Invalid",
        "decayShapeHandle": "Invalid",
        "releaseShapeHandle": "Invalid",
        "forceHideShapeHandles": True,
        "forceCurveShape": 0.5,
        "curveType": "Quadratic",
    }


def page_qlinks(page):
    qmap = {"Q-Link %d" % i: -1 for i in range(1, 17)}
    for col, entries in enumerate(page["cols"]):
        start = page["row_start"][col]
        for offset, (param_id, _label) in enumerate(entries):
            row = start + offset
            qlink = 13 + col - 4 * row
            if not 1 <= qlink <= 16:
                raise SystemExit("bad Q-Link number %d for %s" % (qlink, page["name"]))
            qmap["Q-Link %d" % qlink] = param_index(param_id)
    return qmap


def column_rects(page):
    rects = []
    for col, entries in enumerate(page["cols"]):
        if not entries:
            continue
        start = page["row_start"][col]
        end = start + len(entries) - 1
        x = COL_X[col] - 8
        y = ROW_Y[start] - 8
        w = SLOT_W + 16
        h = ROW_Y[end] + SLOT_H - ROW_Y[start] + 16
        rects.append("%d %d %d %d" % (x, y, w, h))
    return rects


def build():
    pages = assign_function_keys(build_pages())
    validate_pages(pages)

    slot_defs = []
    for component_name, overlay, kind in [
        ("slot_knob", "knob_overlay", "knob"),
        ("slot_knob_bipolar", "knob_overlay_bipolar", "knob"),
        ("slot_menu", "menu_overlay", "knob"),
        ("slot_switch", None, "switch"),
    ]:
        actions, children = slot_components(kind, overlay)
        slot_defs.append({"key": component_name, "value": component(actions, children)})
    actions, children = slot_components("knob", "knob_overlay", raw=True)
    slot_defs.append({"key": "slot_macro", "value": component(actions, children)})
    local_defs = slot_defs + [{"key": key, "value": value} for key, value in overlay_definitions()]

    tabs = []
    replacement_strings = {}
    exposed = set()
    for page in pages:
        x, y, w, h = 0, 0, 1280, 628
        controls = [image_entry("skin-background", "bg-%d-%d.png" % (page["fn"], page["sub"]),
                                (0, 0, 1280, 628))]
        # Factory preset value in the top bar (not a Q-Link control).
        controls.append(simple_entry("preset-display", "Label", {
            "version": 1,
            "textStyle": text_style(22, "ffeef2ed"),
            "type": "Value",
            "handleName": "Parameter %d" % param_index("factory_preset"),
        }, (814, 12, 186, 32)))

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

        for col, entries in enumerate(page["cols"]):
            start = page["row_start"][col]
            for offset, (param_id, label) in enumerate(entries):
                row = start + offset
                controls.append(parameter_slot(param_id, label, COL_X[col], ROW_Y[row]))
                exposed.add(param_id)
                choices = choice_list(param_id)
                if choices is not None:
                    replacement_strings[param_index(param_id)] = list(choices)

        tabs.append({
            "version": 1,
            "tabName": page["name"],
            "fnKeyIndex": page["fn"],
            "fnKeySubIndex": page["sub"],
            "qlinkBoundsData": column_rects(page),
            "componentDefinition": {
                "version": 2,
                "actions": [],
                "backgroundData": {
                    "version": 1,
                    "focussed": {"version": 1, "colour": "0", "image": ""},
                    "unfocussed": {"version": 1, "colour": "0", "image": ""},
                },
                "ignoreMousePresses": False,
                "disableCoarseDataWheel": False,
                "componentsData": controls,
            },
        })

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
            "Tab": page["fn"] + 1,
            "SubTab": page["sub"] + 1,
            "Bank Direction": "Column",
            "Q-Links": page_qlinks(page),
        })
    program_qlinks = [param_index(pid) for pid in (
        "macro_control_1", "macro_control_2", "macro_control_3", "macro_control_4",
        "macro_control_5", "macro_control_6", "macro_control_7", "macro_control_8",
        "volume", "voice_amplitude", "polyphony", "voice_transpose", "voice_tune",
        "effect_chain_bypass", "effect_chain_mix", "factory_preset",
    )]
    qlinks = {
        "version": 4,
        "info": {"version": 1, "type": "CompleteDescription"},
        "Screen Mode Q-Links": {"version": 4, "map": screen_maps},
        "Program Mode Q-Links": {"Q-Link %d" % (i + 1): value
                                 for i, value in enumerate(program_qlinks)},
    }

    with open(os.path.join(ROOT, "TUI.json"), "w", encoding="utf-8", newline="\n") as file:
        file.write(dump_json(tui) + "\n")
    with open(os.path.join(ROOT, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as file:
        file.write(dump_json(qlinks) + "\n")

    art = {"aurixon-knob.svg": knob_svg(), "switch-on.svg": switch_svg(True),
           "switch-off.svg": switch_svg(False)}
    sizes = {"aurixon-knob.svg": (64, 64 * 64), "switch-on.svg": (88, 48),
             "switch-off.svg": (88, 48)}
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
        pieces = []
        for key, item in value.items:
            pieces.append(inner + json.dumps(key, ensure_ascii=False) + ": " + dump_json(item, level + 1))
        return "{\n" + ",\n".join(pieces) + "\n" + indent + "}"
    if isinstance(value, dict):
        if not value:
            return "{}"
        pieces = []
        for key, item in value.items():
            pieces.append(inner + json.dumps(key, ensure_ascii=False) + ": " + dump_json(item, level + 1))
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
