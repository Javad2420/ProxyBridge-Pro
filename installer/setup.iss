[Setup]
AppName=ProxyNet
AppVersion=1.3.0
AppPublisher=Javad2420
DefaultDirName={autopf}\ProxyNet
DefaultGroupName=ProxyNet
UninstallDisplayIcon={app}\ProxyNet.exe
Compression=lzma2
SolidCompression=yes
OutputDir=..\release
OutputBaseFilename=ProxyNet-Setup-v1.3.0-Win64
SetupIconFile=..\assets\icon.ico
PrivilegesRequired=admin
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\ProxyNet\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\ProxyNet"; Filename: "{app}\ProxyNet.exe"
Name: "{userdesktop}\ProxyNet"; Filename: "{app}\ProxyNet.exe"; Tasks: desktopicon

[Run]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""sing-tun ({app}\_internal\assets\core\sing-box.exe)"""; Flags: runhidden waituntilterminated; StatusMsg: "Cleaning old firewall rules..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""ProxyNet sing-box Inbound"""; Flags: runhidden waituntilterminated; StatusMsg: "Updating Windows Firewall rule..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""ProxyNet sing-box Inbound"" dir=in action=allow program=""{app}\_internal\assets\core\sing-box.exe"" protocol=any profile=any enable=yes"; Flags: runhidden waituntilterminated; StatusMsg: "Allowing ProxyNet core in Windows Firewall..."
Filename: "{app}\ProxyNet.exe"; Description: "{cm:LaunchProgram,ProxyNet}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""ProxyNet sing-box Inbound"""; Flags: runhidden; RunOnceId: "RemoveProxyNetFirewallRule"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""sing-tun ({app}\_internal\assets\core\sing-box.exe)"""; Flags: runhidden; RunOnceId: "RemoveProxyNetLegacyFirewallRule"
