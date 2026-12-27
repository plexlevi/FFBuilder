; Inno Setup script for FFBuilder

#ifndef AppName
  #define AppName "FFBuilder"
#endif

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

#ifndef AppVersionNumeric
  #define AppVersionNumeric "1.0.0.0"
#endif

#ifndef AppSource
  #define AppSource "..\..\dist\FFBuilder"
#endif

#ifndef OutputDir
  #define OutputDir "..\..\dist"
#endif

#ifndef SetupIcon
  #define SetupIcon "..\..\assets\icons\app.ico"
#endif

[Setup]
AppId={{4F9D77B5-9D8B-45FA-9E11-3E728C0E2A01}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=FFBuilder
AppPublisherURL=https://github.com/plexlevi/FFBuilder
AppSupportURL=https://github.com/plexlevi/FFBuilder
AppUpdatesURL=https://github.com/plexlevi/FFBuilder/releases
VersionInfoVersion={#AppVersionNumeric}
VersionInfoProductVersion={#AppVersionNumeric}
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} Setup
VersionInfoCompany=FFBuilder
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir={#OutputDir}
OutputBaseFilename={#AppName}-{#AppVersion}-windows-setup
SetupIconFile={#SetupIcon}
UninstallDisplayIcon={app}\{#AppName}.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
; x64compatible = native x64 Windows + Windows 11 on ARM (x64 emulation).
; Plain "x64" in Inno Setup 6.3+ means strictly x64 OS and rejects ARM64 Windows 11.
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop icon"; GroupDescription: "Additional icons:"

[Files]
Source: "{#AppSource}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
