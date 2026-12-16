#!/usr/bin/env bash
# DMDP Linux 打包脚本（CI 与本地共用）
#
# 产物（输出到 dist/）：
#   DMDP.exe                          单文件版（NSIS 自解压）
#   DMDP-<ver>-setup.exe              安装版
#   DMDP-<ver>-win64-portable.zip     绿色版
#   DMDP-<ver>.zip                    源码包
#   SHA256.txt
#
# 依赖：python3、curl 或 wget、unzip、zip、makensis；可选 x86_64-w64-mingw32-gcc
# 用法：bash packaging/build_linux.sh [--no-zip]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # src/DMDP
cd "$ROOT"

DO_ZIP=1
[ "${1:-}" = "--no-zip" ] && DO_ZIP=0

# 版本号唯一来源
VER="$(python3 - <<'PY'
import re
s = open("dmdp_engine.py", encoding="utf-8").read()
print(re.search(r'APP_VERSION\s*=\s*"([^"]+)"', s).group(1))
PY
)"
echo "[build] DMDP $VER"

PY_VER="3.12.10"
WORK="$ROOT/build"
DIST="$ROOT/dist"
rm -rf "$WORK"; mkdir -p "$WORK" "$DIST"
PORT="$WORK/DMDP-portable"
mkdir -p "$PORT/runtime" "$PORT/app"

dl() {  # dl <url> <out>
  if command -v curl >/dev/null; then curl -fsSL --retry 3 -o "$2" "$1"
  else wget -q -O "$2" "$1"; fi
}

# 1) Python embeddable（npmmirror 镜像，python.org 直连会被截断）
PYZIP="$WORK/python-embed.zip"
MIRROR="https://registry.npmmirror.com/-/binary/python/$PY_VER/python-$PY_VER-embed-amd64.zip"
echo "[build] 下载 Python $PY_VER embeddable"
dl "$MIRROR" "$PYZIP"
unzip -q -o "$PYZIP" -d "$PORT/runtime"
rm -f "$PYZIP"

# 2) 依赖：下载 win_amd64 轮子并解压进 runtime/Lib/site-packages
SP="$PORT/runtime/Lib/site-packages"
mkdir -p "$SP"
echo "[build] 下载依赖轮子"
python3 -m pip download -q -d "$WORK/wheels" \
  --only-binary=:all: --platform win_amd64 --python-version 312 \
  --implementation cp --abi cp312 \
  "PyQt6==6.7.1" "PyQt6-Qt6==6.7.3" "PyQt6-sip==13.13.1" \
  "requests==2.34.2" "minecraft-launcher-lib==8.0" 2>&1 | tail -3 || true
