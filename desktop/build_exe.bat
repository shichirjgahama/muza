@echo off
cd /d "%~dp0"
pip install pyinstaller
set EXTRA=
if exist fonts set EXTRA=%EXTRA% --add-data "fonts;fonts"
set VLCDIR=%ProgramFiles%\VideoLAN\VLC
if exist "%VLCDIR%\libvlc.dll" (
  echo Найден VLC - кладу его внутрь программы
  set EXTRA=%EXTRA% --add-binary "%VLCDIR%\libvlc.dll;." --add-binary "%VLCDIR%\libvlccore.dll;." --add-data "%VLCDIR%\plugins;plugins"
) else (
  echo VLC не найден - программа соберётся без него (эквалайзер будет недоступен)
)
pyinstaller --noconsole --onefile --name PyMusicWave --collect-all yt_dlp %EXTRA% main.py
echo Готово: dist\PyMusicWave.exe
pause
