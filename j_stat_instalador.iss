#define MyAppName "j_stat"
#define MyAppVersion "0.0.4"

[Setup]
AppId={{B1E87919-52E6-4F48-9BE1-972725C9E7CA}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=STAT_G
DefaultDirName={localappdata}\Programs\j_stat
DefaultGroupName=j_stat
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist\{#MyAppVersion}
OutputBaseFilename=j_stat_instalador
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\j_stat.exe
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "dist\{#MyAppVersion}\j_stat.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\j_stat"; Filename: "{app}\j_stat.exe"
Name: "{autodesktop}\j_stat"; Filename: "{app}\j_stat.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Run]
Filename: "{app}\j_stat.exe"; Description: "Abrir j_stat"; Flags: nowait postinstall skipifsilent
