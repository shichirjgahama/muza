@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONPATH=%~dp0..
python -m unittest discover -s tests -v
pause
