#!/usr/bin/env python3
"""Design-strict AURIXON touch skin (AURIXON-Design draft, 1280 x 628).

This module replaces the page-0 layouts of generate_skin.py with the layouts
from the finished design draft (VOICE / EFFECTS / MATRIX / ADVANCE / LEGACY /
MPE / Wavetable Editor), keeping the user's anime artwork and the cyan/violet
palette.  All controls bind existing parameter ids from parameters.json; the
old detail panels stay available as secondary pages.

generate_skin.py calls design_ui.apply(globals()) after its own definitions;
the functions here then override the old generators by name.
"""

import html
import json
import math
import os

G = None


# ---------------------------------------------------------------------------
# Palette (image-derived, already agreed)
# ---------------------------------------------------------------------------
BG = "#080d12"
PANEL = "#0f1a21dc"
PANEL_DARK = "#0b1319e3"
EDGE = "#273b45"
EDGE_SOFT = "#1b2c35"
ACCENT = "#63e6df"
VIOLET = "#b9a7ff"
TEXT = "#eef6f8"
MUTED = "#9bb0ba"
DIM = "#6f8690"
WELL = "#071016"
TRACK = "#122029"
GRID = "#17313b"
GRID_SOFT = "#12242c"
WARM = "#ff9a8f"
FONT = "Roboto, Arial, sans-serif"
MONO = "Consolas, 'Courier New', monospace"

FUNCTION_KEYS = ["VOICE", "EFFECTS", "MATRIX", "ADVANCE", "AFTERTOUCH", "ABOUT"]
HEADER_RANGE = {0: "01-10", 1: "01-12", 2: "01-16", 3: "01-13", 4: "01", 5: "01-08"}
FACTORY_PRESETS = [
    "Init", "Faded Chord", "Faded Lead", "Soul Lead Pluck", "Soul Lead",
    "Levels Lead", "Better Off Alone", "Animal Fire Lead", "Animal Pluck",
    "Animal", "Alone Bass", "Saw", "Sine", "Square", "Triangle",
]
FACTORY_TAGS = ["INIT", "CHORDS", "LEADS", "PLUCKS", "LEADS", "LEADS", "LEADS",
                "LEADS", "PLUCKS", "LEADS", "BASS", "WAVES", "WAVES", "WAVES", "WAVES"]
# category index 0 ALL, 1 LEADS, 2 PLUCKS, 3 BASS, 4 WAVES, 5 CHORDS, 6 INIT
CATEGORY_OF = [6, 5, 1, 2, 1, 1, 1, 1, 2, 1, 3, 4, 4, 4, 4]
CATEGORY_COUNTS = [15, 6, 2, 1, 4, 1, 1]
CATEGORY_LABELS = ["ALL 15", "LEADS 6", "PLUCKS 2", "BASS 1", "WAVES 4", "CHORDS 1", "INIT 1"]


# ---------------------------------------------------------------------------
# Tiny wrappers around the generator helpers (resolved through G at call time)
# ---------------------------------------------------------------------------
def rect(*a, **k):
    return G["svg_rect"](*a, **k)


def txt(*a, **k):
    return G["svg_text"](*a, **k)


def line(*a, **k):
    return G["svg_line"](*a, **k)


def ts(font_size, colour, justification="left verticallyCentred", case="Original",
       font="Titillium Web", style="SemiBold"):
    """Native label text style. The SDK design rules require >= 22 px on the touch screen,
    so every native label is clamped to 22 px; Titillium Web keeps the read-outs compact."""
    return {"version": 1, "font": {"version": 1, "name": font, "style": style,
                                   "height": float(max(22.0, font_size))},
            "colour": colour, "justification": justification, "case": case}


def led(handle, label_type, font_size, colour, justification="left verticallyCentred", case="Original",
        style="SemiBold"):
    return {"version": 1, "textStyle": ts(font_size, colour, justification, case, style=style),
            "type": label_type, "handleName": handle}


def se(*a, **k):
    return G["simple_entry"](*a, **k)


def ie(*a, **k):
    return G["image_entry"](*a, **k)


def comp(actions, children):
    return G["component"](actions, children)


def bounds(x, y, w, h, gate=None, focus="Yes", invalid="Hide"):
    return G["bounds_data"](x, y, w, h, focus, invalid, "Always", gate)


def idx_gate(i, n, handle):
    return "IndexedEnabling/%d/%d/%s" % (i, n, handle)


def rng_gate(lo, hi, n, handle):
    return "RangedEnabling/%d/%d/%d/%s" % (lo, hi, n, handle)


def panel_gate(handle, index, count):
    return "IndexedEnabling/%d/%d/%s" % (index, count, handle)


def pidx(pid):
    return G["param_index"](pid)


def ph(pid):
    return "Parameter %d" % pidx(pid)


def start_svg():
    return ['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
            rect(0, 0, 1280, 628, BG)]


def end_svg(parts):
    parts.append("</svg>")
    return "".join(parts)


def rule(parts, x, y, w, color=EDGE_SOFT, h=1):
    parts.append(rect(x, y, w, h, color))


def vrule(parts, x, y, h, color=EDGE_SOFT, w=1):
    parts.append(rect(x, y, w, h, color))


def grid(parts, x, y, w, h, cols=16, rows=8, center_x=False, center_y=True, color=GRID_SOFT, center=GRID):
    for i in range(1, cols):
        xx = x + w * i / cols
        parts.append(line(round(xx, 1), y, round(xx, 1), y + h, color, 1))
    for j in range(1, rows):
        yy = y + h * j / rows
        parts.append(line(x, round(yy, 1), x + w, round(yy, 1), color, 1))
    if center_x:
        parts.append(line(x + w / 2, y, x + w / 2, y + h, center, 1))
    if center_y:
        parts.append(line(x, y + h / 2, x + w, y + h / 2, center, 1))


def spark(parts, x, y, w, h, values, color=ACCENT, width=1.6, fill=False, closed=False):
    pts = []
    n = len(values)
    for i, v in enumerate(values):
        px = x + (w * i / (n - 1) if n > 1 else 0)
        py = y + h * (1.0 - max(0.0, min(1.0, v)))
        pts.append("%.1f,%.1f" % (px, py))
    if fill:
        poly = " ".join(pts) + " %.1f,%.1f %.1f,%.1f" % (x + w, y + h, x, y + h)
        parts.append('<polygon points="%s" fill="%s" fill-opacity="0.10"/>' % (poly, color))
    parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round"/>'
                 % (" ".join(pts), color, width))


def panel(parts, x, y, w, h, fill=PANEL_DARK, stroke=EDGE, title=None, sub=None, title_size=17, sub_size=9.5):
    parts.append(rect(x, y, w, h, fill, stroke, 1, 0))
    if title:
        parts.append(txt(x + 16, y + 28, title, title_size, TEXT, 700, spacing=1.4))
    if sub:
        sub_x = x + 16 + max(112, int(len(title or "") * (title_size * 0.68 + 1.4) + 14))
        parts.append(txt(sub_x, y + 27, sub, sub_size, MUTED, 600, spacing=1.1))


# ---------------------------------------------------------------------------
# Shared header (logo, 6 equal nav cells, native preset, MASTER, Q-LINK MAP)
# ---------------------------------------------------------------------------
def header_svg(parts, page):
    fn = page.get("fn", 0)
    parts.append(rect(0, 0, 1280, 56, "#0b1319f4"))
    parts.append(rect(0, 55, 1280, 1, EDGE))
    parts.append('<image href="aurixon-wordmark.png" x="18" y="14" width="97" height="28" preserveAspectRatio="xMidYMid meet"/>')
    for i, name in enumerate(FUNCTION_KEYS):
        cx = 180 + 102 * (i + 0.5)
        colour = ACCENT if i == fn else MUTED
        parts.append(txt(cx, 35, name, 14.0, colour, 700, "middle", 1.2))
        if i == fn:
            parts.append(rect(cx - 32, 46, 64, 3, ACCENT))
    parts.append(rect(1002, 10, 1, 36, EDGE))


def header_controls(gate=None):
    # Real interactive synth volume KNOB in the header (d_hdr family: 48 px
    # filmstrip + MASTER name + live value to its right), bound to `volume`.
    return [G["slot_entry"]("volume", "MASTER", 1010, 4, 200, 50, family="d_hdr", gate=gate)]


# ---------------------------------------------------------------------------
# Small control builders
# ---------------------------------------------------------------------------
def btn(name, x, y, w, h, handle, bid, count, on, off, gate=None, focus="Yes"):
    if w < 48:
        x -= (48 - w) // 2
        w = 48
    if h < 48:
        y -= (48 - h) // 2
        h = 48
    return se(name, "Button", {"version": 2, "onImage": on, "offImage": off, "buttonId": bid,
                               "numButtonsInGroup": count, "handleName": handle,
                               "gestureBehaviour": "Instant"}, (x, y, w, h), focus=focus,
              invalid="Hide", gate=gate)


def hit(x, y, w, h, handle, bid, count, gate=None, name="hit"):
    if w < 48:
        x -= (48 - w) // 2
        w = 48
    if h < 48:
        y -= (48 - h) // 2
        h = 48
    return G["hit_button"](x, y, w, h, handle, bid, count, gate, name)


def val_label(name, pid, bounds_, size=14.0, colour="ffeef6f8", justify="left verticallyCentred", gate=None):
    return se(name, "Label", {"version": 1, "textStyle": ts(size, colour, justify), "type": "Value",
                              "handleName": ph(pid)}, bounds_, gate=gate)


def text_label(name, text, bounds_, size=12.0, colour="ff9bb0ba", justify="left verticallyCentred", gate=None):
    return se(name, "Label", {"version": 1, "textStyle": ts(size, colour, justify), "type": "Text",
                              "text": text}, bounds_, focus="No", invalid="Show", gate=gate)


def slider_h(name, pid, bounds_, gate=None, bipolar=False, value_colour="ff63e6df",
             bg_colour="ff0c141a", outline_colour="ff273b45"):
    """Hardware-safe Slider v2 ColourBar (well-trodden on all MPC firmware)."""
    x, y, w, h = bounds_
    if h < 48:
        y -= (48 - h) // 2
        h = 48
    if w < 48:
        w = 48
    return se(name, "Slider", {"version": 2, "sliderType": "ColourBar", "direction": "Horizontal",
                               "backgroundColour": bg_colour, "outlineColour": outline_colour,
                               "valueColour": value_colour, "isBipolar": bool(bipolar),
                               "handleName": ph(pid)}, (x, y, w, h), focus="Yes", invalid="Hide", gate=gate)


def slider_v(name, pid, x, y, gate=None, h=48, bipolar=False):
    return se(name, "Slider", {"version": 2, "sliderType": "ColourBar", "direction": "Vertical",
                               "backgroundColour": "ff0c141a", "outlineColour": "ff273b45",
                               "valueColour": "ff63e6df", "isBipolar": bool(bipolar),
                               "handleName": ph(pid)}, (x, y, 48, h), focus="Yes", invalid="Hide", gate=gate)


def switch_entry(pid, x, y, w=70, h=28, gate=None, family="d_sw"):
    return se("switch-%s" % pid, "Button", {"version": 2, "onImage": "dswitch-on.png", "offImage": "dswitch-off.png",
                                             "buttonId": 1, "numButtonsInGroup": 1, "handleName": ph(pid),
                                             "gestureBehaviour": "Instant"},
              (x, y - 10, 70, 48), focus="Yes", invalid="Hide", gate=gate)


def trigger_entry(name, pid, family, x, y, w, h, gate=None):
    return {"version": 2,
            "componentData": {"version": 1, "name": name, "type": family,
                              "data": {"version": 1, "handleName": "Data"}},
            "handle remapping": {"version": 1, "map": [{"key": "Data", "value": ph(pid)}]},
            "bounds": bounds(x, y, w, h, gate)}


def trigger_def(width, height, label_bounds, size, name="trigger"):
    return comp([
        G["action"]("Mouse Down", "Q-Link", "Data", ""),
        G["action"]("Double Click", "Show Overlay", "Data", "menu_overlay"),
        G["action"]("Enter Pressed", "Show Overlay", "Data", "menu_overlay"),
    ], [
        G["focus_entry"](width, height),
        se("value", "Label", led("Data", "Value", size, "ffeef6f8", "left verticallyCentred"), label_bounds),
    ])


def make_knob_family(width, height, knob_size, image, name_bounds, value_bounds,
                     name_size=13.0, value_size=13.0, menu=False):
    knob_x = (width - knob_size) // 2
    knob_y = name_bounds[1] + name_bounds[3] + 1
    children = [
        G["focus_entry"](width, height),
        se("name", "Label", led("Label", "Name", name_size, "ff9bb0ba", "horizontallyCentred verticallyCentred", style="SemiBold"),
           name_bounds),
        se("knob", "Knob", G["knob_data"](image), (knob_x, knob_y, knob_size, knob_size)),
        se("value", "Label", led("Data", "Value", value_size, "ffeef6f8", "horizontallyCentred verticallyCentred", style="Regular"),
           value_bounds),
    ]
    return comp(G["overlay_actions"]("menu_overlay" if menu else "knob_overlay"), children)


def make_switch_family(width=70, height=28):
    return comp([G["qlink_action"]()], [
        G["focus_entry"](70, 48),
        se("toggle", "Button", {"version": 2, "onImage": "dswitch-on.png", "offImage": "dswitch-off.png",
                                "buttonId": 1, "numButtonsInGroup": 1, "handleName": "Data",
                                "gestureBehaviour": "Instant"}, (0, 0, 70, 48)),
    ])


def make_header_knob():
    """Compact header knob: 48 px filmstrip on the left, MASTER + value on the right."""
    children = [
        G["focus_entry"](200, 50),
        se("knob", "Knob", G["knob_data"]("aurixon-knob-48.png"), (0, 1, 48, 48)),
        se("name", "Label", led("Label", "Name", 9.5, "ff9bb0ba", "left verticallyCentred", style="SemiBold"),
           (98, 8, 92, 18)),
        se("value", "Label", led("Data", "Value", 12.0, "ffeef6f8", "left verticallyCentred"),
           (98, 25, 92, 22)),
    ]
    return comp(G["overlay_actions"]("knob_overlay"), children)


def slot_definitions():
    defs = G["_base_slots_for_bare"]()
    defs.extend([
        ("d_osc", make_knob_family(140, 102, 56, "aurixon-knob-56.png", (0, 0, 140, 22), (0, 80, 140, 22), 22.0, 22.0)),
        ("d_osc_menu", make_knob_family(140, 102, 56, "aurixon-knob-56.png", (0, 0, 140, 22), (0, 80, 140, 22), 22.0, 22.0, True)),
        ("d_env", make_knob_family(60, 94, 48, "aurixon-knob-48.png", (0, 0, 60, 22), (0, 72, 60, 22), 22.0, 22.0)),
        ("d_env_menu", make_knob_family(60, 94, 48, "aurixon-knob-48.png", (0, 0, 60, 22), (0, 72, 60, 22), 22.0, 22.0, True)),
        ("d_ctl", make_knob_family(88, 94, 48, "aurixon-knob-48.png", (0, 0, 88, 22), (0, 72, 88, 22), 22.0, 22.0)),
        ("d_ctl_menu", make_knob_family(88, 94, 48, "aurixon-knob-48.png", (0, 0, 88, 22), (0, 72, 88, 22), 22.0, 22.0, True)),
        ("d_fx", make_knob_family(72, 94, 48, "aurixon-knob-48.png", (0, 0, 72, 22), (0, 72, 72, 22), 22.0, 22.0)),
        ("d_fx_menu", make_knob_family(72, 94, 48, "aurixon-knob-48.png", (0, 0, 72, 22), (0, 72, 72, 22), 22.0, 22.0, True)),
        ("d_adv", make_knob_family(100, 94, 48, "aurixon-knob-48.png", (0, 0, 100, 22), (0, 72, 100, 22), 22.0, 22.0)),
        ("d_hdr", make_header_knob()),
        ("d_adv_menu", make_knob_family(100, 94, 48, "aurixon-knob-48.png", (0, 0, 100, 22), (0, 72, 100, 22), 22.0, 22.0, True)),
        ("d_pg", make_knob_family(130, 94, 48, "aurixon-knob-48.png", (0, 0, 130, 22), (0, 72, 130, 22), 22.0, 22.0)),
        ("d_pg_menu", make_knob_family(130, 94, 48, "aurixon-knob-48.png", (0, 0, 130, 22), (0, 72, 130, 22), 22.0, 22.0, True)),
        ("d_sw", make_switch_family(70, 48)),
        ("trig_src", trigger_def(168, 40, (4, 0, 144, 40), 22.0)),
        ("trig_dst", trigger_def(280, 40, (4, 0, 256, 40), 22.0)),
        ("trig_pol", trigger_def(94, 40, (2, 0, 76, 40), 22.0)),
        ("trig_rail", trigger_def(190, 28, (2, 0, 168, 28), 22.0)),
    ])
    existing = dict(defs)
    for alias, src in (("d_osc_knob", "d_osc"), ("d_env_knob", "d_env"), ("d_ctl_knob", "d_ctl"),
                       ("d_fx_knob", "d_fx"), ("d_adv_knob", "d_adv"), ("d_pg_knob", "d_pg"),
                       ("d_hdr_knob", "d_hdr"),
                       ("d_ctl_menu_menu", "d_ctl_menu")):
        if src in existing:
            defs.append((alias, existing[src]))
    return defs


# ---------------------------------------------------------------------------
# VOICE  (834 / 398 columns, design coordinates)
# ---------------------------------------------------------------------------
VOICE_FN = 0
VOICE_PANELS = 17
OSC_TAB_X = [552, 612, 672, 732]
OSC_TAB5_X = [552, 598, 644, 690, 736]
ENV_TAB_X = [1070, 1136, 1202]
LFO_TAB_X = [934, 989, 1044, 1099, 1154, 1209]


