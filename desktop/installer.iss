; Установщик (Inno Setup, https://jrsoftware.org/isinfo.php): сначала запустите build_exe.bat
[Setup]
AppName=PyMusic Wave
AppVersion=1.0
DefaultDirName={autopf}\PyMusic Wave
DefaultGroupName=PyMusic Wave
OutputBaseFilename=PyMusicWave-Setup
Compression=lzma
SolidCompression=yes

[Files]
Source: "dist\PyMusicWave.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\PyMusic Wave"; Filename: "{app}\PyMusicWave.exe"
Name: "{autodesktop}\PyMusic Wave"; Filename: "{app}\PyMusicWave.exe"
