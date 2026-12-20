#!/usr/bin/env python3
"""GUI entry point for the frozen converter binary.

This entry point is built with PyInstaller in --windowed mode, so double-clicking
AURIXON-Preset-Converter(.exe) / opening the .app shows the GUI directly without
a console window.  The separate AURIXON-Preset-Converter-CLI binary (built from
converter.py with --console) provides the command line interface.
"""
from __future__ import annotations

import sys


def main():
    args = sys.argv[1:]
    if args and args[0] == "--gui":
        args = args[1:]
    # Ignore accidental command-line arguments in the windowed build: the CLI
    # has its own console binary; always open the GUI here.
    import gui
    gui.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
