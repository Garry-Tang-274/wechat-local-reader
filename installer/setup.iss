#define Product "微信本地读取"
[Setup]
AppId={{14A25BCE-FA2C-4098-919C-8CF9D95E285A}
AppName={#Product}
AppVersion=0.1.0
AppPublisher=WeChat Local Reader contributors
AppPublisherURL=https://github.com/Garry-Tang-274/wechat-local-reader
DefaultDirName={localappdata}\Programs\WeChatLocalReader
DefaultGroupName={#Product}
DisableProgramGroupPage=yes
AllowNoIcons=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
OutputDir=..\out
OutputBaseFilename=WeChat-Local-Reader-Setup-x64
UninstallDisplayIcon={app}\python\python.exe
CloseApplications=no
[Messages]
SetupWindowTitle=安装 · {#Product}
WelcomeLabel1=欢迎安装微信本地读取
SelectDirLabel3=程序会把只读工具和独立运行环境安装到下列文件夹。
ReadyLabel1=准备安装
FinishedHeadingLabel=微信本地读取已安装
FinishedLabel=下一步：在本机配置账号授权，并把只读工具连接到 Codex。
ButtonNext=下一步(&N) >
ButtonBack=< 上一步(&B)
ButtonCancel=取消
ButtonInstall=安装(&I)
ButtonFinish=完成(&F)
[Files]
Source: "..\build\stage\*"; DestDir: "{app}"; Excludes: "__pycache__,*.pyc"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{group}\配置微信读取"; Filename: "{app}\python\python.exe"; Parameters: "-B -X utf8 ""{app}\app\onboard.py"" setup"; WorkingDir: "{app}"
Name: "{group}\用 ChatGPT 读微信"; Filename: "{app}\python\python.exe"; Parameters: "-B -X utf8 ""{app}\app\onboard.py"" start"; WorkingDir: "{app}"
Name: "{group}\离线样例自检"; Filename: "{app}\python\python.exe"; Parameters: "-B -X utf8 ""{app}\app\onboard.py"" demo"; WorkingDir: "{app}"
Name: "{group}\撤销读取授权"; Filename: "{app}\python\python.exe"; Parameters: "-B -X utf8 ""{app}\app\onboard.py"" revoke"; WorkingDir: "{app}"
[Run]
Filename: "{app}\python\python.exe"; Parameters: "-B -X utf8 ""{app}\app\onboard.py"" setup"; Description: "现在配置本地读取（可稍后从开始菜单打开）"; Flags: postinstall nowait skipifsilent
[UninstallRun]
Filename: "{app}\python\python.exe"; Parameters: "-B -X utf8 ""{app}\app\onboard.py"" uninstall"; Flags: runhidden waituntilterminated; RunOnceId: "UnregisterReader"
[UninstallDelete]
Type: files; Name: "{app}\client\bin\codex.exe"
Type: files; Name: "{app}\client\bin\codex-code-mode-host.exe"
Type: files; Name: "{app}\client\codex-path\rg.exe"
Type: files; Name: "{app}\client\codex-resources\codex-command-runner.exe"
Type: files; Name: "{app}\client\codex-resources\codex-windows-sandbox-setup.exe"
Type: files; Name: "{app}\client\codex-package.json"
Type: dirifempty; Name: "{app}\client\bin"
Type: dirifempty; Name: "{app}\client\codex-path"
Type: dirifempty; Name: "{app}\client\codex-resources"
Type: dirifempty; Name: "{app}\client"



