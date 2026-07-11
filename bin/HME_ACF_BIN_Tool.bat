@echo off
chcp 65001 >nul
cd /d "%~dp0"
python acfmerge_gui.py
pause
