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
ACCENT = "#b5ff3b"
PURPLE = "#b5ff3b"
MUTED = "#929a92"
TEXT = "#eef2ed"
PANEL = "#141714"
PANEL_DARK = "#0c0f0c"
EDGE = "#303830"
FONT = "Roboto, Arial, sans-serif"

PARAMS = {
    "volume": 0,
    "macros": list(range(1048, 1056)),
    "oscillators": [
        {"switch": 1390, "level": 1386, "pan": 1391, "tune": 1404, "frame": 1409,
         "transpose": 1402, "unison_voices": 1407, "unison_detune": 1406, "distortion_amount": 1381},
        {"switch": 1422, "level": 1418, "pan": 1423, "tune": 1436, "frame": 1441,
         "transpose": 1434, "unison_voices": 1439, "unison_detune": 1438, "distortion_amount": 1413},
        {"switch": 1454, "level": 1450, "pan": 1455, "tune": 1468, "frame": 1473,
         "transpose": 1466, "unison_voices": 1471, "unison_detune": 1470, "distortion_amount": 1445},
        {"switch": 1486, "level": 1482, "pan": 1487, "tune": 1500, "frame": 1505,
         "transpose": 1498, "unison_voices": 1503, "unison_detune": 1502, "distortion_amount": 1477},
        {"switch": 1518, "level": 1514, "pan": 1519, "tune": 1532, "frame": 1537,
         "transpose": 1530, "unison_voices": 1535, "unison_detune": 1534, "distortion_amount": 1509},
    ],
    "env1": [528, 530, 536, 534], "env1_delay": 532, "env1_hold": 533,
    "env2": [537, 539, 545, 543], "env2_delay": 541, "env2_hold": 542,
    "env3": [546, 548, 554, 552], "env3_delay": 550, "env3_hold": 551,
    "lfo_groups": [
        [953, 960, 962, 952], [965, 972, 974, 964],
        [977, 984, 986, 976], [989, 996, 998, 988],
    ],
    "lfo_plot": [1836, 1837, 1838, 1839],
    "osc_wave_plot": [1840, 1846, 1852, 1858, 1864],
    "osc_surface": [
        [1841, 1842, 1843, 1844, 1845],
        [1847, 1848, 1849, 1850, 1851],
        [1853, 1854, 1855, 1856, 1857],
        [1859, 1860, 1861, 1862, 1863],
        [1865, 1866, 1867, 1868, 1869],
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


def rect(x, y, w, h, fill=PANEL, stroke=EDGE, radius=0):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
    )


def line(x1, y1, x2, y2, color=EDGE, width=1, dash=""):
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="M{x1} {y1} L{x2} {y2}" fill="none" stroke="{color}" stroke-width="{width}"{dash_attr}/>'


def module(x, y, w, h, title, caption="", title_size=12):
    parts = [rect(x, y, w, h), text(x + 13, y + 22, title.upper(), title_size, TEXT, 700, spacing=1.1)]
    if caption:
        parts.append(text(x + w - 13, y + 22, caption.upper(), 9, MUTED, 500, "end", .8))
    parts.append(line(x + 12, y + 31, x + w - 12, y + 31, EDGE))
    return "".join(parts)


def wave_plot(x, y, w, h, title, color=ACCENT):
    parts = [rect(x, y, w, h, PANEL_DARK, EDGE), text(x + 10, y + 17, title, 9, MUTED, 600, spacing=.7)]
    for i in range(1, 5):
        gy = y + 20 + i * (h - 28) / 5
        parts.append(line(x + 2, gy, x + w - 2, gy, "#202620", 1))
    for i in range(1, 9):
        gx = x + i * w / 9
        parts.append(line(gx, y + 21, gx, y + h - 4, "#1c211c", 1))
    parts.append(line(x + 3, y + h / 2, x + w - 3, y + h / 2, "#424a42", 1))
    return "".join(parts)


def background(page, body, qlink_label):
    nav = ["VOICE", "EFFECTS", "MATRIX", "ADVANCE", "LEGACY"]
    nav_left, nav_right = 138, 798
    nav_cell = (nav_right - nav_left) / len(nav)
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="628" viewBox="0 0 1280 628">',
        '<rect width="1280" height="628" fill="#090b09"/>',
        '<rect width="1280" height="46" fill="#111411"/>',
        line(0, 45, 1280, 45, "#2a302b"),
        '<image href="aurixon-wordmark.png" x="14" y="7" width="104" height="32" preserveAspectRatio="xMidYMid meet"/>',
        line(126, 8, 126, 38, EDGE),
    ]
    for i, name in enumerate(nav):
        x = nav_left + nav_cell * (i + 0.5)
        color = ACCENT if name == page else MUTED
        parts.append(text(f"{x:.1f}", 26, name, 12, color, 700, "middle", 1.1))
        if name == page:
            underline_width = len(name) * 7 + 4
            parts.append(f'<rect x="{x - underline_width / 2:.1f}" y="41" width="{underline_width}" height="3" rx="1.5" fill="{ACCENT}"/>')
    parts.extend([
        rect(808, 6, 284, 34, "#171b17", EDGE),
        text(820, 27, "PRESET", 8, MUTED, 650, spacing=.7),
        line(887, 13, 887, 33, EDGE),
        text(1132, 14, "MASTER", 8, MUTED, 600, spacing=.8),
        line(1110, 8, 1110, 37, EDGE),
        text(1215, 54, qlink_label, 10, ACCENT, 650, "end", .4),
        body,
        '</svg>',
    ])
    return "".join(parts)


