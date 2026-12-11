# Forgehand v3 启动自测入口
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = if ($env:FORGEHAND_PYTHON) { $env:FORGEHAND_PYTHON } else { 'python' }
& $python (Join-Path $root 'v3/selftest.py')
exit $LASTEXITCODE
