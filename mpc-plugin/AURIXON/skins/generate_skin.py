#!/usr/bin/env python3
"""Generate the hand-drawn AURIXON MPC screen layout and its vector artwork."""

import argparse
import html
import json
import math
import os
import shutil
import subprocess


ROOT = os.path.dirname(os.path.abspath(__file__))
ACCENT = "#44e6d2"
PURPLE = "#a36be8"
MUTED = "#898b98"
TEXT = "#f3f2f7"
PANEL = "#20212a"
PANEL_DARK = "#191a22"
EDGE = "#343643"
FONT = "Roboto, Arial, sans-serif"

PARAMS = {
    "volume": 0,
    "macros": list(range(1048, 1056)),
    "osc1_switch": 1390, "osc1_level": 1386, "osc1_pan": 1391,
    "osc1_tune": 1404, "osc1_frame": 1409,
    "osc2_switch": 1422, "osc2_level": 1418, "osc2_pan": 1423,
    "osc2_tune": 1436, "osc2_frame": 1441,
    "env1": [528, 530, 536, 534], "env1_delay": 532, "env1_hold": 533,
    "env2": [537, 539, 545, 543], "env2_delay": 541, "env2_hold": 542,
    "env3": [546, 548, 554, 552], "env3_delay": 550, "env3_hold": 551,
    "lfo_groups": [
        [953, 960, 962, 952], [965, 972, 974, 964],
        [977, 984, 986, 976], [989, 996, 998, 988],
    ],
    "random_groups": [[1626, 1631, 1633, 1630], [1634, 1639, 1641, 1638]],
    "chorus_mix": 124, "chorus_switch": 128,
    "delay_mix": 380, "delay_switch": 385,
    "distortion_drive": 445, "distortion_switch": 451,
    "phaser_mix": 1611, "phaser_switch": 1615,
    "reverb_decay": 1751, "reverb_mix": 1753, "reverb_switch": 1758,
    "compressor_switch": 291,
    "filter1_cutoff": 688, "filter1_drive": 689, "filter1_keytrack": 698,
    "filter1_mix": 699, "filter1_model": 700, "filter1_switch": 701,
    "filter1_res": 702, "filter1_style": 703,
    "filter2_cutoff": 706, "filter2_drive": 707, "filter2_keytrack": 716,
    "filter2_mix": 717, "filter2_model": 718, "filter2_switch": 719,
    "filter2_res": 720, "filter2_style": 721,
    "voice_amplitude": 1821, "voice_override": 1822, "voice_priority": 1823,
    "voice_slots": 1824, "voice_transpose": 1825, "voice_tune": 1826,
    "portamento": 1625, "preset": 1827,
    "mpe_lock": 1828, "mpe_on": 1829, "mpe_zone": 1830,
    "mpe_channels": 1831, "mpe_bend": 1832, "mpe_perf_lock": 1833,
    "mpe_press": 1834, "mpe_slide": 1835,
}
FACTORY_PRESETS = [
    "Init", "Faded Chord", "Faded Lead", "Soul Lead Pluck", "Soul Lead",
    "Levels Lead", "Better Off Alone", "Animal Fire Lead", "Animal Pluck",
    "Animal", "Alone Bass", "Saw", "Sine", "Square", "Triangle",
]


def text(x, y, value, size=13, color=TEXT, weight=500, anchor="start", spacing=0):
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-family="{FONT}" '
        f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
        f'letter-spacing="{spacing}">{html.escape(value)}</text>'
    )


def rect(x, y, w, h, fill=PANEL, stroke=EDGE, radius=8):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
    )


def line(x1, y1, x2, y2, color=EDGE, width=1, dash=""):
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="M{x1} {y1} L{x2} {y2}" fill="none" stroke="{color}" stroke-width="{width}"{dash_attr}/>'


def module(x, y, w, h, title, caption=""):
    parts = [rect(x, y, w, h), text(x + 13, y + 22, title.upper(), 12, TEXT, 700, spacing=1.1)]
    if caption:
        parts.append(text(x + w - 13, y + 22, caption.upper(), 9, MUTED, 500, "end", .8))
    parts.append(line(x + 12, y + 31, x + w - 12, y + 31, EDGE))
    return "".join(parts)


def wave_plot(x, y, w, h, title, color=ACCENT):
    parts = [rect(x, y, w, h, PANEL_DARK, EDGE, 5), text(x + 10, y + 17, title, 9, MUTED, 600, spacing=.7)]
    for i in range(1, 5):
        gy = y + 20 + i * (h - 28) / 5
        parts.append(line(x + 2, gy, x + w - 2, gy, "#2a2c36", 1))
    for i in range(1, 9):
        gx = x + i * w / 9
        parts.append(line(gx, y + 21, gx, y + h - 4, "#262832", 1))
    parts.append(line(x + 3, y + h / 2, x + w - 3, y + h / 2, "#454754", 1))
    return "".join(parts)


