; Inno Setup script for PageTone. Compiled by the GitHub Actions build (.github/workflows/build.yml).
;
; PageTone is not frozen into an .exe. The installer copies the program files (dist\PageTone, made by
; "python release.py package VERSION"), then runs Setup.bat /installer, which installs a private Python,
; the packages (with NVIDIA GPU support when an NVIDIA card is found) and the voice model. That needs
; an internet connection and takes a few minutes the first time; updates reuse what is already there.

#ifndef MyAppVersion
#define MyAppVersion "1.0.0"
#endif

[Setup]
AppName=PageTone
; AppId identifies the program to Windows. Keep this value forever: a new installer with the same AppId
; replaces the installed version instead of installing beside it. Only the opening brace is doubled.
; PageTone's own ID: not the same as OSC Player's or Protocol Hub's, so the apps install side by side.
AppId={{1D2D17FD-8756-40D5-9B49-66CBF05F3C1A}
AppVersion={#MyAppVersion}
AppVerName=PageTone {#MyAppVersion}
AppPublisher=Steveri-Things
AppPublisherURL=https://github.com/Steveri-Things/PageTone
DefaultDirName={localappdata}\Programs\PageTone
DefaultGroupName=PageTone
OutputDir=installer
OutputBaseFilename=PageTone-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\assets\pagetone.ico
SetupIconFile=assets\pagetone.ico
; Python, the packages and the voice model are downloaded during setup (up to about 2.5 GB with GPU support).
ExtraDiskSpaceRequired=2684354560
; Dark installer with the PageTone icon, made by packaging/make_images.py.
; Needs Inno Setup 6.6 or newer (the GitHub Actions build installs it); older versions get the standard look.
#if VER >= EncodeVer(6, 6, 0)
#pragma message "Dark installer style with the PageTone pictures"
WizardStyle=modern dark
WizardImageFile=packaging\windows\wizard-image.png
WizardSmallImageFile=packaging\windows\wizard-small.png
WizardImageBackColor=$161412
WizardSmallImageBackColor=$161412
#else
#pragma message "Inno Setup is older than 6.6: standard installer style"
WizardStyle=modern
#endif

[Files]
Source: "dist\PageTone\*"; DestDir: "{app}"; Excludes: "pronunciations.txt"; Flags: recursesubdirs createallsubdirs ignoreversion
; the user's own pronunciation fixes are never overwritten by an update
Source: "dist\PageTone\pronunciations.txt"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "installer\PageTone-Manual-{#MyAppVersion}.pdf"; DestDir: "{app}"; DestName: "PageTone manual.pdf"; Flags: ignoreversion skipifsourcedoesntexist
Source: "installer\PageTone-Changelog-{#MyAppVersion}.pdf"; DestDir: "{app}"; DestName: "PageTone changelog.pdf"; Flags: ignoreversion skipifsourcedoesntexist

[InstallDelete]
; shortcuts from before the app was renamed
Type: files; Name: "{userdesktop}\Book2Audio.lnk"
Type: files; Name: "{usersendto}\Book2Audio.lnk"

[Icons]
Name: "{group}\PageTone"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\app\gui.py"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\pagetone.ico"
Name: "{autodesktop}\PageTone"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\app\gui.py"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\pagetone.ico"
Name: "{usersendto}\PageTone"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\app\gui.py"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\pagetone.ico"
Name: "{group}\PageTone manual"; Filename: "{app}\PageTone manual.pdf"; Check: ManualExists
Name: "{group}\PageTone changelog"; Filename: "{app}\PageTone changelog.pdf"; Check: ChangelogExists
Name: "{group}\Repair PageTone (run setup again)"; Filename: "{app}\Setup.bat"; WorkingDir: "{app}"; IconFilename: "{app}\assets\pagetone.ico"
Name: "{group}\Uninstall PageTone"; Filename: "{uninstallexe}"

[UninstallDelete]
; made by Setup.bat and by running the app, not by the installer
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\models"
Type: filesandordirs; Name: "{app}\app\__pycache__"
; the resume cache of unfinished conversions (settings and the log are kept)
Type: filesandordirs; Name: "{localappdata}\PageTone\work"

[Run]
Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\app\gui.py"""; WorkingDir: "{app}"; Description: "Launch PageTone"; Flags: postinstall nowait skipifsilent; Check: EngineInstalled

[Code]
function ManualExists: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\PageTone manual.pdf'));
end;

function ChangelogExists: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\PageTone changelog.pdf'));
end;

function EngineInstalled: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\.venv\Scripts\pythonw.exe')) and
            FileExists(ExpandConstant('{app}\models\kokoro-v1.0.onnx'));
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  Params: String;
begin
  if CurStep = ssPostInstall then
  begin
    WizardForm.StatusLabel.Caption := 'Installing Python, the voice engine and the voice model. This takes a few minutes the first time...';
    Params := '/c ""' + ExpandConstant('{app}') + '\Setup.bat" /installer"';
    if not Exec(ExpandConstant('{cmd}'), Params, ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, ResultCode)
       or (ResultCode <> 0) then
      MsgBox('PageTone was copied, but installing the voice engine did not finish (code ' + IntToStr(ResultCode) + ').' + #13#10#13#10 +
             'Check the internet connection, then run "Repair PageTone (run setup again)" from the Start menu.',
             mbError, MB_OK);
  end;
end;
