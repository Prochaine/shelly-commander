@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -c "import curses" 2>nul || python -m pip install windows-curses
python shelly_commander.py
