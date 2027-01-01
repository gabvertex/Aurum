[Setup]
AppId=io.github.gabrieleforestieri0912-lab.aurum
AppName=Aurum
AppVersion={#AurumVersion}
VersionInfoVersion={#AurumVersion}
DefaultDirName={localappdata}\Programs\Aurum
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableDirPage=yes
OutputDir=..\dist
OutputBaseFilename=Aurum-Windows-x64
SetupIconFile=..\gui\aurum.ico
UninstallDisplayIcon={app}\Aurum.exe
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Files]
Source: "..\dist\Aurum\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Aurum"; Filename: "{app}\Aurum.exe"
Name: "{autodesktop}\Aurum"; Filename: "{app}\Aurum.exe"

[Run]
Filename: "{app}\Aurum.exe"; Description: "Avvia Aurum"; Flags: nowait postinstall skipifsilent
Filename: "{app}\Aurum.exe"; Flags: nowait skipifnotsilent
