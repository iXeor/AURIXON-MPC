#!/usr/bin/env python3
"""AURIXON Preset Converter - MPC-styled local GUI (Tkinter, no web server).

The interface is available in 中文 / 日本語 / English via the header switch.
Window title: "AURIXON Preset Converter".
"""
from __future__ import annotations

import ctypes
import queue
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox

import converter


def _enable_dpi_awareness():
    """Render at native resolution on HiDPI Windows displays (avoids bitmap-stretched blur)."""
    if not sys.platform.startswith("win"):
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_enable_dpi_awareness()

BG = "#080d12"
PANEL = "#0f1a21"
PANEL2 = "#0b1319"
BORDER = "#273b45"
CYAN = "#63e6df"
VIOLET = "#b9a7ff"
TEXT = "#eef6f8"
MUTED = "#9bb0ba"
# One bundled OFL font for all three languages: Noto Sans CJK SC, subset to the UI
# glyph set (English + 中文 + 日本語 incl. all kana).  No system-font fallback.
FONT_FAMILIES = {"en": "Noto Sans CJK SC", "zh": "Noto Sans CJK SC", "ja": "Noto Sans CJK SC"}
FONT = FONT_FAMILIES["zh"]
MONO = FONT


def _register_one_font(path: Path):
    if not path.is_file():
        return
    try:
        if sys.platform.startswith("win"):
            ctypes.windll.gdi32.AddFontResourceExW(str(path), 0x10, 0)  # FR_PRIVATE
            try:
                ctypes.windll.user32.SendNotifyMessageW(0xFFFF, 0x001D, 0, 0)
            except Exception:
                pass
        elif sys.platform == "darwin":
            cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
            ct = ctypes.CDLL("/System/Library/Frameworks/CoreText.framework/CoreText")
            raw = str(path).encode("utf-8")
            cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
            cf.CFURLCreateFromFileSystemRepresentation.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_bool]
            url = cf.CFURLCreateFromFileSystemRepresentation(None, raw, len(raw), False)
            if url:
                ct.CTFontManagerRegisterFontsForURL.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
                ct.CTFontManagerRegisterFontsForURL(url, 1, None)  # kCTFontManagerScopeProcess
                cf.CFRelease.argtypes = [ctypes.c_void_p]
                cf.CFRelease(url)
        else:
            fc = ctypes.CDLL("libfontconfig.so.1")
            fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            fc.FcConfigAppFontAddFile(None, str(path).encode("utf-8"))
    except Exception:
        pass


def _register_bundled_fonts():
    _register_one_font(converter.HERE / "assets" / "fonts" / "NotoSansCJKsc-Regular.otf")