def background(page, body):
    nav = ["VOICE", "EFFECTS", "MATRIX", "ADVANCE", "LEGACY"]
    x_positions = [138, 240, 360, 468, 594]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
        f'<rect width="1280" height="628" fill="#15161c"/>',
        '<rect width="1280" height="46" fill="#1d1e26"/>',
        line(0, 45, 1280, 45, "#363844"),
        '<image href="aurixon-wordmark.png" x="14" y="7" width="104" height="32" preserveAspectRatio="xMidYMid meet"/>',
        line(126, 8, 126, 38, EDGE),
    ]
    for name, x in zip(nav, x_positions):
        color = ACCENT if name == page else MUTED
        parts.append(text(x, 28, name, 12, color, 700, spacing=1.1))
        if name == page:
            parts.append(f'<rect x="{x}" y="41" width="{len(name) * 7 + 4}" height="3" rx="1.5" fill="{ACCENT}"/>')
    parts.extend([
        text(677, 28, "INIT", 12, TEXT, 650, spacing=.8),
        text(724, 28, "FACTORY", 9, MUTED, 500, spacing=.9),
        line(780, 11, 780, 35, EDGE),
        text(1132, 14, "MASTER", 8, MUTED, 600, spacing=.8),
        line(1110, 8, 1110, 37, EDGE),
        body,
        '</svg>',
    ])
    return "".join(parts)


def voice_art():
    parts = [module(10, 55, 152, 520, "Macro Controls", "8 assignable")]
    for i in range(8):
        col, row = i % 2, i // 2
        x, y = 31 + col * 70, 105 + row * 111
        parts.append(text(x + 24, y - 5, f"MACRO {i + 1}", 9, MUTED, 650, "middle", .7))
        parts.append(f'<circle cx="{x + 24}" cy="{y + 28}" r="22" fill="#17181e" stroke="#373945" stroke-width="2"/>')
        parts.append(f'<circle cx="{x + 24}" cy="{y + 28}" r="15" fill="#242630" stroke="#4b4d59" stroke-width="1"/>')
        parts.append(line(x + 24, y + 28, x + 24, y + 15, ACCENT, 2))
    parts.append(module(173, 55, 654, 281, "Oscillator 1", "wavetable"))
    parts.append(text(190, 101, "WAVETABLE", 9, MUTED, 600, spacing=.8))
    parts.append(wave_plot(190, 108, 620, 118, "OSC 1 / FRAME VIEW"))
    parts.append(text(190, 254, "FRAME", 9, MUTED, 600, spacing=.8))
    for i, label in enumerate(["LEVEL", "PAN", "TUNE"]):
        parts.append(text(230 + i * 150, 282, label, 9, MUTED, 600, "middle", .7))
    parts.append(text(680, 282, "POWER", 9, MUTED, 600, "middle", .7))
    parts.append(module(173, 347, 654, 240, "Oscillator 2", "wavetable"))
    parts.append(wave_plot(190, 397, 620, 84, "OSC 2 / FRAME VIEW", "#9d75ed"))
    for i, label in enumerate(["FRAME", "LEVEL", "PAN", "TUNE"]):
        parts.append(text(230 + i * 145, 526, label, 9, MUTED, 600, "middle", .7))
    parts.append(text(767, 526, "POWER", 9, MUTED, 600, "middle", .7))
    parts.append(module(839, 55, 431, 234, "Envelope", ""))
    for i, label in enumerate(["ENV 1", "ENV 2", "ENV 3"]):
        parts.append(text(1074 + i * 61, 77, label, 8, MUTED, 650, "middle", .3))
    parts.append(rect(850, 91, 409, 126, PANEL_DARK, EDGE, 5))
    parts.append(text(861, 108, "ADSR", 9, MUTED, 600, spacing=.8))
    parts.append(line(861, 202, 1248, 202, "#343641"))
    parts.append(line(861, 130, 1248, 130, "#2a2c35"))
    for i, label in enumerate(["DELAY", "HOLD", "ATTACK", "DECAY", "SUSTAIN", "RELEASE"]):
        parts.append(text(877 + i * 74, 270, label, 8, MUTED, 600, "middle", .35))
    parts.append(module(839, 300, 431, 275, "Low Frequency Oscillator", ""))
    for i in range(4):
        parts.append(text(1049 + i * 52, 322, f"LFO {i + 1}", 8, MUTED, 650, "middle", .2))
    parts.append(wave_plot(850, 344, 409, 105, "MODULATION SHAPE", "#a674eb"))
    parts.append(f'<path d="M864 427 L928 367 L991 427 L1054 367 L1117 427 L1180 367 L1244 427" fill="none" stroke="#a674eb" stroke-width="2"/>')
    for i, label in enumerate(["RATE", "SYNC", "TEMPO", "FADE"]):
        parts.append(text(895 + i * 91, 548, label, 8, MUTED, 600, "middle", .4))
    return "".join(parts)


def effects_art():
    parts = []
    cards = [
        (12, 57, "CHORUS", "STEREO WIDTH", ["MIX", "RATE", "DEPTH"]),
        (430, 57, "DELAY", "TIME / FEEDBACK", ["MIX", "TIME", "FEEDBACK"]),
        (848, 57, "DISTORTION", "SATURATION", ["DRIVE", "MIX", "TONE"]),
        (12, 318, "PHASER", "PHASE MODULATION", ["MIX", "RATE", "DEPTH"]),
        (430, 318, "REVERB", "SPACE", ["MIX", "DECAY", "DAMPING"]),
        (848, 318, "COMPRESSOR", "DYNAMICS", ["THRESHOLD", "RATIO", "OUTPUT"]),
    ]
    for x, y, title, sub, labels in cards:
        parts.append(module(x, y, 405, 246, title, sub))
        for i, label in enumerate(labels):
            parts.append(text(x + 80 + i * 122, y + 75, label, 9, MUTED, 600, "middle", .5))
        parts.append(f'<circle cx="{x + 25}" cy="{y + 58}" r="13" fill="#22242c" stroke="#4c4e59"/>')
    parts.append(text(1064, 67, "ON", 8, ACCENT, 700, anchor="middle", spacing=.8))
    return "".join(parts)


