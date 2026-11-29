; Razer Lite installer (Inno Setup 6). Built by GitHub Actions; see .github/workflows/build.yml.
; Installs just for the current user, so it never asks for an admin password.

#ifndef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif
#define MyAppName "Razer Lite"
#define MyAppExe "Razer Lite.exe"

[Setup]
AppId={{6F1D2B7C-5A4E-4C1B-9E1A-52A3C0D7B1E4}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=devtmack
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=RazerLite-Setup
SetupIconFile=..\assets\razer-lite.ico
UninstallDisplayIcon={app}\{#MyAppExe}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Put a Razer Lite shortcut on my desktop"; Flags: unchecked

[Files]
Source: "..\dist\Razer Lite\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; This is what makes "Razer Lite" show up when you search the Start menu.
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Registry]
; The app adds this itself if you tick "Set my colors automatically when I log in".
; Listed here only so uninstalling removes it.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "RazerLite"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "Open Razer Lite now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Stop Razer Lite's own copy of OpenRGB (never a separate OpenRGB you installed yourself).
Filename: "powershell.exe"; Parameters: "-NoProfile -Command ""Get-Process OpenRGB -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like '{app}\*' }} | Stop-Process -Force"""; Flags: runhidden; RunOnceId: "StopHelper"

[UninstallDelete]
Type: filesandordirs; Name: "{userappdata}\RazerLite"
