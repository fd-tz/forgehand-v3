# Forgehand v3 构建入口（Windows）
# 需要：.NET 8 SDK + Visual Studio 2022 C++ 工具链 + CMake。
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
if (-not $dotnet) {
    throw "找不到 dotnet SDK。安装 .NET 8 SDK 后重试：https://dotnet.microsoft.com/download"
}
$cmake = Get-Command cmake -ErrorAction SilentlyContinue
if (-not $cmake) {
    throw "找不到 cmake。安装 CMake 并加入 PATH，或从 Visual Studio Installer 勾选 C++ CMake 工具。"
}

Write-Host "== 构建 C++ 原生层 =="
cmake -S v3/Forgehand.Native -B v3/Forgehand.Native/build -A x64
cmake --build v3/Forgehand.Native/build --config Release

Write-Host "== 构建 C# 宿主 =="
dotnet build v3/Forgehand.Host/Forgehand.Host.csproj -c Release

$out = "v3/Forgehand.Host/bin/Release/net8.0-windows"
$dll = Get-ChildItem "v3/Forgehand.Native/build" -Recurse -Filter "Forgehand.Native.dll" |
    Select-Object -First 1
if ($dll) { Copy-Item $dll.FullName $out -Force }
Write-Host "构建完成：$out"
Write-Host "运行：`$env:FORGEHAND_ROOT='$root'; $out/Forgehand.Host.exe"
