[Setup]
AppId=FolioKindleDesk
AppName=Folio 页间
AppVersion={#Version}
AppPublisher=Folio contributors
AppPublisherURL=https://github.com/Dongmei6661/folio-kindle
AppSupportURL=https://github.com/Dongmei6661/folio-kindle/issues
DefaultDirName={localappdata}\Programs\FolioKindle
DefaultGroupName=Folio 页间
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableDirPage=yes
DisableProgramGroupPage=yes
AllowNoIcons=yes
SetupIconFile={#Stage}\Folio.ico
UninstallDisplayIcon={app}\Folio.exe
OutputBaseFilename=Folio-{#Version}-Windows-x64-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=no
RestartApplications=no

[Languages]
Name: "zh"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "{#Stage}\dist\Folio\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Folio 页间"; Filename: "{app}\Folio.exe"
Name: "{group}\页间设置"; Filename: "{app}\Folio.exe"; Parameters: "--settings"
Name: "{userdesktop}\Folio 页间"; Filename: "{app}\Folio.exe"; Check: not WizardNoIcons

[Run]
Filename: "{app}\Folio.exe"; Description: "{cm:LaunchProgram,Folio 页间}"; Flags: nowait postinstall skipifsilent