def voice_home_bg():
    pg = {"fn": 0, "title": "VOICE", "panel_index": 0}
    parts = start_svg()
    header_svg(parts, pg)
    # panels
    parts.append(rect(16, 68, 834, 544, PANEL_DARK, EDGE, 1, 0))
    parts.append(rect(866, 68, 398, 282, PANEL_DARK, EDGE, 1, 0))
    parts.append(rect(866, 362, 398, 250, PANEL_DARK, EDGE, 1, 0))
    # --- oscillator head / plot / frame row
    parts.append(txt(32, 95, "OSCILLATOR", 17, TEXT, 700, spacing=1.5))
    parts.append(txt(170, 94, "LIVE WAVETABLE", 9.5, MUTED, 600, spacing=1.2))
    parts.append(rect(32, 132, 800, 168, WELL, EDGE, 1, 0))
    grid(parts, 32, 132, 800, 168, 16, 8, center_y=True)
    parts.append(txt(46, 150, "LIVE WAVETABLE", 10.5, ACCENT, 700, spacing=1.1))
    parts.append(txt(150, 150, "2048 SAMPLES \u00b7 256 FRAMES", 8.5, MUTED, 600, spacing=1.0))
    for k in range(9):
        parts.append(txt(40 + k * 97.0, 293, str(k * 256), 8, DIM, 500))
    # frame slider row
    parts.append(rect(32, 310, 800, 40, "#0a1319", EDGE, 1, 0))
    parts.append(txt(44, 336, "FRAME", 11, TEXT, 700, spacing=1.2))
    for k, frac in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
        xx = 88 + 604 * frac
        parts.append(rect(round(xx), 334, 1, 6, EDGE))
        parts.append(txt(round(xx), 361, str(int(round(255 * frac))), 8, DIM, 500, "middle"))
    # footer hints
    parts.append(txt(32, 596, "Tap the waveform to open the editor. One oscillator is shown at a time; the other tabs keep their own parameters.", 9.5, MUTED, 500))
    parts.append(txt(604, 595, "OSC PARAMS \u203a", 9.5, ACCENT, 700, spacing=0.8))
    # --- envelope panel
    parts.append(txt(882, 95, "ENVELOPE \u203a", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(984, 94, "ADSR", 9, MUTED, 600, spacing=1.2))
    parts.append(rect(880, 128, 368, 108, WELL, EDGE, 1, 0))
    parts.append(txt(890, 142, "ADSR \u00b7 LIVE ENVELOPE", 8, DIM, 600, spacing=1.1))
    # --- LFO panel
    parts.append(txt(882, 389, "LFO \u203a", 17, TEXT, 700, spacing=1.4))
    parts.append(rect(880, 422, 368, 90, WELL, EDGE, 1, 0))
    parts.append(txt(890, 438, "MODULATION SHAPE", 8, DIM, 600, spacing=1.1))
    return end_svg(parts)


def _voice_lfo_controls(gates, controls):
    for i in range(4):
        n = i + 1
        g = gates[i]
        controls.append(G["plot_entry"]("home-lfo-%d" % n, "ui_lfo_plot_%d" % n, (882, 424, 364, 86), gate=g))
        for k, (pid, label) in enumerate([
                ("lfo_%d_frequency" % n, "Rate"), ("lfo_%d_sync" % n, "Sync"),
                ("lfo_%d_tempo" % n, "Tempo"), ("lfo_%d_fade_time" % n, "Fade In")]):
            controls.append(G["slot_entry"](pid, label, 882 + k * 92, 506, 88, 86, family="d_ctl", gate=g))
    for i, n in ((4, 1), (5, 2)):
        g = gates[i]
        controls.append(G["plot_entry"]("home-rand-%d" % n, "ui_lfo_plot_%d" % (i + 1), (882, 424, 364, 86), gate=g))
        for k, (pid, label) in enumerate([
                ("random_%d_frequency" % n, "Rate"), ("random_%d_sync" % n, "Sync"),
                ("random_%d_tempo" % n, "Tempo"), ("random_%d_style" % n, "Style")]):
            controls.append(G["slot_entry"](pid, label, 882 + k * 92, 506, 88, 86, family="d_ctl", gate=g))


def voice_home_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    controls = [ie("skin-background", "bg-0-0.png", (0, 0, 1280, 628), gate=pg)]
    controls.extend(header_controls(pg))
    cnt = ph("ui_osc_count")
    wt = ph("ui_wt_osc")
    # OSC tabs: 4 full-width tabs + "+" in the normal state; a compact 5-tab strip when all 5 exist
    for i, x in enumerate(OSC_TAB_X):
        g = [pg, rng_gate(i, 3, 5, cnt)]
        controls.append(btn("osc tab %d" % (i + 1), x, 68, 52, 48, wt, i, 5,
                            "osctab-%d-on.png" % (i + 1), "osctab-%d-off.png" % (i + 1), g))
    g = [pg, rng_gate(0, 3, 5, cnt)]
    controls.append(btn("osc add", 794, 68, 46, 48, ph("ui_osc_add"), 1, 1, "osctab-plus.png", "osctab-plus.png", g))
    for i, x in enumerate(OSC_TAB5_X):
        g = [pg, rng_gate(4, 4, 5, cnt)]
        controls.append(btn("osc tab 5-set %d" % (i + 1), x, 68, 42, 48, wt, i, 5,
                            "osctab5-%d-on.png" % (i + 1), "osctab5-%d-off.png" % (i + 1), g))
    # footer remove
    g = [pg, rng_gate(1, 4, 5, cnt)]
    controls.append(ie("osc-remove-label", "osc-remove.png", (696, 574, 96, 30), gate=g))
    controls.append(hit(696, 574, 96, 30, ph("ui_osc_delete"), 1, 1, g, "osc delete"))
    for i in range(5):
        g = [pg, idx_gate(i, 5, wt)]
        controls.append(hit(600, 574, 88, 30, handle, 1 + i, count, g, "osc params"))
        controls.append(G["plot_entry"]("home-osc-%d" % (i + 1), "ui_osc_wave_%d" % (i + 1),
                                        (33, 133, 798, 166), gate=g))
        controls.append(hit(32, 132, 800, 168, handle, 6, count, g, "wavetable editor"))
        controls.append(slider_h("home-frame-%d" % (i + 1), "osc_%d_wave_frame" % (i + 1),
                                 (88, 319, 604, 22), gate=g))
        controls.append(val_label("home-frame-val-%d" % (i + 1), "osc_%d_wave_frame" % (i + 1),
                                  (708, 314, 96, 32), 16.0, "ffeef6f8", "right verticallyCentred", gate=g))
        n = i + 1
        row1 = [("osc_%d_level" % n, "Level"), ("osc_%d_pan" % n, "Pan"),
                ("osc_%d_tune" % n, "Tune"), ("osc_%d_transpose" % n, "Transpose")]
        row2 = [("osc_%d_on" % n, "Power"), ("osc_%d_unison_voices" % n, "Unison Voices"),
                ("osc_%d_unison_detune" % n, "Detune"), ("osc_%d_distortion_amount" % n, "Distortion")]
        for c, (pid, label) in enumerate(row1):
            controls.append(G["slot_entry"](pid, label, 62 + c * 200, 372, 140, 94, family="d_osc", gate=g))
        for c, (pid, label) in enumerate(row2):
            controls.append(G["slot_entry"](pid, label, 62 + c * 200, 474, 140, 94, family="d_osc", gate=g))
    # ENV tabs + content
    for i in range(3):
        controls.append(btn("env tab %d" % (i + 1), ENV_TAB_X[i], 68, 60, 48, "Local/3/envTab", i, 3,
                            "envtab-%d-on.png" % (i + 1), "envtab-%d-off.png" % (i + 1), [pg]))
    for i in range(3):
        n = i + 1
        g = [pg, idx_gate(i, 3, "Local/3/envTab")]
        controls.append(hit(878, 71, 98, 40, handle, 7 + i, count, g, "env detail"))
        controls.append(se("home-env-%d" % n, "Envelope",
                           G["envelope_data"](["env_%d_%s" % (n, k) for k in ("attack", "decay", "sustain", "release")],
                                              "ENV %d" % n, compact=True),
                           (882, 131, 364, 102), focus="Yes", invalid="Hide", gate=g))
        for k, key in enumerate(["delay", "hold", "attack", "decay", "sustain", "release"]):
            controls.append(G["slot_entry"]("env_%d_%s" % (n, key), key.upper(), 878 + k * 61, 246, 60, 84,
                                            family="d_env", gate=g))
    # LFO tabs (LFO 1-4, RAND 1-2) + content
    for i in range(6):
        g = [pg]
        if i < 4:
            controls.append(btn("lfo tab %d" % (i + 1), LFO_TAB_X[i], 362, 52, 48, "Local/6/lfoSel", i, 6,
                                "lfotab-%d-on.png" % (i + 1), "lfotab-%d-off.png" % (i + 1), g))
        else:
            controls.append(btn("rand tab %d" % (i - 3), LFO_TAB_X[i], 362, 52, 48, "Local/6/lfoSel", i, 6,
                                "randtab-%d-on.png" % (i - 3), "randtab-%d-off.png" % (i - 3), g))
    lfo_gates = [[pg, idx_gate(i, 6, "Local/6/lfoSel")] for i in range(6)]
    _voice_lfo_controls(lfo_gates, controls)
    for i in range(4):
        controls.append(hit(878, 366, 60, 40, handle, 13 + i, count, lfo_gates[i], "lfo detail"))
    # close the RAND-selector detail hole: nothing extra (RAND has no detail panel)
    return controls


# ---------------------------------------------------------------------------
# Secondary detail pages (all old 4x4 parameter pages stay reachable)
# ---------------------------------------------------------------------------
def local_tab_positions(count):
    width, gap = 108, 8
    total = count * width + (count - 1) * gap
    start = 420
    return [(start + i * (width + gap), 58, width, 48) for i in range(count)]


def close_button(handle, count, gate):
    return hit(16, 61, 88, 40, handle, 0, count, gate, "close")


def graph_slot(p, graph):
    v0 = p["views"][0]
    rs = v0.get("row_start", [0, 0, 0, 0])
    if all(s >= 1 for s in rs):
        return (graph["x"], 112, graph["w"], 116)
    if rs[0] >= 1 and graph["w"] <= 232:
        return (24, 112, graph["w"], 116)
    return None


def _detail_toolbar(parts, page, tab_count):
    parts.append(rect(0, 56, 1280, 52, "#0a1319d9"))
    parts.append(rect(0, 107, 1280, 1, EDGE))
    parts.append(rect(16, 61, 88, 40, "#14262b", EDGE, 1, 0))
    parts.append(txt(60, 86, "\u2190 CLOSE", 12, ACCENT, 700, "middle", 0.6))
    parts.append(txt(116, 88, page.get("title", ""), 17, TEXT, 700, spacing=1.2))
    if tab_count > 1 and page.get("local_tabs"):
        for i, ((x, y, w, h), label) in enumerate(zip(local_tab_positions(tab_count), page["local_tabs"])):
            parts.append(txt(x + w / 2, y + 30, label, 16, ACCENT if i == 0 else "#c6cec6", 700, "middle", 0.8))


def page_background(page):
    parts = start_svg()
    header_svg(parts, page)
    view_count = len(page["views"])
    _detail_toolbar(parts, page, view_count)
    cells = set()
    for view in page["views"]:
        for col, entries in enumerate(view["cols"]):
            start = view["row_start"][col]
            for off in range(len(entries)):
                cells.add((start + off, col))
    for row, col in sorted(cells):
        parts.append(rect(G["COL_X"][col], G["ROW_Y"][row], 232, 116, PANEL, EDGE, 1, 0))
    for graph in page.get("graphs", []):
        slot = graph_slot(page, graph)
        if not slot:
            continue
        gx, gy, gw, gh = slot
        parts.append(rect(gx, gy, gw, gh, WELL, EDGE, 1, 0))
        parts.append(txt(gx + 10, gy + 19, graph.get("title", ""), 10, MUTED, 600, spacing=1.0))
        if graph["kind"] == "plot":
            grid(parts, gx + 8, gy + 30, gw - 16, gh - 40, 16, 4, center_y=True)
    return end_svg(parts)


def standard_panel_components(p, handle, idx, count):
    gate = panel_gate(handle, idx, count)
    controls = [ie("skin-background", "bg-%d-%d.png" % (p["fn"], p["sub"]), (0, 0, 1280, 628), gate=gate)]
    controls.extend(header_controls(gate))
    if idx > 0:
        controls.append(close_button(handle, count, gate))
    view_count = len(p["views"])
    for vi, (x, y, w, h) in enumerate(local_tab_positions(view_count)):
        if view_count > 1:
            controls.append(G["local_button_entry"](vi, view_count, x, y, w, h, gate=gate))
    for graph in p.get("graphs", []):
        slot = graph_slot(p, graph)
        if not slot:
            continue
        gx, gy, gw, gh = slot
        if graph["kind"] == "plot":
            controls.append(G["plot_entry"]("graph-%s" % graph["param"], graph["param"],
                                            (gx + 8, gy + 30, gw - 16, gh - 40), gate=gate))
        else:
            controls.append(se("graph-envelope-%s" % graph["title"], "Envelope",
                               G["envelope_data"](graph["handles"], graph["title"]),
                               (gx + 8, gy + 30, gw - 16, gh - 40), focus="Yes", invalid="Hide", gate=gate))
    for vi, view in enumerate(p["views"]):
        gates = [gate]
        if view_count > 1:
            gates.append(idx_gate(vi, view_count, "Local/%d/view" % view_count))
        for col, entries in enumerate(view["cols"]):
            start = view["row_start"][col]
            for off, (pid, label) in enumerate(entries):
                row = start + off
                controls.append(G["slot_entry"](pid, label, G["COL_X"][col], G["ROW_Y"][row], 232, 116,
                                                family="grid", gate=gates))
    return controls


# ---------------------------------------------------------------------------
# WAVETABLE EDITOR (voice panel 6)
# ---------------------------------------------------------------------------
WT_TOOL_TABS = [(420, "wttab-2d-on.png", "wttab-2d-off.png"),
                (508, "wttab-3d-on.png", "wttab-3d-off.png"),
                (596, "wttab-sample-on.png", "wttab-sample-off.png")]


def wt_editor_bg():
    pg = {"fn": 0, "title": "WAVETABLE EDITOR", "panel_index": 1}
    parts = start_svg()
    header_svg(parts, pg)
    parts.append(rect(0, 56, 1280, 56, "#0a1319d9"))
    parts.append(rect(0, 111, 1280, 1, EDGE))
    parts.append(rect(16, 64, 104, 48, "#14262b", EDGE, 1, 0))
    parts.append(txt(68, 94, "\u2190 CLOSE", 14, ACCENT, 700, "middle", 0.6))
    parts.append(txt(136, 94, "WAVETABLE EDITOR", 17, TEXT, 700, spacing=1.3))
    parts.append(txt(1056, 92, "EDITOR VIEW \u00b7 RETURNS TO VOICE", 9, MUTED, 600, "end", 1.0))
    # canvas + rail
    parts.append(rect(16, 116, 994, 388, WELL, EDGE, 1, 0))
    parts.append(rect(1024, 116, 240, 388, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(28, 138, "2D / CURRENT FRAME", 10.5, ACCENT, 700, spacing=1.2))
    parts.append(txt(300, 138, "16 EDIT HANDLES \u00b7 DRAG A COLUMN BELOW TO RESHAPE THIS FRAME", 8.5, DIM, 600, spacing=0.8))
    grid(parts, 28, 148, 970, 292, 16, 8, center_y=True)
    parts.append(txt(28, 500, "POINT EDIT \u00b7 16 HANDLES", 8.5, MUTED, 600, spacing=1.0))
    # frame row + footer
    parts.append(rect(16, 512, 994, 52, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 542, "FRAME", 11, TEXT, 700, spacing=1.2))
    parts.append(txt(16, 590, "\u2190 CLOSE returns to VOICE", 9.5, MUTED, 500))
    parts.append(txt(1060, 590, "2D / 3D / SAMPLE \u2014 one view at a time", 9.5, MUTED, 500, "end"))
    # rail: frame readout
    parts.append(txt(1044, 134, "FRAME", 9.5, MUTED, 600, spacing=1.2))
    parts.append(txt(1214, 174, "/ 255", 12, DIM, 500))
    # rail: OSC selector label
    parts.append(txt(1044, 204, "OSC", 9.5, MUTED, 600, spacing=1.2))
    # rail: EDIT row
    parts.append(txt(1044, 238, "EDIT", 9.5, MUTED, 600, spacing=1.2))
    parts.append(rect(1044, 246, 84, 30, "#123037", ACCENT, 1, 0))
    parts.append(txt(1086, 266, "DRAW", 11, ACCENT, 700, "middle", 1.2))
    parts.append(txt(1238, 266, "SMOOTH", 10, MUTED, 600, "end", 1.0))
    # rail: metadata
    parts.append(rect(1044, 292, 200, 1, EDGE_SOFT))
    for i, label in enumerate(["Name", "Frames", "Frame size", "Source"]):
        parts.append(txt(1044, 312 + i * 17, label, 9.5, MUTED, 500))
    parts.append(txt(1238, 312, "256", 9.5, TEXT, 500, "end"))
    parts.append(txt(1238, 329, "2048", 9.5, TEXT, 500, "end"))
    parts.append(txt(1238, 346, "Factory / Preset", 9.5, TEXT, 500, "end"))
    parts.append(rect(1044, 360, 200, 1, EDGE_SOFT))
    parts.append(txt(1044, 382, "SHAPE", 9.5, MUTED, 600, "start", 1.0))
    parts.append(txt(1044, 410, "WAVETABLE", 9.5, MUTED, 600, "start", 1.0))
    parts.append(rect(1044, 424, 200, 1, EDGE_SOFT))
    parts.append(txt(1044, 446, "DRAW POINTS: drag a column in the", 9, MUTED, 500))
    parts.append(txt(1044, 460, "strip below to reshape this frame.", 9, MUTED, 500))
    parts.append(txt(1044, 482, "Double-tap a value box to pick.", 9, DIM, 500))
    return end_svg(parts)


def _wt_bg_variant(view):
    """3D and SAMPLE versions of the editor background (shared chrome)."""
    pg = {"fn": 0, "title": "WAVETABLE EDITOR", "panel_index": 1}
    parts = start_svg()
    header_svg(parts, pg)
    parts.append(rect(0, 56, 1280, 56, "#0a1319d9"))
    parts.append(rect(0, 111, 1280, 1, EDGE))
    parts.append(rect(16, 64, 104, 48, "#14262b", EDGE, 1, 0))
    parts.append(txt(68, 94, "\u2190 CLOSE", 14, ACCENT, 700, "middle", 0.6))
    parts.append(txt(136, 94, "WAVETABLE EDITOR", 17, TEXT, 700, spacing=1.3))
    parts.append(txt(1056, 92, "EDITOR VIEW \u00b7 RETURNS TO VOICE", 9, MUTED, 600, "end", 1.0))
    parts.append(rect(16, 116, 994, 388, WELL, EDGE, 1, 0))
    parts.append(rect(1024, 116, 240, 388, PANEL_DARK, EDGE, 1, 0))
    if view == 1:
        parts.append(txt(28, 138, "3D / FRAME STACK", 10.5, ACCENT, 700, spacing=1.2))
        parts.append(txt(300, 138, "5 LIVE SLICES \u00b7 DEPTH 0\u2013255", 8.5, DIM, 600, spacing=0.8))
        grid(parts, 28, 148, 970, 292, 16, 8, center_y=True)
        parts.append(txt(28, 500, "SLICE DEPTH: NEAR (TOP) \u2192 FAR (BOTTOM)", 8.5, MUTED, 600, spacing=1.0))
    else:
        parts.append(txt(28, 138, "SAMPLE / WAVEFORM GRID", 10.5, ACCENT, 700, spacing=1.2))
        parts.append(txt(300, 138, "128 SAMPLES \u00b7 16 \u00d7 8 GRID", 8.5, DIM, 600, spacing=0.8))
        grid(parts, 28, 148, 970, 292, 16, 8, center_y=True)
        parts.append(txt(28, 500, "POINT EDIT \u00b7 16 HANDLES", 8.5, MUTED, 600, spacing=1.0))
    parts.append(rect(16, 512, 994, 52, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 542, "FRAME", 11, TEXT, 700, spacing=1.2))
    parts.append(txt(16, 590, "\u2190 CLOSE returns to VOICE", 9.5, MUTED, 500))
    parts.append(txt(1060, 590, "2D / 3D / SAMPLE \u2014 one view at a time", 9.5, MUTED, 500, "end"))
    parts.append(txt(1044, 134, "FRAME", 9.5, MUTED, 600, spacing=1.2))
    parts.append(txt(1214, 174, "/ 255", 12, DIM, 500))
    parts.append(txt(1044, 204, "OSC", 9.5, MUTED, 600, spacing=1.2))
    parts.append(txt(1044, 238, "EDIT", 9.5, MUTED, 600, spacing=1.2))
    parts.append(rect(1044, 246, 84, 30, "#123037", ACCENT, 1, 0))
    parts.append(txt(1086, 266, "DRAW", 11, ACCENT, 700, "middle", 1.2))
    parts.append(txt(1238, 266, "SMOOTH", 10, MUTED, 600, "end", 1.0))
    parts.append(rect(1044, 292, 200, 1, EDGE_SOFT))
    for i, label in enumerate(["Name", "Frames", "Frame size", "Source"]):
        parts.append(txt(1044, 312 + i * 17, label, 9.5, MUTED, 500))
    parts.append(txt(1238, 312, "256", 9.5, TEXT, 500, "end"))
    parts.append(txt(1238, 329, "2048", 9.5, TEXT, 500, "end"))
    parts.append(txt(1238, 346, "Factory / Preset", 9.5, TEXT, 500, "end"))
    parts.append(rect(1044, 360, 200, 1, EDGE_SOFT))
    parts.append(txt(1044, 382, "SHAPE", 9.5, MUTED, 600, "start", 1.0))
    parts.append(txt(1044, 410, "WAVETABLE", 9.5, MUTED, 600, "start", 1.0))
    parts.append(rect(1044, 424, 200, 1, EDGE_SOFT))
    parts.append(txt(1044, 446, "DRAW POINTS: drag a column in the", 9, MUTED, 500))
    parts.append(txt(1044, 460, "strip below to reshape this frame.", 9, MUTED, 500))
    parts.append(txt(1044, 482, "Double-tap a value box to pick.", 9, DIM, 500))
    return end_svg(parts)


def wt_editor_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    sel = "Local/3/wtView"
    controls = []
    for v in range(3):
        img = ["bg-0-6.png", "bg-0-6-3d.png", "bg-0-6-sample.png"][v]
        controls.append(ie("skin-background-%d" % v, img, (0, 0, 1280, 628), gate=[pg, idx_gate(v, 3, sel)]))
    controls.extend(header_controls(pg))
    for i, (x, on, off) in enumerate(WT_TOOL_TABS):
        controls.append(btn("wt view %d" % i, x, 66, 84, 44, sel, i, 3, on, off, [pg]))
    controls.append(hit(16, 64, 104, 48, handle, 0, count, pg, "close wavetable editor"))
    g0 = [pg, idx_gate(0, 3, sel)]
    g1 = [pg, idx_gate(1, 3, sel)]
    g2 = [pg, idx_gate(2, 3, sel)]
    controls.append(G["plot_entry"]("wt-2d", "ui_wt_plot", (29, 150, 968, 288), gate=g0))
    controls.append(G["plot_entry"]("wt-sample", "ui_wt_plot", (29, 150, 968, 288), gate=g2))
    for s in range(5):
        controls.append(G["plot_entry"]("wt-slice-%d" % (s + 1), "ui_wt_slice_%d" % (s + 1),
                                        (62 + s * 26, 152 + s * 56, 900 - s * 56, 46), gate=g1))
    # 16 point editors (drag handles) for 2D and SAMPLE views
    for point in range(16):
        g = [g0, g2]
        controls.append(slider_h("wt-point-%d" % (point + 1), "ui_wt_point_%d" % (point + 1),
                                 (44 + point * 60, 450, 40, 46), gate=g, bipolar=True,
                                 value_colour="ff63e6df", bg_colour="ff0a1419", outline_colour="ff1b2c35"))
    # rail: frame value, OSC selector, edit modes, metadata name, shape / wavetable pickers
    controls.append(val_label("wt-frame-big", "ui_wt_frame", (1040, 142, 154, 44), 32.0, "ffeef6f8", "left verticallyCentred", gate=pg))
    controls.append(trigger_entry("wt-osc-pick", "ui_wt_osc", "trig_rail", 1036, 186, 178, 26, gate=pg))
    for i in range(5):
        g = [pg, idx_gate(i, 5, ph("ui_wt_osc"))]
        controls.append(switch_entry("osc_%d_smooth_interpolation" % (i + 1), 1152, 246, 70, 28, gate=g))
    controls.append(val_label("wt-metadata-name", "factory_preset", (1090, 303, 148, 16), 9.5, "ffeef6f8", "right verticallyCentred", gate=pg))
    controls.append(trigger_entry("wt-shape-pick", "ui_wt_shape", "trig_rail", 1040, 368, 178, 26, gate=pg))
    controls.append(trigger_entry("wt-file-pick", "ui_wt_file", "trig_rail", 1040, 396, 178, 26, gate=pg))
    controls.append(slider_h("wt-frame-slider", "ui_wt_frame", (96, 524, 790, 24), gate=pg))
    controls.append(val_label("wt-frame-row-val", "ui_wt_frame", (900, 524, 94, 26), 14.0, "ffeef6f8", "right verticallyCentred", gate=pg))
    controls.append(val_label("wt-footer-frame", "ui_wt_frame", (102, 576, 46, 20), 9.5, "ffeef6f8", "left verticallyCentred", gate=pg))
    return controls


# ---------------------------------------------------------------------------
# FILES / TUNING (advance panel 18) and LFO SHAPE EDITOR (advance panel 17)
# ---------------------------------------------------------------------------
def files_bg():
    pg = {"fn": 3, "title": "FILES / TUNING", "panel_index": 1}
    parts = start_svg()
    header_svg(parts, pg)
    _detail_toolbar(parts, {"title": "FILES / TUNING"}, 0)
    parts.append(rect(16, 116, 1248, 230, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 144, "CONTENT FOLDERS \u00b7 SAMPLES / SOUNDFONTS / TUNINGS", 12, TEXT, 700, spacing=1.2))
    notes = [
        "Copy your files into the plugin's Content/User folders, then choose them here.",
        "Samples: Content/User/Samples (.wav)  \u00b7  SoundFonts: Content/User/Soundfonts (.sf2)  \u00b7  Tunings: Content/User/Tuning (.scl .kbm .tun)",
        "Samples load into the selected sampler; SoundFont replaces the active bank; tuning is saved with the project.",
        "Use the SoundFont module on the SMP 1 page to choose a program. Wavetables and LFO shapes have their own editors on VOICE and ADVANCE.",
    ]
    for i, note in enumerate(notes):
        parts.append(txt(32, 176 + i * 26, note, 12, MUTED if i else TEXT, 500))
    parts.append(rect(16, 356, 1248, 240, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 384, "LOADERS", 12, TEXT, 700, spacing=1.2))
    return end_svg(parts)


def files_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    controls = [ie("skin-background", "bg-3-18.png", (0, 0, 1280, 628), gate=pg)]
    controls.extend(header_controls(pg))
    controls.append(close_button(handle, count, pg))
    for i, (pid, label) in enumerate([
            ("ui_sample_target", "Sample Target"), ("ui_sample_file", "Load Sample"),
            ("ui_sf_file", "Load SoundFont"), ("ui_tuning_file", "Load Tuning")]):
        controls.append(G["slot_entry"](pid, label, 24 + i * 248, 420, 232, 116, family="grid", gate=pg))
    return controls


def lfo_editor_bg():
    pg = {"fn": 3, "title": "LFO SHAPE EDITOR", "panel_index": 1}
    parts = start_svg()
    header_svg(parts, pg)
    _detail_toolbar(parts, {"title": "LFO SHAPE EDITOR"}, 0)
    parts.append(rect(16, 116, 900, 330, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 142, "LIVE LFO SHAPE", 11, ACCENT, 700, spacing=1.2))
    parts.append(rect(28, 152, 872, 236, WELL, EDGE, 1, 0))
    grid(parts, 28, 152, 872, 236, 16, 8, center_y=True)
    parts.append(txt(32, 464, "DRAW LFO \u00b7 16 POINTS", 11, MUTED, 600, spacing=1.0))
    parts.append(rect(928, 116, 336, 330, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(944, 142, "SOURCE", 11, MUTED, 600, spacing=1.2))
    parts.append(txt(944, 292, "8 SHAPES \u00b7 16 POINTS EACH", 11, MUTED, 600, spacing=0.9))
    parts.append(txt(944, 310, "DRAG THE COLUMNS BELOW TO DRAW", 9, DIM, 600, spacing=1.0))
    parts.append(txt(944, 344, "SOURCE: LFO 1\u20138 \u00b7 SHAPE \u00b7 IMPORT", 9, DIM, 500))
    return end_svg(parts)


def lfo_editor_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    controls = [ie("skin-background", "bg-3-17.png", (0, 0, 1280, 628), gate=pg)]
    controls.extend(header_controls(pg))
    controls.append(close_button(handle, count, pg))
    for i in range(8):
        g = [pg, idx_gate(i, 8, ph("ui_lfo_editor_lfo"))]
        controls.append(G["plot_entry"]("lfo-edit-%d" % i, "ui_lfo_plot_%d" % (i + 1), (29, 154, 870, 232), gate=g))
        controls.append(btn("lfo edit tab %d" % (i + 1), 560 + i * 55, 62, 52, 44,
                            ph("ui_lfo_editor_lfo"), i, 8,
                            "lfotab-%d-on.png" % (i + 1), "lfotab-%d-off.png" % (i + 1), [pg]))
    for point in range(16):
        controls.append(slider_h("lfo-p%d" % (point + 1), "ui_lfo_point_%d" % (point + 1),
                                 (40 + point * 54, 482, 44, 46), gate=pg, value_colour="ff63e6df",
                                 bg_colour="ff0a1419", outline_colour="ff1b2c35"))
    controls.append(G["slot_entry"]("ui_lfo_file", "Import", 944, 160, 88, 86, family="d_ctl_menu", gate=pg))
    controls.append(G["slot_entry"]("ui_lfo_shape", "Shape", 1040, 160, 88, 86, family="d_ctl_menu", gate=pg))
    controls.append(G["slot_entry"]("ui_lfo_editor_lfo", "LFO", 1136, 160, 88, 86, family="d_ctl_menu", gate=pg))
    controls.append(se("lfo-edit-note", "Label", {"version": 1, "textStyle": ts(11, "ff9bb0ba"), "type": "Text",
                                                  "text": "8 LFO shapes \u00b7 16 points each \u00b7 import a .aurixonlfo or pick a factory shape."},
                       (944, 280, 304, 40), focus="No", invalid="Show", gate=pg))
    return controls


# ---------------------------------------------------------------------------
# WAVETABLE EDITOR v2 (22 px native labels, 48 px targets, thumbs on SVG tracks)
# ---------------------------------------------------------------------------
def _wt_bg(view):
    pg = {"fn": 0, "title": "WAVETABLE EDITOR", "panel_index": 1}
    parts = start_svg()
    header_svg(parts, pg)
    parts.append(rect(0, 56, 1280, 56, "#0a1319d9"))
    parts.append(rect(0, 111, 1280, 1, EDGE))
    parts.append(rect(16, 64, 104, 48, "#14262b", EDGE, 1, 0))
    parts.append(txt(68, 94, "\u2190 CLOSE", 14, ACCENT, 700, "middle", 0.6))
    parts.append(txt(136, 94, "WAVETABLE EDITOR", 17, TEXT, 700, spacing=1.3))
    parts.append(txt(1016, 92, "EDITOR VIEW \u00b7 RETURNS TO VOICE", 9, MUTED, 600, "end", 1.0))
    parts.append(rect(16, 116, 994, 388, WELL, EDGE, 1, 0))
    parts.append(rect(1024, 116, 240, 388, PANEL_DARK, EDGE, 1, 0))
    grid(parts, 28, 148, 970, 290, 16, 8, center_y=True)
    if view == 0:
        parts.append(txt(28, 138, "2D / CURRENT FRAME", 10.5, ACCENT, 700, spacing=1.2))
        parts.append(txt(300, 138, "16 EDIT HANDLES \u00b7 DRAG A COLUMN BELOW TO RESHAPE THIS FRAME", 8.5, DIM, 600, spacing=0.8))
        parts.append(txt(28, 500, "POINT EDIT \u00b7 16 HANDLES", 8.5, MUTED, 600, spacing=1.0))
    elif view == 1:
        parts.append(txt(28, 138, "3D / FRAME STACK", 10.5, ACCENT, 700, spacing=1.2))
        parts.append(txt(300, 138, "5 LIVE SLICES \u00b7 DEPTH 0\u2013255", 8.5, DIM, 600, spacing=0.8))
        parts.append(txt(28, 500, "SLICE DEPTH: NEAR (TOP) \u2192 FAR (BOTTOM)", 8.5, MUTED, 600, spacing=1.0))
    else:
        parts.append(txt(28, 138, "SAMPLE / WAVEFORM GRID", 10.5, ACCENT, 700, spacing=1.2))
        parts.append(txt(300, 138, "128 SAMPLES \u00b7 16 \u00d7 8 GRID", 8.5, DIM, 600, spacing=0.8))
        parts.append(txt(28, 500, "POINT EDIT \u00b7 16 HANDLES", 8.5, MUTED, 600, spacing=1.0))
    # frame row + tracks
    parts.append(rect(16, 512, 994, 52, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 542, "FRAME", 11, TEXT, 700, spacing=1.2))
    parts.append(rect(96, 540, 790, 5, TRACK))
    for k, frac in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
        xx = 96 + 790 * frac
        parts.append(rect(round(xx), 548, 1, 5, EDGE))
        parts.append(txt(round(xx), 507, str(int(round(255 * frac))), 7, DIM, 500, "middle"))
    # footer
    parts.append(txt(16, 590, "\u2190 CLOSE returns to VOICE", 9.5, MUTED, 500))
    parts.append(txt(100, 590, "FRAME", 9.5, MUTED, 600, spacing=1.0))
    parts.append(txt(216, 590, "/ 255 \u00b7 256 frames \u00b7 2048 samples", 9.5, MUTED, 500))
    parts.append(txt(1016, 590, "2D / 3D / SAMPLE \u2014 one view at a time", 9.5, MUTED, 500, "end"))
    # rail
    parts.append(txt(1044, 130, "FRAME", 9.5, MUTED, 600, spacing=1.2))
    parts.append(txt(1214, 174, "/ 255", 12, DIM, 500))
    parts.append(txt(1044, 194, "OSC", 9.5, MUTED, 600, spacing=1.2))
    parts.append(txt(1044, 238, "EDIT", 9.5, MUTED, 600, spacing=1.2))
    parts.append(rect(1044, 246, 84, 30, "#123037", ACCENT, 1, 0))
    parts.append(txt(1086, 266, "DRAW", 11, ACCENT, 700, "middle", 1.2))
    parts.append(txt(1156, 238, "SMOOTH", 9.5, MUTED, 600, spacing=1.0))
    parts.append(rect(1044, 292, 200, 1, EDGE_SOFT))
    for i, label in enumerate(["Name", "Frames", "Frame size", "Source"]):
        parts.append(txt(1044, 310 + i * 17, label, 9.5, MUTED, 500))
    parts.append(txt(1238, 331, "256", 9.5, TEXT, 500, "end"))
    parts.append(txt(1238, 347, "2048", 9.5, TEXT, 500, "end"))
    parts.append(txt(1238, 363, "Factory / Preset", 9.5, TEXT, 500, "end"))
    parts.append(rect(1044, 376, 200, 1, EDGE_SOFT))
    parts.append(txt(1044, 392, "SHAPE", 9.5, MUTED, 600, "start", 1.0))
    parts.append(txt(1044, 438, "WAVETABLE", 9.5, MUTED, 600, "start", 1.0))
    parts.append(rect(1044, 480, 200, 1, EDGE_SOFT))
    parts.append(txt(1044, 493, "DRAW POINTS: drag a column in the strip", 8, MUTED, 500))
    parts.append(txt(1044, 503, "below. Double-tap a value to pick.", 8, MUTED, 500))
    return end_svg(parts)


def wt_editor_bg():
    return _wt_bg(0)


def _wt_bg_variant(view):
    return _wt_bg(view)


def wt_editor_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    sel = "Local/3/wtView"
    controls = []
    for v in range(3):
        img = ["bg-0-6.png", "bg-0-6-3d.png", "bg-0-6-sample.png"][v]
        controls.append(ie("skin-background-%d" % v, img, (0, 0, 1280, 628), gate=[pg, idx_gate(v, 3, sel)]))
    controls.extend(header_controls(pg))
    for i, (x, on, off) in enumerate(WT_TOOL_TABS):
        controls.append(btn("wt view %d" % i, x, 64, 84, 44, sel, i, 3, on, off, [pg]))
    controls.append(hit(16, 64, 104, 48, handle, 0, count, pg, "close wavetable editor"))
    g0 = [pg, idx_gate(0, 3, sel)]
    g1 = [pg, idx_gate(1, 3, sel)]
    g2 = [pg, idx_gate(2, 3, sel)]
    for _nm, _im, _gg in (("wt-strip-2d", "wt-2d-strip.png", g0),
                           ("wt-strip-3d", "wt-3d-strip.png", g1),
                           ("wt-strip-sample", "wt-sample-strip.png", g2)):
        controls.append(se(_nm, "Image", {"version": 2, "imageType": "FilmStrip", "colour": "0",
                                           "image": _im, "numFrames": 24, "handleName": ph("ui_wt_frame")},
                           (29, 150, 968, 286), focus="No", invalid="Hide", gate=_gg))
    for point in range(16):
        controls.append(slider_v("wt-point-2d-%d" % (point + 1), "ui_wt_point_%d" % (point + 1),
                                 44 + point * 60, 316, gate=g0, h=112, bipolar=True))
    for point in range(16):
        controls.append(slider_v("wt-point-sm-%d" % (point + 1), "ui_wt_point_%d" % (point + 1),
                                 44 + point * 60, 316, gate=g2, h=112, bipolar=True))
    controls.append(val_label("wt-frame-big", "ui_wt_frame", (1040, 138, 154, 44), 32.0, "ffeef6f8", "left verticallyCentred", gate=pg))
    controls.append(trigger_entry("wt-osc-pick", "ui_wt_osc", "trig_rail", 1036, 198, 200, 28, gate=pg))
    for i in range(5):
        g = [pg, idx_gate(i, 5, ph("ui_wt_osc"))]
        controls.append(switch_entry("osc_%d_smooth_interpolation" % (i + 1), 1156, 246, 70, 28, gate=g))
    controls.append(val_label("wt-metadata-name", "factory_preset", (1116, 297, 124, 26), 22.0, "ffeef6f8", "right verticallyCentred", gate=pg))
    controls.append(trigger_entry("wt-shape-pick", "ui_wt_shape", "trig_rail", 1036, 396, 200, 28, gate=pg))
    controls.append(trigger_entry("wt-file-pick", "ui_wt_file", "trig_rail", 1036, 442, 200, 28, gate=pg))
    controls.append(slider_h("wt-frame-slider", "ui_wt_frame", (96, 518, 790, 48), gate=pg))
    controls.append(val_label("wt-frame-row-val", "ui_wt_frame", (900, 522, 94, 32), 22.0, "ffeef6f8", "right verticallyCentred", gate=pg))
    controls.append(val_label("wt-footer-frame", "ui_wt_frame", (150, 566, 60, 32), 22.0, "ffeef6f8", "left verticallyCentred", gate=pg))
    return controls


# ---------------------------------------------------------------------------
# MATRIX v2 (22 px native labels, track-and-thumb amounts)
# ---------------------------------------------------------------------------
def _matrix_right_bg(parts):
    parts.append(rect(924, 68, 340, 244, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(944, 92, "LFO / RAND SOURCES", 11, TEXT, 700, spacing=1.0))
    parts.append(txt(1244, 92, "SOURCE MONITOR", 8, MUTED, 600, "end", 1.0))
    parts.append(rect(940, 106, 308, 1, EDGE_SOFT))
    lfo_rows = [
        ("LFO 1", "TRIANGLE", ACCENT, [0.5, 0.64, 0.82, 0.9, 0.82, 0.64, 0.5, 0.36, 0.18, 0.1, 0.18, 0.36, 0.5]),
        ("LFO 2", "SINE", ACCENT, [0.5, 0.64, 0.79, 0.89, 0.93, 0.89, 0.79, 0.64, 0.5, 0.36, 0.21, 0.11, 0.07, 0.11, 0.21, 0.36, 0.5]),
        ("LFO 3", "TRIANGLE", ACCENT, [0.5, 0.64, 0.82, 0.9, 0.82, 0.64, 0.5, 0.36, 0.18, 0.1, 0.18, 0.36, 0.5]),
        ("LFO 4", "SQUARE", ACCENT, [0.86, 0.86, 0.86, 0.86, 0.2, 0.2, 0.2, 0.2, 0.86, 0.86, 0.86, 0.86, 0.2]),
        ("RAND 1", "PERLIN", VIOLET, [0.44, 0.52, 0.46, 0.6, 0.66, 0.54, 0.4, 0.34, 0.48, 0.6, 0.52, 0.44, 0.5]),
        ("RAND 2", "PERLIN", VIOLET, [0.52, 0.46, 0.56, 0.5, 0.38, 0.44, 0.58, 0.64, 0.52, 0.4, 0.46, 0.56, 0.5]),
    ]
    for i, (name, shape, colour, vals) in enumerate(lfo_rows):
        y = 108 + i * 31
        parts.append(rect(940, y + 30, 308, 1, EDGE_SOFT))
        parts.append(txt(944, y + 20, name, 10, TEXT, 700, spacing=0.6))
        spark(parts, 1006, y + 8, 76, 18, vals, colour, 1.5)
        parts.append(txt(1092, y + 20, shape + " \u00b7", 7.8, MUTED, 600, spacing=0.8))
        parts.append(rect(1206, y + 6, 50, 22, "#0c161d", EDGE, 1, 0))
        parts.append(txt(1231, y + 20, "LFO" if i < 4 else "RAND", 7, MUTED, 600, "middle", 0.8))
    parts.append(rect(924, 344, 340, 132, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(944, 368, "ROUTING SUMMARY", 9.5, MUTED, 700, spacing=1.2))
    parts.append(txt(944, 410, "64", 24, ACCENT, 700))
    parts.append(txt(1008, 406, "LANES \u00b7 8 BANKS OF 8", 8.2, MUTED, 600, spacing=0.8))
    parts.append(txt(944, 436, "ROUTING 01\u201308: source, polarity, amount, destination, bypass.", 7.4, MUTED, 500))
    parts.append(txt(944, 452, "MOD REMAP: power, amount, bipolar, stereo, bypass for every lane.", 7.4, MUTED, 500))


def matrix_bg(view):
    parts = start_svg()
    header_svg(parts, {"fn": 2, "panel_index": 0})
    parts.append(rect(16, 68, 892, 544, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 95, "MODULATION MATRIX", 17, TEXT, 700, spacing=1.4))
    if view == 0:
        parts.append(txt(252, 94, "64 LANES \u00b7 8 PER BANK", 9, MUTED, 600, spacing=1.1))
        headers = [(32, "#"), (70, "SOURCE"), (240, "POLARITY"), (338, "ROUTE"), (380, "AMOUNT"),
                   (516, "DESTINATION"), (822, "BYPASS")]
    else:
        base = 1 if view == 1 else (view - 1) * 8 + 1
        parts.append(txt(252, 94, "MOD REMAP \u00b7 LANES %02d\u2013%02d \u00b7 ALL 64 LANES BY BANK" % (base, base + 7),
                         9, MUTED, 600, spacing=1.1))
        headers = [(32, "#"), (100, "POWER"), (330, "AMOUNT"), (520, "BIPOLAR"), (650, "STEREO"), (760, "BYPASS")]
    for x, label in headers:
        parts.append(txt(x, 140, label, 7.8, MUTED, 600, spacing=1.0))
    parts.append(rect(28, 148, 868, 1, EDGE))
    for i, top in enumerate(MATRIX_ROW_TOP):
        parts.append(rect(28, top, 868, 1, EDGE_SOFT))
        num = (i + 1) if view == 0 else ((1 if view == 1 else (view - 1) * 8 + 1) + i)
        parts.append(txt(32, top + 29, "%02d" % num, 8.5, DIM, 600))
        if view == 0:
            parts.append(txt(338, top + 29, "\u2192", 10, DIM, 600, "middle"))
            parts.append(rect(380, top + 23, 84, 5, TRACK))
            parts.append(rect(421, top + 21, 1, 9, EDGE))
        else:
            parts.append(rect(100, top + 23, 120, 5, TRACK))
            parts.append(rect(159, top + 21, 1, 9, EDGE))
            parts.append(rect(330, top + 23, 112, 5, TRACK))
            parts.append(rect(385, top + 21, 1, 9, EDGE))
    parts.append(rect(28, 548, 868, 1, EDGE))
    if view == 0:
        parts.append(txt(32, 604, "Tap a row to edit \u00b7 drag AMOUNT to scale \u00b7 double-tap SOURCE / POLARITY / DESTINATION to pick a value", 8.5, MUTED, 500))
    else:
        parts.append(txt(32, 604, "Drag POWER / AMOUNT to scale \u00b7 double-tap BIPOLAR to pick Unipolar/Bipolar \u00b7 STEREO and BYPASS are switches", 8.5, MUTED, 500))
    _matrix_right_bg(parts)
    return end_svg(parts)


def matrix_controls():
    sel = MATRIX_SEL
    controls = []
    for v in range(9):
        img = "bg-2-0.png" if v == 0 else "bg-2-0-v%d.png" % v
        controls.append(ie("matrix-bg-%d" % v, img, (0, 0, 1280, 628), gate=[idx_gate(v, 9, sel)]))
    controls.extend(header_controls(None))
    controls.append(btn("matrix tab routing", 716, 68, 84, 44, sel, 0, 9, "mtab-routing-on.png", "mtab-routing-off.png"))
    controls.append(btn("matrix tab remap", 804, 68, 84, 44, sel, 1, 9, "mtab-remap-on.png", "mtab-remap-off.png"))
    for bank in range(8):
        controls.append(btn("matrix bank %d" % bank, 32 + bank * 69, 554, 64, 24, sel, BANK_VIEW[bank], 9,
                            "matpage-%d-on.png" % bank, "matpage-%d-off.png" % bank))
    g = [idx_gate(0, 9, sel)]
    for i, top in enumerate(MATRIX_ROW_TOP):
        n = i + 1
        controls.append(trigger_entry("matrix-src-%d" % n, "ui_matrix_source_%d" % n, "trig_src", 68, top + 4, 168, 40, gate=g))
        controls.append(trigger_entry("matrix-pol-%d" % n, "modulation_%d_bipolar" % n, "trig_pol", 240, top + 4, 94, 40, gate=g))
        controls.append(slider_h("matrix-amt-%d" % n, "modulation_%d_amount" % n, (380, top, 84, 48), gate=g, bipolar=True))
        controls.append(val_label("matrix-amt-val-%d" % n, "modulation_%d_amount" % n, (466, top + 11, 48, 26), 22.0, "ffeef6f8", "right verticallyCentred", gate=g))
        controls.append(trigger_entry("matrix-dst-%d" % n, "ui_matrix_destination_%d" % n, "trig_dst", 516, top + 4, 280, 40, gate=g))
        controls.append(switch_entry("modulation_%d_bypass" % n, 822, top + 10, 70, 28, gate=g))
    for view in range(1, 9):
        g = [idx_gate(view, 9, sel)]
        base_no = 1 if view == 1 else (view - 1) * 8 + 1
        for j, top in enumerate(MATRIX_ROW_TOP):
            n = base_no + j
            controls.append(slider_h("matrix-pow-%d" % n, "modulation_%d_power" % n, (100, top, 120, 48), gate=g, bipolar=True))
            controls.append(val_label("matrix-pow-val-%d" % n, "modulation_%d_power" % n, (222, top + 11, 62, 26), 22.0, "ffeef6f8", "right verticallyCentred", gate=g))
            controls.append(slider_h("matrix-ramt-%d" % n, "modulation_%d_amount" % n, (330, top, 112, 48), gate=g, bipolar=True))
            controls.append(val_label("matrix-ramt-val-%d" % n, "modulation_%d_amount" % n, (444, top + 11, 56, 26), 22.0, "ffeef6f8", "right verticallyCentred", gate=g))
            controls.append(trigger_entry("matrix-rpol-%d" % n, "modulation_%d_bipolar" % n, "trig_pol", 516, top + 4, 94, 40, gate=g))
            controls.append(switch_entry("modulation_%d_stereo" % n, 650, top + 10, 70, 28, gate=g))
            controls.append(switch_entry("modulation_%d_bypass" % n, 760, top + 10, 70, 28, gate=g))
    for i in range(4):
        y = 108 + i * 31
        controls.append(val_label("matrix-lfo-rate-%d" % (i + 1), "lfo_%d_frequency" % (i + 1), (1146, y + 4, 54, 24), 22.0, "ffeef6f8", "left verticallyCentred"))
    for r, n in ((4, 1), (5, 2)):
        y = 108 + r * 31
        controls.append(val_label("matrix-rand-rate-%d" % n, "random_%d_frequency" % n, (1146, y + 4, 54, 24), 22.0, "ffeef6f8", "left verticallyCentred"))
    return controls


# ---------------------------------------------------------------------------
# EFFECTS  (design chain column + 6 grouped cards, design coordinates)
# ---------------------------------------------------------------------------
FX_SLOT_ORDER = [
    ("DISTORTION", "BIT / SYNC", "distortion_on", 6),
    ("REVERB", "MODULATED", "reverb_on", 9),
    ("EQ", "3 BAND", "eq_on", 4),
    ("COMPRESSOR", "MULTIBAND", "compressor_on", 2),
    ("DELAY", "STEREO", "delay_on", 3),
    ("CHORUS", "VOICES", "chorus_on", 1),
    ("PHASER", "NOTCH", "phaser_on", 8),
    ("FLANGER", "FEEDBACK", "flanger_on", 7),
]
FX_CARDS = [
    # key, title, x, y, w, h, switch param, detail panel, caption
    ("comp", "COMPRESSOR", 344, 68, 464, 270, "compressor_on", 2, "MULTIBAND"),
    ("reverb", "REVERB", 820, 68, 444, 270, "reverb_on", 9, "MODULATED"),
    ("eq", "EQ", 344, 348, 232, 264, "eq_on", 4, "LOW / MID / HIGH"),
    ("delay", "DELAY", 588, 348, 232, 264, "delay_on", 3, "STEREO / PING-PONG"),
    ("dist", "DISTORTION", 832, 348, 232, 264, "distortion_on", 6, "SYNC / DRIVE / FILTER"),
    ("chorus", "CHORUS", 1076, 348, 188, 264, "chorus_on", 1, "MODULATED VOICES"),
]


def _fx_diagram(parts, kind, x, y, w, h):
    parts.append(rect(x, y, w, h, WELL, EDGE, 1, 0))
    grid(parts, x, y, w, h, 8, 4, center_y=True)
    titles = {"comp": "GAIN REDUCTION \u00b7 dB", "reverb": "DECAY CURVE", "eq": "FREQUENCY RESPONSE",
              "delay": "STEREO ECHOES", "dist": "TRANSFER CURVE"}
    parts.append(txt(x + 7, y + 12, titles.get(kind, "MODULATION"), 7, DIM, 600, spacing=0.8))
    if kind == "comp":
        for k, lab in enumerate(("-18", "-30", "-42")):
            parts.append(txt(x + 6, y + 30 + k * 20, lab, 6.5, DIM, 500))


def effects_home_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 1, "panel_index": 0})
    # chain column
    parts.append(rect(16, 68, 316, 544, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 95, "EFFECT CHAIN", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(300, 94, "8 SLOTS", 9, MUTED, 600, "end", 1.2))
    parts.append(rect(32, 124, 284, 42, "#0a1319", EDGE, 1, 0))
    parts.append(txt(44, 151, "CHAIN MIX", 10, MUTED, 700, spacing=1.0))
    parts.append(txt(244, 132, "BYPASS", 7, MUTED, 600, spacing=1.0))
    for i, (name, sub, pid, panel) in enumerate(FX_SLOT_ORDER):
        y = 174 + i * 35
        parts.append(rect(32, y, 284, 33, "#0c161d", EDGE_SOFT, 1, 0))
        parts.append(txt(38, y + 21, "%02d" % (i + 1), 8.5, DIM, 600))
        parts.append(txt(70, y + 15, name, 11.5, TEXT, 700, spacing=0.7))
        parts.append(txt(70, y + 27, sub, 7, DIM, 600, spacing=0.8))
    parts.append(rect(36, 466, 276, 40, "#0e1a21", EDGE, 1, 0))
    parts.append(txt(174, 491, "+ ADD EFFECT", 11, ACCENT, 700, "middle", 1.0))
    parts.append(txt(32, 526, "Signal flow: top to bottom. Tap a module row", 8.5, MUTED, 500))
    parts.append(txt(32, 540, "to open its full parameter page; switches bypass", 8.5, MUTED, 500))
    parts.append(txt(32, 554, "one slot. ADD EFFECT opens the FX filter.", 8.5, MUTED, 500))
    # cards
    for key, title, x, y, w, h, sw, detail, caption in FX_CARDS:
        parts.append(rect(x, y, w, h, PANEL_DARK, EDGE, 1, 0))
        parts.append(txt(x + 14, y + 27 if y == 68 else y + 27, title, 15 if y == 68 else 13.0, TEXT, 700, spacing=1.2))
        if key == "comp":
            parts.append(txt(x + 136, y + 26, "MULTIBAND", 8.5, MUTED, 600, spacing=1.0))
            parts.append(txt(x + 320, y + 31, "EDIT \u203a", 9, ACCENT, 700))
        elif key == "reverb":
            parts.append(txt(x + 94, y + 26, "MODULATED", 8.5, MUTED, 600, spacing=1.0))
            parts.append(txt(x + 288, y + 31, "EDIT \u203a", 9, ACCENT, 700))
        elif key == "chorus":
            parts.append(txt(x + 71, y + 31, "EDIT \u203a", 8, ACCENT, 700))
        else:
            parts.append(txt(x + 100, y + 31, "EDIT \u203a", 8.5, ACCENT, 700))
        if y == 68:
            _fx_diagram(parts, key, x + 14, 132, 154, 112)
        else:
            _fx_diagram(parts, key, x + 12, 394, w - 24, 84)
            parts.append(txt(x + 14, 596, caption, 7.5, DIM, 600, spacing=1.1))
    return end_svg(parts)


def effects_home_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    controls = [ie("skin-background", "bg-1-0.png", (0, 0, 1280, 628), gate=pg)]
    controls.extend(header_controls(pg))
    for _nm, _pid, _bb, _im in (
            ("fx-strip-comp", "compressor_mix", (366, 142, 138, 76), "fx-comp-strip.png"),
            ("fx-strip-reverb", "reverb_dry_wet", (842, 142, 138, 76), "fx-reverb-strip.png"),
            ("fx-strip-eq", "eq_band_gain", (364, 412, 192, 56), "fx-eq-strip.png"),
            ("fx-strip-delay", "delay_feedback", (608, 412, 192, 56), "fx-delay-strip.png"),
            ("fx-strip-dist", "distortion_mix", (852, 412, 192, 56), "fx-dist-strip.png"),
            ("fx-strip-chorus", "chorus_mod_depth", (1096, 412, 148, 56), "fx-chorus-strip.png")):
        controls.append(se(_nm, "Image", {"version": 2, "imageType": "FilmStrip", "colour": "0",
                                           "image": _im, "numFrames": 32, "handleName": ph(_pid)},
                           _bb, focus="No", invalid="Hide", gate=pg))
    # chain controls
    controls.append(slider_h("fx-chain-mix", "effect_chain_mix", (110, 136, 88, 20), gate=pg))
    controls.append(val_label("fx-chain-mix-val", "effect_chain_mix", (202, 133, 36, 26), 11.0, "ffeef6f8", "left verticallyCentred", gate=pg))
    controls.append(switch_entry("effect_chain_bypass", 242, 133, 70, 28, gate=pg))
    for i, (name, sub, pid, panel) in enumerate(FX_SLOT_ORDER):
        y = 174 + i * 35
        controls.append(hit(42, y + 2, 190, 29, handle, panel, count, pg, "fx slot %s" % name))
        controls.append(switch_entry(pid, 240, y + 3, 70, 28, gate=pg))
    controls.append(hit(36, 466, 276, 40, handle, 5, count, pg, "add effect / fx filter"))
    # cards
    for key, title, x, y, w, h, sw, detail, caption in FX_CARDS:
        controls.append(switch_entry(sw, x + w - 84, 82 if y == 68 else 356, 70, 28, gate=pg))
        if key == "comp":
            controls.append(hit(x + 314, 80, 62, 34, handle, detail, count, pg, "edit compressor"))
        elif key == "reverb":
            controls.append(hit(x + 282, 80, 62, 34, handle, detail, count, pg, "edit reverb"))
        elif key == "chorus":
            controls.append(hit(x + 68, 352, 36, 32, handle, detail, count, pg, "edit chorus"))
        else:
            controls.append(hit(x + 96, 352, 50, 32, handle, detail, count, pg, "edit %s" % key))
    # compressor knobs
    for r, (row) in enumerate([
            [("compressor_mix", "Mix"), ("compressor_attack", "Attack"), ("compressor_release", "Release")],
            [("compressor_low_gain", "Low Gain"), ("compressor_band_gain", "Mid Gain"), ("compressor_high_gain", "High Gain")]]):
        for c, (pid, label) in enumerate(row):
            controls.append(G["slot_entry"](pid, label, 520 + c * 72, 162 + r * 88, 72, 80, family="d_fx", gate=pg))
    # reverb knobs
    for r, row in enumerate([
            [("reverb_dry_wet", "Mix"), ("reverb_decay_time", "Decay"), ("reverb_size", "Size")],
            [("reverb_delay", "Pre Delay"), ("reverb_pre_low_cutoff", "Low Cut"), ("reverb_chorus_amount", "Chorus")]]):
        for c, (pid, label) in enumerate(row):
            controls.append(G["slot_entry"](pid, label, 998 + c * 72, 162 + r * 88, 72, 80, family="d_fx", gate=pg))
    # row2 compact cards
    for c, (pid, label) in enumerate([("eq_low_gain", "Low Gain"), ("eq_band_gain", "Band Gain"), ("eq_high_gain", "High Gain")]):
        controls.append(G["slot_entry"](pid, label, 350 + c * 72, 486, 72, 80, family="d_fx", gate=pg))
    for c, (pid, label) in enumerate([("delay_dry_wet", "Mix"), ("delay_feedback", "Feedback"), ("delay_frequency", "Rate")]):
        controls.append(G["slot_entry"](pid, label, 594 + c * 72, 486, 72, 80, family="d_fx", gate=pg))
    for c, (pid, label) in enumerate([("distortion_drive", "Drive"), ("distortion_mix", "Mix"), ("distortion_filter_cutoff", "Cutoff")]):
        controls.append(G["slot_entry"](pid, label, 838 + c * 72, 486, 72, 80, family="d_fx", gate=pg))
    for c, (pid, label) in enumerate([("chorus_dry_wet", "Mix"), ("chorus_frequency", "Rate"), ("chorus_mod_depth", "Depth")]):
        controls.append(G["slot_entry"](pid, label, 1080 + c * 62, 484, 60, 84, family="d_env", gate=pg))
    return controls


# ---------------------------------------------------------------------------
# ADVANCE  (Filter 1/2, Voice Level, Pitch & Glide, Voice Allocation)
# ---------------------------------------------------------------------------
ADV_FN = 3
ADV_PANELS = 19
ADV_HOME_SEL = "Local/2/advHome"
ADV_MODULES = [
    "FILTER 1", "FILTER 2", "FILTER 3", "FILTER 4",
    "ENV 1-2", "ENV 3-4", "ENV 5-6",
    "LFO 1-2", "LFO 3-4", "LFO 5-6", "LFO 7-8",
    "RANDOM LFO", "ARPEGGIATOR", "SAMPLER 1", "SAMPLER 2", "SAMPLER 3",
    "LFO SHAPE EDITOR", "FILES / TUNING",
]


def _filter_panel(parts, number, x):
    parts.append(rect(x, 68, 410, 264, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(x + 18, 95, "FILTER %d" % number, 17, TEXT, 700, spacing=1.4))
    parts.append(rect(x + 16, 128, 378, 76, WELL, EDGE, 1, 0))
    grid(parts, x + 16, 128, 378, 76, 16, 4, center_y=True)
    parts.append(txt(x + 22, 140, "FREQUENCY RESPONSE \u00b7 LP 24", 7.5, DIM, 600, spacing=0.7))
    parts.append(txt(x + 298, 140, "CUTOFF", 7, MUTED, 600, spacing=0.7))


def advance_home_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 3, "panel_index": 0})
    _filter_panel(parts, 1, 16)
    _filter_panel(parts, 2, 434)
    # voice level
    parts.append(rect(868, 68, 396, 264, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(886, 95, "VOICE LEVEL", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(1190, 94, "ALL PARAMETERS \u203a", 9, ACCENT, 700, "end", 0.7))
    parts.append(txt(1064, 94, "ARP \u203a", 9, ACCENT, 700, "end", 0.7))
    parts.append(txt(886, 240, "FX BYPASS", 9.5, MUTED, 600, spacing=1.0))
    parts.append(txt(886, 278, "OUTPUT \u00b7 MASTER", 8, DIM, 600, spacing=1.1))
    parts.append(rect(886, 288, 360, 6, TRACK))
    parts.append(rect(886, 288, 180, 6, ACCENT))
    for k, lab in enumerate(("-48", "-24", "-12", "-6", "0 dB")):
        parts.append(txt(886 + k * 86, 310, lab, 7, DIM, 500, "middle" if 0 < k < 4 else ("start" if k == 0 else "end")))
    # pitch & glide
    parts.append(rect(16, 344, 610, 268, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(34, 371, "PITCH & GLIDE", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(610, 370, "PORTAMENTO \u00b7 BENDING", 8.5, MUTED, 600, "end", 1.1))
    parts.append(txt(34, 502, "LEGATO", 9.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 548, "PITCH BEND RANGE", 9.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 590, "Symmetric up/down bend range in semitones. MPE bend range is set on the MPE page.", 8, DIM, 500))
    # voice allocation
    parts.append(rect(634, 344, 630, 268, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(652, 371, "VOICE ALLOCATION", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(1248, 370, "POLY \u00b7 LEGATO \u00b7 MPE", 8.5, MUTED, 600, "end", 1.1))
    parts.append(txt(652, 404, "POLYPHONY", 9, MUTED, 600, spacing=1.1))
    parts.append(txt(828, 404, "VOICE SLOTS \u00b7 ALLOCATION DISPLAY", 8.5, MUTED, 600, spacing=1.0))
    for i in range(8):
        sx = 828 + i * 50
        parts.append(rect(sx, 420, 44, 38, ACCENT if i == 0 else "#0e1a21", ACCENT if i == 0 else EDGE, 1, 0))
        parts.append(txt(sx + 22, 471, "V%d" % (i + 1), 7, DIM, 500, "middle"))
    parts.append(txt(652, 500, "DRAG TO SET POLYPHONY", 7.5, DIM, 600, spacing=1.0))
    parts.append(txt(1048, 512, "MONO = POLYPHONY 1", 8, DIM, 600, spacing=0.9))
    parts.append(txt(652, 556, "Polyphony sets the voice count; Legato joins overlapping notes.", 8, DIM, 500))
    parts.append(txt(652, 570, "Voice stealing: oldest note first. MPE zone, channels and bend range are on the MPE page.", 8, DIM, 500))
    return end_svg(parts)


def advance_home_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    g0 = [pg, idx_gate(0, 2, ADV_HOME_SEL)]
    g1 = [pg, idx_gate(1, 2, ADV_HOME_SEL)]
    controls = [ie("skin-background", "bg-3-0.png", (0, 0, 1280, 628), gate=pg),
                ie("advance-hub-bg", "bg-3-0-hub.png", (0, 0, 1280, 628), gate=g1)]
    controls.extend(header_controls(pg))
    # ---- design home (view 0)
    controls.append(hit(1120, 74, 136, 34, ADV_HOME_SEL, 1, 2, g0, "advance all modules"))
    for number, x in ((1, 16), (2, 434)):
        controls.append(switch_entry("filter_%d_on" % number, x + 336, 82, 70, 28, gate=g0))
        controls.append(G["plot_entry"]("adv-filter-%d" % number, "ui_filter_plot_%d" % number,
                                        (x + 17, 129, 376, 74), gate=g0))
        controls.append(val_label("adv-filter-%d-cut" % number, "filter_%d_cutoff" % number,
                                  (x + 338, 132, 38, 14), 8.0, "ffeef6f8", "right verticallyCentred", gate=g0))
        for c, (pid, label) in enumerate([
                ("filter_%d_cutoff" % number, "Cutoff"), ("filter_%d_resonance" % number, "Resonance"),
                ("filter_%d_drive" % number, "Drive")]):
            controls.append(G["slot_entry"](pid, label, x + 28 + c * 104, 238, 100, 86, family="d_adv", gate=g0))
    # voice level
    for c, (pid, label) in enumerate([("voice_amplitude", "Voice Amp"), ("volume", "Master"), ("effect_chain_mix", "FX Mix")]):
        controls.append(G["slot_entry"](pid, label, 886 + c * 124, 118, 100, 86, family="d_adv", gate=g0))
    controls.append(switch_entry("effect_chain_bypass", 988, 226, 70, 28, gate=g0))
    # pitch & glide
    for c, (pid, label) in enumerate([("voice_transpose", "Transpose"), ("voice_tune", "Fine"),
                                      ("portamento_time", "Glide"), ("pitch_bend_range", "Bend")]):
        controls.append(G["slot_entry"](pid, label, 24 + c * 144, 394, 130, 86, family="d_pg", gate=g0))
    controls.append(switch_entry("legato", 96, 482, 70, 28, gate=g0))
    controls.append(slider_h("adv-bend-range", "pitch_bend_range", (180, 534, 260, 24), gate=g0))
    controls.append(val_label("adv-bend-range-val", "pitch_bend_range", (448, 532, 96, 28), 13.0, "ffeef6f8", "left verticallyCentred", gate=g0))
    # voice allocation
    controls.append(val_label("adv-poly", "polyphony", (648, 410, 140, 44), 25.0, "ffeef6f8", "left verticallyCentred", gate=g0))
    controls.append(slider_h("adv-poly-slider", "polyphony", (650, 462, 150, 18), gate=g0))
    controls.append(btn("adv-mode-poly", 836, 486, 96, 38, ph("legato"), 0, 2, "mode-poly-on.png", "mode-poly-off.png", g0))
    controls.append(btn("adv-mode-legato", 940, 486, 96, 38, ph("legato"), 1, 2, "mode-legato-on.png", "mode-legato-off.png", g0))
    # ---- all-modules hub (view 1)
    controls.append(hit(16, 61, 150, 40, ADV_HOME_SEL, 0, 2, g1, "back to advance design"))
    for i, name in enumerate(ADV_MODULES):
        col, row = i % 4, i // 4
        controls.append(hit(24 + col * 312, 118 + row * 96, 300, 86, handle, i + 1, count, g1, "module %s" % name))
    return controls


def advance_hub_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 3, "panel_index": 1})
    parts.append(rect(0, 56, 1280, 52, "#0a1319d9"))
    parts.append(rect(0, 107, 1280, 1, EDGE))
    parts.append(rect(16, 61, 150, 40, "#14262b", EDGE, 1, 0))
    parts.append(txt(91, 86, "\u2190 BACK TO DESIGN", 12, ACCENT, 700, "middle", 0.5))
    parts.append(txt(184, 88, "ADVANCE / ALL MODULES", 17, TEXT, 700, spacing=1.2))
    for i, name in enumerate(ADV_MODULES):
        col, row = i % 4, i // 4
        x, y = 24 + col * 312, 118 + row * 96
        parts.append(rect(x, y, 300, 86, PANEL, EDGE, 1, 0))
        parts.append(txt(x + 16, y + 36, name, 14.5, TEXT, 700, spacing=0.8))
        parts.append(txt(x + 16, y + 58, "OPEN PARAMETERS \u203a", 8.5, MUTED, 600, spacing=0.9))
    return end_svg(parts)


# ---------------------------------------------------------------------------
# LEGACY  (category tabs + 5 x 3 real factory preset cards + FILE ACTIONS view)
# ---------------------------------------------------------------------------
LEGACY_CAT_SEL = "Local/7/legacyCat"
LEGACY_VIEW_SEL = "Local/2/legacyView"
CARD_X0, CARD_Y0, CARD_W, CARD_H, CARD_DX, CARD_DY = 32, 176, 235, 133, 243, 145
CARD_SPARKS = [
    [0.55, 0.6, 0.68, 0.6, 0.5, 0.42, 0.5, 0.58, 0.62, 0.55],
    [0.5, 0.55, 0.6, 0.5, 0.55, 0.62, 0.58, 0.52, 0.5, 0.45],
    [0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.68, 0.72, 0.7, 0.6],
    [0.4, 0.55, 0.7, 0.62, 0.5, 0.46, 0.5, 0.55, 0.5, 0.46],
    [0.42, 0.48, 0.58, 0.64, 0.58, 0.5, 0.55, 0.62, 0.52, 0.45],
    [0.3, 0.38, 0.46, 0.54, 0.62, 0.7, 0.74, 0.5, 0.3, 0.28],
    [0.5, 0.62, 0.55, 0.45, 0.52, 0.62, 0.56, 0.45, 0.52, 0.6],
    [0.35, 0.45, 0.55, 0.65, 0.3, 0.45, 0.6, 0.72, 0.35, 0.5],
    [0.45, 0.58, 0.66, 0.6, 0.5, 0.46, 0.55, 0.62, 0.52, 0.46],
    [0.35, 0.42, 0.5, 0.58, 0.66, 0.45, 0.52, 0.6, 0.68, 0.42],
    [0.5, 0.52, 0.48, 0.45, 0.5, 0.55, 0.52, 0.47, 0.5, 0.52],
    [0.35, 0.45, 0.55, 0.65, 0.72, 0.35, 0.45, 0.58, 0.7, 0.35],
    [0.5, 0.62, 0.68, 0.6, 0.48, 0.38, 0.42, 0.52, 0.6, 0.55],
    [0.35, 0.35, 0.68, 0.68, 0.35, 0.35, 0.68, 0.68, 0.35, 0.35],
    [0.5, 0.62, 0.55, 0.42, 0.3, 0.42, 0.55, 0.62, 0.5, 0.4],
]


def card_svg(index):
    name = FACTORY_PRESETS[index]
    tag = FACTORY_TAGS[index]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="235" height="133" viewBox="0 0 235 133">',
             rect(0, 0, 235, 133, "#0b151bf2", EDGE, 1, 0)]
    parts.append(rect(12.5, 16.5, 46, 16, "none", "#2a3c47", 1, 0))
    parts.append(txt(35.5, 28, tag, 7.2, MUTED, 700, "middle", 1.0))
    parts.append(txt(222, 28, "%02d" % (index + 1), 7.5, DIM, 500, "end"))
    parts.append(txt(12, 58, name, 14.5, TEXT, 700, spacing=0.2))
    parts.append(txt(12, 73, "AURIXON FACTORY", 7.2, DIM, 600, spacing=1.2))
    spark(parts, 12, 95, 211, 28, CARD_SPARKS[index], ACCENT, 1.5, True)
    parts.append("</svg>")
    return "".join(parts)


def cardsel_svg():
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="235" height="133" viewBox="0 0 235 133">',
             rect(0.5, 0.5, 234, 132, "none", ACCENT, 1, 0),
             rect(0, 0, 4, 133, ACCENT),
             rect(12.5, 16.5, 46, 16, "none", ACCENT, 1, 0),
             txt(223, 72, "SELECTED", 7.2, ACCENT, 700, "end", 1.1)]
    parts.append("</svg>")
    return "".join(parts)


def library_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 4, "panel_index": 0})
    parts.append(rect(16, 68, 1248, 544, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 95, "PRESET LIBRARY", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(200, 94, "FACTORY \u00b7 15 PRESETS", 9, MUTED, 600, spacing=1.1))
    parts.append(txt(32, 144, "15 FACTORY SOUNDS \u00b7 SORTED BY CATEGORY \u00b7 SOURCE: ORIGINAL AURIXON FACTORY LIBRARY", 8.5, MUTED, 600, spacing=0.8))
    parts.append(txt(1240, 144, "FILE ACTIONS \u203a", 9.5, ACCENT, 700, "end", 0.8))
    parts.append(rect(32, 158, 1216, 1, EDGE_SOFT))
    return end_svg(parts)


def library_controls(gate=None):
    v0 = idx_gate(0, 2, LEGACY_VIEW_SEL)
    v1 = idx_gate(1, 2, LEGACY_VIEW_SEL)
    controls = [ie("skin-background", "bg-4-0.png", (0, 0, 1280, 628), gate=v0)]
    controls.extend(header_controls(None))
    # category tabs (local, functional filtering)
    for i in range(7):
        controls.append(btn("legacy cat %d" % i, 608 + i * 92, 68, 88, 44, LEGACY_CAT_SEL, i, 7,
                            "cattab-%d-on.png" % i, "cattab-%d-off.png" % i, gate=[v0]))
    # 15 real preset cards: visible in ALL and in their own category
    for i in range(15):
        col, row = i % 5, i // 5
        x, y = CARD_X0 + col * CARD_DX, CARD_Y0 + row * CARD_DY
        for state in (0, CATEGORY_OF[i]):
            g = [idx_gate(state, 7, LEGACY_CAT_SEL), v0]
            controls.append(ie("legacy-card-img-%d-%d" % (i, state), "card-%d.png" % i, (x, y, CARD_W, CARD_H), gate=g))
            controls.append(btn("legacy-card-%d-%d" % (i, state), x, y, CARD_W, CARD_H, ph("factory_preset"), i, 15,
                                "cardsel.png", "hit.png", g))
    controls.append(hit(1130, 128, 120, 28, LEGACY_VIEW_SEL, 1, 2, [v0], "legacy file actions"))
    # ---- file actions view (user preset file access remains available)
    controls.append(ie("legacy-files-bg", "bg-4-0-files.png", (0, 0, 1280, 628), gate=v1))
    controls.append(hit(16, 61, 150, 40, LEGACY_VIEW_SEL, 0, 2, v1, "back to library"))
    for c, (pid, label) in enumerate([("factory_preset", "Preset File"), ("ui_preset_action", "File Action"),
                                      ("ui_preset_page", "File Page")]):
        controls.append(G["slot_entry"](pid, label, 44 + c * 126, 184, 88, 86, family="d_ctl_menu", gate=v1))
    return controls


def legacy_files_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 4, "panel_index": 1})
    parts.append(rect(0, 56, 1280, 52, "#0a1319d9"))
    parts.append(rect(0, 107, 1280, 1, EDGE))
    parts.append(rect(16, 61, 150, 40, "#14262b", EDGE, 1, 0))
    parts.append(txt(91, 86, "\u2190 BACK TO LIBRARY", 12, ACCENT, 700, "middle", 0.5))
    parts.append(txt(184, 88, "FILE ACTIONS & USER PRESETS", 17, TEXT, 700, spacing=1.2))
    parts.append(rect(16, 116, 1248, 480, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 146, "PRESET FILES", 12, TEXT, 700, spacing=1.2))
    notes = [
        ("PRESET is a file browser: it lists the 15 factory .aurixon files plus every .aurixon", TEXT),
        ("in Content/User/Presets. Choose a file to load it.", MUTED),
        ("SAVE overwrites the selected user file (factory files are never touched). SAVE AS NEW", MUTED),
        ("writes User/Presets/<name>.aurixon with an unused suffix and selects it; DELETE removes", MUTED),
        ("the selected user file; RESCAN rebuilds the menu after copying files from a computer.", MUTED),
        ("There are no fixed preset slots: file names come from the actual files on disk.", MUTED),
        ("Wavetables, LFO shapes, samples, SoundFonts and tunings load from Content/User/", MUTED),
        ("Wavetables, LFOs, Samples, Soundfonts and Tuning respectively.", MUTED),
        ("WAVETABLE EDITOR: VOICE > tap the live wavetable graph.", ACCENT),
        ("LFO SHAPE EDITOR & FILES / TUNING: ADVANCE > ALL PARAMETERS.", ACCENT),
    ]
    for i, (note, colour) in enumerate(notes):
        parts.append(txt(470, 186 + i * 24, note, 10.5, colour, 600 if colour == ACCENT else 500))
    parts.append(rect(464, 176, 1, 300, EDGE_SOFT))
    return end_svg(parts)


# ---------------------------------------------------------------------------
# MPE  (design coordinates 452/780 columns; all 8 MPE parameters bound)
# ---------------------------------------------------------------------------
def mpe_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 4, "panel_index": 0})
    # MPE ZONE
    parts.append(rect(16, 68, 452, 288, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(34, 96, "MPE ZONE", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(450, 94, "LOWER \u00b7 ACTIVE", 8.5, MUTED, 600, "end", 1.1))
    parts.append(txt(34, 148, "MPE ENABLED", 10.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 196, "ZONE", 10.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 243, "MEMBER CHANNELS", 10.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 290, "MASTER CHANNEL", 10.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 337, "BEND RANGE", 10.5, MUTED, 600, spacing=1.1))
    for yy in (166, 212, 260, 306):
        parts.append(rect(28, yy, 428, 1, EDGE_SOFT))
    parts.append(txt(438, 291, "1", 14, TEXT, 600, "end"))
    # PRESSURE & SLIDE
    parts.append(rect(16, 368, 452, 244, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(34, 396, "PRESSURE & SLIDE", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(450, 394, "EXPRESSION", 8.5, MUTED, 600, "end", 1.1))
    for i, label in enumerate(["PRESS ON", "SLIDE ON", "PARAMETER LOCK", "PERF. PARAM LOCK"]):
        parts.append(txt(34, 440 + i * 38, label, 10.5, MUTED, 600, spacing=1.1))
        parts.append(rect(28, 414 + i * 38, 428, 1, EDGE_SOFT))
    parts.append(txt(34, 596, "LIVE PRESSURE", 8, MUTED, 600, spacing=0.9))
    parts.append(rect(144, 588, 120, 6, TRACK))
    parts.append(rect(144, 588, 74, 6, ACCENT))
    parts.append(txt(270, 596, "0.62", 8.5, ACCENT, 600))
    parts.append(txt(296, 596, "LIVE SLIDE", 8, MUTED, 600, spacing=0.9))
    parts.append(rect(376, 588, 78, 6, TRACK))
    parts.append(rect(376, 588, 27, 6, VIOLET))
    parts.append(txt(460, 596, "0.34", 8.5, VIOLET, 600, "end"))
    # NOTE EXPRESSION
    parts.append(rect(484, 68, 780, 406, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(502, 96, "NOTE EXPRESSION", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(1246, 94, "LOWER ZONE \u00b7 CH 1\u201315 \u00b7 3 NOTES \u00b7 LINE \u00b7 PLAYHEAD", 8.5, MUTED, 600, "end", 1.0))
    parts.append(txt(502, 138, "NOTES", 8.5, MUTED, 600, spacing=1.2))
    # note blocks
    for label, tag, x, y, w, hi in (("C3", "V1", 616, 122, 152, False), ("E3", "V2", 760, 148, 152, False), ("G3", "V3", 900, 122, 188, True)):
        parts.append(rect(x, y, w, 22, "#15200d" if hi else "#101410", ACCENT if hi else "#3a4f58", 1, 0))
        parts.append(txt(x + 8, y + 15, label, 9.5, ACCENT if hi else TEXT, 700, spacing=0.5))
        parts.append(txt(x + w - 8, y + 15, tag, 7.5, MUTED, 600, "end", 0.3))
    lanes = [("PITCH BEND", "\u00b148 ST", ACCENT,
              [0.46, 0.5, 0.58, 0.62, 0.68, 0.6, 0.52, 0.46, 0.52, 0.6, 0.66, 0.7, 0.64, 0.56, 0.6, 0.62, 0.56, 0.5, 0.54, 0.56]),
             ("PRESSURE", "0.62", ACCENT,
              [0.16, 0.22, 0.34, 0.46, 0.6, 0.68, 0.6, 0.48, 0.42, 0.5, 0.64, 0.72, 0.64, 0.5, 0.4, 0.34, 0.3, 0.26, 0.2, 0.16]),
             ("SLIDE / CC74", "0.34", "#cfd8dc",
              [0.38, 0.42, 0.44, 0.48, 0.52, 0.56, 0.62, 0.58, 0.5, 0.46, 0.52, 0.58, 0.62, 0.56, 0.5, 0.46, 0.52, 0.56, 0.5, 0.46])]
    for i, (label, sub, colour, vals) in enumerate(lanes):
        top = 204 + i * 72
        parts.append(rect(494, top, 756, 1, EDGE_SOFT))
        parts.append(txt(502, top + 26, label, 9.5, TEXT, 700, spacing=0.9))
        parts.append(txt(502, top + 42, sub, 8, DIM, 600, spacing=0.8))
        parts.append(txt(1246, top + 12, "LIVE" if i < 2 else "CC74", 7, DIM, 600, "end", 0.8))
        spark(parts, 590, top + 12, 648, 44, vals, colour, 1.8, True, True)
        px = 590 + 0.62 * 648
        parts.append(rect(round(px), top + 5, 1, 58, "#7f99a1"))
        idx = int(round(0.62 * (len(vals) - 1)))
        py = top + 12 + 44 * (1 - vals[idx])
        parts.append(rect(round(px) - 3, round(py) - 3, 7, 7, "#0b1319", colour, 1.2))
    for k in range(5):
        parts.append(txt(590 + k * 162, 430, "BAR %d" % (k + 1), 7.2, DIM, 600, "middle", 0.9))
    # EXPRESSION MAPPING
    parts.append(rect(484, 486, 780, 126, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(502, 516, "EXPRESSION MAPPING", 11, MUTED, 700, spacing=1.2))
    cells = [("PITCH", "\u00b148 st BEND", "PER NOTE"), ("PRESSURE", "AFTERTOUCH", "PER NOTE"),
             ("SLIDE", "CC74 TIMBRE", "PER NOTE"), ("ZONE", "LOWER 1\u201315", "MASTER CH 1")]
    for i, (a, b, sub) in enumerate(cells):
        x = 500 + i * 189
        parts.append(rect(x, 534, 180, 62, "#0b151b", EDGE_SOFT, 1, 0))
        parts.append(txt(x + 10, 552, a, 7.5, MUTED, 600, spacing=1.1))
        parts.append(txt(x + 10, 571, b, 11.5, TEXT, 700, spacing=0.5))
        parts.append(txt(x + 10, 586, sub, 7.2, DIM, 600, spacing=1.0))
    return end_svg(parts)


def mpe_controls(gate=None):
    controls = [ie("skin-background", "bg-5-0.png", (0, 0, 1280, 628), gate=gate)]
    controls.extend(header_controls(gate))
    # MPE ZONE
    controls.append(switch_entry("mpe_on", 368, 134, 70, 28, gate=gate))
    controls.append(btn("mpe zone lower", 238, 170, 88, 36, ph("mpe_zone"), 0, 2,
                        "zone-lower-on.png", "zone-lower-off.png", gate))
    controls.append(btn("mpe zone upper", 330, 170, 88, 36, ph("mpe_zone"), 1, 2,
                        "zone-upper-on.png", "zone-upper-off.png", gate))
    controls.append(slider_h("mpe-channels", "mpe_channels", (316, 221, 80, 24), gate=gate))
    controls.append(val_label("mpe-channels-val", "mpe_channels", (402, 219, 46, 28), 12.0, "ffeef6f8", "right verticallyCentred", gate=gate))
    controls.append(slider_h("mpe-bend", "mpe_bend_range", (316, 315, 80, 24), gate=gate))
    controls.append(val_label("mpe-bend-val", "mpe_bend_range", (402, 313, 46, 28), 12.0, "ffeef6f8", "right verticallyCentred", gate=gate))
    # PRESSURE & SLIDE
    for i, pid in enumerate(["mpe_press_on", "mpe_slide_on", "mpe_lock", "mpe_perf_lock"]):
        controls.append(switch_entry(pid, 368, 426 + i * 38, 70, 28, gate=gate))
    return controls


# ---------------------------------------------------------------------------
# MATRIX  (design routing table + source stack + lane banks / MOD REMAP)
# ---------------------------------------------------------------------------
MATRIX_SEL = "Local/9/matrixView"
BANK_VIEW = [0, 2, 3, 4, 5, 6, 7, 8]
MATRIX_ROW_TOP = [156 + i * 49 for i in range(8)]


def _matrix_right_bg(parts):
    # LFO / RAND sources
    parts.append(rect(924, 68, 340, 262, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(944, 92, "LFO / RAND SOURCES", 11, TEXT, 700, spacing=1.0))
    parts.append(txt(1244, 92, "SOURCE MONITOR", 8, MUTED, 600, "end", 1.0))
    parts.append(rect(940, 108, 308, 1, EDGE_SOFT))
    lfo_rows = [
        ("LFO 1", "TRIANGLE", ACCENT, [0.5, 0.64, 0.82, 0.9, 0.82, 0.64, 0.5, 0.36, 0.18, 0.1, 0.18, 0.36, 0.5]),
        ("LFO 2", "SINE", ACCENT, [0.5, 0.64, 0.79, 0.89, 0.93, 0.89, 0.79, 0.64, 0.5, 0.36, 0.21, 0.11, 0.07, 0.11, 0.21, 0.36, 0.5]),
        ("LFO 3", "TRIANGLE", ACCENT, [0.5, 0.64, 0.82, 0.9, 0.82, 0.64, 0.5, 0.36, 0.18, 0.1, 0.18, 0.36, 0.5]),
        ("LFO 4", "SQUARE", ACCENT, [0.86, 0.86, 0.86, 0.86, 0.2, 0.2, 0.2, 0.2, 0.86, 0.86, 0.86, 0.86, 0.2]),
        ("RAND 1", "PERLIN", VIOLET, [0.44, 0.52, 0.46, 0.6, 0.66, 0.54, 0.4, 0.34, 0.48, 0.6, 0.52, 0.44, 0.5]),
        ("RAND 2", "PERLIN", VIOLET, [0.52, 0.46, 0.56, 0.5, 0.38, 0.44, 0.58, 0.64, 0.52, 0.4, 0.46, 0.56, 0.5]),
    ]
    for i, (name, shape, colour, vals) in enumerate(lfo_rows):
        y = 124 + i * 32
        parts.append(rect(940, y + 30, 308, 1, EDGE_SOFT))
        parts.append(txt(944, y + 20, name, 10, TEXT, 700, spacing=0.6))
        spark(parts, 1006, y + 8, 76, 18, vals, colour, 1.5)
        parts.append(txt(1092, y + 20, shape + " \u00b7", 7.8, MUTED, 600, spacing=0.8))
        parts.append(rect(1206, y + 6, 50, 22, "#0c161d", EDGE, 1, 0))
        parts.append(txt(1231, y + 20, "LFO" if i < 4 else "RAND", 7, MUTED, 600, "middle", 0.8))
    # MACRO sources
    parts.append(rect(924, 342, 340, 170, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(944, 366, "MACRO SOURCES", 11, TEXT, 700, spacing=1.0))
    parts.append(txt(1244, 366, "8 MACROS", 8, MUTED, 600, "end", 1.0))
    parts.append(rect(940, 378, 308, 1, EDGE_SOFT))
    for i in range(8):
        y = 384 + i * 15
        parts.append(txt(944, y + 11, "MACRO %d" % (i + 1), 8.5, MUTED, 600, spacing=0.6))
        parts.append(txt(1216, y + 11, "FREE", 7.2, DIM, 600, spacing=0.8))
    # SUMMARY
    parts.append(rect(924, 522, 340, 90, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(944, 544, "ROUTING SUMMARY", 9.5, MUTED, 700, spacing=1.2))
    parts.append(txt(944, 578, "64", 24, ACCENT, 700))
    parts.append(txt(1008, 574, "LANES \u00b7 8 BANKS OF 8", 8.2, MUTED, 600, spacing=0.8))
    parts.append(txt(944, 592, "ROUTING 01\u201308: source, polarity, amount, destination, bypass.", 7.6, MUTED, 500))
    parts.append(txt(944, 604, "MOD REMAP: power, amount, bipolar, stereo, bypass for every lane.", 7.6, MUTED, 500))


def matrix_bg(view):
    parts = start_svg()
    header_svg(parts, {"fn": 2, "panel_index": 0})
    parts.append(rect(16, 68, 892, 544, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 95, "MODULATION MATRIX", 17, TEXT, 700, spacing=1.4))
    if view == 0:
        parts.append(txt(252, 94, "64 LANES \u00b7 8 PER BANK", 9, MUTED, 600, spacing=1.1))
        headers = [(32, "#"), (70, "SOURCE"), (240, "POLARITY"), (338, "ROUTE"), (380, "AMOUNT"),
                   (516, "DESTINATION"), (822, "BYPASS")]
    else:
        base = 1 if view == 1 else (view - 1) * 8 + 1
        parts.append(txt(252, 94, "MOD REMAP \u00b7 LANES %02d\u2013%02d \u00b7 ALL 64 LANES BY BANK" % (base, base + 7),
                         9, MUTED, 600, spacing=1.1))
        headers = [(32, "#"), (100, "POWER"), (330, "AMOUNT"), (520, "BIPOLAR"), (650, "STEREO"), (760, "BYPASS")]
    for x, label in headers:
        parts.append(txt(x, 140, label, 7.8, MUTED, 600, spacing=1.0))
    parts.append(rect(28, 148, 868, 1, EDGE))
    for i, top in enumerate(MATRIX_ROW_TOP):
        parts.append(rect(28, top, 868, 1, EDGE_SOFT))
        num = (i + 1) if view == 0 else ((1 if view == 1 else (view - 1) * 8 + 1) + i)
        parts.append(txt(32, top + 29, "%02d" % num, 8.5, DIM, 600))
        if view == 0:
            parts.append(txt(338, top + 29, "\u2192", 10, DIM, 600, "middle"))
    parts.append(rect(28, 548, 868, 1, EDGE))
    if view == 0:
        parts.append(txt(32, 600, "Tap a row to edit \u00b7 drag AMOUNT to scale \u00b7 double-tap SOURCE / POLARITY / DESTINATION to pick a value", 8.5, MUTED, 500))
    else:
        parts.append(txt(32, 600, "Drag POWER / AMOUNT to scale \u00b7 double-tap BIPOLAR to pick Unipolar/Bipolar \u00b7 STEREO and BYPASS are switches", 8.5, MUTED, 500))
    _matrix_right_bg(parts)
    return end_svg(parts)


def matrix_controls():
    sel = MATRIX_SEL
    controls = []
    for v in range(9):
        img = "bg-2-0.png" if v == 0 else "bg-2-0-v%d.png" % v
        controls.append(ie("matrix-bg-%d" % v, img, (0, 0, 1280, 628), gate=[idx_gate(v, 9, sel)]))
    controls.extend(header_controls(None))
    controls.append(btn("matrix tab routing", 716, 68, 84, 44, sel, 0, 9, "mtab-routing-on.png", "mtab-routing-off.png"))
    controls.append(btn("matrix tab remap", 804, 68, 84, 44, sel, 1, 9, "mtab-remap-on.png", "mtab-remap-off.png"))
    for bank in range(8):
        controls.append(btn("matrix bank %d" % bank, 32 + bank * 69, 554, 64, 24, sel, BANK_VIEW[bank], 9,
                            "matpage-%d-on.png" % bank, "matpage-%d-off.png" % bank))
    # ---- view 0: design routing table, lanes 1-8
    g = [idx_gate(0, 9, sel)]
    for i, top in enumerate(MATRIX_ROW_TOP):
        n = i + 1
        controls.append(trigger_entry("matrix-src-%d" % n, "ui_matrix_source_%d" % n, "trig_src", 68, top + 5, 168, 38, gate=g))
        controls.append(trigger_entry("matrix-pol-%d" % n, "modulation_%d_bipolar" % n, "trig_pol", 240, top + 5, 94, 38, gate=g))
        controls.append(slider_h("matrix-amt-%d" % n, "modulation_%d_amount" % n, (380, top + 13, 84, 22), gate=g, bipolar=True))
        controls.append(val_label("matrix-amt-val-%d" % n, "modulation_%d_amount" % n, (468, top + 11, 44, 26), 10.5, "ffeef6f8", "right verticallyCentred", gate=g))
        controls.append(trigger_entry("matrix-dst-%d" % n, "ui_matrix_destination_%d" % n, "trig_dst", 516, top + 5, 280, 38, gate=g))
        controls.append(switch_entry("modulation_%d_bypass" % n, 822, top + 10, 70, 28, gate=g))
    # ---- views 1..8: MOD REMAP (power / amount / bipolar / stereo / bypass for every lane)
    for view in range(1, 9):
        g = [idx_gate(view, 9, sel)]
        base_no = 1 if view == 1 else (view - 1) * 8 + 1
        for j, top in enumerate(MATRIX_ROW_TOP):
            n = base_no + j
            controls.append(slider_h("matrix-pow-%d" % n, "modulation_%d_power" % n, (100, top + 13, 120, 22), gate=g, bipolar=True))
            controls.append(val_label("matrix-pow-val-%d" % n, "modulation_%d_power" % n, (224, top + 11, 60, 26), 10.5, "ffeef6f8", "right verticallyCentred", gate=g))
            controls.append(slider_h("matrix-ramt-%d" % n, "modulation_%d_amount" % n, (330, top + 13, 112, 22), gate=g, bipolar=True))
            controls.append(val_label("matrix-ramt-val-%d" % n, "modulation_%d_amount" % n, (446, top + 11, 54, 26), 10.5, "ffeef6f8", "right verticallyCentred", gate=g))
            controls.append(trigger_entry("matrix-rpol-%d" % n, "modulation_%d_bipolar" % n, "trig_pol", 516, top + 5, 94, 38, gate=g))
            controls.append(switch_entry("modulation_%d_stereo" % n, 650, top + 10, 70, 28, gate=g))
            controls.append(switch_entry("modulation_%d_bypass" % n, 760, top + 10, 70, 28, gate=g))
    # ---- source monitor values (always visible)
    for i in range(4):
        y = 124 + i * 32
        controls.append(val_label("matrix-lfo-rate-%d" % (i + 1), "lfo_%d_frequency" % (i + 1), (1146, y + 2, 54, 26), 9.5, "ffeef6f8", "left verticallyCentred"))
    for r, n in ((4, 1), (5, 2)):
        y = 124 + r * 32
        controls.append(val_label("matrix-rand-rate-%d" % n, "random_%d_frequency" % n, (1146, y + 2, 54, 26), 9.5, "ffeef6f8", "left verticallyCentred"))
    for i in range(8):
        y = 384 + i * 15
        controls.append(slider_h("matrix-macro-%d" % (i + 1), "macro_control_%d" % (i + 1), (1006, y + 1, 104, 14)))
        controls.append(val_label("matrix-macro-val-%d" % (i + 1), "macro_control_%d" % (i + 1), (1120, y, 48, 16), 9.0, "ffeef6f8", "right verticallyCentred"))
    return controls


# ---------------------------------------------------------------------------
# SVG art for tabs, switches, cards and extra backgrounds
# ---------------------------------------------------------------------------
def tab_img(label, w, h, on, accent=ACCENT, size=11.5, border=False, bg_on="#14262b", spacing=0.8):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (w, h, w, h)]
    if on:
        parts.append(rect(0, 0, w, h, bg_on))
        if border:
            parts.append(rect(0.5, 0.5, w - 1, h - 1, "none", accent, 1, 0))
        parts.append(txt(w / 2.0, h / 2.0 + 4, label, size, accent, 700, "middle", spacing))
        parts.append(rect(6, h - 3, w - 12, 2, accent))
    else:
        if border:
            parts.append(rect(0.5, 0.5, w - 1, h - 1, "none", EDGE, 1, 0))
        parts.append(txt(w / 2.0, h / 2.0 + 4, label, size, MUTED, 600, "middle", spacing))
        parts.append(rect(6, h - 2, w - 12, 1, EDGE_SOFT))
    parts.append("</svg>")
    return "".join(parts)


def dswitch_svg(on):
    if on:
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="70" height="48" viewBox="0 0 70 48">'
                '<rect x="0.5" y="10.5" width="69" height="27" fill="#63e6df" stroke="#63e6df"/>'
                '<text x="35" y="29" fill="#061e22" font-family="%s" font-size="11" font-weight="700" text-anchor="middle" letter-spacing="1.1">ON</text></svg>' % FONT)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="70" height="48" viewBox="0 0 70 48">'
            '<rect x="0.5" y="10.5" width="69" height="27" fill="#0c151b" stroke="#273b45"/>'
            '<text x="35" y="29" fill="#9bb0ba" font-family="%s" font-size="11" font-weight="600" text-anchor="middle" letter-spacing="1.1">OFF</text></svg>' % FONT)


def ptab_svg(on):
    if on:
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
                '<rect x="0" y="0" width="48" height="48" fill="#14262b"/><rect x="6" y="44" width="36" height="2" fill="#63e6df"/></svg>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
            '<rect x="6" y="45" width="36" height="1" fill="#1b2c35"/></svg>')


def localtab_svg(on):
    if on:
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="108" height="48" viewBox="0 0 108 48">'
                '<rect x="10" y="44" width="88" height="2" fill="#63e6df"/></svg>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="108" height="48" viewBox="0 0 108 48">'
            '<rect x="10" y="45" width="88" height="1" fill="#273b45"/></svg>')

def caret_svg():
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="8" viewBox="0 0 10 8">'
            '<path d="M1 1 L9 1 L5 7 Z" fill="#9bb0ba"/></svg>')


def osc_remove_svg():
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="96" height="30" viewBox="0 0 96 30">'
            '<rect x="0.5" y="0.5" width="95" height="29" fill="#0e1a21" stroke="#273b45"/>'
            '<text x="48" y="19" fill="#9bb0ba" font-family="%s" font-size="8.2" font-weight="700" text-anchor="middle" letter-spacing="0.8">\u2212 REMOVE OSC</text></svg>' % FONT)


def extra_art(art, sizes):
    ex = {}

    def add(name, svg, w, h):
        ex[name] = svg
        sizes[name] = (w, h)

    # restyled generic widgets
    add("switch-on.svg", dswitch_svg(True), 70, 48)
    add("switch-off.svg", dswitch_svg(False), 70, 48)
    add("dswitch-on.svg", dswitch_svg(True), 70, 48)
    add("dswitch-off.svg", dswitch_svg(False), 70, 48)
    add("ptab-on.svg", ptab_svg(True), 48, 48)
    add("ptab-off.svg", ptab_svg(False), 48, 48)
    add("localtab-on.svg", localtab_svg(True), 108, 48)
    add("localtab-off.svg", localtab_svg(False), 108, 48)
    add("caret.svg", caret_svg(), 10, 8)
    add("osc-remove.svg", osc_remove_svg(), 96, 30)
    add("osctab-plus.svg", tab_img("+", 46, 48, True, ACCENT, 22, bg_on="#14262b"), 46, 48)
    # voice tabs
    for i in range(4):
        add("osctab-%d-on.svg" % (i + 1), tab_img("OSC %d" % (i + 1), 52, 48, True, ACCENT, 11.5), 52, 48)
        add("osctab-%d-off.svg" % (i + 1), tab_img("OSC %d" % (i + 1), 52, 48, False, ACCENT, 11.5), 52, 48)
    for i in range(5):
        add("osctab5-%d-on.svg" % (i + 1), tab_img("OSC %d" % (i + 1), 42, 48, True, ACCENT, 9.0), 42, 48)
        add("osctab5-%d-off.svg" % (i + 1), tab_img("OSC %d" % (i + 1), 42, 48, False, ACCENT, 9.0), 42, 48)
    for i in range(3):
        add("envtab-%d-on.svg" % (i + 1), tab_img("ENV %d" % (i + 1), 60, 48, True, ACCENT, 11.5), 60, 48)
        add("envtab-%d-off.svg" % (i + 1), tab_img("ENV %d" % (i + 1), 60, 48, False, ACCENT, 11.5), 60, 48)
    for i in range(8):
        add("lfotab-%d-on.svg" % (i + 1), tab_img("LFO %d" % (i + 1), 52, 48, True, ACCENT, 10.5), 52, 48)
        add("lfotab-%d-off.svg" % (i + 1), tab_img("LFO %d" % (i + 1), 52, 48, False, ACCENT, 10.5), 52, 48)
    for i in range(2):
        add("randtab-%d-on.svg" % (i + 1), tab_img("RAND %d" % (i + 1), 52, 48, True, VIOLET, 9.5, True, "#1b1a30"), 52, 48)
        add("randtab-%d-off.svg" % (i + 1), tab_img("RAND %d" % (i + 1), 52, 48, False, VIOLET, 9.5, True, "#1b1a30"), 52, 48)
    # wavetable editor tabs
    for key, label in (("2d", "2D"), ("3d", "3D"), ("sample", "SAMPLE")):
        add("wttab-%s-on.svg" % key, tab_img(label, 84, 44, True, ACCENT, 12.0, False, "#123037"), 84, 44)
        add("wttab-%s-off.svg" % key, tab_img(label, 84, 44, False, ACCENT, 12.0, False, "#123037"), 84, 44)
    # legacy category tabs
    for i, label in enumerate(CATEGORY_LABELS):
        add("cattab-%d-on.svg" % i, tab_img(label, 88, 44, True, ACCENT, 11.0), 88, 44)
        add("cattab-%d-off.svg" % i, tab_img(label, 88, 44, False, ACCENT, 11.0), 88, 44)
    # matrix header tabs + lane bank pager
    add("mtab-routing-on.svg", tab_img("ROUTING", 84, 44, True, ACCENT, 10.5, False, "#123037"), 84, 44)
    add("mtab-routing-off.svg", tab_img("ROUTING", 84, 44, False, ACCENT, 10.5, False, "#123037"), 84, 44)
    add("mtab-remap-on.svg", tab_img("MOD REMAP", 84, 44, True, ACCENT, 9.5, False, "#123037"), 84, 44)
    add("mtab-remap-off.svg", tab_img("MOD REMAP", 84, 44, False, ACCENT, 9.5, False, "#123037"), 84, 44)
    for bank in range(8):
        label = "%02d\u2013%02d" % (bank * 8 + 1, bank * 8 + 8)
        add("matpage-%d-on.svg" % bank, tab_img(label, 64, 24, True, ACCENT, 9.0, False, "#123037", 0.4), 64, 24)
        add("matpage-%d-off.svg" % bank, tab_img(label, 64, 24, False, ACCENT, 9.0, False, "#123037", 0.4), 64, 24)
    # MPE segmented controls
    for label, key in (("LOWER", "lower"), ("UPPER", "upper")):
        add("zone-%s-on.svg" % key, tab_img(label, 88, 36, True, ACCENT, 11.5, False, "#123037"), 88, 36)
        add("zone-%s-off.svg" % key, tab_img(label, 88, 36, False, ACCENT, 11.5, False, "#123037"), 88, 36)
    for label, key in (("POLY", "poly"), ("LEGATO", "legato")):
        add("mode-%s-on.svg" % key, tab_img(label, 96, 38, True, ACCENT, 11.5, False, "#123037"), 96, 38)
        add("mode-%s-off.svg" % key, tab_img(label, 96, 38, False, ACCENT, 11.5, False, "#123037"), 96, 38)
    # legacy cards
    add("cardsel.svg", cardsel_svg(), 235, 133)
    for i in range(15):
        add("card-%d.svg" % i, card_svg(i), 235, 133)
    # extra backgrounds
    add("bg-3-0-hub.svg", advance_hub_bg(), 1280, 628)
    add("bg-4-0-files.svg", legacy_files_bg(), 1280, 628)
    add("bg-0-6-3d.svg", _wt_bg_variant(1), 1280, 628)
    add("bg-0-6-sample.svg", _wt_bg_variant(2), 1280, 628)
    for v in range(9):
        add("bg-2-0.svg" if v == 0 else "bg-2-0-v%d.svg" % v, matrix_bg(v), 1280, 628)
    art.update(ex)
    return art, sizes


# ---------------------------------------------------------------------------
# Plotter override: primary cyan trace for every live graph
# ---------------------------------------------------------------------------
def plot_entry(name, param_id, bounds_, gate=None):
    colour = "ff63e6d2"
    return se(name, "Plotter", {
        "version": 2, "backgroundColour": "00000000", "drawLine": True,
        "lineDirection": "Right", "tightClip": True,
        "lineColourStart": colour, "lineColourEnd": colour, "horizLineGradient": False,
        "lineWidth": 2.2, "fillColourStart": "2863e6d2", "fillColourEnd": "0063e6d2",
        "horizFillGradient": False, "fillZero": 0.5,
        "dataHandle": ph(param_id), "dataMin": 0.0, "dataMax": 1.0, "drawHistory": True,
        "historyDirection": "Left", "historyColour1": colour, "historyColour2": "0063e6d2",
        "historyTime": 2.0, "historySkipFrames": 1,
    }, bounds_, focus="No", invalid="Hide", gate=gate)


# ---------------------------------------------------------------------------
# Install everything into generate_skin's module globals
# ---------------------------------------------------------------------------
def apply(g):
    global G
    G = g
    g["COL_X"] = [24, 272, 520, 768]
    g["ROW_Y"] = [112, 234, 356, 478]
    g["SLOT_W"] = 232
    g["SLOT_H"] = 116
    g["FONT"] = FONT
    choices = g["CHOICE_OVERRIDES"]
    for n in range(1, 65):
        choices["modulation_%d_bipolar" % n] = ["Unipolar", "Bipolar"]
    overrides = {
        "header_svg": header_svg, "plot_entry": plot_entry,
        "slot_definitions": slot_definitions, "local_tab_positions": local_tab_positions,
        "close_button": close_button, "page_background": page_background,
        "standard_panel_components": standard_panel_components,
        "voice_home_bg": voice_home_bg, "voice_home_controls": voice_home_controls,
        "effects_home_bg": effects_home_bg, "effects_home_controls": effects_home_controls,
        "advance_home_bg": advance_home_bg, "advance_home_controls": advance_home_controls,
        "library_bg": legacy_cards_bg, "library_controls": legacy_cards_controls,
        "wt_editor_bg": wt_editor_bg, "wt_editor_controls": wt_editor_controls,
        "lfo_editor_bg": lfo_editor_bg, "lfo_editor_controls": lfo_editor_controls,
        "files_bg": files_bg, "files_controls": files_controls,
        "mpe_bg": mpe_bg, "mpe_controls": mpe_controls,
    }
    g.update(overrides)
    g["DESIGN_UI"] = True


# ===========================================================================
# v2 layout pass: native labels use the SDK-required 22 px (Titillium Web),
# sliders are 48-px-high track-and-thumb widgets with the track in the SVG.
# ===========================================================================
def voice_home_bg():
    pg = {"fn": 0, "title": "VOICE", "panel_index": 0}
    parts = start_svg()
    header_svg(parts, pg)
    parts.append(rect(16, 68, 834, 544, PANEL_DARK, EDGE, 1, 0))
    parts.append(rect(866, 68, 398, 282, PANEL_DARK, EDGE, 1, 0))
    parts.append(rect(866, 362, 398, 250, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 95, "OSCILLATOR", 17, TEXT, 700, spacing=1.5))
    parts.append(txt(170, 94, "LIVE WAVETABLE", 9.5, MUTED, 600, spacing=1.2))
    parts.append(rect(32, 132, 800, 168, WELL, EDGE, 1, 0))
    grid(parts, 32, 132, 800, 168, 16, 8, center_y=True)
    parts.append(txt(46, 150, "LIVE WAVETABLE", 10.5, ACCENT, 700, spacing=1.1))
    parts.append(txt(150, 150, "2048 SAMPLES \u00b7 256 FRAMES", 8.5, MUTED, 600, spacing=1.0))
    for k in range(9):
        parts.append(txt(40 + k * 97.0, 293, str(k * 256), 8, DIM, 500))
    parts.append(rect(32, 310, 800, 40, "#0a1319", EDGE, 1, 0))
    parts.append(txt(44, 336, "FRAME", 11, TEXT, 700, spacing=1.2))
    parts.append(rect(88, 331, 604, 5, TRACK))
    for k, frac in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
        xx = 88 + 604 * frac
        parts.append(rect(round(xx), 342, 1, 6, EDGE))
        parts.append(txt(round(xx), 361, str(int(round(255 * frac))), 8, DIM, 500, "middle"))
    parts.append(txt(32, 592, "Tap the waveform to open the editor. One oscillator is shown at a time; the other tabs keep their own parameters.", 9.5, MUTED, 500))
    parts.append(txt(606, 591, "OSC PARAMS \u203a", 9.5, ACCENT, 700, spacing=0.8))
    parts.append(txt(882, 95, "ENVELOPE \u203a", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(1040, 94, "ADSR", 9, MUTED, 600, spacing=1.2))
    parts.append(rect(880, 128, 368, 108, WELL, EDGE, 1, 0))
    parts.append(txt(890, 142, "ADSR \u00b7 LIVE ENVELOPE", 8, DIM, 600, spacing=1.1))
    parts.append(txt(882, 389, "LFO \u203a", 17, TEXT, 700, spacing=1.4))
    parts.append(rect(880, 422, 368, 90, WELL, EDGE, 1, 0))
    parts.append(txt(890, 438, "MODULATION SHAPE", 8, DIM, 600, spacing=1.1))
    return end_svg(parts)


def _voice_lfo_controls_v2(gates, controls):
    for i in range(4):
        n = i + 1
        g = gates[i]
        controls.append(plot_entry("home-lfo-%d" % n, "ui_lfo_plot_%d" % n, (882, 424, 364, 86), gate=g))
        for k, (pid, label) in enumerate([
                ("lfo_%d_frequency" % n, "Rate"), ("lfo_%d_sync" % n, "Sync"),
                ("lfo_%d_tempo" % n, "Tempo"), ("lfo_%d_fade_time" % n, "Fade In")]):
            controls.append(G["slot_entry"](pid, label, 882 + k * 92, 504, 88, 94, family="d_ctl", gate=g))
    for i, n in ((4, 1), (5, 2)):
        g = gates[i]
        controls.append(plot_entry("home-rand-%d" % n, "ui_lfo_plot_%d" % (i + 1), (882, 424, 364, 86), gate=g))
        for k, (pid, label) in enumerate([
                ("random_%d_frequency" % n, "Rate"), ("random_%d_sync" % n, "Sync"),
                ("random_%d_tempo" % n, "Tempo"), ("random_%d_style" % n, "Style")]):
            controls.append(G["slot_entry"](pid, label, 882 + k * 92, 504, 88, 94, family="d_ctl", gate=g))


def voice_home_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    controls = [ie("skin-background", "bg-0-0.png", (0, 0, 1280, 628), gate=pg)]
    controls.extend(header_controls(pg))
    cnt = ph("ui_osc_count")
    wt = ph("ui_wt_osc")
    for i, x in enumerate(OSC_TAB_X):
        g = [pg, rng_gate(i, 3, 5, cnt)]
        controls.append(btn("osc tab %d" % (i + 1), x, 68, 52, 48, wt, i, 5,
                            "osctab-%d-on.png" % (i + 1), "osctab-%d-off.png" % (i + 1), g))
    g = [pg, rng_gate(0, 3, 5, cnt)]
    controls.append(btn("osc add", 794, 68, 48, 48, ph("ui_osc_add"), 1, 1, "osctab-plus.png", "osctab-plus.png", g))
    for i, x in enumerate(OSC_TAB5_X):
        g = [pg, rng_gate(4, 4, 5, cnt)]
        controls.append(btn("osc tab 5-set %d" % (i + 1), x, 68, 48, 48, wt, i, 5,
                            "osctab5-%d-on.png" % (i + 1), "osctab5-%d-off.png" % (i + 1), g))
    g = [pg, rng_gate(1, 4, 5, cnt)]
    controls.append(ie("osc-remove-label", "osc-remove.png", (696, 576, 96, 30), gate=g))
    controls.append(hit(696, 570, 96, 48, ph("ui_osc_delete"), 1, 1, g, "osc delete"))
    for i in range(5):
        g = [pg, idx_gate(i, 5, wt)]
        controls.append(hit(600, 580, 88, 48, handle, 1 + i, count, g, "osc params"))
        controls.append(plot_entry("home-osc-%d" % (i + 1), "ui_osc_wave_%d" % (i + 1),
                                   (33, 133, 798, 166), gate=g))
        controls.append(hit(32, 132, 800, 168, handle, 6, count, g, "wavetable editor"))
        controls.append(slider_h("home-frame-%d" % (i + 1), "osc_%d_wave_frame" % (i + 1),
                                 (88, 308, 604, 48), gate=g))
        controls.append(val_label("home-frame-val-%d" % (i + 1), "osc_%d_wave_frame" % (i + 1),
                                  (708, 312, 96, 32), 22.0, "ffeef6f8", "right verticallyCentred", gate=g))
        n = i + 1
        row1 = [("osc_%d_level" % n, "Level"), ("osc_%d_pan" % n, "Pan"),
                ("osc_%d_tune" % n, "Tune"), ("osc_%d_transpose" % n, "Transpose")]
        row2 = [("osc_%d_on" % n, "Power"), ("osc_%d_unison_voices" % n, "Unison Voices"),
                ("osc_%d_unison_detune" % n, "Detune"), ("osc_%d_distortion_amount" % n, "Distortion")]
        for c, (pid, label) in enumerate(row1):
            controls.append(G["slot_entry"](pid, label, 62 + c * 200, 368, 140, 102, family="d_osc", gate=g))
        for c, (pid, label) in enumerate(row2):
            controls.append(G["slot_entry"](pid, label, 62 + c * 200, 472, 140, 102, family="d_osc", gate=g))
    for i in range(3):
        controls.append(btn("env tab %d" % (i + 1), ENV_TAB_X[i], 68, 60, 48, "Local/3/envTab", i, 3,
                            "envtab-%d-on.png" % (i + 1), "envtab-%d-off.png" % (i + 1), [pg]))
    for i in range(3):
        n = i + 1
        g = [pg, idx_gate(i, 3, "Local/3/envTab")]
        controls.append(hit(878, 68, 98, 48, handle, 7 + i, count, g, "env detail"))
        controls.append(se("home-env-%d" % n, "Envelope",
                           G["envelope_data"](["env_%d_%s" % (n, k) for k in ("attack", "decay", "sustain", "release")],
                                              "ENV %d" % n, compact=True),
                           (882, 131, 364, 102), focus="Yes", invalid="Hide", gate=g))
        for k, key in enumerate(["delay", "hold", "attack", "decay", "sustain", "release"]):
            controls.append(G["slot_entry"]("env_%d_%s" % (n, key), key.upper(), 878 + k * 61, 240, 60, 94,
                                            family="d_env", gate=g))
    for i in range(6):
        g = [pg]
        if i < 4:
            controls.append(btn("lfo tab %d" % (i + 1), LFO_TAB_X[i], 362, 52, 48, "Local/6/lfoSel", i, 6,
                                "lfotab-%d-on.png" % (i + 1), "lfotab-%d-off.png" % (i + 1), g))
        else:
            controls.append(btn("rand tab %d" % (i - 3), LFO_TAB_X[i], 362, 52, 48, "Local/6/lfoSel", i, 6,
                                "randtab-%d-on.png" % (i - 3), "randtab-%d-off.png" % (i - 3), g))
    lfo_gates = [[pg, idx_gate(i, 6, "Local/6/lfoSel")] for i in range(6)]
    _voice_lfo_controls_v2(lfo_gates, controls)
    for i in range(4):
        controls.append(hit(878, 362, 54, 48, handle, 13 + i, count, lfo_gates[i], "lfo detail"))
    return controls


def _fx_diagram_v2(parts, kind, x, y, w, h):
    _fx_diagram(parts, kind, x, y, w, h)


def effects_home_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 1, "panel_index": 0})
    parts.append(rect(16, 68, 316, 544, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 95, "EFFECT CHAIN", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(300, 94, "8 SLOTS", 9, MUTED, 600, "end", 1.2))
    parts.append(rect(32, 124, 284, 42, "#0a1319", EDGE, 1, 0))
    parts.append(txt(44, 151, "CHAIN MIX", 10, MUTED, 700, spacing=1.0))
    parts.append(txt(244, 133, "BYPASS", 7, MUTED, 600, spacing=1.0))
    parts.append(rect(108, 142, 84, 5, TRACK))
    for i, (name, sub, pid, panel) in enumerate(FX_SLOT_ORDER):
        y = 172 + i * 38
        parts.append(rect(32, y, 284, 36, "#0c161d", EDGE_SOFT, 1, 0))
        parts.append(txt(38, y + 23, "%02d" % (i + 1), 8.5, DIM, 600))
        parts.append(txt(70, y + 17, name, 11.5, TEXT, 700, spacing=0.7))
        parts.append(txt(70, y + 30, sub, 7, DIM, 600, spacing=0.8))
    parts.append(rect(36, 486, 276, 48, "#0e1a21", EDGE, 1, 0))
    parts.append(txt(174, 515, "+ ADD EFFECT", 11, ACCENT, 700, "middle", 1.0))
    parts.append(txt(32, 552, "Signal flow: top to bottom. Tap a row name to", 8.5, MUTED, 500))
    parts.append(txt(32, 566, "open its full parameter page; switches bypass", 8.5, MUTED, 500))
    parts.append(txt(32, 580, "one slot. ADD EFFECT opens the FX filter.", 8.5, MUTED, 500))
    for key, title, x, y, w, h, sw, detail, caption in FX_CARDS:
        parts.append(rect(x, y, w, h, PANEL_DARK, EDGE, 1, 0))
        parts.append(txt(x + 14, y + 27, title, 15 if y == 68 else 13.0, TEXT, 700, spacing=1.2))
        if key == "comp":
            parts.append(txt(x + 136, y + 26, "MULTIBAND", 8.5, MUTED, 600, spacing=1.0))
            parts.append(txt(x + 332, y + 32, "EDIT \u203a", 9, ACCENT, 700))
        elif key == "reverb":
            parts.append(txt(x + 94, y + 26, "MODULATED", 8.5, MUTED, 600, spacing=1.0))
            parts.append(txt(x + 298, y + 32, "EDIT \u203a", 9, ACCENT, 700))
        elif key == "chorus":
            parts.append(txt(x + 70, y + 32, "EDIT \u203a", 8, ACCENT, 700))
        else:
            parts.append(txt(x + 108, y + 32, "EDIT \u203a", 8.5, ACCENT, 700))
        if y == 68:
            _fx_diagram_v2(parts, key, x + 14, 124, 154, 104)
        else:
            _fx_diagram_v2(parts, key, x + 12, 394, w - 24, 84)
            parts.append(txt(x + 14, 596, caption, 7.5, DIM, 600, spacing=1.1))
    return end_svg(parts)


def effects_home_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    controls = [ie("skin-background", "bg-1-0.png", (0, 0, 1280, 628), gate=pg)]
    controls.extend(header_controls(pg))
    for _nm, _pid, _bb, _im in (
            ("fx-strip-comp", "compressor_mix", (366, 142, 138, 76), "fx-comp-strip.png"),
            ("fx-strip-reverb", "reverb_dry_wet", (842, 142, 138, 76), "fx-reverb-strip.png"),
            ("fx-strip-eq", "eq_band_gain", (364, 412, 192, 56), "fx-eq-strip.png"),
            ("fx-strip-delay", "delay_feedback", (608, 412, 192, 56), "fx-delay-strip.png"),
            ("fx-strip-dist", "distortion_mix", (852, 412, 192, 56), "fx-dist-strip.png"),
            ("fx-strip-chorus", "chorus_mod_depth", (1096, 412, 148, 56), "fx-chorus-strip.png")):
        controls.append(se(_nm, "Image", {"version": 2, "imageType": "FilmStrip", "colour": "0",
                                           "image": _im, "numFrames": 32, "handleName": ph(_pid)},
                           _bb, focus="No", invalid="Hide", gate=pg))
    controls.append(slider_h("fx-chain-mix", "effect_chain_mix", (104, 124, 92, 48), gate=pg))
    controls.append(val_label("fx-chain-mix-val", "effect_chain_mix", (198, 133, 38, 26), 22.0, "ffeef6f8", "left verticallyCentred", gate=pg))
    controls.append(switch_entry("effect_chain_bypass", 242, 133, 70, 28, gate=pg))
    for i, (name, sub, pid, panel) in enumerate(FX_SLOT_ORDER):
        y = 172 + i * 38
        controls.append(hit(42, y - 1, 190, 48, handle, panel, count, pg, "fx slot %s" % name))
        controls.append(switch_entry(pid, 240, y + 4, 70, 28, gate=pg))
    controls.append(hit(36, 486, 276, 48, handle, 5, count, pg, "add effect / fx filter"))
    for key, title, x, y, w, h, sw, detail, caption in FX_CARDS:
        controls.append(switch_entry(sw, x + w - 84, 82 if y == 68 else 356, 70, 28, gate=pg))
        if key == "comp":
            controls.append(hit(x + 332, 70, 48, 48, handle, detail, count, pg, "edit compressor"))
        elif key == "reverb":
            controls.append(hit(x + 298, 70, 48, 48, handle, detail, count, pg, "edit reverb"))
        elif key == "chorus":
            controls.append(hit(x + 60, 350, 48, 48, handle, detail, count, pg, "edit chorus"))
        else:
            controls.append(hit(x + 104, 350, 48, 48, handle, detail, count, pg, "edit %s" % key))
    for r, row in enumerate([
            [("compressor_mix", "Mix"), ("compressor_attack", "Attack"), ("compressor_release", "Release")],
            [("compressor_low_gain", "Low Gain"), ("compressor_band_gain", "Mid Gain"), ("compressor_high_gain", "High Gain")]]):
        for c, (pid, label) in enumerate(row):
            controls.append(G["slot_entry"](pid, label, 520 + c * 72, 118 + r * 98, 72, 94, family="d_fx", gate=pg))
    for r, row in enumerate([
            [("reverb_dry_wet", "Mix"), ("reverb_decay_time", "Decay"), ("reverb_size", "Size")],
            [("reverb_delay", "Pre Delay"), ("reverb_pre_low_cutoff", "Low Cut"), ("reverb_chorus_amount", "Chorus")]]):
        for c, (pid, label) in enumerate(row):
            controls.append(G["slot_entry"](pid, label, 998 + c * 72, 118 + r * 98, 72, 94, family="d_fx", gate=pg))
    for c, (pid, label) in enumerate([("eq_low_gain", "Low Gain"), ("eq_band_gain", "Band Gain"), ("eq_high_gain", "High Gain")]):
        controls.append(G["slot_entry"](pid, label, 350 + c * 72, 486, 72, 94, family="d_fx", gate=pg))
    for c, (pid, label) in enumerate([("delay_dry_wet", "Mix"), ("delay_feedback", "Feedback"), ("delay_frequency", "Rate")]):
        controls.append(G["slot_entry"](pid, label, 594 + c * 72, 486, 72, 94, family="d_fx", gate=pg))
    for c, (pid, label) in enumerate([("distortion_drive", "Drive"), ("distortion_mix", "Mix"), ("distortion_filter_cutoff", "Cutoff")]):
        controls.append(G["slot_entry"](pid, label, 838 + c * 72, 486, 72, 94, family="d_fx", gate=pg))
    for c, (pid, label) in enumerate([("chorus_dry_wet", "Mix"), ("chorus_frequency", "Rate"), ("chorus_mod_depth", "Depth")]):
        controls.append(G["slot_entry"](pid, label, 1080 + c * 62, 484, 60, 94, family="d_env", gate=pg))
    return controls


def advance_home_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 3, "panel_index": 0})
    _filter_panel(parts, 1, 16)
    _filter_panel(parts, 2, 434)
    parts.append(rect(868, 68, 396, 264, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(886, 95, "VOICE LEVEL", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(1190, 94, "ALL PARAMETERS \u203a", 9, ACCENT, 700, "end", 0.7))
    parts.append(txt(1064, 94, "ARP \u203a", 9, ACCENT, 700, "end", 0.7))
    parts.append(txt(886, 240, "FX BYPASS", 9.5, MUTED, 600, spacing=1.0))
    parts.append(txt(886, 278, "OUTPUT \u00b7 MASTER", 8, DIM, 600, spacing=1.1))
    parts.append(rect(886, 288, 360, 6, TRACK))
    parts.append(rect(886, 288, 180, 6, ACCENT))
    for k, lab in enumerate(("-48", "-24", "-12", "-6", "0 dB")):
        parts.append(txt(886 + k * 86, 310, lab, 7, DIM, 500, "middle" if 0 < k < 4 else ("start" if k == 0 else "end")))
    parts.append(rect(16, 344, 610, 268, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(34, 371, "PITCH & GLIDE", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(610, 370, "PORTAMENTO \u00b7 BENDING", 8.5, MUTED, 600, "end", 1.1))
    parts.append(txt(34, 502, "LEGATO", 9.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 548, "PITCH BEND RANGE", 9.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 590, "Symmetric up/down bend range in semitones. MPE bend range is set on the MPE page.", 8, DIM, 500))
    parts.append(rect(634, 344, 630, 268, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(652, 371, "VOICE ALLOCATION", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(1248, 370, "POLY \u00b7 LEGATO \u00b7 MPE", 8.5, MUTED, 600, "end", 1.1))
    parts.append(txt(652, 404, "POLYPHONY", 9, MUTED, 600, spacing=1.1))
    parts.append(txt(828, 404, "VOICE SLOTS \u00b7 ALLOCATION DISPLAY", 8.5, MUTED, 600, spacing=1.0))
    for i in range(8):
        sx = 828 + i * 50
        parts.append(rect(sx, 420, 44, 38, ACCENT if i == 0 else "#0e1a21", ACCENT if i == 0 else EDGE, 1, 0))
        parts.append(txt(sx + 22, 471, "V%d" % (i + 1), 7, DIM, 500, "middle"))
    parts.append(txt(652, 516, "DRAG TO SET POLYPHONY", 7.5, DIM, 600, spacing=1.0))
    parts.append(txt(1048, 512, "MONO = POLYPHONY 1", 8, DIM, 600, spacing=0.9))
    parts.append(txt(652, 556, "Polyphony sets the voice count; Legato joins overlapping notes.", 8, DIM, 500))
    parts.append(txt(652, 570, "Voice stealing: oldest note first. MPE zone, channels and bend range are on the MPE page.", 8, DIM, 500))
    return end_svg(parts)


def advance_home_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    g0 = [pg, idx_gate(0, 2, ADV_HOME_SEL)]
    g1 = [pg, idx_gate(1, 2, ADV_HOME_SEL)]
    controls = [ie("skin-background", "bg-3-0.png", (0, 0, 1280, 628), gate=pg),
                ie("advance-hub-bg", "bg-3-0-hub.png", (0, 0, 1280, 628), gate=g1)]
    controls.extend(header_controls(pg))
    controls.append(hit(1116, 64, 144, 48, ADV_HOME_SEL, 1, 2, g0, "advance all modules"))
    controls.append(hit(1004, 64, 76, 48, handle, ADV_MODULES.index("ARPEGGIATOR") + 1, count,
                        g0, "arp editor"))
    for number, x in ((1, 16), (2, 434)):
        controls.append(switch_entry("filter_%d_on" % number, x + 336, 82, 70, 28, gate=g0))
        controls.append(plot_entry("adv-filter-%d" % number, "ui_filter_plot_%d" % number,
                                   (x + 17, 129, 376, 74), gate=g0))
        controls.append(val_label("adv-filter-%d-cut" % number, "filter_%d_cutoff" % number,
                                  (x + 316, 128, 64, 26), 22.0, "ffeef6f8", "right verticallyCentred", gate=g0))
        for c, (pid, label) in enumerate([
                ("filter_%d_cutoff" % number, "Cutoff"), ("filter_%d_resonance" % number, "Resonance"),
                ("filter_%d_drive" % number, "Drive")]):
            controls.append(G["slot_entry"](pid, label, x + 28 + c * 104, 234, 100, 94, family="d_adv", gate=g0))
    for c, (pid, label) in enumerate([("voice_amplitude", "Voice Amp"), ("volume", "Master"), ("effect_chain_mix", "FX Mix")]):
        controls.append(G["slot_entry"](pid, label, 886 + c * 124, 110, 100, 94, family="d_adv", gate=g0))
    controls.append(switch_entry("effect_chain_bypass", 988, 226, 70, 28, gate=g0))
    for c, (pid, label) in enumerate([("voice_transpose", "Transpose"), ("voice_tune", "Fine"),
                                      ("portamento_time", "Glide"), ("pitch_bend_range", "Bend")]):
        controls.append(G["slot_entry"](pid, label, 24 + c * 144, 390, 130, 94, family="d_pg", gate=g0))
    controls.append(switch_entry("legato", 96, 488, 70, 28, gate=g0))
    controls.append(slider_h("adv-bend-range", "pitch_bend_range", (180, 524, 260, 48), gate=g0))
    controls.append(val_label("adv-bend-range-val", "pitch_bend_range", (448, 532, 96, 28), 22.0, "ffeef6f8", "left verticallyCentred", gate=g0))
    controls.append(val_label("adv-poly", "polyphony", (648, 404, 140, 40), 25.0, "ffeef6f8", "left verticallyCentred", gate=g0))
    controls.append(slider_h("adv-poly-slider", "polyphony", (650, 452, 150, 48), gate=g0))
    controls.append(btn("adv-mode-poly", 836, 478, 96, 48, ph("legato"), 0, 2, "mode-poly-on.png", "mode-poly-off.png", g0))
    controls.append(btn("adv-mode-legato", 940, 478, 96, 48, ph("legato"), 1, 2, "mode-legato-on.png", "mode-legato-off.png", g0))
    controls.append(hit(16, 60, 150, 48, ADV_HOME_SEL, 0, 2, g1, "back to advance design"))
    for i, name in enumerate(ADV_MODULES):
        col, row = i % 4, i // 4
        controls.append(hit(24 + col * 312, 118 + row * 96, 300, 86, handle, i + 1, count, g1, "module %s" % name))
    return controls


def mpe_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 4, "panel_index": 0})
    parts.append(rect(16, 68, 452, 288, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(34, 96, "MPE ZONE", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(450, 94, "ZONE \u00b7 EXPRESSION", 8.5, MUTED, 600, "end", 1.1))
    parts.append(txt(34, 148, "MPE ENABLED", 10.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 196, "ZONE", 10.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 243, "MEMBER CHANNELS", 10.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 290, "MASTER CHANNEL", 10.5, MUTED, 600, spacing=1.1))
    parts.append(txt(34, 337, "BEND RANGE", 10.5, MUTED, 600, spacing=1.1))
    for yy in (166, 212, 260, 306):
        parts.append(rect(28, yy, 428, 1, EDGE_SOFT))
    parts.append(txt(438, 291, "1", 14, TEXT, 600, "end"))
    parts.append(rect(320, 234, 72, 5, TRACK))
    parts.append(rect(320, 328, 72, 5, TRACK))
    parts.append(rect(16, 368, 452, 244, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(34, 396, "PRESSURE & SLIDE", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(450, 394, "EXPRESSION", 8.5, MUTED, 600, "end", 1.1))
    for i, label in enumerate(["PRESS ON", "SLIDE ON", "PARAMETER LOCK", "PERF. PARAM LOCK"]):
        parts.append(txt(34, 440 + i * 38, label, 10.5, MUTED, 600, spacing=1.1))
        parts.append(rect(28, 414 + i * 38, 428, 1, EDGE_SOFT))
    parts.append(txt(34, 596, "LIVE PRESSURE", 8, MUTED, 600, spacing=0.9))
    parts.append(rect(144, 588, 120, 6, TRACK))
    parts.append(rect(144, 588, 74, 6, ACCENT))
    parts.append(txt(270, 596, "0.62", 8.5, ACCENT, 600))
    parts.append(txt(296, 596, "LIVE SLIDE", 8, MUTED, 600, spacing=0.9))
    parts.append(rect(376, 588, 78, 6, TRACK))
    parts.append(rect(376, 588, 27, 6, VIOLET))
    parts.append(txt(460, 596, "0.34", 8.5, VIOLET, 600, "end"))
    parts.append(rect(484, 68, 780, 406, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(502, 96, "NOTE EXPRESSION", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(1246, 94, "LOWER ZONE \u00b7 CH 1\u201315 \u00b7 3 NOTES \u00b7 LINE \u00b7 PLAYHEAD", 8.5, MUTED, 600, "end", 1.0))
    parts.append(txt(502, 138, "NOTES", 8.5, MUTED, 600, spacing=1.2))
    for label, tag, x, y, w, hi in (("C3", "V1", 616, 122, 152, False), ("E3", "V2", 760, 148, 152, False), ("G3", "V3", 900, 122, 188, True)):
        parts.append(rect(x, y, w, 22, "#15200d" if hi else "#101410", ACCENT if hi else "#3a4f58", 1, 0))
        parts.append(txt(x + 8, y + 15, label, 9.5, ACCENT if hi else TEXT, 700, spacing=0.5))
        parts.append(txt(x + w - 8, y + 15, tag, 7.5, MUTED, 600, "end", 0.3))
    lanes = [("PITCH BEND", "\u00b148 ST", ACCENT,
              [0.46, 0.5, 0.58, 0.62, 0.68, 0.6, 0.52, 0.46, 0.52, 0.6, 0.66, 0.7, 0.64, 0.56, 0.6, 0.62, 0.56, 0.5, 0.54, 0.56]),
             ("PRESSURE", "0.62", ACCENT,
              [0.16, 0.22, 0.34, 0.46, 0.6, 0.68, 0.6, 0.48, 0.42, 0.5, 0.64, 0.72, 0.64, 0.5, 0.4, 0.34, 0.3, 0.26, 0.2, 0.16]),
             ("SLIDE / CC74", "0.34", "#cfd8dc",
              [0.38, 0.42, 0.44, 0.48, 0.52, 0.56, 0.62, 0.58, 0.5, 0.46, 0.52, 0.58, 0.62, 0.56, 0.5, 0.46, 0.52, 0.56, 0.5, 0.46])]
    for i, (label, sub, colour, vals) in enumerate(lanes):
        top = 204 + i * 72
        parts.append(rect(494, top, 756, 1, EDGE_SOFT))
        parts.append(txt(502, top + 26, label, 9.5, TEXT, 700, spacing=0.9))
        parts.append(txt(502, top + 42, sub, 8, DIM, 600, spacing=0.8))
        parts.append(txt(1246, top + 12, "LIVE" if i < 2 else "CC74", 7, DIM, 600, "end", 0.8))
        spark(parts, 590, top + 12, 648, 44, vals, colour, 1.8, True)
        px = 590 + 0.62 * 648
        parts.append(rect(round(px), top + 5, 1, 58, "#7f99a1"))
        idx = int(round(0.62 * (len(vals) - 1)))
        py = top + 12 + 44 * (1 - vals[idx])
        parts.append(rect(round(px) - 3, round(py) - 3, 7, 7, "#0b1319", colour, 1.2))
    for k in range(5):
        parts.append(txt(590 + k * 162, 430, "BAR %d" % (k + 1), 7.2, DIM, 600, "middle", 0.9))
    parts.append(rect(484, 486, 780, 126, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(502, 516, "EXPRESSION MAPPING", 11, MUTED, 700, spacing=1.2))
    cells = [("PITCH", "\u00b148 st BEND", "PER NOTE"), ("PRESSURE", "AFTERTOUCH", "PER NOTE"),
             ("SLIDE", "CC74 TIMBRE", "PER NOTE"), ("ZONE", "LOWER 1\u201315", "MASTER CH 1")]
    for i, (a, b, sub) in enumerate(cells):
        x = 500 + i * 189
        parts.append(rect(x, 534, 180, 62, "#0b151b", EDGE_SOFT, 1, 0))
        parts.append(txt(x + 10, 552, a, 7.5, MUTED, 600, spacing=1.1))
        parts.append(txt(x + 10, 571, b, 11.5, TEXT, 700, spacing=0.5))
        parts.append(txt(x + 10, 586, sub, 7.2, DIM, 600, spacing=1.0))
    return end_svg(parts)


def mpe_controls(gate=None):
    controls = [ie("skin-background", "bg-5-0.png", (0, 0, 1280, 628), gate=gate)]
    controls.extend(header_controls(gate))
    controls.append(switch_entry("mpe_on", 368, 134, 70, 28, gate=gate))
    controls.append(btn("mpe zone lower", 238, 170, 88, 36, ph("mpe_zone"), 0, 2,
                        "zone-lower-on.png", "zone-lower-off.png", gate))
    controls.append(btn("mpe zone upper", 330, 170, 88, 36, ph("mpe_zone"), 1, 2,
                        "zone-upper-on.png", "zone-upper-off.png", gate))
    controls.append(slider_h("mpe-channels", "mpe_channels", (316, 212, 80, 48), gate=gate))
    controls.append(val_label("mpe-channels-val", "mpe_channels", (402, 222, 46, 28), 22.0, "ffeef6f8", "right verticallyCentred", gate=gate))
    controls.append(slider_h("mpe-bend", "mpe_bend_range", (316, 306, 80, 48), gate=gate))
    controls.append(val_label("mpe-bend-val", "mpe_bend_range", (402, 316, 46, 28), 22.0, "ffeef6f8", "right verticallyCentred", gate=gate))
    for i, pid in enumerate(["mpe_press_on", "mpe_slide_on", "mpe_lock", "mpe_perf_lock"]):
        controls.append(switch_entry(pid, 368, 426 + i * 38, 70, 28, gate=gate))
    return controls


def library_controls(gate=None):
    """LEGACY opens directly in the file-based preset browser (stale card grid removed)."""
    controls = [ie("skin-background", "bg-4-0-files.png", (0, 0, 1280, 628))]
    controls.extend(header_controls(None))
    for c, (pid, label) in enumerate([("factory_preset", "Preset File"), ("ui_preset_action", "File Action"),
                                      ("ui_preset_page", "File Page")]):
        controls.append(G["slot_entry"](pid, label, 44 + c * 126, 184, 88, 94, family="d_ctl_menu"))
    return controls


def lfo_editor_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    controls = [ie("skin-background", "bg-3-17.png", (0, 0, 1280, 628), gate=pg)]
    controls.extend(header_controls(pg))
    controls.append(close_button(handle, count, pg))
    for i in range(8):
        g = [pg, idx_gate(i, 8, ph("ui_lfo_editor_lfo"))]
        controls.append(plot_entry("lfo-edit-%d" % i, "ui_lfo_plot_%d" % (i + 1), (29, 154, 870, 232), gate=g))
        controls.append(btn("lfo edit tab %d" % (i + 1), 560 + i * 55, 62, 52, 44,
                            ph("ui_lfo_editor_lfo"), i, 8,
                            "lfotab-%d-on.png" % (i + 1), "lfotab-%d-off.png" % (i + 1), [pg]))
    for point in range(16):
        controls.append(slider_v("lfo-p%d" % (point + 1), "ui_lfo_point_%d" % (point + 1),
                                 40 + point * 54, 480, gate=pg))
    controls.append(G["slot_entry"]("ui_lfo_file", "Import", 944, 160, 88, 94, family="d_ctl_menu", gate=pg))
    controls.append(G["slot_entry"]("ui_lfo_shape", "Shape", 1040, 160, 88, 94, family="d_ctl_menu", gate=pg))
    controls.append(G["slot_entry"]("ui_lfo_editor_lfo", "LFO", 1136, 160, 88, 94, family="d_ctl_menu", gate=pg))
    return controls


# ---------------------------------------------------------------------------
# WAVETABLE EDITOR v2 (22 px native labels, 48 px targets, thumbs on SVG tracks)
# ---------------------------------------------------------------------------
def _wt_bg(view):
    pg = {"fn": 0, "title": "WAVETABLE EDITOR", "panel_index": 1}
    parts = start_svg()
    header_svg(parts, pg)
    parts.append(rect(0, 56, 1280, 56, "#0a1319d9"))
    parts.append(rect(0, 111, 1280, 1, EDGE))
    parts.append(rect(16, 64, 104, 48, "#14262b", EDGE, 1, 0))
    parts.append(txt(68, 94, "\u2190 CLOSE", 14, ACCENT, 700, "middle", 0.6))
    parts.append(txt(136, 94, "WAVETABLE EDITOR", 17, TEXT, 700, spacing=1.3))
    parts.append(txt(1016, 92, "EDITOR VIEW \u00b7 RETURNS TO VOICE", 9, MUTED, 600, "end", 1.0))
    parts.append(rect(16, 116, 994, 388, WELL, EDGE, 1, 0))
    parts.append(rect(1024, 116, 240, 388, PANEL_DARK, EDGE, 1, 0))
    grid(parts, 28, 148, 970, 290, 16, 8, center_y=True)
    if view == 0:
        parts.append(txt(28, 138, "2D / CURRENT FRAME", 10.5, ACCENT, 700, spacing=1.2))
        parts.append(txt(300, 138, "16 EDIT HANDLES \u00b7 DRAG A COLUMN BELOW TO RESHAPE THIS FRAME", 8.5, DIM, 600, spacing=0.8))
        parts.append(txt(28, 500, "POINT EDIT \u00b7 16 HANDLES", 8.5, MUTED, 600, spacing=1.0))
    elif view == 1:
        parts.append(txt(28, 138, "3D / FRAME STACK", 10.5, ACCENT, 700, spacing=1.2))
        parts.append(txt(300, 138, "5 LIVE SLICES \u00b7 DEPTH 0\u2013255", 8.5, DIM, 600, spacing=0.8))
        parts.append(txt(28, 500, "SLICE DEPTH: NEAR (TOP) \u2192 FAR (BOTTOM)", 8.5, MUTED, 600, spacing=1.0))
    else:
        parts.append(txt(28, 138, "SAMPLE / WAVEFORM GRID", 10.5, ACCENT, 700, spacing=1.2))
        parts.append(txt(300, 138, "128 SAMPLES \u00b7 16 \u00d7 8 GRID", 8.5, DIM, 600, spacing=0.8))
        parts.append(txt(28, 500, "POINT EDIT \u00b7 16 HANDLES", 8.5, MUTED, 600, spacing=1.0))
    parts.append(rect(16, 512, 994, 52, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 542, "FRAME", 11, TEXT, 700, spacing=1.2))
    parts.append(rect(96, 540, 790, 5, TRACK))
    for k, frac in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
        xx = 96 + 790 * frac
        parts.append(rect(round(xx), 548, 1, 5, EDGE))
        parts.append(txt(round(xx), 507, str(int(round(255 * frac))), 7, DIM, 500, "middle"))
    parts.append(txt(16, 590, "\u2190 CLOSE returns to VOICE", 9.5, MUTED, 500))
    parts.append(txt(100, 590, "FRAME", 9.5, MUTED, 600, spacing=1.0))
    parts.append(txt(216, 590, "/ 255 \u00b7 256 frames \u00b7 2048 samples", 9.5, MUTED, 500))
    parts.append(txt(1016, 590, "2D / 3D / SAMPLE \u2014 one view at a time", 9.5, MUTED, 500, "end"))
    parts.append(txt(1044, 130, "FRAME", 9.5, MUTED, 600, spacing=1.2))
    parts.append(txt(1214, 174, "/ 255", 12, DIM, 500))
    parts.append(txt(1044, 194, "OSC", 9.5, MUTED, 600, spacing=1.2))
    parts.append(txt(1044, 238, "EDIT", 9.5, MUTED, 600, spacing=1.2))
    parts.append(rect(1044, 246, 84, 30, "#123037", ACCENT, 1, 0))
    parts.append(txt(1086, 266, "DRAW", 11, ACCENT, 700, "middle", 1.2))
    parts.append(txt(1156, 238, "SMOOTH", 9.5, MUTED, 600, spacing=1.0))
    parts.append(rect(1044, 292, 200, 1, EDGE_SOFT))
    for i, label in enumerate(["Name", "Frames", "Frame size", "Source"]):
        parts.append(txt(1044, 310 + i * 17, label, 9.5, MUTED, 500))
    parts.append(txt(1238, 331, "256", 9.5, TEXT, 500, "end"))
    parts.append(txt(1238, 347, "2048", 9.5, TEXT, 500, "end"))
    parts.append(txt(1238, 363, "Factory / Preset", 9.5, TEXT, 500, "end"))
    parts.append(rect(1044, 376, 200, 1, EDGE_SOFT))
    parts.append(txt(1044, 392, "SHAPE", 9.5, MUTED, 600, "start", 1.0))
    parts.append(txt(1044, 438, "WAVETABLE", 9.5, MUTED, 600, "start", 1.0))
    parts.append(rect(1044, 480, 200, 1, EDGE_SOFT))
    parts.append(txt(1044, 493, "DRAW POINTS: drag a column in the strip", 8, MUTED, 500))
    parts.append(txt(1044, 503, "below. Double-tap a value to pick.", 8, MUTED, 500))
    return end_svg(parts)


def wt_editor_bg():
    return _wt_bg(0)


def _wt_bg_variant(view):
    return _wt_bg(view)


def wt_editor_controls(handle, idx, count, gate):
    pg = panel_gate(handle, idx, count)
    sel = "Local/3/wtView"
    controls = []
    for v in range(3):
        img = ["bg-0-6.png", "bg-0-6-3d.png", "bg-0-6-sample.png"][v]
        controls.append(ie("skin-background-%d" % v, img, (0, 0, 1280, 628), gate=[pg, idx_gate(v, 3, sel)]))
    controls.extend(header_controls(pg))
    for i, (x, on, off) in enumerate(WT_TOOL_TABS):
        controls.append(btn("wt view %d" % i, x, 64, 84, 44, sel, i, 3, on, off, [pg]))
    controls.append(hit(16, 64, 104, 48, handle, 0, count, pg, "close wavetable editor"))
    g0 = [pg, idx_gate(0, 3, sel)]
    g1 = [pg, idx_gate(1, 3, sel)]
    g2 = [pg, idx_gate(2, 3, sel)]
    controls.append(plot_entry("wt-2d", "ui_wt_plot", (29, 150, 968, 286), gate=g0))
    controls.append(plot_entry("wt-sample", "ui_wt_plot", (29, 150, 968, 286), gate=g2))
    for s in range(5):
        controls.append(plot_entry("wt-slice-%d" % (s + 1), "ui_wt_slice_%d" % (s + 1),
                                   (62 + s * 26, 152 + s * 56, 900 - s * 56, 46), gate=g1))
    for point in range(16):
        controls.append(slider_v("wt-point-2d-%d" % (point + 1), "ui_wt_point_%d" % (point + 1),
                                 44 + point * 60, 316, gate=g0, h=112, bipolar=True))
    for point in range(16):
        controls.append(slider_v("wt-point-sm-%d" % (point + 1), "ui_wt_point_%d" % (point + 1),
                                 44 + point * 60, 316, gate=g2, h=112, bipolar=True))
    controls.append(val_label("wt-frame-big", "ui_wt_frame", (1040, 138, 154, 44), 32.0, "ffeef6f8", "left verticallyCentred", gate=pg))
    controls.append(trigger_entry("wt-osc-pick", "ui_wt_osc", "trig_rail", 1036, 198, 200, 28, gate=pg))
    for i in range(5):
        g = [pg, idx_gate(i, 5, ph("ui_wt_osc"))]
        controls.append(switch_entry("osc_%d_smooth_interpolation" % (i + 1), 1156, 246, 70, 28, gate=g))
    controls.append(val_label("wt-metadata-name", "factory_preset", (1116, 297, 124, 26), 22.0, "ffeef6f8", "right verticallyCentred", gate=pg))
    controls.append(trigger_entry("wt-shape-pick", "ui_wt_shape", "trig_rail", 1036, 396, 200, 28, gate=pg))
    controls.append(trigger_entry("wt-file-pick", "ui_wt_file", "trig_rail", 1036, 442, 200, 28, gate=pg))
    controls.append(slider_h("wt-frame-slider", "ui_wt_frame", (96, 518, 790, 48), gate=pg))
    controls.append(val_label("wt-frame-row-val", "ui_wt_frame", (900, 522, 94, 32), 22.0, "ffeef6f8", "right verticallyCentred", gate=pg))
    controls.append(val_label("wt-footer-frame", "ui_wt_frame", (150, 566, 60, 32), 22.0, "ffeef6f8", "left verticallyCentred", gate=pg))
    return controls


# ---------------------------------------------------------------------------
# MATRIX v2 (22 px native labels, track-and-thumb amounts)
# ---------------------------------------------------------------------------
def _matrix_right_bg(parts):
    parts.append(rect(924, 68, 340, 244, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(944, 92, "LFO / RAND SOURCES", 11, TEXT, 700, spacing=1.0))
    parts.append(txt(1244, 92, "SOURCE MONITOR", 8, MUTED, 600, "end", 1.0))
    parts.append(rect(940, 106, 308, 1, EDGE_SOFT))
    lfo_rows = [
        ("LFO 1", "TRIANGLE", ACCENT, [0.5, 0.64, 0.82, 0.9, 0.82, 0.64, 0.5, 0.36, 0.18, 0.1, 0.18, 0.36, 0.5]),
        ("LFO 2", "SINE", ACCENT, [0.5, 0.64, 0.79, 0.89, 0.93, 0.89, 0.79, 0.64, 0.5, 0.36, 0.21, 0.11, 0.07, 0.11, 0.21, 0.36, 0.5]),
        ("LFO 3", "TRIANGLE", ACCENT, [0.5, 0.64, 0.82, 0.9, 0.82, 0.64, 0.5, 0.36, 0.18, 0.1, 0.18, 0.36, 0.5]),
        ("LFO 4", "SQUARE", ACCENT, [0.86, 0.86, 0.86, 0.86, 0.2, 0.2, 0.2, 0.2, 0.86, 0.86, 0.86, 0.86, 0.2]),
        ("RAND 1", "PERLIN", VIOLET, [0.44, 0.52, 0.46, 0.6, 0.66, 0.54, 0.4, 0.34, 0.48, 0.6, 0.52, 0.44, 0.5]),
        ("RAND 2", "PERLIN", VIOLET, [0.52, 0.46, 0.56, 0.5, 0.38, 0.44, 0.58, 0.64, 0.52, 0.4, 0.46, 0.56, 0.5]),
    ]
    for i, (name, shape, colour, vals) in enumerate(lfo_rows):
        y = 108 + i * 31
        parts.append(rect(941, y + 30, 306, 1, EDGE_SOFT))
        parts.append(txt(944, y + 20, name, 10, TEXT, 700, spacing=0.6))
        spark(parts, 1006, y + 8, 76, 18, vals, colour, 1.5)
        parts.append(txt(1092, y + 20, shape + " \u00b7", 7.8, MUTED, 600, spacing=0.8))
        parts.append(rect(1206, y + 6, 50, 22, "#0c161d", EDGE, 1, 0))
        parts.append(txt(1231, y + 20, "LFO" if i < 4 else "RAND", 7, MUTED, 600, "middle", 0.8))
    # The macro-source monitor was removed: the macros are not modulation
    # sources on this revision, and its panel overlapped the routing summary.
    # The summary now owns the space below the LFO / RAND source list.
    parts.append(rect(924, 320, 340, 220, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(944, 348, "ROUTING SUMMARY", 9.5, MUTED, 700, spacing=1.2))
    parts.append(rect(940, 362, 308, 1, EDGE_SOFT))
    parts.append(txt(944, 404, "64", 24, ACCENT, 700))
    parts.append(txt(1008, 400, "LANES \u00b7 8 BANKS OF 8", 8.2, MUTED, 600, spacing=0.8))
    parts.append(txt(944, 438, "ROUTING 01\u201308: source, polarity, amount, destination, bypass.", 7.4, MUTED, 500))
    parts.append(txt(944, 456, "MOD REMAP: power, amount, bipolar, stereo, bypass for every lane.", 7.4, MUTED, 500))


def matrix_bg(view):
    parts = start_svg()
    header_svg(parts, {"fn": 2, "panel_index": 0})
    parts.append(rect(16, 68, 892, 544, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(32, 95, "MODULATION MATRIX", 17, TEXT, 700, spacing=1.4))
    if view == 0:
        parts.append(txt(252, 94, "64 LANES \u00b7 8 PER BANK", 9, MUTED, 600, spacing=1.1))
        headers = [(32, "#"), (70, "SOURCE"), (240, "POLARITY"), (338, "ROUTE"), (380, "AMOUNT"),
                   (516, "DESTINATION"), (822, "BYPASS")]
    else:
        base = 1 if view == 1 else (view - 1) * 8 + 1
        parts.append(txt(252, 94, "MOD REMAP \u00b7 LANES %02d\u2013%02d \u00b7 ALL 64 LANES BY BANK" % (base, base + 7),
                         9, MUTED, 600, spacing=1.1))
        headers = [(32, "#"), (100, "POWER"), (330, "AMOUNT"), (520, "BIPOLAR"), (650, "STEREO"), (760, "BYPASS")]
    for x, label in headers:
        parts.append(txt(x, 140, label, 7.8, MUTED, 600, spacing=1.0))
    parts.append(rect(28, 148, 868, 1, EDGE))
    for i, top in enumerate(MATRIX_ROW_TOP):
        parts.append(rect(28, top, 868, 1, EDGE_SOFT))
        num = (i + 1) if view == 0 else ((1 if view == 1 else (view - 1) * 8 + 1) + i)
        parts.append(txt(32, top + 29, "%02d" % num, 8.5, DIM, 600))
        if view == 0:
            parts.append(txt(338, top + 29, "\u2192", 10, DIM, 600, "middle"))
            parts.append(rect(380, top + 23, 84, 5, TRACK))
            parts.append(rect(421, top + 21, 1, 9, EDGE))
        else:
            parts.append(rect(100, top + 23, 120, 5, TRACK))
            parts.append(rect(159, top + 21, 1, 9, EDGE))
            parts.append(rect(330, top + 23, 112, 5, TRACK))
            parts.append(rect(385, top + 21, 1, 9, EDGE))
    parts.append(rect(28, 548, 868, 1, EDGE))
    if view == 0:
        parts.append(txt(32, 604, "Tap a row to edit \u00b7 drag AMOUNT to scale \u00b7 double-tap SOURCE / POLARITY / DESTINATION to pick a value", 8.5, MUTED, 500))
    else:
        parts.append(txt(32, 604, "Drag POWER / AMOUNT to scale \u00b7 double-tap BIPOLAR to pick Unipolar/Bipolar \u00b7 STEREO and BYPASS are switches", 8.5, MUTED, 500))
    _matrix_right_bg(parts)
    return end_svg(parts)


def matrix_controls():
    sel = MATRIX_SEL
    controls = []
    for v in range(9):
        img = "bg-2-0.png" if v == 0 else "bg-2-0-v%d.png" % v
        controls.append(ie("matrix-bg-%d" % v, img, (0, 0, 1280, 628), gate=[idx_gate(v, 9, sel)]))
    controls.extend(header_controls(None))
    controls.append(btn("matrix tab routing", 716, 68, 84, 44, sel, 0, 9, "mtab-routing-on.png", "mtab-routing-off.png"))
    controls.append(btn("matrix tab remap", 804, 68, 84, 44, sel, 1, 9, "mtab-remap-on.png", "mtab-remap-off.png"))
    for bank in range(8):
        controls.append(btn("matrix bank %d" % bank, 32 + bank * 69, 554, 64, 24, sel, BANK_VIEW[bank], 9,
                            "matpage-%d-on.png" % bank, "matpage-%d-off.png" % bank))
    g = [idx_gate(0, 9, sel)]
    for i, top in enumerate(MATRIX_ROW_TOP):
        n = i + 1
        controls.append(trigger_entry("matrix-src-%d" % n, "ui_matrix_source_%d" % n, "trig_src", 68, top + 4, 168, 40, gate=g))
        controls.append(trigger_entry("matrix-pol-%d" % n, "modulation_%d_bipolar" % n, "trig_pol", 240, top + 4, 94, 40, gate=g))
        controls.append(slider_h("matrix-amt-%d" % n, "modulation_%d_amount" % n, (380, top, 84, 48), gate=g, bipolar=True))
        controls.append(val_label("matrix-amt-val-%d" % n, "modulation_%d_amount" % n, (466, top + 11, 48, 26), 22.0, "ffeef6f8", "right verticallyCentred", gate=g))
        controls.append(trigger_entry("matrix-dst-%d" % n, "ui_matrix_destination_%d" % n, "trig_dst", 516, top + 4, 280, 40, gate=g))
        controls.append(switch_entry("modulation_%d_bypass" % n, 822, top + 10, 70, 28, gate=g))
    for view in range(1, 9):
        g = [idx_gate(view, 9, sel)]
        base_no = 1 if view == 1 else (view - 1) * 8 + 1
        for j, top in enumerate(MATRIX_ROW_TOP):
            n = base_no + j
            controls.append(slider_h("matrix-pow-%d" % n, "modulation_%d_power" % n, (100, top, 120, 48), gate=g, bipolar=True))
            controls.append(val_label("matrix-pow-val-%d" % n, "modulation_%d_power" % n, (222, top + 11, 62, 26), 22.0, "ffeef6f8", "right verticallyCentred", gate=g))
            controls.append(slider_h("matrix-ramt-%d" % n, "modulation_%d_amount" % n, (330, top, 112, 48), gate=g, bipolar=True))
            controls.append(val_label("matrix-ramt-val-%d" % n, "modulation_%d_amount" % n, (444, top + 11, 56, 26), 22.0, "ffeef6f8", "right verticallyCentred", gate=g))
            controls.append(trigger_entry("matrix-rpol-%d" % n, "modulation_%d_bipolar" % n, "trig_pol", 516, top + 4, 94, 40, gate=g))
            controls.append(switch_entry("modulation_%d_stereo" % n, 650, top + 10, 70, 28, gate=g))
            controls.append(switch_entry("modulation_%d_bypass" % n, 760, top + 10, 70, 28, gate=g))
    for i in range(4):
        y = 108 + i * 31
        controls.append(val_label("matrix-lfo-rate-%d" % (i + 1), "lfo_%d_frequency" % (i + 1), (1146, y + 4, 54, 24), 22.0, "ffeef6f8", "left verticallyCentred"))
    for r, n in ((4, 1), (5, 2)):
        y = 108 + r * 31
        controls.append(val_label("matrix-rand-rate-%d" % n, "random_%d_frequency" % n, (1146, y + 4, 54, 24), 22.0, "ffeef6f8", "left verticallyCentred"))
    return controls


# add the square slider thumbs to the art set
_extra_art_v1 = extra_art


def extra_art(art, sizes):
    art, sizes = _extra_art_v1(art, sizes)
    art["slider-thumb.svg"] = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="28" viewBox="0 0 10 28">'
        '<rect x="0" y="0" width="10" height="28" fill="#63e6df"/>'
        '<rect x="1" y="1" width="8" height="26" fill="#63e6df" stroke="#0b1319" stroke-width="1"/></svg>')
    art["slider-thumb-v.svg"] = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="28" height="10" viewBox="0 0 28 10">'
        '<rect x="0" y="0" width="28" height="10" fill="#63e6df"/>'
        '<rect x="1" y="1" width="26" height="8" fill="#63e6df" stroke="#0b1319" stroke-width="1"/></svg>')
    sizes["slider-thumb.svg"] = (10, 28)
    sizes["slider-thumb-v.svg"] = (28, 10)
    return art, sizes


# ---------------------------------------------------------------------------
# LEGACY dynamic file cards (labels/page refreshed by C++ from the real files)
# ---------------------------------------------------------------------------
def legacy_cards_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 4, "panel_index": 0})
    parts.append(rect(0, 56, 1280, 52, "#0a1319d9"))
    parts.append(rect(0, 107, 1280, 1, EDGE))
    parts.append(txt(32, 88, "FILE ACTIONS & USER PRESETS", 17, TEXT, 700, spacing=1.2))
    parts.append(txt(1246, 86, "PRESET FILES \u00b7 REAL FILES ON DISK", 8.5, MUTED, 600, "end", 1.1))
    for i in range(15):
        col, row = i % 5, i // 5
        x, y = 32 + col * 243, 122 + row * 116
        parts.append(rect(x, y, 232, 104, "#0b151bf2", EDGE, 1, 0))
        parts.append(rect(x, y, 4, 104, ACCENT if i == 0 else "#1b2c36"))
        parts.append(txt(x + 14, y + 22, "%02d" % (i + 1), 8, DIM, 600, spacing=1.0))
        parts.append(rect(x + 14, y + 80, 204, 1, EDGE_SOFT))
    parts.append(rect(16, 488, 1248, 118, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(150, 512, "FILE ACTIONS", 9, MUTED, 600, spacing=1.1))
    parts.append(txt(150, 536, "SAVE / SAVE AS NEW / DELETE / RESCAN \u2014 file actions apply to the selected user preset file; factory files are never overwritten.", 8, DIM, 500))
    parts.append(txt(150, 558, "Tap a card to load that preset. Page arrows browse all factory + Content/User/Presets .aurixon files.", 8, DIM, 500))
    parts.append(txt(150, 580, "Loaded cards follow the MPC system preset list and file rescans.", 8, DIM, 500))
    parts.append(txt(988, 548, "\u2039", 22, ACCENT, 700, "middle"))
    parts.append(txt(1216, 548, "\u203a", 22, ACCENT, 700, "middle"))
    return end_svg(parts)


def legacy_cards_controls(gate=None):
    controls = [ie("skin-background", "bg-4-0.png", (0, 0, 1280, 628))]
    controls.extend(header_controls(None))
    for i in range(15):
        col, row = i % 5, i // 5
        x, y = 32 + col * 243, 122 + row * 116
        controls.append(val_label("card-label-%d" % i, "ui_card_label_%d" % (i + 1),
                                  (x + 12, y + 32, 208, 42), 13.0, "ffeef6f8", "left verticallyCentred"))
        controls.append(hit(x, y, 232, 104, ph("ui_card_pick"), i + 1, 16, None, "preset card %d" % (i + 1)))
    controls.append(hit(964, 524, 48, 48, ph("ui_card_prev"), 1, 2, None, "previous preset page"))
    controls.append(hit(1192, 524, 48, 48, ph("ui_card_next"), 1, 2, None, "next preset page"))
    controls.append(val_label("card-page-display", "ui_card_page", (1014, 524, 184, 48), 10.5, "ff9bb0ba", "horizontallyCentred verticallyCentred"))
    controls.append(G["slot_entry"]("ui_preset_action", "File Action", 28, 496, 100, 94, family="d_ctl_menu"))
    return controls


# ---------------------------------------------------------------------------
# AFTERTOUCH configuration (3 routes; replaces MPE page)
# ---------------------------------------------------------------------------
def aftertouch_bg():
    parts = start_svg()
    header_svg(parts, {"fn": 4, "panel_index": 0})
    parts.append(rect(0, 56, 1280, 52, "#0a1319d9"))
    parts.append(rect(0, 107, 1280, 1, EDGE))
    parts.append(txt(32, 88, "AFTERTOUCH", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(1246, 86, "CHANNEL PRESSURE + POLY AFTERTOUCH", 8.5, MUTED, 600, "end", 1.0))
    parts.append(rect(16, 120, 1248, 492, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(40, 154, "AFTERTOUCH ENABLED", 11, TEXT, 700, spacing=1.1))
    parts.append(txt(350, 154, "When enabled, incoming aftertouch is converted to the routes below.", 8.5, MUTED, 500))
    for i in range(3):
        y = 196 + i * 110
        parts.append(rect(32, y, 1216, 98, PANEL, EDGE, 1, 0))
        parts.append(txt(1140, y + 22, "ROUTE %d" % (i + 1), 9.5, ACCENT, 700, "end", 1.1))
        parts.append(txt(560, y + 22, "AMOUNT", 8, MUTED, 600, spacing=0.9))
    parts.append(txt(40, 556, "Aftertouch 0..127 is scaled 0..1. The base value is snapshotted when aftertouch starts and restored on release or when", 8.5, MUTED, 500))
    parts.append(txt(40, 574, "the route/destination changes. Destinations: Filter 1 Cutoff / Resonance / Drive, Osc 1 Level / Wave Frame / Tune.", 8.5, MUTED, 500))
    parts.append(txt(40, 592, "TIP: amounts are bipolar (-100%..+100%). 0% leaves the destination unchanged; a route with destination Off is inactive.", 8.5, DIM, 500))
    return end_svg(parts)


def aftertouch_controls(gate=None):
    controls = [ie("skin-background", "bg-4-0.png", (0, 0, 1280, 628))]
    controls.extend(header_controls(None))
    controls.append(switch_entry("ui_at_on", 232, 138, 70, 28))
    for i in range(3):
        y = 196 + i * 110
        controls.append(G["slot_entry"]("ui_at_%d_dest" % (i + 1), "Destination", 48, y + 6, 200, 94, family="d_ctl_menu"))
        controls.append(slider_h("at-amt-%d" % (i + 1), "ui_at_%d_amount" % (i + 1), (560, y + 36, 300, 48), bipolar=True))
        controls.append(val_label("at-amt-val-%d" % (i + 1), "ui_at_%d_amount" % (i + 1), (880, y + 44, 110, 32), 17.0, "ffeef6f8", "left verticallyCentred"))
    return controls


# ---------------------------------------------------------------------------
# ABOUT (version, license and credits; English only)
# ---------------------------------------------------------------------------
def _plugin_manifest():
    try:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugin.json")
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return {}


def about_bg():
    manifest = _plugin_manifest()
    version = str(manifest.get("version", "") or "")
    license_id = str(manifest.get("license", "") or "GPL-3.0-only")
    parts = start_svg()
    header_svg(parts, {"fn": 5, "panel_index": 0})
    parts.append(rect(0, 56, 1280, 52, "#0a1319d9"))
    parts.append(rect(0, 107, 1280, 1, EDGE))
    parts.append(txt(32, 88, "ABOUT", 17, TEXT, 700, spacing=1.4))
    parts.append(txt(1246, 86, "VERSION \u00b7 LICENSE \u00b7 CREDITS", 8.5, MUTED, 600, "end", 1.0))

    # Identity, version and credits.
    parts.append(rect(16, 120, 606, 492, PANEL_DARK, EDGE, 1, 0))
    parts.append('<image href="aurixon-wordmark.png" x="48" y="138" width="250" height="72" preserveAspectRatio="xMidYMid meet"/>')
    parts.append(txt(48, 224, "OPEN-SOURCE WAVETABLE SYNTHESIZER FOR MPC", 10.5, MUTED, 600, spacing=1.0))
    parts.append(rect(48, 242, 542, 1, EDGE_SOFT))
    parts.append(txt(48, 270, "VERSION", 9, MUTED, 600, spacing=1.2))
    parts.append(txt(48, 312, version, 34, ACCENT, 700, spacing=1.6))
    parts.append(rect(48, 340, 542, 1, EDGE_SOFT))
    parts.append(txt(48, 366, "AUTHOR", 9, MUTED, 600, spacing=1.2))
    parts.append(txt(48, 402, "HIGH28", 24, TEXT, 700, spacing=1.2))
    parts.append(txt(48, 446, "MPC PORT", 9, MUTED, 600, spacing=1.2))
    parts.append(txt(48, 482, "39milli", 24, TEXT, 700, spacing=1.2))
    parts.append(rect(48, 508, 542, 1, EDGE_SOFT))
    parts.append(txt(48, 536, "AURIXON is an open-source wavetable synthesizer.", 8.8, MUTED, 500))
    parts.append(txt(48, 556, "Original project: github.com/high28hutaba/AURIXON", 8.8, DIM, 500))
    parts.append(txt(48, 576, "MPC port: github.com/iXeor/AURIXON-MPC", 8.8, DIM, 500))
    parts.append(txt(48, 598, "Built for Akai MPC  \u00b7  VST2 instrument", 8.0, DIM, 500, spacing=0.6))

    # License information.
    parts.append(rect(636, 120, 628, 492, PANEL_DARK, EDGE, 1, 0))
    parts.append(txt(668, 158, "OPEN-SOURCE LICENSE", 9.5, MUTED, 700, spacing=1.2))
    parts.append(txt(668, 202, license_id, 28, ACCENT, 700, spacing=1.4))
    parts.append(txt(668, 234, "GNU General Public License, version 3 or later", 12, TEXT, 700, spacing=0.6))
    parts.append(rect(668, 252, 564, 1, EDGE_SOFT))
    parts.append(txt(668, 280, "This program is free software: you can redistribute it and/or modify it", 8.8, MUTED, 500))
    parts.append(txt(668, 299, "under the terms of the GNU General Public License as published by the", 8.8, MUTED, 500))
    parts.append(txt(668, 318, "Free Software Foundation, either version 3 of the License, or (at your", 8.8, MUTED, 500))
    parts.append(txt(668, 337, "option) any later version.", 8.8, MUTED, 500))
    parts.append(txt(668, 360, "This program is distributed in the hope that it will be useful, but", 8.8, MUTED, 500))
    parts.append(txt(668, 379, "WITHOUT ANY WARRANTY; without even the implied warranty of", 8.8, MUTED, 500))
    parts.append(txt(668, 398, "MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the", 8.8, MUTED, 500))
    parts.append(txt(668, 417, "GNU General Public License for more details.", 8.8, MUTED, 500))
    parts.append(rect(668, 442, 564, 1, EDGE_SOFT))
    parts.append(txt(668, 470, "The AURIXON engine is derived from the open-source Vital synthesizer", 8.8, MUTED, 500))
    parts.append(txt(668, 490, "by Matt Tytel, licensed under the GNU General Public License.", 8.8, MUTED, 500))
    parts.append(txt(668, 518, "SOURCE CODE", 9, MUTED, 600, spacing=1.2))
    parts.append(txt(668, 542, "github.com/high28hutaba/AURIXON", 11.0, TEXT, 700, spacing=0.8))
    parts.append(txt(668, 568, "Full license text: the LICENSE file in the source repository.", 8.0, DIM, 500))
    parts.append(txt(668, 588, "The software is provided without warranty; see the license for details.", 8.0, DIM, 500))
    return end_svg(parts)


def about_controls(gate=None):
    controls = [ie("skin-background", "bg-5-0.png", (0, 0, 1280, 628))]
    controls.extend(header_controls(None))
    return controls
