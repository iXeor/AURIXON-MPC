@echo off
cd /d "%~dp0"
echo Usage: python converter.py "path\\to\\presets" --out "path\\to\\output" --xpl-start 16
python converter.py %*
pause
