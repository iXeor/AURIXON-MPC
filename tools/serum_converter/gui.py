#!/usr/bin/env python3
"""AURIXON Preset Converter - MPC-styled local GUI (Tkinter, no web server)."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import converter

BG = "#080d12"
PANEL = "#0f1a21"
PANEL2 = "#0b1319"
BORDER = "#273b45"
CYAN = "#63e6df"
VIOLET = "#b9a7ff"
TEXT = "#eef6f8"
MUTED = "#9bb0ba"
FONT = "Bahnschrift"
MONO = "Consolas"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AURIXON — Preset Converter")
        self.configure(bg=BG)
        self.geometry("980x700")
        self.minsize(860, 600)
        self.log_queue: queue.Queue = queue.Queue()
        self.busy = False
        self._build()
        self.after(120, self._drain)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    # ---------- helpers ----------
    def _label(self, parent, text, fg=TEXT, bg=BG, size=10, weight="normal", mono=False):
        return tk.Label(parent, text=text, fg=fg, bg=bg, font=(MONO if mono else FONT, size, weight),
                        anchor="w", justify="left")

    def _entry(self, parent, var):
        e = tk.Entry(parent, textvariable=var, bg=PANEL2, fg=TEXT, insertbackground=CYAN,
                     relief="flat", highlightthickness=1, highlightbackground=BORDER,
                     highlightcolor=CYAN, font=(FONT, 10))
        return e

    def _button(self, parent, text, cmd, primary=False, width=16):
        b = tk.Button(parent, text=text, command=cmd, width=width, relief="flat", cursor="hand2",
                      font=(FONT, 10, "bold" if primary else "normal"), bd=0,
                      bg=CYAN if primary else PANEL, fg=BG if primary else TEXT,
                      activebackground=VIOLET, activeforeground=BG, highlightthickness=1,
                      highlightbackground=CYAN if primary else BORDER, padx=10, pady=7)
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
        tk.Label(header, text="AURIXON", fg=CYAN, bg=BG, font=(FONT, 22, "bold")).pack(side="left")
        tk.Label(header, text="  PRESET CONVERTER", fg=TEXT, bg=BG, font=(FONT, 22)).pack(side="left")
        tk.Label(header, text="LOCAL / OFFLINE", fg=VIOLET, bg=BG, font=(FONT, 9, "bold")).pack(side="right", pady=(10, 0))
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=28)
        tabs = tk.Frame(self, bg=BG)
        tabs.pack(fill="x", padx=28, pady=(10, 12))
        for t, on in (("CONVERT", True), ("PACKAGE", False), ("INSTALL", False)):
            tk.Label(tabs, text=t, fg=CYAN if on else MUTED, bg=BG, font=(FONT, 9, "bold"),
                     padx=0).pack(side="left", padx=(0, 28))
            if on:
                tk.Frame(tabs, bg=CYAN, height=2, width=70).place(x=0, y=20)

        # source
        src = self._panel(self, "01  SOURCE  —  Serum 1 .fxp / Serum 2 .SerumPreset / Vital .vital / wavetable .wav")
        src.pack(fill="x", padx=28, pady=(0, 12))
        self.src_var = tk.StringVar(value=str(converter.WORKSPACE / "samples") if (converter.WORKSPACE / "samples").exists() else "")
        row = tk.Frame(src, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(0, 12))
        self._entry(row, self.src_var).pack(side="left", fill="x", expand=True, ipady=7)
        self._button(row, "BROWSE FOLDER", self.pick_source, width=17).pack(side="left", padx=(8, 0))
        self._button(row, "BROWSE FILES", self.pick_files, width=15).pack(side="left", padx=(6, 0))

        # output + options
        opt = self._panel(self, "02  OUTPUT  —  auto-packaged folder + ZIP for copying to the MPC")
        opt.pack(fill="x", padx=28, pady=(0, 12))
        self.out_var = tk.StringVar(value=str(converter.DEFAULT_OUT))
        orow = tk.Frame(opt, bg=PANEL)
        orow.pack(fill="x", padx=16, pady=(0, 10))
        self._entry(orow, self.out_var).pack(side="left", fill="x", expand=True, ipady=7)
        self._button(orow, "OUTPUT FOLDER", self.pick_out, width=17).pack(side="left", padx=(8, 0))
        row2 = tk.Frame(opt, bg=PANEL)
        row2.pack(fill="x", padx=16, pady=(0, 12))
        self.xpl_var = tk.BooleanVar(value=True)
        self.wt_var = tk.BooleanVar(value=True)
        self.zip_var = tk.BooleanVar(value=True)
        for text, var in (("MPC XPL preset-list mount", self.xpl_var),
                          ("Convert WAV wavetables (full frames)", self.wt_var),
                          ("ZIP package", self.zip_var)):
            tk.Checkbutton(row2, text=text, variable=var, bg=PANEL, fg=TEXT, selectcolor=PANEL2,
                           activebackground=PANEL, activeforeground=CYAN, font=(FONT, 9),
                           highlightthickness=0, bd=0).pack(side="left", padx=(0, 18))
        self.start_var = tk.StringVar(value="16")
        tk.Label(row2, text="XPL start #", fg=MUTED, bg=PANEL, font=(FONT, 9)).pack(side="left", padx=(4, 4))
        tk.Spinbox(row2, from_=1, to=999, textvariable=self.start_var, width=5, bg=PANEL2, fg=TEXT,
                   buttonbackground=PANEL, relief="flat", highlightthickness=1, highlightbackground=BORDER,
                   font=(FONT, 9)).pack(side="left")

        # action
        act = tk.Frame(self, bg=BG)
        act.pack(fill="x", padx=28, pady=(2, 10))
        self.go_btn = self._button(act, "CONVERT + PACKAGE  ▸", self.start, primary=True, width=24)
        self.go_btn.pack(side="left", ipady=3)
        self.open_btn = self._button(act, "OPEN OUTPUT", self.open_output, width=13)
        self.open_btn.pack(side="left", padx=(10, 0))
        self.status = tk.Label(act, text="READY", fg=MUTED, bg=BG, font=(FONT, 9, "bold"))
        self.status.pack(side="right", pady=(8, 0))

        # log
        logf = self._panel(self, "03  LOG")
        logf.pack(fill="both", expand=True, padx=28, pady=(0, 12))
        self.log = tk.Text(logf, bg=PANEL2, fg=TEXT, insertbackground=CYAN, relief="flat",
                           highlightthickness=1, highlightbackground=BORDER, font=(MONO, 9),
                           wrap="word", height=10, padx=12, pady=10)
        self.log.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        self.log.tag_configure("ok", foreground=CYAN)
        self.log.tag_configure("err", foreground="#ff8f8f")
        self.log.tag_configure("muted", foreground=MUTED)
        self.log.insert("end", "[ready] select a source folder or files, then CONVERT + PACKAGE.\n", "muted")
        self.log.configure(state="disabled")

    # ---------- actions ----------
    def pick_source(self):
        p = filedialog.askdirectory(initialdir=self.src_var.get() or str(converter.WORKSPACE))
        if p:
            self.src_var.set(p)

    def pick_files(self):
        ps = filedialog.askopenfilenames(initialdir=self.src_var.get() or str(converter.WORKSPACE),
                                         filetypes=[("Serum / Vital presets", "*.SerumPreset *.fxp *.vital"),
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
            messagebox.showinfo("AURIXON", "Output folder does not exist yet.")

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
            messagebox.showwarning("AURIXON", "Choose a source folder or files first.")
            return
        inputs = [x.strip() for x in raw.split(";") if x.strip()]
        out = Path(self.out_var.get().strip() or str(converter.DEFAULT_OUT))
        try:
            start = int(self.start_var.get())
        except Exception:
            start = 16
        self.busy = True
        self.go_btn.configure(state="disabled", text="CONVERTING…")
        self.status.configure(text="WORKING", fg=CYAN)
        self.log.configure(state="normal")
        self.log.insert("end", "\n— " + " | ".join(inputs) + " —\n", "muted")
        self.log.configure(state="disabled")

        def work():
            try:
                r = converter.convert(inputs, out, start, self.xpl_var.get(), self.wt_var.get(),
                                      log=lambda m: self.log_queue.put(("muted", m)))
                if self.zip_var.get() and r.get("zip") and Path(r["zip"]).exists():
                    pass
                self.log_queue.put(("ok", "DONE: %d presets, %d wavetables, %d XPL" % (r["presets"], r["wavetables"], r["xpl"])))
                self.log_queue.put(("ok", "ZIP: " + r["zip"]))
                self.log_queue.put(("ok", "Copy the ZIP contents into the AURIXON plugin folder on the MPC."))
                self.after(0, lambda: self.status.configure(text="DONE", fg=CYAN))
            except Exception as e:
                self.log_queue.put(("err", "ERROR: " + str(e)))
                self.after(0, lambda: self.status.configure(text="ERROR", fg="#ff8f8f"))
            finally:
                self.after(0, self._done)

        threading.Thread(target=work, daemon=True).start()

    def _done(self):
        self.busy = False
        self.go_btn.configure(state="normal", text="CONVERT + PACKAGE  ▸")


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