def matrix_art():
    parts = [
        module(12, 57, 616, 242, "Low Frequency Oscillator", ""),
        module(647, 57, 621, 242, "Random LFO", ""),
        module(12, 316, 616, 252, "Modulation Routing", "engine matrix"),
        module(647, 316, 621, 252, "Macro Sources", "performance"),
    ]
    for i in range(4):
        parts.append(text(344 + i * 54, 79, f"LFO {i + 1}", 8, MUTED, 650, "middle", .2))
    for i in range(2):
        parts.append(text(1156 + i * 58, 79, f"RAND {i + 1}", 8, MUTED, 650, "middle", .2))
    parts.append(wave_plot(24, 101, 592, 106, "SELECTED LFO"))
    parts.append(wave_plot(659, 101, 597, 106, "SELECTED RANDOM"))
    parts.append(f'<path d="M35 184 Q120 97 215 184 T397 184 T601 184" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
    parts.append(f'<path d="M671 180 Q739 121 807 173 T943 152 T1079 178 T1245 153" fill="none" stroke="#e89c53" stroke-width="2"/>')
    for i, label in enumerate(["LFO 1", "ENV", "RAND", "MACRO"]):
        y = 380 + i * 42
        parts.append(text(40, y, label, 10, ACCENT if i == 0 else MUTED, 650, spacing=.7))
        parts.append(line(125, y - 4, 572, y - 4, "#343642", 3))
        parts.append(f'<circle cx="{225 + i * 82}" cy="{y - 4}" r="5" fill="{ACCENT if i == 0 else "#747684"}"/>')
    for i in range(8):
        x = 672 + (i % 4) * 142
        y = 383 + (i // 4) * 76
        parts.append(rect(x, y, 126, 55, "#1a1b23", "#363844", 6))
        parts.append(text(x + 12, y + 20, f"MACRO {i + 1}", 9, MUTED, 650, spacing=.6))
        parts.append(line(x + 12, y + 37, x + 112, y + 37, "#343642", 3))
    for i, (source, target) in enumerate([
        ("ENV", "AMPLITUDE"), ("LFO", "FILTER"), ("RAND", "WAVETABLE"), ("MACRO", "EFFECTS"),
    ]):
        y = 382 + i * 43
        parts.append(rect(28, y - 16, 568, 34, "#191a22", "#30323d", 5))
        parts.append(text(44, y + 6, source, 10, ACCENT, 650, spacing=.7))
        parts.append(line(125, y + 1, 393, y + 1, "#454754", 2))
        parts.append(text(408, y + 6, ">", 14, MUTED, 500))
        parts.append(text(438, y + 6, target, 10, TEXT, 600, spacing=.5))
    return "".join(parts)


def advance_art():
    parts = [
        module(12, 57, 618, 244, "Filter 1", "multimode"),
        module(648, 57, 620, 244, "Filter 2", "multimode"),
        module(12, 318, 404, 250, "Pitch & Glide", "voice"),
        module(433, 318, 404, 250, "Voice Allocation", "polyphony"),
        module(854, 318, 414, 250, "Voice Level", "output"),
    ]
    for x in (24, 660):
        parts.append(wave_plot(x, 104, 593, 93, "FILTER RESPONSE"))
    parts.append(f'<path d="M35 183 C130 182 173 180 224 145 S287 108 339 105 S417 182 471 183 S535 181 605 183" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
    parts.append(f'<path d="M671 183 C760 182 800 164 837 141 S906 119 955 125 S1024 151 1065 159 S1144 180 1248 183" fill="none" stroke="#a674eb" stroke-width="2"/>')
    return "".join(parts)


def legacy_art():
    parts = [module(12, 57, 1256, 511, "Factory Library", "15 original presets")]
    categories = ["INIT", "LEADS", "PLUCKS", "BASSES", "CLASSIC"]
    for i, category in enumerate(categories):
        x = 35 + i * 245
        parts.append(rect(x, 102, 222, 34, "#252630", "#3b3d49", 14))
        parts.append(text(x + 111, 124, category, 10, ACCENT if i == 0 else MUTED, 650, "middle", 1))
    presets = [
        "Init", "Faded Chord", "Faded Lead", "Soul Lead Pluck", "Soul Lead",
        "Levels Lead", "Better Off Alone", "Animal Fire Lead", "Animal Pluck",
        "Animal", "Alone Bass", "Saw", "Sine", "Square", "Triangle",
    ]
    for i, preset in enumerate(presets):
        col, row = i % 5, i // 5
        x, y = 35 + col * 244, 159 + row * 112
        parts.append(rect(x, y, 222, 82, "#191a22", "#30323d", 7))
        parts.append(text(x + 15, y + 29, f"{i + 1:02d}", 10, ACCENT, 650))
        parts.append(text(x + 15, y + 54, preset.upper(), 12, TEXT, 650, spacing=.4))
    return "".join(parts)


def mpe_art():
    parts = [
        module(12, 57, 1256, 511, "MPE Performance", "multidimensional expression"),
        rect(34, 111, 360, 405, "#191a22", "#30323d", 8),
        text(58, 147, "MPE ZONE", 10, MUTED, 650, spacing=.9),
        text(58, 196, "Lower / Upper", 18, TEXT, 650),
        text(58, 244, "CHANNELS", 10, MUTED, 650, spacing=.9),
        text(58, 291, "BEND RANGE", 10, MUTED, 650, spacing=.9),
        text(58, 354, "GLOBAL EXPRESSION", 10, MUTED, 650, spacing=.9),
        text(58, 394, "Pressure", 12, TEXT, 500),
        text(58, 425, "Slide", 12, TEXT, 500),
        text(58, 456, "Parameter lock", 12, TEXT, 500),
        text(58, 487, "Performance lock", 12, TEXT, 500),
        rect(430, 111, 812, 405, "#191a22", "#30323d", 8),
        text(456, 147, "MPE NOTE EXPRESSION", 10, MUTED, 650, spacing=.9),
    ]
    for i in range(12):
        x = 456 + i * 62
        parts.append(rect(x, 190, 46, 234 - (i % 5) * 24, "#252631", "#353743", 3))
        parts.append(rect(x + 5, 414 - (i % 5) * 24, 36, 10, ACCENT if i in (3, 7, 10) else "#555866", "none", 2))
    return "".join(parts)


def wave_svg(frame_count=32, width=620, height=126, color=ACCENT, variant=0):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height * frame_count}" viewBox="0 0 {width} {height * frame_count}">']
    for frame in range(frame_count):
        morph = frame / (frame_count - 1)
        points = []
        samples = 180
        for i in range(samples + 1):
            phase = i / samples * math.tau
            a = math.sin(phase)
            triangle = 2 / math.pi * math.asin(math.sin(phase))
            saw = 2 * (phase / math.tau) - 1
            pulse = 1.0 if (phase / math.tau) % 1 < 0.35 + .3 * morph else -1.0
            if morph < .25:
                ratio = morph / .25
                v = a * (1 - ratio) + triangle * ratio
            elif morph < .5:
                ratio = (morph - .25) / .25
                v = triangle * (1 - ratio) + saw * ratio
            elif morph < .75:
                ratio = (morph - .5) / .25
                v = saw * (1 - ratio) + pulse * ratio
            else:
                ratio = (morph - .75) / .25
                v = pulse * (1 - ratio) + math.sin(phase * (3 + variant)) * ratio
            px = 10 + i / samples * (width - 20)
            py = frame * height + height / 2 - v * (height * .29)
            points.append(f"{px:.1f},{py:.1f}")
        y = frame * height
        parts.append(f'<rect x="0" y="{y}" width="{width}" height="{height}" fill="#191a22"/>')
        for i in range(1, 5):
            gy = y + i * height / 5
            parts.append(f'<path d="M0 {gy:.1f} H{width}" stroke="#2b2d37" stroke-width="1"/>')
        for i in range(1, 9):
            gx = i * width / 9
            parts.append(f'<path d="M{gx:.1f} {y} V{y + height}" stroke="#262832" stroke-width="1"/>')
        parts.append(f'<path d="M0 {y + height / 2:.1f} H{width}" stroke="#4a4c58" stroke-width="1"/>')
        points_str = " ".join(points)
        parts.append(f'<polyline points="{points_str}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/>')
    parts.append("</svg>")
    return "".join(parts)


def knob_svg(frame_count=64, size=56):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size * frame_count}" viewBox="0 0 {size} {size * frame_count}">']
    cx = cy = size / 2
    radius = 22
    for frame in range(frame_count):
        yoff = frame * size
        angle = math.radians(-135 + frame / (frame_count - 1) * 270)
        pointer_x = cx + math.cos(angle) * 14
        pointer_y = cy + math.sin(angle) * 14 + yoff
        parts.extend([
            f'<circle cx="{cx}" cy="{cy + yoff}" r="{radius + 2}" fill="#12131a" stroke="#373945" stroke-width="1"/>',
            f'<circle cx="{cx}" cy="{cy + yoff}" r="{radius - 2}" fill="#292b35" stroke="#4c4e5a" stroke-width="1"/>',
            f'<path d="M{cx} {cy - 22 + yoff} A22 22 0 0 1 {cx + 15} {cy + 16 + yoff}" fill="none" stroke="{ACCENT}" stroke-width="2" opacity=".8"/>',
            f'<circle cx="{pointer_x:.1f}" cy="{pointer_y:.1f}" r="2.4" fill="#f3f2f7"/>',
        ])
    parts.append("</svg>")
    return "".join(parts)


def switch_svg(on):
    color = ACCENT if on else "#737581"
    x = 43 if on else 13
    label = "ON" if on else "OFF"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="68" height="32" viewBox="0 0 68 32">'
        '<rect x="1" y="1" width="66" height="30" rx="15" fill="#17181f" stroke="#3b3d48" stroke-width="2"/>'
        f'<circle cx="{x}" cy="16" r="10" fill="{color}"/>'
        f'<text x="{55 if on else 37}" y="20" fill="#f3f2f7" font-family="{FONT}" font-size="8" font-weight="700" text-anchor="middle">{label}</text>'
        '</svg>'
    )


