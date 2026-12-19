; Forgehand v3 安装脚本（Inno Setup 7）
#define MyAppName "Forgehand v3"
#define MyAppVersion "3.0.0-dev.8"
#define MyAppPublisher "fd-tz"
#define MyAppExeName "Forgehand.Host.exe"

[Setup]
AppId={{7F2D8B8E-0C2A-4B8E-9D62-4A5E3B7A1C31}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\ForgehandV3
DefaultGroupName=Forgehand v3
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
SetupIconFile=..\..\packaging\forgehand.ico
OutputDir=..\dist
OutputBaseFilename=Forgehand-v3-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\win-x64\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Forgehand v3"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Forgehand v3"; Filename: "{app}\{#MyAppExeName}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "启动 Forgehand v3"; Flags: nowait postinstall skipifsilent
