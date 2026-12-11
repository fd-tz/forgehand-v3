#!/usr/bin/env bash
# Linux v3 宿主发布：需要 Linux 上的 .NET 8 SDK；Python 3.10+ 由系统提供。
set -euo pipefail
root="$(cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$root"
dotnet publish v3/Forgehand.Host.Linux/Forgehand.Host.Linux.csproj \
  -c Release -r linux-x64 --self-contained false -o v3/dist/linux-x64
out="v3/dist/linux-x64"
mkdir -p "$out/v3"
cp -r src "$out/"
cp -r v3/engine "$out/v3/engine"
cp -r plugins_market "$out/"
cp plugins_market.json plugins_market.sig config.example.json README.md LICENSE "$out/"
echo "Linux 宿主发布完成: $out"
echo "运行: FORGEHAND_ROOT=$root $out/Forgehand.Host.Linux"