def track_svg(frame_count=32, width=320, height=48):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height * frame_count}" viewBox="0 0 {width} {height * frame_count}">']
    for frame in range(frame_count):
        y = frame * height
        fill_width = (width - 24) * frame / (frame_count - 1)
        thumb_x = 12 + fill_width
        parts.extend([
            f'<path d="M12 {y + height / 2} H{width - 12}" stroke="#3c3e49" stroke-width="4" stroke-linecap="round"/>',
            f'<path d="M12 {y + height / 2} H{12 + fill_width:.2f}" stroke="{ACCENT}" stroke-width="4" stroke-linecap="round"/>',
            f'<rect x="{thumb_x - 4:.2f}" y="{y + 9}" width="8" height="{height - 18}" rx="4" fill="#e9f4f3" stroke="{ACCENT}" stroke-width="1"/>',
        ])
    parts.append("</svg>")
    return "".join(parts)


def preset_svg(on):
    border = ACCENT if on else "#444652"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="222" height="82" viewBox="0 0 222 82">'
        f'<rect x="1" y="1" width="220" height="80" rx="7" fill="none" stroke="{border}" stroke-width="3"/>'
        '</svg>'
    )


def tab_svg(active):
    color = ACCENT if active else "#494b56"
    opacity = "1" if active else ".35"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="32" viewBox="0 0 48 32">'
        f'<rect x="2" y="27" width="44" height="3" rx="1.5" fill="{color}" opacity="{opacity}"/>'
        '</svg>'
    )


