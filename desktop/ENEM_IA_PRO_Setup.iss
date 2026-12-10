#define MyAppName "ENEM IA PRO"
#define MyAppVersion "2.2.0"
#define MyAppPublisher "Kaio - ENEM IA PRO"
#define MyAppExeName "ENEM_IA_PRO.exe"

[Setup]
AppId={{8E94D7C1-5F2A-4B89-9E71-20261210ENEM}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\ENEM IA PRO
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
OutputDir=..\dist\ENEM_IA_PRO_Windows
OutputBaseFilename=ENEM_IA_PRO_Setup
SetupIconFile=..\static\icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "portuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Area de Trabalho"; GroupDescription: "Atalhos:"; Flags: checkedonce

[Files]
Source: "..\dist\ENEM_IA_PRO\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "Abrir ENEM IA PRO (Sem Bloqueio).bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "Abrir ENEM IA PRO (Sem Janela CMD).vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\enem_app_native.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\enem_core.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\db.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\static\*"; DestDir: "{app}\static"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\ENEM IA PRO"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\static\icon.ico"
Name: "{group}\ENEM IA PRO (Modo Seguro Windows)"; Filename: "{app}\Abrir ENEM IA PRO (Sem Janela CMD).vbs"; IconFilename: "{app}\static\icon.ico"
Name: "{autodesktop}\ENEM IA PRO"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\static\icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir ENEM IA PRO agora"; Flags: nowait postinstall skipifsilent
