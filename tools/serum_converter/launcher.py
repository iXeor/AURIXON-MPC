#!/usr/bin/env python3
"""Single entry point for the frozen binary: GUI by default, CLI when arguments are given.

Examples:
    AURIXON-Preset-Converter                       -> opens the GUI
    AURIXON-Preset-Converter --gui                 -> opens the GUI explicitly
    AURIXON-Preset-Converter --help                -> CLI help
    AURIXON-Preset-Converter "samples" --out "out" --no-mpc-presets
"""
from __future__ import annotations

import sys


def main():
    args = sys.argv[1:]
    if args and args[0] == "--gui":
        args = args[1:]
        if not args:
            import gui
            gui.main()
            return 0
    if args:
        import converter
        return converter.main(args)
    import gui
    gui.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