def write_svg(name, content):
    with open(os.path.join(ROOT, name), "w", encoding="utf-8") as file:
        file.write(content)


def image_entry(name, filename, bounds, handle=None, frames=None):
    if frames:
        data = {"version": 2, "imageType": "FilmStrip", "colour": "0", "image": filename,
                "numFrames": frames, "handleName": f"Parameter {handle}"}
    else:
        data = {"version": 2, "imageType": "Regular", "colour": "0", "image": filename}
    return entry(name, "Image", data, bounds, focus="No", invalid="Show")


def entry(name, kind, data, bounds, focus="Yes", invalid="Hide"):
    return {
        "version": 2,
        "componentData": {"version": 1, "name": name, "type": kind, "data": data},
        "handle remapping": {"version": 1, "map": []},
        "bounds": {"version": 1, "acceptsHWFocus": focus,
                   "showWhenDataModelInvalid": invalid, "whenVisible": "Always",
                   "boundsType": "Absolute", "bounds": " ".join(str(v) for v in bounds)},
    }


def knob(name, index, x, y, size=56, frames=64):
    handle = f"Parameter {index}"
    return [
        entry(name, "Knob", {"version": 3, "knobType": "FilmStrip", "filmStrip": "aurixon-knob.png",
                             "numFrames": frames, "invert": False, "dragOrientation": "Vertical",
                             "handleName": handle}, (x, y, size, size)),
    ]


def slider(name, index, x, y, w, h, direction="Horizontal", bipolar=False):
    bounds = (x, y, w, h)
    return [
        image_entry(name + "-art", "aurixon-track.png", bounds, index, 32),
        entry(name, "Slider", {"version": 2, "sliderType": "ColourBar", "direction": direction,
                               "backgroundColour": "0", "outlineColour": "0",
                               "valueColour": "0", "isBipolar": bipolar,
                               "handleName": f"Parameter {index}"}, bounds),
    ]


def switch(name, index, x, y):
    return entry(name, "Button", {"version": 2, "onImage": "switch-on.png", "offImage": "switch-off.png",
                                  "buttonId": 1, "numButtonsInGroup": 1,
                                  "handleName": f"Parameter {index}", "gestureBehaviour": "Instant"},
                 (x, y, 68, 48))


def value_label(name, index, x, y, w=88, h=24, size=22):
    return entry(name, "Label", {
        "version": 1,
        "textStyle": {"version": 1, "font": {"version": 1, "name": "Roboto", "style": "Regular", "height": float(size)},
                      "colour": "ffe5e5eb", "justification": "horizontallyCentred verticallyCentred",
                      "case": "Original"},
        "type": "Value", "handleName": f"Parameter {index}",
    }, (x, y, w, h), focus="No")


def add_knob(components, name, index, x, y, size=56):
    components.extend(knob(name, index, x, y, size))


def gated(items, local_name, selected, count):
    handle = f"IndexedEnabling/{selected}/{count}/Local/{count}/{local_name}"
    for item in items:
        bounds = item["bounds"]
        bounds["version"] = 2
        bounds["additionalInvalidatingHandles"] = [handle]
    return items


def local_tabs(name, local_name, count, xs, y):
    components = []
    for i, x in enumerate(xs):
        components.append(entry(f"{name}-{i + 1}-tab", "Button", {
            "version": 2, "onImage": "tab-on.png", "offImage": "tab-off.png",
            "buttonId": i, "numButtonsInGroup": count, "handleName": f"Local/{count}/{local_name}",
            "gestureBehaviour": "Instant",
        }, (x, y, 48, 48), invalid="Show"))
    return components


def envelope_data(handles, name):
    return {
        "version": 1, "envelopeType": "ADSR", "envelopeStyle": "WithoutHeader", "envelopeName": name,
        "backgroundColour": "ff191a22", "scaleColour": "ff353743", "lineColour": "ff44e6d2",
        "fillColour": "3544e6d2", "highlightColour": "ffffffff", "lineWidth": 2,
        "handleWidth": 14, "handleHeight": 10, "handleShape": "Circle", "handleLineWidth": 2,
        "handleLineColour": "ff44e6d2", "handleFillColour": "ff20212a",
        "handleTextColour": "ffffffff", "handleLineWidthOnPressed": 2,
        "handleLineColourOnPressed": "ffffffff", "handleFillColourOnPressed": "ff44e6d2",
        "handleTextColourOnPressed": "ffffffff", "handleArrowLineColourOnPressed": "ffffffff",
        "handleArrowFillColourOnPressed": "ff44e6d2", "attackHandle": f"Parameter {handles[0]}",
        "decayHandle": f"Parameter {handles[1]}", "sustainHandle": f"Parameter {handles[2]}",
        "releaseHandle": f"Parameter {handles[3]}", "attackShapeHandle": "Invalid",
        "decayShapeHandle": "Invalid", "releaseShapeHandle": "Invalid", "forceHideShapeHandles": True,
        "forceCurveShape": 0.5, "curveType": "Quadratic",
    }


