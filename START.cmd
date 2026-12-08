@echo off
cd /d "%~dp0"
if not exist temp mkdir temp
set "TEMP=%CD%\temp"
set "TMP=%TEMP%"
set "PYTHONDONTWRITEBYTECODE=1"
set "HF_HUB_OFFLINE=1"
set "TRANSFORMERS_OFFLINE=1"
python -B pixel_app.py
