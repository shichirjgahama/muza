@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install pyinstaller
pyinstaller --noconsole --onefile --name muza --collect-submodules muza main.py
echo Готово: dist\muza.exe
pause
