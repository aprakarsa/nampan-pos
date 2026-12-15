; Run: ISCC /DWork=<work folder> /DOut=<output folder> installer.iss
#define Version "1.0.0"

[Setup]
AppId={{6B0B1C52-5D0E-4C0B-9B7C-7A0F6C2E51D4}
AppName=Nampan POS
AppVersion={#Version}
AppVerName=Nampan POS {#Version}
DefaultDirName={autopf}\Nampan POS
DisableProgramGroupPage=yes
DisableDirPage=auto
DisableReadyPage=yes
PrivilegesRequired=lowest
AppMutex=NampanPOS-running
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir={#Out}
OutputBaseFilename=NampanPOS-Setup-{#Version}
SetupIconFile={#Work}\nampan.ico
UninstallDisplayIcon={app}\NampanPOS.exe
UninstallDisplayName=Nampan POS
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
VersionInfoVersion={#Version}
VersionInfoProductName=Nampan POS
VersionInfoDescription=Nampan POS Setup

[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Work}\dist\NampanPOS\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "licenses.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Nampan POS"; Filename: "{app}\NampanPOS.exe"
Name: "{autodesktop}\Nampan POS"; Filename: "{app}\NampanPOS.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\NampanPOS.exe"; Description: "{cm:LaunchProgram,Nampan POS}"; Flags: nowait postinstall skipifsilent