def root_component(filename, components):
    return {
        "version": 2, "actions": [],
        "backgroundData": {"version": 1,
                            "focussed": {"version": 1, "colour": "0", "image": ""},
                            "unfocussed": {"version": 1, "colour": "0", "image": ""}},
        "ignoreMousePresses": False, "disableCoarseDataWheel": False,
        "componentsData": [image_entry("skin-background", filename, (0, 0, 1280, 628))] + components,
    }


def make_voice():
    c = [image_entry("osc1-waveform", "wave-osc1.png", (190, 108, 620, 126), PARAMS["osc1_frame"], 32),
         image_entry("osc2-waveform", "wave-osc2.png", (190, 397, 620, 84), PARAMS["osc2_frame"], 32)]
    c.extend(knob("master-volume-ratio", 0, 1227, 0, 48))
    c.append(value_label("master-volume-value", 0, 1132, 17, 88, 24, 22))
    for i, index in enumerate(PARAMS["macros"]):
        col, row = i % 2, i // 2
        add_knob(c, f"macro-{i + 1}", index, 7 + col * 70, 111 + row * 111, 48)
    c.extend(slider("osc1-frame", PARAMS["osc1_frame"], 190, 238, 620, 48))
    c.append(switch("osc1-power", PARAMS["osc1_switch"], 646, 288))
    for name, index, x in [("osc1-level", PARAMS["osc1_level"], 204),
                           ("osc1-pan", PARAMS["osc1_pan"], 351),
                           ("osc1-tune", PARAMS["osc1_tune"], 501)]:
        add_knob(c, name, index, x, 286, 52)
    c.append(switch("osc2-power", PARAMS["osc2_switch"], 733, 536))
    c.extend(slider("osc2-frame", PARAMS["osc2_frame"], 190, 488, 620, 48))
    for name, index, x in [("osc2-level", PARAMS["osc2_level"], 194),
                           ("osc2-pan", PARAMS["osc2_pan"], 339),
                           ("osc2-tune", PARAMS["osc2_tune"], 482)]:
        add_knob(c, name, index, x, 526, 48)
    env_positions = [848, 922, 996, 1070, 1144, 1218]
    env_sets = [
        (PARAMS["env1"], PARAMS["env1_delay"], PARAMS["env1_hold"]),
        (PARAMS["env2"], PARAMS["env2_delay"], PARAMS["env2_hold"]),
        (PARAMS["env3"], PARAMS["env3_delay"], PARAMS["env3_hold"]),
    ]
    for i, (stages, delay, hold) in enumerate(env_sets):
        group = [entry(f"env{i + 1}-graph", "Envelope",
                       envelope_data(stages, f"AMP ENV {i + 1}"), (850, 92, 409, 126))]
        for name, index, x in [
            (f"env{i + 1}-delay", delay, env_positions[0]),
            (f"env{i + 1}-hold", hold, env_positions[1]),
            (f"env{i + 1}-attack", stages[0], env_positions[2]),
            (f"env{i + 1}-decay", stages[1], env_positions[3]),
            (f"env{i + 1}-sustain", stages[2], env_positions[4]),
            (f"env{i + 1}-release", stages[3], env_positions[5]),
        ]:
            add_knob(group, name, index, x, 222, 48)
        c.extend(gated(group, "voiceEnvelope", i, 3))
    c.extend(local_tabs("voice-env", "voiceEnvelope", 3, [1050, 1110, 1170], 47))

    lfo_positions = [864, 956, 1048, 1140]
    for i, parameters in enumerate(PARAMS["lfo_groups"]):
        group = []
        for label, index, x in zip(("rate", "sync", "tempo", "fade"), parameters, lfo_positions):
            add_knob(group, f"lfo{i + 1}-{label}", index, x, 499, 52)
        c.extend(gated(group, "voiceLfo", i, 4))
    c.extend(local_tabs("voice-lfo", "voiceLfo", 4, [1043, 1095, 1147, 1199], 292))
    return c


def make_effects():
    c = []
    effect_params = [
        ("chorus", PARAMS["chorus_switch"], [("mix", PARAMS["chorus_mix"])]),
        ("delay", PARAMS["delay_switch"], [("mix", PARAMS["delay_mix"])]),
        ("distortion", PARAMS["distortion_switch"], [("drive", PARAMS["distortion_drive"])]),
        ("phaser", PARAMS["phaser_switch"], [("mix", PARAMS["phaser_mix"])]),
        ("reverb", PARAMS["reverb_switch"], [("mix", PARAMS["reverb_mix"]), ("decay", PARAMS["reverb_decay"])]),
        ("compressor", PARAMS["compressor_switch"], []),
    ]
    positions = [(12, 57), (430, 57), (848, 57), (12, 318), (430, 318), (848, 318)]
    for (name, sw, knobs), (x, y) in zip(effect_params, positions):
        c.append(switch(f"{name}-switch", sw, x + 20, y + 43))
        for i, (label, index) in enumerate(knobs):
            px = x + 93 + i * 122
            add_knob(c, f"{name}-{label}", index, px, y + 101, 56)
    return c


