#!/usr/bin/env python3
"""GUI entry point for the frozen converter binary.

This entry point is built with PyInstaller in --windowed mode, so double-clicking
AURIXON-Preset-Converter(.exe) / opening the .app shows the GUI directly without
a console window.  The separate AURIXON-Preset-Converter-CLI binary (built from
converter.py with --console) provides the command line interface.
"""
from __future__ import annotations

import sys


def _attach_windows_console():
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        if k.AttachConsole(-1):  # ATTACH_PARENT_PROCESS
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            for name, handle in (("stdout", -11), ("stderr", -12)):
                h = k.GetStdHandle(handle)
                if h not in (0, -1):
                    setattr(sys, name, open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1))
    except Exception:
        pass


def _ensure_cli_stdio():
    """Windowed builds (.app / --windowed) can have stdout/stderr = None.

    argparse --help and CLI output then fail silently with exit code 1.  Reopen
    a console/tty when possible and fall back to os.devnull so CLI mode always
    exits cleanly on every platform (including CI smoke tests).
    """
    if sys.stdout is not None and sys.stderr is not None:
        return
    stream = None
    if sys.platform.startswith("win"):
        _attach_windows_console()
    try:
        if not sys.platform.startswith("win"):
            stream = open("/dev/tty", "w", encoding="utf-8", errors="replace", buffering=1)
    except Exception:
        stream = None
    if stream is None:
        import os
        try:
            stream = open(os.devnull, "w", encoding="utf-8")
        except Exception:
            return
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def main():
    args = sys.argv[1:]
    if args and args[0] == "--gui":
        args = args[1:]
    if args:
        _ensure_cli_stdio()
        import converter
        return converter.main(args)
    import gui
    gui.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