for w in "$WORK"/wheels/*.whl; do
  unzip -q -o "$w" -d "$SP"
done
# 清掉轮子里的无用到东西
rm -rf "$SP"/*.data "$SP"/bin 2>/dev/null || true

# 2b) 精简 PyQt6：只留 QtCore / QtGui / QtWidgets 及其依赖
QT="$SP/PyQt6"
find "$QT" -maxdepth 1 -name "*.pyd" \
  ! -name "QtCore.pyd" ! -name "QtGui.pyd" ! -name "QtWidgets.pyd" \
  ! -name "sip.*.pyd" -delete 2>/dev/null || true
for f in "$QT"/Qt6/bin/*.dll; do
  [ -e "$f" ] || continue
  case "$(basename "$f")" in
    Qt6Core.dll|Qt6Gui.dll|Qt6Widgets.dll|Qt6Network.dll|Qt6Svg.dll|Qt6Pdf.dll) ;;
    d3dcompiler_47.dll|msvcp140.dll|msvcp140_1.dll|msvcp140_2.dll) ;;
    vcruntime140.dll|vcruntime140_1.dll|opengl32sw.dll) ;;
    *) rm -f "$f" ;;
  esac
done
rm -rf "$QT"/Qt6/qml "$QT"/Qt6/translations "$QT"/Qt6/qsci
KEEP_PLUGINS="iconengines/qsvgicon.dll
imageformats/qgif.dll
imageformats/qicns.dll
imageformats/qico.dll
imageformats/qjpeg.dll
imageformats/qpdf.dll
imageformats/qsvg.dll
imageformats/qtga.dll
imageformats/qtiff.dll
imageformats/qwbmp.dll
imageformats/qwebp.dll
platforms/qminimal.dll
platforms/qoffscreen.dll
platforms/qwindows.dll
styles/qmodernwindowsstyle.dll"
find "$QT"/Qt6/plugins -type f | while read -r f; do
  rel="${f#"$QT"/Qt6/plugins/}"
  echo "$KEEP_PLUGINS" | grep -qxF "$rel" || rm -f "$f"
done
find "$QT"/Qt6/plugins -type d -empty -delete

# python312._pth：让 runtime 能找到 app 与 site-packages
printf 'python312.zip\n.\n..\\app\nLib\\site-packages\nimport site\n' > "$PORT/runtime/python312._pth"

# 3) 程序文件
cp dmdp.py dmdp_ui.py dmdp_engine.py ui_icons.py README.md LICENSE "$PORT/app/"
# DuckUI 底盘随 app 一起打包（对外不单独交付这个库）
rm -rf "$PORT/app/duckui"
DUCKUI_SRC="${DUCKUI_SRC:-vendor/duckui}"
[ -d "$DUCKUI_SRC" ] || DUCKUI_SRC="/home/user/.doubao/agent_mode/workspace/toolkit/duckui/duckui"
cp -a "$DUCKUI_SRC" "$PORT/app/duckui"
find "$PORT/app/duckui" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
mkdir -p "$PORT/app/assets"
cp assets/app.png assets/app.ico assets/app-512.png "$PORT/app/assets/" 2>/dev/null || true
cp packaging/使用说明.txt packaging/带控制台启动（排错用）.bat packaging/自检（排错用）.bat "$PORT/"
cp README.md LICENSE "$PORT/"

# 4) 启动器：有 mingw 就现编，否则用仓库里编好的
echo "[build] 准备启动器"
if command -v x86_64-w64-mingw32-gcc >/dev/null; then
  cd packaging
  x86_64-w64-mingw32-windres launcher.rc -O coff -o "$WORK/launcher.res"
  x86_64-w64-mingw32-gcc -O2 -municode -mwindows -static \
    -o "$PORT/DMDP.exe" launcher.c "$WORK/launcher.res"
  cd "$ROOT"
else
  cp packaging/DMDP-launcher.exe "$PORT/DMDP.exe"
fi

# 5) NSIS 外壳
command -v makensis >/dev/null || { echo "[build] 缺少 makensis"; exit 1; }
echo "[build] 打 sfx 与安装包"
for kind in sfx inst; do
  d="$WORK/$kind"; mkdir -p "$d"
  cp -al "$PORT/." "$d/payload/" 2>/dev/null || cp -a "$PORT/." "$d/payload/"
done
cp packaging/app.ico "$WORK/sfx/app.ico"
cp packaging/app.ico "$WORK/inst/app.ico"
sed "s/^!define VERSION .*/!define VERSION \"$VER\"/" packaging/sfx.nsi > "$WORK/sfx/sfx.nsi"
sed "s/^!define VERSION .*/!define VERSION \"$VER\"/" packaging/installer.nsi > "$WORK/inst/installer.nsi"
( cd "$WORK/sfx" && makensis -V2 sfx.nsi >/dev/null )
( cd "$WORK/inst" && makensis -V2 installer.nsi >/dev/null )
cp "$WORK/sfx/DMDP.exe.new" "$DIST/DMDP.exe"
cp "$WORK/inst/DMDP-$VER-setup.exe" "$DIST/DMDP-$VER-setup.exe"

# 6) 绿色包
if [ "$DO_ZIP" = 1 ]; then
  echo "[build] 打绿色包与源码包"
  ( cd "$WORK" && rm -f "$DIST/DMDP-$VER-win64-portable.zip" && \
    zip -9 -r -q "$DIST/DMDP-$VER-win64-portable.zip" DMDP-portable \
      -x "*/__pycache__/*" "*.pyc" "*/build/*" )
  rm -rf "$WORK/srcpkg"; mkdir -p "$WORK/srcpkg"
  rsync -a --exclude __pycache__ --exclude .minecraft --exclude build --exclude dist \
    ./ "$WORK/srcpkg/"
  ( cd "$WORK/srcpkg" && rm -f "$DIST/DMDP-$VER.zip" && \
    zip -9 -r -q "$DIST/DMDP-$VER.zip" . -x "*/__pycache__/*" "*.pyc" )
fi

# 7) 校验值
( cd "$DIST" && sha256sum DMDP.exe "DMDP-$VER-setup.exe" \
    "DMDP-$VER-win64-portable.zip" "DMDP-$VER.zip" 2>/dev/null | tee SHA256.txt )

echo "[build] 完成 → $DIST"