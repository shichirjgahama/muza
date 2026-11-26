; Установщик (Inno Setup, https://jrsoftware.org/isinfo.php): сначала запустите build_exe.bat
[Setup]
AppName=muza
AppVersion=0.1
DefaultDirName={autopf}\muza
DefaultGroupName=muza
OutputBaseFilename=muza-Setup
Compression=lzma
SolidCompression=yes

[Files]
Source: "dist\muza.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\muza"; Filename: "{app}\muza.exe"
Name: "{autodesktop}\muza"; Filename: "{app}\muza.exe"
