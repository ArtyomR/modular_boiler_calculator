; Установщик Modular Boiler Calculator (демо-версия 2 — файл цен на Яндекс Диске; R-02: установщик, без автообновления).
; Сборка: ISCC.exe installer\modular_boiler_calculator.iss (после PyInstaller-сборки dist\ModularBoilerCalculator).

[Setup]
AppId={{6A2C9F1E-4B7D-4E3A-9C58-2D1F0A7B5C64}}
AppName=Modular Boiler Calculator
AppVersion=1.1.0
AppVerName=Modular Boiler Calculator 1.1.0 (демонстрационная версия)
DefaultDirName={localappdata}\Programs\ModularBoilerCalculator
DefaultGroupName=Modular Boiler Calculator
OutputDir=..\installer_output
OutputBaseFilename=ModularBoilerCalculator-Setup-1.1.0
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
UninstallDisplayName=Modular Boiler Calculator (демо)
UninstallDisplayIcon={app}\ModularBoilerCalculator.exe

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительно:"; Flags: unchecked

[Files]
Source: "..\dist\ModularBoilerCalculator\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Modular Boiler Calculator"; Filename: "{app}\ModularBoilerCalculator.exe"
Name: "{group}\Удалить Modular Boiler Calculator"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Modular Boiler Calculator"; Filename: "{app}\ModularBoilerCalculator.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ModularBoilerCalculator.exe"; Description: "Запустить Modular Boiler Calculator"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