def make_matrix():
    c = []
    for i, parameters in enumerate(PARAMS["lfo_groups"]):
        group = []
        for label, index, x in zip(("rate", "sync", "tempo", "fade"), parameters, [55, 169, 283, 397]):
            add_knob(group, f"matrix-lfo{i + 1}-{label}", index, x, 217, 56)
        c.extend(gated(group, "matrixLfo", i, 4))
    c.extend(local_tabs("matrix-lfo", "matrixLfo", 4, [344, 398, 452, 506], 49))
    random_positions = [704, 826, 948, 1070]
    for i, parameters in enumerate(PARAMS["random_groups"]):
        group = []
        for label, index, x in zip(("rate", "sync", "tempo", "style"), parameters, random_positions):
            add_knob(group, f"random{i + 1}-{label}", index, x, 217, 56)
        c.extend(gated(group, "randomLfo", i, 2))
    c.extend(local_tabs("random-lfo", "randomLfo", 2, [1150, 1207], 49))
    for i, index in enumerate(PARAMS["macros"]):
        x = 672 + (i % 4) * 142
        y = 382 + (i // 4) * 76
        c.extend(slider(f"matrix-macro-{i + 1}", index, x + 12, y + 4, 102, 48))
    return c


def make_advance():
    c = [switch("filter1-power", PARAMS["filter1_switch"], 24, 101),
         switch("filter2-power", PARAMS["filter2_switch"], 660, 101)]
    for name, index, x in [("filter1-cutoff", PARAMS["filter1_cutoff"], 65),
                           ("filter1-resonance", PARAMS["filter1_res"], 167),
                           ("filter1-drive", PARAMS["filter1_drive"], 269),
                           ("filter1-model", PARAMS["filter1_model"], 371),
                           ("filter1-style", PARAMS["filter1_style"], 473),
                           ("filter1-keytrack", PARAMS["filter1_keytrack"], 575),
                           ("filter2-cutoff", PARAMS["filter2_cutoff"], 701),
                           ("filter2-resonance", PARAMS["filter2_res"], 803),
                           ("filter2-drive", PARAMS["filter2_drive"], 905),
                           ("filter2-keytrack", PARAMS["filter2_keytrack"], 1007),
                           ("filter2-model", PARAMS["filter2_model"], 1109),
                           ("filter2-style", PARAMS["filter2_style"], 1211)]:
        add_knob(c, name, index, x, 207, 48)
    for name, index, x in [("voice-transpose", PARAMS["voice_transpose"], 40),
                           ("voice-tune", PARAMS["voice_tune"], 144),
                           ("portamento", PARAMS["portamento"], 248)]:
        add_knob(c, name, index, x, 391, 56)
    c.append(switch("voice-override", PARAMS["voice_override"], 456, 389))
    for name, index, x in [("voice-priority", PARAMS["voice_priority"], 537),
                           ("voice-slots", PARAMS["voice_slots"], 641)]:
        add_knob(c, name, index, x, 391, 56)
    c.extend(slider("voice-amplitude-level", PARAMS["voice_amplitude"], 875, 486, 340, 48))
    c.extend(slider("filter1-mix", PARAMS["filter1_mix"], 56, 253, 520, 48))
    c.extend(slider("filter2-mix", PARAMS["filter2_mix"], 692, 253, 520, 48))
    return c


def make_legacy():
    c = []
    for i, _preset in enumerate(FACTORY_PRESETS):
        col, row = i % 5, i // 5
        x, y = 35 + col * 244, 159 + row * 112
        bounds = (x, y, 222, 82)
        c.append(entry(f"preset-state-{i}", "Button", {
            "version": 2, "onImage": "preset-on.png", "offImage": "preset-off.png",
            "buttonId": i, "numButtonsInGroup": 15, "handleName": f"Parameter {PARAMS['preset']}",
            "gestureBehaviour": "Instant",
        }, bounds))
    return c


def make_mpe():
    c = [
        entry("mpe-zone", "Knob", {"version": 3, "knobType": "FilmStrip", "filmStrip": "aurixon-knob.png",
                                  "numFrames": 64, "invert": False, "dragOrientation": "Vertical",
                                  "handleName": f"Parameter {PARAMS['mpe_zone']}"}, (52, 164, 60, 60)),
        entry("mpe-on", "Button", {"version": 2, "onImage": "switch-on.png", "offImage": "switch-off.png",
                                  "buttonId": 1, "numButtonsInGroup": 1,
                                  "handleName": f"Parameter {PARAMS['mpe_on']}",
                                  "gestureBehaviour": "Instant"}, (58, 523, 68, 48)),
    ]
    for name, index, x, y in [
        ("mpe-channels", PARAMS["mpe_channels"], 56, 239),
        ("mpe-bend", PARAMS["mpe_bend"], 56, 291),
    ]:
        add_knob(c, name, index, x, y, 52)
    for name, index, x, y in [
        ("mpe-press", PARAMS["mpe_press"], 458, 196),
        ("mpe-slide", PARAMS["mpe_slide"], 458, 258),
        ("mpe-parameter-lock", PARAMS["mpe_lock"], 458, 320),
        ("mpe-performance-lock", PARAMS["mpe_perf_lock"], 458, 382),
    ]:
        c.append(switch(name, index, x, y))
    return c


def qlink_map(indexes):
    values = list(indexes[:16])
    values += [-1] * (16 - len(values))
    return {f"Q-Link {i + 1}": value for i, value in enumerate(values)}


def build():
    pages = [
        ("VOICE", "aurixon-voice.png", make_voice()),
        ("EFFECTS", "aurixon-effects.png", make_effects()),
        ("MATRIX", "aurixon-matrix.png", make_matrix()),
        ("ADVANCE", "aurixon-advance.png", make_advance()),
        ("LEGACY", "aurixon-legacy.png", make_legacy()),
        ("MPE", "aurixon-mpe.png", make_mpe()),
    ]
    tabs = []
    for i, (name, image, controls) in enumerate(pages):
        tabs.append({
            "version": 1, "tabName": name, "fnKeyIndex": i, "fnKeySubIndex": 0,
            "qlinkBoundsData": [], "componentDefinition": root_component(image, controls),
        })
    tui = {"pageData": {
        "version": 1,
        "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": []},
        "replacementStrings": [
            {"key": f"Parameter {PARAMS['preset']}", "value": FACTORY_PRESETS},
        ],
        "info": {"version": 1, "type": "CompleteDescription"},
        "tabs": tabs,
    }}
    tabs_params = [
        [*PARAMS["macros"], 0, 1409, 1386, 1441, 1418, 528, 953],
        [128, 124, 385, 380, 451, 445, 1615, 1611, 1758, 1753, 1751, 291],
        [*PARAMS["lfo_groups"][0], *PARAMS["random_groups"][0], *PARAMS["macros"]],
        [701, 688, 702, 689, 700, 703, 698, 699, 719, 706, 720, 707, 1825],
        [1827],
        [1829, 1830, 1831, 1832, 1834, 1835, 1828, 1833],
    ]
    screen_links = []
    for tab, params in enumerate(tabs_params, 1):
        screen_links.append({"Tab": tab, "SubTab": 1, "Bank Direction": "Column",
                             "Q-Links": qlink_map(params)})
    qlinks = {
        "version": 4,
        "info": {"version": 1, "type": "CompleteDescription"},
        "Screen Mode Q-Links": {"version": 4, "map": screen_links},
        "Program Mode Q-Links": qlink_map([
            0, 1409, 1386, 1391, 1404, 1441, 1418, 1423,
            1436, 528, 530, 536, 534, 953, 960, 962,
        ]),
    }
    with open(os.path.join(ROOT, "TUI.json"), "w", encoding="utf-8") as file:
        json.dump(tui, file, indent=2, ensure_ascii=False)
        file.write("\n")
    with open(os.path.join(ROOT, "Q-Links.json"), "w", encoding="utf-8") as file:
        json.dump(qlinks, file, indent=2)
        file.write("\n")

    artworks = {
        "aurixon-voice.svg": background("VOICE", voice_art()),
        "aurixon-effects.svg": background("EFFECTS", effects_art()),
        "aurixon-matrix.svg": background("MATRIX", matrix_art()),
        "aurixon-advance.svg": background("ADVANCE", advance_art()),
        "aurixon-legacy.svg": background("LEGACY", legacy_art()),
        "aurixon-mpe.svg": background("ADVANCE", mpe_art()),
        "wave-osc1.svg": wave_svg(color=ACCENT, variant=1),
        "wave-osc2.svg": wave_svg(color="#a674eb", variant=2),
        "aurixon-knob.svg": knob_svg(),
        "switch-on.svg": switch_svg(True),
        "switch-off.svg": switch_svg(False),
        "tab-on.svg": tab_svg(True),
        "tab-off.svg": tab_svg(False),
        "aurixon-track.svg": track_svg(),
        "preset-on.svg": preset_svg(True),
        "preset-off.svg": preset_svg(False),
    }
    for name, svg in artworks.items():
        write_svg(name, svg)
    return list(artworks)


