; Installer ARTISt Converter (Inno Setup 6)
; Jalankan build.bat dulu, lalu compile file ini. Hasil: installer\ARTISt_Converter_Setup_<versi>.exe

#define AppName "ARTISt Converter"
#define AppVersion "2.0.0"
#define AppExe "ARTISt_Converter.exe"
#ifndef SourceFolder
  #define SourceFolder "dist\ARTISt_Converter"
#endif

[Setup]
AppId={{7D0B6C52-3E0B-4C0E-9A55-5B1E2C8F4A21}
AppName={#AppName}
AppVersion={#AppVersion}
; Dipasang per pengguna: tanpa hak admin, dan aplikasi bisa menulis config/logs di foldernya
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\{#AppName}
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
SetupIconFile=resources\icons\owl.ico
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=installer
OutputBaseFilename=ARTISt_Converter_Setup_{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[Files]
; Pengaturan, log, dan output milik pembuat build tidak boleh ikut terbagikan
Source: "{#SourceFolder}\*"; DestDir: "{app}"; Excludes: "\config,\logs,\output"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
