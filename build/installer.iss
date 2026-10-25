; Inno Setup script for Music Toolbox.
; Build after PyInstaller:  iscc /DAppVersion=0.1.0 build\installer.iss
; Output: dist\MusicToolbox-Setup-{version}.exe

#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#define AppName "Music Toolbox"
#define AppExe "MusicToolbox.exe"
#define SourceDir "..\dist\MusicToolbox"

[Setup]
AppId={{7D2E6E0B-4C4A-4E8C-9D0A-5B9F0F7C1A21}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Music Toolbox
DefaultDirName={autopf}\Music Toolbox
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=..\dist
OutputBaseFilename=MusicToolbox-Setup-{#AppVersion}
SetupIconFile=icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
; The per-user data folder (%LOCALAPPDATA%\MusicToolbox: binaries, settings, log)
; is deliberately NOT touched on uninstall.

[Languages]
Name: "ukrainian"; MessagesFile: "compiler:Languages\Ukrainian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#StringChange(AppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