def render(names):
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        raise SystemExit("Install Google Chrome or Chromium to rasterize the SVG skin assets.")
    for name in names:
        size = {
            "aurixon-voice.svg": (1280, 628), "aurixon-effects.svg": (1280, 628),
            "aurixon-matrix.svg": (1280, 628), "aurixon-advance.svg": (1280, 628),
            "aurixon-legacy.svg": (1280, 628), "aurixon-mpe.svg": (1280, 628),
            "wave-osc1.svg": (620, 32 * 126), "wave-osc2.svg": (620, 32 * 126),
            "aurixon-track.svg": (320, 32 * 48),
            "aurixon-knob.svg": (56, 56 * 64), "switch-on.svg": (68, 32),
            "switch-off.svg": (68, 32), "preset-on.svg": (222, 82),
            "preset-off.svg": (222, 82), "tab-on.svg": (48, 32),
            "tab-off.svg": (48, 32),
        }[name]
        source = os.path.join(ROOT, name)
        target = os.path.join(ROOT, name[:-4] + ".png")
        command = [
            chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
            "--disable-dev-shm-usage", "--default-background-color=00000000",
            f"--window-size={size[0]},{size[1]}", f"--screenshot={target}",
            "file://" + source,
        ]
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="also rasterize the SVG assets with Chrome")
    args = parser.parse_args()
    files = build()
    if args.render:
        render(files)
