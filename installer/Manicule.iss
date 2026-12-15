#define AppName "Manicule"
#ifndef AppVersion
#define AppVersion "1.2.0"
#endif

[Setup]
AppId={{B7E3A1D2-4C58-4F0B-9A7E-5D2C6F1E8A34}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=VNyMay
AppPublisherURL=https://github.com/VNyMay/Manicule
AppSupportURL=https://github.com/VNyMay/Manicule/issues
AppCopyright=Copyright (c) 2026 VNyMay
VersionInfoCompany=VNyMay
VersionInfoDescription=Manicule Setup
VersionInfoProductName=Manicule
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=Manicule-Setup
SetupIconFile=..\studio\icon.ico
UninstallDisplayIcon={app}\studio\icon.ico
UninstallDisplayName={#AppName}
WizardStyle=modern
WizardImageFile=build\wizard-large.bmp
WizardSmallImageFile=build\wizard-small.bmp
LicenseFile=..\LICENSE
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
CloseApplications=force
ShowLanguageDialog=no
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[InstallDelete]
Type: files; Name: "{autoprograms}\Essay Builder.lnk"
Type: files; Name: "{autodesktop}\Essay Builder.lnk"
Type: files; Name: "{app}\Essay Builder.pyw"
Type: files; Name: "{app}\python\Essay Builder.exe"
Type: files; Name: "{app}\studio\flow.js"
Type: files; Name: "{app}\studio\starters\*.png"
Type: filesandordirs; Name: "{app}\studio\tests"
Type: filesandordirs; Name: "{app}\studio\sample\Demo Essay"
Type: filesandordirs; Name: "{app}\studio\editor-src"
Type: filesandordirs; Name: "{app}\python\Lib\site-packages\onnxruntime"
Type: filesandordirs; Name: "{app}\python\Lib\site-packages\numpy"
Type: filesandordirs; Name: "{app}\python\Lib\site-packages\numpy.libs"
Type: filesandordirs; Name: "{app}\python\Lib\site-packages\networkx"
Type: filesandordirs; Name: "{app}\python\Lib\site-packages\pymupdf_layout"

[Files]
Source: "build\app\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\python\Manicule.exe"; Parameters: """{app}\Manicule.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\studio\icon.ico"; AppUserModelID: "VNyMay.Manicule"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\python\Manicule.exe"; Parameters: """{app}\Manicule.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\studio\icon.ico"; AppUserModelID: "VNyMay.Manicule"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.manicule"; ValueType: string; ValueName: ""; ValueData: "Manicule.Essay"; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\.manicule\OpenWithProgids"; ValueType: string; ValueName: "Manicule.Essay"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\.eb"; ValueType: string; ValueName: ""; ValueData: "Manicule.Essay"; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\.eb\OpenWithProgids"; ValueType: string; ValueName: "Manicule.Essay"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\Manicule.Essay"; ValueType: string; ValueName: ""; ValueData: "Manicule document"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Manicule.Essay\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\studio\icon.ico"
Root: HKA; Subkey: "Software\Classes\Manicule.Essay\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\python\Manicule.exe"" ""{app}\Manicule.pyw"" ""%1"""
Root: HKA; Subkey: "Software\Classes\Applications\Manicule.exe\SupportedTypes"; ValueType: string; ValueName: ".manicule"; ValueData: ""; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Applications\Manicule.exe\SupportedTypes"; ValueType: string; ValueName: ".eb"; ValueData: ""

[Run]
Filename: "{app}\python\Manicule.exe"; Parameters: """{app}\Manicule.pyw"""; WorkingDir: "{app}"; Description: "Start {#AppName}"; Flags: postinstall nowait skipifsilent
Filename: "{app}\python\Manicule.exe"; Parameters: """{app}\Manicule.pyw"""; WorkingDir: "{app}"; Flags: nowait; Check: Relaunch

[UninstallDelete]
Type: filesandordirs; Name: "{app}\engine\fonts"
Type: filesandordirs; Name: "{app}\engine\cache"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\engine\__pycache__"
Type: filesandordirs; Name: "{app}\engine\lib\__pycache__"
Type: filesandordirs; Name: "{app}\engine\lib\kits\__pycache__"
Type: filesandordirs; Name: "{app}\studio\__pycache__"

[Code]
function HasBrowser(): Boolean;
var
  Roots: array of String;
  I: Integer;
begin
  Result := False;
  SetArrayLength(Roots, 3);
  Roots[0] := ExpandConstant('{commonpf}');
  Roots[1] := ExpandConstant('{commonpf32}');
  Roots[2] := ExpandConstant('{localappdata}');
  for I := 0 to 2 do
    if FileExists(Roots[I] + '\Google\Chrome\Application\chrome.exe') or
       FileExists(Roots[I] + '\Microsoft\Edge\Application\msedge.exe') then
    begin
      Result := True;
      Exit;
    end;
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if not HasBrowser() then
    MsgBox('Manicule needs Google Chrome or Microsoft Edge. Install one of them after this setup and Manicule will find it.', mbInformation, MB_OK);
end;

function Relaunch(): Boolean;
begin
  Result := ExpandConstant('{param:RELAUNCH|0}') = '1';
end;