STR = {
    "en": {
        "window": "AURIXON Preset Converter",
        "subtitle": "PRESET CONVERTER",
        "local": "LOCAL / OFFLINE",
        "tab_convert": "CONVERT", "tab_package": "PACKAGE", "tab_install": "INSTALL",
        "source_title": "01  SOURCE  —  Serum 1 .fxp / Serum 2 .SerumPreset / Vital .vital / wavetable .wav",
        "out_title": "02  OUTPUT  —  auto-packaged folder + ZIP for copying to the MPC",
        "browse_folder": "BROWSE FOLDER", "browse_files": "BROWSE FILES", "output_folder": "OUTPUT FOLDER",
        "xpl_toggle": "CONVERT TO MPC PRESETS (XPL)", "wt_toggle": "CONVERT WAV WAVETABLES (FULL FRAMES)",
        "xpl_start": "XPL start #", "log_title": "03  LOG",
        "xpl_on": "MPC presets ON  —  .aurixon + .aurixontable + Presets/*.xpl for the MPC preset list.",
        "xpl_off": "MPC presets OFF  —  only AURIXON .aurixon presets + wavetables; no .xpl / MPC preset-list entries.",
        "convert": "CONVERT + PACKAGE  ▸", "open_output": "OPEN OUTPUT", "working": "CONVERTING…",
        "ready": "READY", "working_status": "WORKING", "done_status": "DONE", "error_status": "ERROR",
        "ready_log": "[ready] select a source folder or files, then CONVERT + PACKAGE.",
        "choose_src": "Choose a source folder or files first.",
        "no_output": "Output folder does not exist yet.",
        "filetypes": "Serum / Vital presets",
        "done": "DONE: %d presets, %d wavetables, %d XPL",
        "zip": "ZIP: %s",
        "copy_hint": "Copy the ZIP contents into the AURIXON plugin folder on the MPC.",
        "error": "ERROR: %s",
        "running": "— %s —",
        "dir_label": "CONVERSION", "target_label": "", "t_aurixon": "Serum/Vital → AURIXON",
        "t_vital": "AURIXON → Vital", "t_serum2": "AURIXON → Serum 2", "t_serum": "AURIXON → Serum 1",
        "scope_note": "Only Serum 1/2 + Vital presets can be converted to AURIXON, and only AURIXON presets can be exported to Vital / Serum 2 / Serum 1. Other synth preset formats are not supported.",
        "from_hint": "AURIXON export: .vital (full state, first 3 oscillators), .SerumPreset / .fxp (approximate core parameters). MPC/XPL options are ignored.",
        "export_hint": "AURIXON export saved. Import the .vital / .SerumPreset / .fxp files into the desktop synth.",
        "source_title2": "01  SOURCE  —  Serum 1/2 · Vital · AURIXON .aurixon · wavetable .wav",
    },
    "zh": {
        "window": "AURIXON Preset Converter",
        "subtitle": "预设转换器",
        "local": "本地 / 离线",
        "tab_convert": "转换", "tab_package": "打包", "tab_install": "安装",
        "source_title": "01  来源  —  Serum 1 .fxp / Serum 2 .SerumPreset / Vital .vital / wavetable .wav",
        "out_title": "02  输出  —  自动打包文件夹 + ZIP，供拷贝到 MPC",
        "browse_folder": "选择文件夹", "browse_files": "选择文件", "output_folder": "输出目录",
        "xpl_toggle": "转换为 MPC 预设 (XPL)", "wt_toggle": "转换 WAV 波表（全帧）",
        "xpl_start": "XPL 起始编号", "log_title": "03  日志",
        "xpl_on": "MPC 预设：开启  —  生成 .aurixon + .aurixontable + Presets/*.xpl，挂载到 MPC 预设列表。",
        "xpl_off": "MPC 预设：关闭  —  仅生成 AURIXON .aurixon 预设与波表；不生成 .xpl / MPC 预设列表条目。",
        "convert": "转换 + 打包  ▸", "open_output": "打开输出", "working": "正在转换…",
        "ready": "就绪", "working_status": "处理中", "done_status": "完成", "error_status": "错误",
        "ready_log": "[就绪] 选择来源文件夹或文件，然后点击“转换 + 打包”。",
        "choose_src": "请先选择来源文件夹或文件。",
        "no_output": "输出目录尚不存在。",
        "filetypes": "Serum / Vital 预设",
        "done": "完成：%d 个预设，%d 个波表，%d 个 XPL",
        "zip": "ZIP：%s",
        "copy_hint": "将 ZIP 内容合并复制到 MPC 上的 AURIXON 插件目录。",
        "error": "错误：%s",
        "running": "— %s —",
        "dir_label": "转换方向", "target_label": "", "t_aurixon": "Serum/Vital → AURIXON",
        "t_vital": "AURIXON → Vital", "t_serum2": "AURIXON → Serum 2", "t_serum": "AURIXON → Serum 1",
        "scope_note": "仅支持：Serum 1/2、Vital → AURIXON；AURIXON → Vital / Serum 2 / Serum 1。其他合成器的预设格式不支持转换。",
        "from_hint": "AURIXON 导出：.vital（完整状态，前 3 个振荡器）、.SerumPreset / .fxp（核心参数近似映射）。MPC/XPL 选项在此方向下无效。",
        "export_hint": "AURIXON 导出完成。请把 .vital / .SerumPreset / .fxp 文件导入对应桌面合成器。",
        "source_title2": "01  来源  —  Serum 1/2 · Vital · AURIXON .aurixon · wavetable .wav",
    },
    "ja": {
        "window": "AURIXON Preset Converter",
        "subtitle": "プリセットコンバーター",
        "local": "ローカル / オフライン",
        "tab_convert": "変換", "tab_package": "パッケージ", "tab_install": "インストール",
        "source_title": "01  ソース  —  Serum 1 .fxp / Serum 2 .SerumPreset / Vital .vital / wavetable .wav",
        "out_title": "02  出力  —  自動パッケージフォルダー + MPC へコピーする ZIP",
        "browse_folder": "フォルダーを選択", "browse_files": "ファイルを選択", "output_folder": "出力フォルダー",
        "xpl_toggle": "MPC プリセットに変換 (XPL)", "wt_toggle": "WAV ウェーブテーブルを変換（全フレーム）",
        "xpl_start": "XPL 開始番号", "log_title": "03  ログ",
        "xpl_on": "MPC プリセット：ON  —  .aurixon + .aurixontable + Presets/*.xpl を生成し、MPC プリセット一覧へ。",
        "xpl_off": "MPC プリセット：OFF  —  AURIXON .aurixon プリセットとウェーブテーブルのみ。.xpl / MPC 一覧は生成しません。",
        "convert": "変換 + パッケージ  ▸", "open_output": "出力を開く", "working": "変換中…",
        "ready": "待機中", "working_status": "処理中", "done_status": "完了", "error_status": "エラー",
        "ready_log": "[準備完了] ソースフォルダーまたはファイルを選び、変換 + パッケージを押してください。",
        "choose_src": "先にソースフォルダーまたはファイルを選択してください。",
        "no_output": "出力フォルダーはまだ存在しません。",
        "filetypes": "Serum / Vital プリセット",
        "done": "完了：%d プリセット、%d ウェーブテーブル、%d XPL",
        "zip": "ZIP：%s",
        "copy_hint": "ZIP の中身を MPC 上の AURIXON プラグインフォルダーへコピーしてください。",
        "error": "エラー：%s",
        "running": "— %s —",
        "dir_label": "変換方向", "target_label": "", "t_aurixon": "Serum/Vital → AURIXON",
        "t_vital": "AURIXON → Vital", "t_serum2": "AURIXON → Serum 2", "t_serum": "AURIXON → Serum 1",
        "scope_note": "対応形式：Serum 1/2・Vital → AURIXON、AURIXON → Vital / Serum 2 / Serum 1 のみ。他のシンセのプリセット形式は変換できません。",
        "from_hint": "AURIXON 書き出し：.vital（フル状態・先頭 3 オシレーター）、.SerumPreset / .fxp（主要パラメータの近似）。MPC/XPL 設定は無効です。",
        "export_hint": "AURIXON 書き出し完了。.vital / .SerumPreset / .fxp を各デスクトップシンセへ読み込んでください。",
        "source_title2": "01  ソース  —  Serum 1/2 · Vital · AURIXON .aurixon · wavetable .wav",
    },
}


