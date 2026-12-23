#define AppName "M-PESA Analytics Pro"
#define AppVersion "1.0.0"
#define AppPublisher "M-PESA Analytics Pro"
#define AppExe "M-PESA-Analytics-Pro.exe"

[Setup]
AppId={{A7C93D11-6F5E-4C82-9B27-8D4A1F630921}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\M-PESA Analytics Pro
DefaultGroupName=M-PESA Analytics Pro
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=installer_output
OutputBaseFilename=M-PESA-Analytics-Pro-Setup-1.0.0
ArchitecturesInstallIn64BitMode=x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\M-PESA-Analytics-Pro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\M-PESA Analytics Pro"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{autodesktop}\M-PESA Analytics Pro"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch M-PESA Analytics Pro"; Flags: postinstall nowait skipifsilent
