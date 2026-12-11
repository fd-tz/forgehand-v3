# Forgehand v3 Windows 发布：C# 宿主 + C++ DLL + Python 引擎源码
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dotnet = $null
if (Get-Command dotnet -ErrorAction SilentlyContinue) { $dotnet = (Get-Command dotnet).Source }
elseif (Test-Path 'C:\Program Files\dotnet\dotnet.exe') { $dotnet = 'C:\Program Files\dotnet\dotnet.exe' }
else { throw '找不到 dotnet SDK' }
$out = Join-Path $root 'v3/dist/win-x64'
Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue
& $dotnet publish (Join-Path $root 'v3/Forgehand.Host/Forgehand.Host.csproj') `
    -c Release -r win-x64 --self-contained true -o $out
if ($LASTEXITCODE -ne 0) { throw 'C# 发布失败' }

$dll = Join-Path $root 'v3/Forgehand.Native/build/Release/Forgehand.Native.dll'
if (-not (Test-Path $dll)) { throw '缺少 Forgehand.Native.dll，先运行 v3/build_v3.ps1' }
Copy-Item $dll $out -Force
Copy-Item (Join-Path $root 'src') $out -Recurse -Force
New-Item -ItemType Directory (Join-Path $out 'v3') -Force | Out-Null
Copy-Item (Join-Path $root 'v3/engine') (Join-Path $out 'v3/engine') -Recurse -Force
Copy-Item (Join-Path $root 'plugins_market') $out -Recurse -Force
Copy-Item (Join-Path $root 'plugins_market.json') $out -Force
Copy-Item (Join-Path $root 'plugins_market.sig') $out -Force
Copy-Item (Join-Path $root 'config.example.json') $out -Force
Copy-Item (Join-Path $root 'README.md') $out -Force
Copy-Item (Join-Path $root 'LICENSE') $out -Force

$python = if ($env:FORGEHAND_PYTHON) { $env:FORGEHAND_PYTHON } else { 'python' }
& $python (Join-Path $root 'v3/fetch_python_embed.py') --target (Join-Path $out 'python')
if ($LASTEXITCODE -ne 0) { throw 'Python embeddable 下载失败' }

$iscc = 'C:\Program Files (x86)\Inno Setup 7\ISCC.exe'
if (Test-Path $iscc) {
    & $iscc (Join-Path $root 'v3/installer/Forgehand_v3.iss')
    if ($LASTEXITCODE -ne 0) { throw 'Inno Setup 打包失败' }
} else {
    Write-Host '未找到 Inno Setup，已生成便携目录：' $out
}