def qlink_range_label(parameters):
    slots = [slot + 1 for slot, parameter in enumerate(parameters) if parameter >= 0]
    if not slots:
        return "Q-LINK MAP NONE"

    ranges = []
    start = previous = slots[0]
    for slot in slots[1:]:
        if slot != previous + 1:
            ranges.append((start, previous))
            start = slot
        previous = slot
    ranges.append((start, previous))
    return "Q-LINK MAP " + ", ".join(
        f"{start:02d}-{end:02d}" if start != end else f"{start:02d}"
        for start, end in ranges
    )


def voice_art():
    parts = [module(10, 55, 205, 520, "Macro Controls", title_size=14)]
    for i in range(8):
        cy = 119 + i * 59
        parts.append(f'<circle cx="175" cy="{cy}" r="22" fill="#17181e" stroke="#373945" stroke-width="2"/>')
        parts.append(f'<circle cx="175" cy="{cy}" r="15" fill="#171b17" stroke="#4b5449" stroke-width="1"/>')
        parts.append(line(175, cy, 175, cy - 13, ACCENT, 2))
    parts.append(module(228, 55, 599, 520, "Oscillator", title_size=14))
    parts.append(wave_plot(245, 108, 565, 126, "WAVETABLE FRAME VIEW"))
    parts.append(text(245, 251, "FRAME", 9, MUTED, 600, spacing=.8))
    parts.append(text(290, 365, "LEVEL", 9, MUTED, 600, "middle", .7))
    parts.append(text(403, 365, "PAN", 9, MUTED, 600, "middle", .7))
    parts.append(text(516, 365, "TUNE", 9, MUTED, 600, "middle", .7))
    parts.append(text(629, 365, "TRANSPOSE", 9, MUTED, 600, "middle", .7))
    parts.append(text(767, 365, "POWER", 9, MUTED, 600, "middle", .7))
    for x, label in [(378, "UNISON VOICES"), (508, "DETUNE"), (638, "DISTORTION")]:
        parts.append(text(x, 468, label, 8, MUTED, 600, "middle", .35))
    for i, label in enumerate(["OSC 1", "OSC 2", "OSC 3", "OSC 4", "+"]):
        parts.append(text(572 + i * 48, 77, label, 11, MUTED, 650, "middle", .2))
    parts.append(module(839, 55, 431, 234, "Envelope", title_size=14))
    for i, label in enumerate(["ENV 1", "ENV 2", "ENV 3"]):
        parts.append(text(1074 + i * 61, 77, label, 11, MUTED, 650, "middle", .3))
    parts.append(rect(850, 91, 409, 126, PANEL_DARK, EDGE))
    parts.append(text(861, 108, "ADSR", 9, MUTED, 600, spacing=.8))
    parts.append(line(861, 202, 1248, 202, "#343641"))
    parts.append(line(861, 130, 1248, 130, "#2a2c35"))
    for i, label in enumerate(["DELAY", "HOLD", "ATTACK", "DECAY", "SUSTAIN", "RELEASE"]):
        parts.append(text(877 + i * 74, 283, label, 9, MUTED, 600, "middle", .35))
    parts.append(module(839, 300, 431, 275, "LFO", title_size=14))
    for i in range(4):
        parts.append(text(1067 + i * 52, 322, f"LFO {i + 1}", 11, MUTED, 650, "middle", .2))
    parts.append(wave_plot(850, 344, 409, 105, "MODULATION SHAPE", ACCENT))
    for i, label in enumerate(["RATE", "SYNC", "TEMPO", "FADE"]):
        parts.append(text(890 + i * 91, 480, label, 10, MUTED, 600, "middle", .4))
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
        parts.append(rect(x, y, 126, 55, "#101410", "#303830"))
        parts.append(text(x + 12, y + 20, f"MACRO {i + 1}", 9, MUTED, 650, spacing=.6))
        parts.append(line(x + 12, y + 37, x + 112, y + 37, "#343642", 3))
    for i, (source, target) in enumerate([
        ("ENV", "AMPLITUDE"), ("LFO", "FILTER"), ("RAND", "WAVETABLE"), ("MACRO", "EFFECTS"),
    ]):
        y = 382 + i * 43
        parts.append(rect(28, y - 16, 568, 34, "#0c0f0c", "#303830"))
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
    parts.append(f'<path d="M671 183 C760 182 800 164 837 141 S906 119 955 125 S1024 151 1065 159 S1144 180 1248 183" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
    return "".join(parts)


def legacy_art():
    parts = [module(12, 57, 1256, 511, "Factory Library", "15 original presets")]
    categories = ["INIT", "LEADS", "PLUCKS", "BASSES", "CLASSIC"]
    for i, category in enumerate(categories):
        x = 35 + i * 245
        parts.append(rect(x, 102, 222, 34, "#171b17", "#303830"))
        parts.append(text(x + 111, 124, category, 10, ACCENT if i == 0 else MUTED, 650, "middle", 1))
    presets = [
        "Init", "Faded Chord", "Faded Lead", "Soul Lead Pluck", "Soul Lead",
        "Levels Lead", "Better Off Alone", "Animal Fire Lead", "Animal Pluck",
        "Animal", "Alone Bass", "Saw", "Sine", "Square", "Triangle",
    ]
    for i, preset in enumerate(presets):
        col, row = i % 5, i // 5
        x, y = 35 + col * 244, 159 + row * 112
        parts.append(rect(x, y, 222, 82, "#0c0f0c", "#303830"))
        parts.append(text(x + 15, y + 29, f"{i + 1:02d}", 10, ACCENT, 650))
        parts.append(text(x + 15, y + 54, preset.upper(), 12, TEXT, 650, spacing=.4))
    return "".join(parts)


def mpe_art():
    parts = [
        module(12, 57, 1256, 511, "MPE Performance", "multidimensional expression"),
        rect(34, 111, 360, 405, "#0c0f0c", "#303830"),
        text(58, 147, "MPE ZONE", 10, MUTED, 650, spacing=.9),
        text(58, 196, "Lower / Upper", 18, TEXT, 650),
        text(58, 244, "CHANNELS", 10, MUTED, 650, spacing=.9),
        text(58, 291, "BEND RANGE", 10, MUTED, 650, spacing=.9),
        text(58, 354, "GLOBAL EXPRESSION", 10, MUTED, 650, spacing=.9),
        text(58, 394, "Pressure", 12, TEXT, 500),
        text(58, 425, "Slide", 12, TEXT, 500),
        text(58, 456, "Parameter lock", 12, TEXT, 500),
        text(58, 487, "Performance lock", 12, TEXT, 500),
        rect(430, 111, 812, 405, "#0c0f0c", "#303830"),
        text(456, 147, "MPE NOTE EXPRESSION", 10, MUTED, 650, spacing=.9),
    ]
    for i in range(12):
        x = 456 + i * 62
        parts.append(rect(x, 190, 46, 234 - (i % 5) * 24, "#191d19", "#303830"))
        parts.append(rect(x + 5, 414 - (i % 5) * 24, 36, 10, ACCENT if i in (3, 7, 10) else "#555c55", "none"))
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
        parts.append(f'<rect x="0" y="{y}" width="{width}" height="{height}" fill="#0c0f0c"/>')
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
            f'<circle cx="{cx}" cy="{cy + yoff}" r="{radius - 2}" fill="#191d19" stroke="#4b5449" stroke-width="1"/>',
            f'<path d="M{cx} {cy - 22 + yoff} A22 22 0 0 1 {cx + 15} {cy + 16 + yoff}" fill="none" stroke="{ACCENT}" stroke-width="2" opacity=".8"/>',
            f'<circle cx="{pointer_x:.1f}" cy="{pointer_y:.1f}" r="2.4" fill="#eef2ed"/>',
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
        f'<text x="{55 if on else 37}" y="20" fill="#eef2ed" font-family="{FONT}" font-size="8" font-weight="700" text-anchor="middle">{label}</text>'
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
        f'<rect x="1" y="1" width="220" height="80" rx="0" fill="none" stroke="{border}" stroke-width="3"/>'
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
                               "backgroundColour": "ff171b17", "outlineColour": "ff303830",
                               "valueColour": "ffb5ff3b", "isBipolar": bipolar,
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


def plotter(name, index, bounds, color=ACCENT, alpha="ff"):
    colour = alpha + color.lstrip("#")
    return entry(name, "Plotter", {
        "version": 2, "backgroundColour": "00000000", "drawLine": True,
        "lineDirection": "Right", "tightClip": True,
        "lineColourStart": colour, "lineColourEnd": colour,
        "horizLineGradient": False, "lineWidth": 2.0,
        "fillColourStart": "35" + color.lstrip("#"), "fillColourEnd": "00" + color.lstrip("#"),
        "horizFillGradient": False, "fillZero": 0.5,
        "dataHandle": f"Parameter {index}", "dataMin": 0.0, "dataMax": 1.0,
        "drawHistory": True, "historyDirection": "Left",
        "historyColour1": colour, "historyColour2": "00" + color.lstrip("#"),
        "historyTime": 1.0, "historySkipFrames": 1,
    }, bounds, focus="No")


def wave_preview_entry(index, oscillator):
    component_name = f"osc-wave-preview-{index + 1}"
    return {
        "version": 2,
        "componentData": {
            "version": 1, "name": component_name, "type": component_name,
            "data": {"version": 1, "handleName": "Data"},
        },
        "handle remapping": {
            "version": 1, "map": [{"key": "Data", "value": f"Parameter {oscillator['frame']}"}],
        },
        "bounds": {
            "version": 1, "acceptsHWFocus": "Yes", "showWhenDataModelInvalid": "Hide",
            "whenVisible": "Always", "boundsType": "Absolute",
            "bounds": "245 108 565 126",
        },
    }


def name_label(name, index, x, y, w, h, size=9):
    return entry(name, "Label", {
        "version": 1,
        "textStyle": {"version": 1, "font": {"version": 1, "name": "Roboto", "style": "Regular", "height": float(size)},
                      "colour": "ffe5e5eb", "justification": "left verticallyCentred",
                      "case": "Upper Case"},
        "type": "Name", "handleName": f"Parameter {index}",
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
        "backgroundColour": "ff0c0f0c", "scaleColour": "ff303830", "lineColour": "ffb5ff3b",
        "fillColour": "35b5ff3b", "highlightColour": "ffffffff", "lineWidth": 2,
        "handleWidth": 14, "handleHeight": 10, "handleShape": "Circle", "handleLineWidth": 2,
        "handleLineColour": "ffb5ff3b", "handleFillColour": "ff141714",
        "handleTextColour": "ffffffff", "handleLineWidthOnPressed": 2,
        "handleLineColourOnPressed": "ffffffff", "handleFillColourOnPressed": "ffb5ff3b",
        "handleTextColourOnPressed": "ffffffff", "handleArrowLineColourOnPressed": "ffffffff",
        "handleArrowFillColourOnPressed": "ffb5ff3b", "attackHandle": f"Parameter {handles[0]}",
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


def waveform_overlay_art(oscillator, mode):
    view_names = {"2d": "2D", "3d": "3D", "sample": "SAMPLE"}
    graph_titles = {
        "2d": "WAVEFORM / FRAME ANALYSIS",
        "3d": "WAVETABLE / FRAME STACK",
        "sample": "DISCRETE SAMPLE VIEW",
    }
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="800" viewBox="0 0 1280 800">',
        '<rect width="1280" height="800" fill="#090b09"/>',
        '<rect width="1280" height="102" fill="#111411"/>',
        line(0, 101, 1280, 101, EDGE),
        text(50, 62, f"OSC {oscillator + 1} / WAVETABLE EDITOR", 22, TEXT, 700, spacing=1.2),
        text(580, 79, view_names["2d"], 13, TEXT, 650, "middle", .8),
        text(644, 79, view_names["3d"], 13, TEXT, 650, "middle", .8),
        text(708, 79, view_names["sample"], 13, TEXT, 650, "middle", .8),
        rect(100, 133, 1080, 520, PANEL_DARK, EDGE),
        text(120, 159, graph_titles[mode], 10, MUTED, 650, spacing=1.0),
        rect(100, 680, 1080, 78, PANEL, EDGE),
        text(124, 728, "FRAME", 10, MUTED, 650, spacing=.9),
        text(1140, 728, "TAP OUTSIDE TO CLOSE", 9, MUTED, 550, "end", .6),
    ]

    left, top, width, height = (190, 188, 900, 410) if mode != "3d" else (220, 190, 830, 420)
    if mode in ("2d", "sample"):
        divisions = 32 if mode == "sample" else 9
        for i in range(1, divisions):
            x = left + i * width / divisions
            parts.append(line(x, top, x, top + height, "#1c211c"))
        for i in range(1, 7):
            y = top + i * height / 7
            parts.append(line(left, y, left + width, y, "#202620"))
        parts.append(line(left, top + height / 2, left + width, top + height / 2, "#424a42"))
    else:
        for i in range(9):
            x = left + i * width / 8
            back_x = left + width / 2 + (x - left) * .55
            parts.append(line(back_x, top, x, top + height, "#202620"))
        for i in range(8):
            y = top + i * height / 7
            near_y = top + height * .42 + i * height * .58 / 7
            parts.append(line(left + (y - top) * .55, y, left + width - (y - top) * .55, y, "#202620"))
            parts.append(line(left, near_y, left + width, near_y, "#202620"))
        parts.append(text(1080, 620, "FRAME DEPTH", 9, MUTED, 550, "end", .7))

    parts.append("</svg>")
    return "".join(parts)


def custom_component_entry(name, component_name, bounds, handle_index):
    return {
        "version": 2,
        "componentData": {
            "version": 1, "name": name, "type": component_name,
            "data": {"version": 1, "handleName": "Data"},
        },
        "handle remapping": {
            "version": 1, "map": [{"key": "Data", "value": f"Parameter {handle_index}"}],
        },
        "bounds": {
            "version": 1, "acceptsHWFocus": "Yes", "showWhenDataModelInvalid": "Hide",
            "whenVisible": "Always", "boundsType": "Absolute",
            "bounds": " ".join(str(value) for value in bounds),
        },
    }


def waveform_component_definitions():
    definitions = []
    for oscillator in range(len(PARAMS["oscillators"])):
        number = oscillator + 1
        preview_name = f"osc-wave-preview-{number}"
        overlay_name = f"osc-wave-overlay-{number}"
        preview_plot = plotter(
            f"osc{number}-live-wave", PARAMS["osc_wave_plot"][oscillator],
            (0, 0, 565, 126),
        )
        definitions.append({
            "key": preview_name,
            "value": {
                "version": 2,
                "actions": [
                    {"version": 1, "onAction": "Double Click", "handler": "Show Overlay",
                     "handleName": "Data", "additionalData": overlay_name},
                    {"version": 1, "onAction": "Enter Pressed", "handler": "Show Overlay",
                     "handleName": "Data", "additionalData": overlay_name},
                ],
                "backgroundData": {
                    "version": 1,
                    "focussed": {"version": 1, "colour": "0", "image": ""},
                    "unfocussed": {"version": 1, "colour": "0", "image": ""},
                },
                "ignoreMousePresses": False, "disableCoarseDataWheel": False,
                "componentsData": [preview_plot],
            },
        })

        mode_name = f"oscWaveView{number}"
        overlay_components = [
            image_entry(f"osc{number}-overlay-2d-bg", f"osc-wave-{number}-2d.png",
                        (0, 0, 1280, 800)),
            image_entry(f"osc{number}-overlay-3d-bg", f"osc-wave-{number}-3d.png",
                        (0, 0, 1280, 800)),
            image_entry(f"osc{number}-overlay-sample-bg", f"osc-wave-{number}-sample.png",
                        (0, 0, 1280, 800)),
        ]
        overlay_components = gated([overlay_components[0]], mode_name, 0, 3) + \
                             gated([overlay_components[1]], mode_name, 1, 3) + \
                             gated([overlay_components[2]], mode_name, 2, 3)
        overlay_components.extend(gated([
            plotter(f"osc{number}-editor-2d-wave", PARAMS["osc_wave_plot"][oscillator],
                    (190, 188, 900, 410)),
        ], mode_name, 0, 3))
        surface = []
        for slice_index, parameter in enumerate(PARAMS["osc_surface"][oscillator]):
            surface.append(plotter(
                f"osc{number}-editor-3d-frame-{slice_index + 1}", parameter,
                (220 + slice_index * 20, 190 + slice_index * 32,
                 830 - slice_index * 20, 300),
                color=ACCENT, alpha=("45", "65", "85", "b0", "ff")[slice_index],
            ))
        overlay_components.extend(gated(surface, mode_name, 1, 3))
        overlay_components.extend(gated([
            plotter(f"osc{number}-editor-sample-wave", PARAMS["osc_wave_plot"][oscillator],
                    (190, 188, 900, 410)),
        ], mode_name, 2, 3))
        overlay_components.extend(local_tabs(
            f"osc{number}-wave-view", mode_name, 3, [556, 620, 684], 48,
        ))
        overlay_components.append(entry(
            f"osc{number}-wave-frame", "Slider", {
                "version": 2, "sliderType": "ColourBar", "direction": "Horizontal",
                "backgroundColour": "ff171b17", "outlineColour": "ff303830",
                "valueColour": "ffb5ff3b", "isBipolar": False, "handleName": "Data",
            }, (220, 696, 840, 48),
        ))
        overlay_components.append(entry(
            f"osc{number}-wave-frame-value", "Label", {
                "version": 1,
                "textStyle": {
                    "version": 1,
                    "font": {"version": 1, "name": "Roboto", "style": "Regular", "height": 22.0},
                    "colour": "ffeef2ed",
                    "justification": "horizontallyCentred verticallyCentred",
                    "case": "Original",
                },
                "type": "Value", "handleName": "Data",
            }, (1080, 700, 80, 36), focus="No",
        ))
        definitions.append({
            "key": overlay_name,
            "value": {
                "version": 2, "actions": [],
                "backgroundData": {
                    "version": 1,
                    "focussed": {"version": 1, "colour": "0", "image": ""},
                    "unfocussed": {"version": 1, "colour": "0", "image": ""},
                },
                "ignoreMousePresses": True, "disableCoarseDataWheel": False,
                "componentsData": overlay_components,
            },
        })
    return definitions


def make_voice():
    c = []
    c.extend(knob("master-volume-ratio", 0, 1227, 0, 48))
    c.append(value_label("master-volume-value", 0, 1132, 17, 88, 24, 22))
    for i, index in enumerate(PARAMS["macros"]):
        y = 95 + i * 59
        add_knob(c, f"macro-{i + 1}", index, 151, y, 48)
        c.append(name_label(f"macro-{i + 1}-name", index, 20, y, 124, 48, 22))

    for i, oscillator in enumerate(PARAMS["oscillators"]):
        group = [wave_preview_entry(i, oscillator)]
        group.extend(slider(f"osc{i + 1}-frame", oscillator["frame"], 245, 258, 565, 48))
        for key, x in (("level", 262), ("pan", 375), ("tune", 488), ("transpose", 601)):
            add_knob(group, f"osc{i + 1}-{key}", oscillator[key], x, 370, 56)
        group.append(switch(f"osc{i + 1}-power", oscillator["switch"], 733, 370))
        for key, x in (("unison_voices", 350), ("unison_detune", 480), ("distortion_amount", 610)):
            add_knob(group, f"osc{i + 1}-{key}", oscillator[key], x, 473, 56)
        c.extend(gated(group, "voiceOscillator", i, len(PARAMS["oscillators"])))
    c.extend(local_tabs("voice-osc", "voiceOscillator", 5, [548, 596, 644, 692, 740], 47))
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
        group = [plotter(f"lfo{i + 1}-waveform", PARAMS["lfo_plot"][i],
                         (862, 365, 385, 76))]
        for label, index, x in zip(("rate", "sync", "tempo", "fade"), parameters, lfo_positions):
            add_knob(group, f"lfo{i + 1}-{label}", index, x, 490, 52)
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
        controls = [value_label("preset-display", PARAMS["preset"], 896, 10, 188, 26, 22)] + controls
        tabs.append({
            "version": 1, "tabName": name, "fnKeyIndex": i, "fnKeySubIndex": 0,
            "qlinkBoundsData": [], "componentDefinition": root_component(image, controls),
        })
    tui = {"pageData": {
        "version": 1,
        "componentDefinitions": {
            "version": 2, "importFiles": [],
            "localComponentDefinitions": waveform_component_definitions(),
        },
        "replacementStrings": [
            {"key": f"Parameter {PARAMS['preset']}", "value": FACTORY_PRESETS},
        ],
        "info": {"version": 1, "type": "CompleteDescription"},
        "tabs": tabs,
    }}
    tabs_params = [
        [*PARAMS["macros"], PARAMS["volume"],
         *[PARAMS["oscillators"][0][key] for key in
           ("frame", "level", "pan", "tune", "transpose", "unison_voices", "unison_detune")]],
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
            PARAMS["volume"], *[PARAMS["oscillators"][0][key] for key in
                                ("frame", "level", "pan", "tune", "transpose", "unison_voices", "unison_detune")],
            *PARAMS["env1"], *PARAMS["lfo_groups"][0],
        ]),
    }
    with open(os.path.join(ROOT, "TUI.json"), "w", encoding="utf-8") as file:
        json.dump(tui, file, indent=2, ensure_ascii=False)
        file.write("\n")
    with open(os.path.join(ROOT, "Q-Links.json"), "w", encoding="utf-8") as file:
        json.dump(qlinks, file, indent=2)
        file.write("\n")

    artworks = {
        "aurixon-voice.svg": background("VOICE", voice_art(), qlink_range_label(tabs_params[0])),
        "aurixon-effects.svg": background("EFFECTS", effects_art(), qlink_range_label(tabs_params[1])),
        "aurixon-matrix.svg": background("MATRIX", matrix_art(), qlink_range_label(tabs_params[2])),
        "aurixon-advance.svg": background("ADVANCE", advance_art(), qlink_range_label(tabs_params[3])),
        "aurixon-legacy.svg": background("LEGACY", legacy_art(), qlink_range_label(tabs_params[4])),
        "aurixon-mpe.svg": background("ADVANCE", mpe_art(), qlink_range_label(tabs_params[5])),
        "wave-osc1.svg": wave_svg(color=ACCENT, variant=1),
        "wave-osc2.svg": wave_svg(color=ACCENT, variant=2),
        "aurixon-knob.svg": knob_svg(),
        "switch-on.svg": switch_svg(True),
        "switch-off.svg": switch_svg(False),
        "tab-on.svg": tab_svg(True),
        "tab-off.svg": tab_svg(False),
        "aurixon-track.svg": track_svg(),
        "preset-on.svg": preset_svg(True),
        "preset-off.svg": preset_svg(False),
    }
    for oscillator in range(len(PARAMS["oscillators"])):
        number = oscillator + 1
        artworks[f"osc-wave-{number}-2d.svg"] = waveform_overlay_art(oscillator, "2d")
        artworks[f"osc-wave-{number}-3d.svg"] = waveform_overlay_art(oscillator, "3d")
        artworks[f"osc-wave-{number}-sample.svg"] = waveform_overlay_art(oscillator, "sample")
    for name, svg in artworks.items():
        write_svg(name, svg)
    return list(artworks)


def render(names):
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        raise SystemExit("Install Google Chrome or Chromium to rasterize the SVG skin assets.")
    for name in names:
        size = (1280, 800) if name.startswith("osc-wave-") and name.endswith(".svg") else {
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
