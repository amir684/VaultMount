; Inno Setup script (https://jrsoftware.org/isinfo.php). Build the portable folder first (build.ps1),
; then compile this with ISCC.exe. Optional: put winfsp-*.msi next to this script to bundle WinFsp.
#define AppName "VaultMount"
#define AppVersion "1.1.1"
#define AppPublisher "Amir Yahud"
#define Dist "..\dist\VaultMount"

[Setup]
AppId={{7F4B1C2E-5A7D-4E0B-9C3A-VAULTMOUNT01}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\VaultMount.exe
OutputDir=..\dist
OutputBaseFilename=VaultMount-{#AppVersion}-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE

[Files]
Source: "{#Dist}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "config.json"
#ifexist "winfsp.msi"
Source: "winfsp.msi"; DestDir: "{tmp}"; Flags: deleteafterinstall
#endif

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\VaultMount.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\VaultMount.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Run]
#ifexist "winfsp.msi"
Filename: "msiexec.exe"; Parameters: "/i ""{tmp}\winfsp.msi"" /qn"; StatusMsg: "Installing WinFsp (drive mounting driver)..."; Check: not WinFspInstalled
#endif
Filename: "{app}\VaultMount.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
function WinFspInstalled: Boolean;
begin
  Result := RegKeyExists(HKLM, 'SOFTWARE\WOW6432Node\WinFsp');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and not WinFspInstalled then
    MsgBox('WinFsp is not installed. VaultMount will use the slower WebDAV mode until you install it from https://winfsp.dev', mbInformation, MB_OK);
end;
