; Installatore di AudioLab - AudioOptimizer per Windows (Inno Setup 6).
;
; Si compila nella compilazione automatica, dopo che la cartella dist\AudioOptimizer
; (base + cartella app) è pronta:
;   ISCC.exe /DVersione=1.9 installatore\AudioOptimizer.iss
;
; Installa nella cartella dell'utente (AppData\Local\Programs), senza chiedere i
; permessi di amministratore: così il pulsante Aggiorna del programma può
; sostituire la cartella app. I file audio, i preset e le impostazioni dell'utente
; non si toccano, né installando né disinstallando.

#ifndef Versione
  #define Versione "0.0"
#endif

[Setup]
AppId={{38F3DBF0-6529-412B-9572-D1E3009F001A}
AppName=AudioLab AudioOptimizer
AppVersion={#Versione}
AppVerName=AudioLab AudioOptimizer {#Versione}
AppPublisher=AudioLab
AppPublisherURL=https://github.com/paolopapinutto-rgb/AudioLab-AudioOptimizer
AppSupportURL=https://github.com/paolopapinutto-rgb/AudioLab-AudioOptimizer/releases
SourceDir=..
DefaultDirName={localappdata}\Programs\AudioLab AudioOptimizer
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=.
OutputBaseFilename=AudioOptimizer_Setup
SetupIconFile=assets\icona\icona.ico
UninstallDisplayIcon={app}\AudioOptimizer.exe
UninstallDisplayName=AudioLab AudioOptimizer
LicenseFile=LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; una base nuova sostituisce del tutto quella vecchia (niente librerie avanzate)
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\app"

[Files]
Source: "dist\AudioOptimizer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "LEGGIMI.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "src\Guida_AudioOptimizer.pdf"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\AudioLab AudioOptimizer"; Filename: "{app}\AudioOptimizer.exe"
Name: "{autoprograms}\Guida di AudioOptimizer"; Filename: "{app}\Guida_AudioOptimizer.pdf"
Name: "{autodesktop}\AudioLab AudioOptimizer"; Filename: "{app}\AudioOptimizer.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\AudioOptimizer.exe"; Description: "{cm:LaunchProgram,AudioLab AudioOptimizer}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; cartelle create dal pulsante Aggiorna
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\app_precedente"