class Toggle(tk.Frame):
    """Flat MPC-style ON/OFF switch made from labels (no Tk checkbutton chrome)."""
    def __init__(self, parent, text, var, bg=PANEL):
        super().__init__(parent, bg=bg, cursor="hand2")
        self.var = var
        self.box = tk.Label(self, text="ON", width=4, bg=CYAN, fg=BG, font=(FONT, 8, "bold"),
                            relief="flat", bd=0, highlightthickness=1, highlightbackground=CYAN, padx=4, pady=3)
        self.box.pack(side="left")
        self.caption = tk.Label(self, text=text, bg=bg, fg=TEXT, font=(FONT, 9, "bold"), padx=8)
        self.caption.pack(side="left")
        for w in (self, self.box, self.caption):
            w.bind("<Button-1>", self._click)
        var.trace_add("write", lambda *_: self.refresh())
        self.refresh()

    def _click(self, _event=None):
        self.var.set(not bool(self.var.get()))

    def refresh(self):
        on = bool(self.var.get())
        self.box.configure(text="ON" if on else "OFF", bg=CYAN if on else PANEL2,
                           fg=BG if on else MUTED, highlightbackground=CYAN if on else BORDER)
        self.caption.configure(fg=TEXT if on else MUTED)


class Seg(tk.Frame):
    """Flat segmented selector (MPC-style), no Tk radiobutton/dropdown chrome."""
    def __init__(self, parent, options, var, bg=PANEL):
        super().__init__(parent, bg=bg)
        self.var = var
        self.items = []
        for value, label in options:
            lb = tk.Label(self, text=label, bg=PANEL2, fg=MUTED, font=(FONT, 8, "bold"),
                          padx=8, pady=3, cursor="hand2", highlightthickness=1,
                          highlightbackground=BORDER, underline=-1)
            lb.pack(side="left", padx=(0, 4))
            lb.bind("<Button-1>", lambda _e, v=value: self.var.set(v))
            self.items.append((value, lb))
        var.trace_add("write", lambda *_: self.refresh())
        self.refresh()

    def refresh(self):
        cur = self.var.get()
        for value, lb in self.items:
            on = value == cur
            lb.configure(bg=CYAN if on else PANEL2, fg=BG if on else MUTED,
                         highlightbackground=CYAN if on else BORDER)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.lang = "zh"
        self.busy = False
        self.log_queue: queue.Queue = queue.Queue()
        self.src_var = tk.StringVar(value=str(converter.WORKSPACE / "samples")
                                    if (converter.WORKSPACE / "samples").exists() else "")
        self.out_var = tk.StringVar(value=str(converter.DEFAULT_OUT))
        self.start_var = tk.StringVar(value="16")
        self.xpl_var = tk.BooleanVar(value=True)
        self.wt_var = tk.BooleanVar(value=True)
        self.mode_var = tk.StringVar(value="aurixon")
        self.title("AURIXON Preset Converter")
        self.configure(bg=BG)
        self.ui_scale = max(1.0, float(self.winfo_fpixels("1i")) / 96.0)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = min(int(1050 * self.ui_scale), max(900, sw - 40))
        h = min(int(780 * self.ui_scale), max(640, sh - 80))
        self.geometry("%dx%d+20+20" % (w, h))
        self.minsize(int(860 * self.ui_scale), int(640 * self.ui_scale))
        _register_bundled_fonts()
        self._ensure_icon()
        self._build()
        self.after(120, self._drain)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _t(self, key):
        return STR.get(self.lang, STR["en"]).get(key, STR["en"].get(key, key))

    def _ensure_icon(self):
        try:
            self._icon = tk.PhotoImage(file=str(converter.HERE / "assets" / "aurixon-icon.png"))
            self.iconphoto(True, self._icon)
        except Exception:
            pass

    # ---------- helpers ----------
    def _label(self, parent, text, fg=TEXT, bg=BG, size=10, weight="normal", mono=False):
        return tk.Label(parent, text=text, fg=fg, bg=bg, font=(MONO if mono else FONT, size, weight),
                        anchor="w", justify="left")

    def _entry(self, parent, var):
        return tk.Entry(parent, textvariable=var, bg=PANEL2, fg=TEXT, insertbackground=CYAN,
                        relief="flat", highlightthickness=1, highlightbackground=BORDER,
                        highlightcolor=CYAN, font=(FONT, 10))

    def _button(self, parent, text, cmd, primary=False, width=16):
        normal_bg = CYAN if primary else PANEL
        hover_bg = VIOLET if primary else "#16303a"
        b = tk.Button(parent, text=text, command=cmd, width=width, relief="flat", cursor="hand2",
                      font=(FONT, 10, "bold" if primary else "normal"), bd=0,
                      bg=normal_bg, fg=BG if primary else TEXT,
                      activebackground=VIOLET, activeforeground=BG, highlightthickness=1,
                      highlightbackground=CYAN if primary else BORDER, padx=10, pady=7)
        # Visible hover highlight for BROWSE FOLDER / BROWSE FILES / OUTPUT FOLDER (and all buttons).
        b.bind("<Enter>", lambda _e: b.configure(bg=hover_bg, highlightbackground=CYAN,
                                                 highlightcolor=CYAN))
        b.bind("<Leave>", lambda _e: b.configure(
            bg=normal_bg, highlightbackground=CYAN if primary else BORDER))
        return b

    def _panel(self, parent, title=None):
        f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        if title:
            tk.Label(f, text=title, fg=CYAN, bg=PANEL, font=(FONT, 9, "bold"), anchor="w").pack(
                fill="x", padx=16, pady=(12, 4))
        return f

    # ---------- layout ----------
    def _build(self):
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=28, pady=(22, 8))
        logo_path = converter.HERE / "assets" / "aurixon-wordmark.png"
        try:
            self._logo = tk.PhotoImage(file=str(logo_path)).subsample(4 if self.ui_scale >= 1.25 else 5,
                                                                      4 if self.ui_scale >= 1.25 else 5)
            tk.Label(header, image=self._logo, bg=BG, bd=0).pack(side="left")
        except Exception:
            tk.Label(header, text="AURIXON", fg=CYAN, bg=BG, font=(FONT, 22, "bold")).pack(side="left")
        tk.Label(header, text="  " + self._t("subtitle"), fg=TEXT, bg=BG, font=(FONT, 22)).pack(side="left")

        # language switch (中文 / 日本語 / EN) — custom labels, no Tk dropdown
        langbox = tk.Frame(header, bg=BG)
        langbox.pack(side="right", pady=(8, 0))
        for code, label in (("zh", "中文"), ("ja", "日本語"), ("en", "EN")):
            active = self.lang == code
            lb = tk.Label(langbox, text=label, fg=CYAN if active else MUTED, bg=BG,
                          font=(FONT, 9, "bold"), padx=7, pady=3, cursor="hand2", underline=-1)
            lb.pack(side="left")
            lb.bind("<Button-1>", lambda _e, c=code: self.set_lang(c))
        tk.Label(header, text=self._t("local"), fg=VIOLET, bg=BG, font=(FONT, 9, "bold")).pack(
            side="right", padx=(0, 16), pady=(8, 0))
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=28)
        tabs = tk.Frame(self, bg=BG)
        tabs.pack(fill="x", padx=28, pady=(10, 12))
        for tkey, on in (("tab_convert", True), ("tab_package", False), ("tab_install", False)):
            tk.Label(tabs, text=self._t(tkey), fg=CYAN if on else MUTED, bg=BG, font=(FONT, 9, "bold"),
                     padx=0, underline=-1).pack(side="left", padx=(0, 28))

        # source
        src = self._panel(self, self._t("source_title2"))
        src.pack(fill="x", padx=28, pady=(0, 12))
        row = tk.Frame(src, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(0, 12))
        self._entry(row, self.src_var).pack(side="left", fill="x", expand=True, ipady=7)
        self._button(row, self._t("browse_folder"), self.pick_source, width=17).pack(side="left", padx=(8, 0))
        self._button(row, self._t("browse_files"), self.pick_files, width=15).pack(side="left", padx=(6, 0))

        # output + options
        opt = self._panel(self, self._t("out_title"))
        opt.pack(fill="x", padx=28, pady=(0, 12))
        orow = tk.Frame(opt, bg=PANEL)
        orow.pack(fill="x", padx=16, pady=(0, 10))
        self._entry(orow, self.out_var).pack(side="left", fill="x", expand=True, ipady=7)
        self._button(orow, self._t("output_folder"), self.pick_out, width=17).pack(side="left", padx=(8, 0))
        drow = tk.Frame(opt, bg=PANEL)
        drow.pack(fill="x", padx=16, pady=(0, 8))
        tk.Label(drow, text=self._t("dir_label"), fg=MUTED, bg=PANEL, font=(FONT, 9)).pack(side="left", padx=(0, 8))
        Seg(drow, (("aurixon", self._t("t_aurixon")), ("vital", self._t("t_vital")),
                   ("serum2", self._t("t_serum2")), ("serum", self._t("t_serum"))), self.mode_var).pack(side="left")
        nrow = tk.Frame(opt, bg=PANEL)
        nrow.pack(fill="x", padx=16, pady=(0, 4))
        tk.Label(nrow, text=self._t("scope_note"), fg=MUTED, bg=PANEL, font=(FONT, 8), justify="left",
                 wraplength=int(980 * self.ui_scale)).pack(anchor="w")
        row2 = tk.Frame(opt, bg=PANEL)
        row2.pack(fill="x", padx=16, pady=(0, 8))
        Toggle(row2, self._t("xpl_toggle"), self.xpl_var).pack(side="left", padx=(0, 24))
        tk.Label(row2, text=self._t("xpl_start"), fg=MUTED, bg=PANEL, font=(FONT, 9)).pack(side="left", padx=(4, 4))
        self.start_entry = tk.Entry(row2, textvariable=self.start_var, width=5, bg=PANEL2, fg=TEXT,
                   insertbackground=CYAN, justify="center", relief="flat", highlightthickness=1,
                   highlightbackground=BORDER, highlightcolor=CYAN, font=(FONT, 9))
        self.start_entry.pack(side="left", ipady=4)
        row3 = tk.Frame(opt, bg=PANEL)
        row3.pack(fill="x", padx=16, pady=(0, 8))
        Toggle(row3, self._t("wt_toggle"), self.wt_var).pack(side="left")
        self.xpl_state = tk.Label(opt, text="", fg=CYAN, bg=PANEL, font=(FONT, 9), justify="left",
                                  wraplength=int(880 * self.ui_scale))
        self.xpl_state.pack(fill="x", padx=16, pady=(0, 10))
        self.xpl_var.trace_add("write", lambda *_: self._sync_xpl_state())
        self.mode_var.trace_add("write", lambda *_: self._sync_xpl_state())
        self._sync_xpl_state()

        # action
        act = tk.Frame(self, bg=BG)
        act.pack(fill="x", padx=28, pady=(2, 10))
        self.go_btn = self._button(act, self._t("convert"), self.start, primary=True, width=24)
        self.go_btn.pack(side="left", ipady=3)
        self.open_btn = self._button(act, self._t("open_output"), self.open_output, width=13)
        self.open_btn.pack(side="left", padx=(10, 0))
        self.status = tk.Label(act, text=self._t("ready"), fg=MUTED, bg=BG, font=(FONT, 9, "bold"))
        self.status.pack(side="right", pady=(8, 0))

        # log
        logf = self._panel(self, self._t("log_title"))
        logf.pack(fill="both", expand=True, padx=28, pady=(0, 12))
        self.log = tk.Text(logf, bg=PANEL2, fg=TEXT, insertbackground=CYAN, relief="flat",
                           highlightthickness=1, highlightbackground=BORDER, font=(MONO, 9),
                           wrap="word", height=10, padx=12, pady=10)
        self.log.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        self.log.tag_configure("ok", foreground=CYAN)
        self.log.tag_configure("err", foreground="#ff8f8f")
        self.log.tag_configure("muted", foreground=MUTED)
        self.log.insert("end", self._t("ready_log") + "\n", "muted")
        self.log.configure(state="disabled")

    def set_lang(self, code):
        if code == self.lang or self.busy:
            return
        logtext = ""
        if hasattr(self, "log"):
            logtext = self.log.get("1.0", "end-1c")
        self.lang = code
        global FONT, MONO
        FONT = FONT_FAMILIES.get(code, FONT_FAMILIES["zh"])
        MONO = FONT
        self.title("AURIXON Preset Converter")
        for w in self.winfo_children():
            w.destroy()
        self._build()
        if logtext:
            self.log.configure(state="normal")
            self.log.delete("1.0", "end")
            self.log.insert("end", logtext + "\n", "muted")
            self.log.configure(state="disabled")

    def _sync_xpl_state(self):
        exporting = self.mode_var.get() != "aurixon"
        on = bool(self.xpl_var.get()) and not exporting
        if hasattr(self, "start_entry"):
            self.start_entry.configure(state="normal" if on else "disabled", fg=TEXT if on else MUTED)
        if hasattr(self, "xpl_state"):
            if exporting:
                self.xpl_state.configure(text=self._t("from_hint"), fg=VIOLET)
            else:
                self.xpl_state.configure(text=self._t("xpl_on") if on else self._t("xpl_off"),
                                         fg=CYAN if on else MUTED)

    # ---------- actions ----------
    def pick_source(self):
        p = filedialog.askdirectory(initialdir=self.src_var.get() or str(converter.WORKSPACE))
        if p:
            self.src_var.set(p)

    def pick_files(self):
        ps = filedialog.askopenfilenames(initialdir=self.src_var.get() or str(converter.WORKSPACE),
                                         filetypes=[(self._t("filetypes"), "*.SerumPreset *.fxp *.vital"),
                                                    ("All files", "*.*")])
        if ps:
            self.src_var.set(";".join(ps))

    def pick_out(self):
        p = filedialog.askdirectory(initialdir=self.out_var.get() or str(converter.WORKSPACE))
        if p:
            self.out_var.set(p)

    def open_output(self):
        p = Path(self.out_var.get())
        if p.exists():
            try:
                import os
                os.startfile(str(p))
            except Exception:
                pass
        else:
            messagebox.showinfo("AURIXON Preset Converter", self._t("no_output"))

    def _drain(self):
        try:
            while True:
                kind, text = self.log_queue.get_nowait()
                self.log.configure(state="normal")
                self.log.insert("end", text + "\n", kind)
                self.log.see("end")
                self.log.configure(state="disabled")
        except queue.Empty:
            pass
        self.after(120, self._drain)

    def start(self):
        if self.busy:
            return
        raw = self.src_var.get().strip()
        if not raw:
            messagebox.showwarning("AURIXON Preset Converter", self._t("choose_src"))
            return
        inputs = [x.strip() for x in raw.split(";") if x.strip()]
        out = Path(self.out_var.get().strip() or str(converter.DEFAULT_OUT))
        try:
            start = int(self.start_var.get())
        except Exception:
            start = 16
        exporting = self.mode_var.get() != "aurixon"
        self.busy = True
        self.go_btn.configure(state="disabled", text=self._t("working"))
        self.status.configure(text=self._t("working_status"), fg=CYAN)
        self.log.configure(state="normal")
        self.log.insert("end", "\n" + self._t("running") % " | ".join(inputs) + "\n", "muted")
        self.log.configure(state="disabled")

        def work():
            try:
                r = converter.convert(inputs, out, start,
                                      self.xpl_var.get() and not exporting, self.wt_var.get() and not exporting,
                                      log=lambda m: self.log_queue.put(("muted", m)),
                                      direction=("from-aurixon" if exporting else "to-aurixon"),
                                      target=(self.mode_var.get() if exporting else "vital"))
                self.log_queue.put(("ok", self._t("done") % (r["presets"], r["wavetables"], r["xpl"])))
                self.log_queue.put(("ok", self._t("zip") % r["zip"]))
                self.log_queue.put(("ok", self._t("export_hint") if exporting else self._t("copy_hint")))
                self.after(0, lambda: self.status.configure(text=self._t("done_status"), fg=CYAN))
            except Exception as e:
                self.log_queue.put(("err", self._t("error") % str(e)))
                self.after(0, lambda: self.status.configure(text=self._t("error_status"), fg="#ff8f8f"))
            finally:
                self.after(0, self._done)

        threading.Thread(target=work, daemon=True).start()

    def _done(self):
        self.busy = False
        self.go_btn.configure(state="normal", text=self._t("convert"))


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
