#!/usr/bin/env bash
# Cài vào .venv và tools/ trong repo, không cần sudo.  ./setup.sh [--slicer]
set -euo pipefail; cd "$(dirname "$0")"
if command -v uv >/dev/null; then [ -d .venv ] || uv venv -q --python 3.12 .venv; uv pip install -q --python .venv/bin/python -r requirements.txt
else [ -d .venv ] || python3 -m venv .venv; .venv/bin/python -m pip install -q -r requirements.txt; fi
if ! .venv/bin/python -c "import gmsh" 2>/dev/null && command -v apt-get >/dev/null; then
  echo "Thiếu thư viện GLU/X11 cho gmsh, tải bản cục bộ vào tools/glu"; mkdir -p tools/glu tools/deb
  (cd tools/deb; for p in libglu1-mesa libopengl0 libxft2 libxcursor1 libxinerama1 libxfixes3 libxrender1 libgl1 libglx0 libglvnd0 libx11-6 libxext6 libxcb1 libxau6 libxdmcp6 libfontconfig1 libfreetype6; do apt-get download "$p" >/dev/null 2>&1 || true; done
   for d in *.deb; do [ -e "$d" ] && dpkg -x "$d" x; done; find x \( -name '*.so*' \) -exec cp -P {} ../glu/ \; ); rm -rf tools/deb
fi
LD_LIBRARY_PATH="$PWD/tools/glu:${LD_LIBRARY_PATH:-}" .venv/bin/python -c "import cadquery, gmsh, mujoco, skfem, trimesh; print('Thư viện: OK')"
if [ "${1:-}" = "--slicer" ] && [ ! -d tools/slicer/squashfs-root ]; then
  mkdir -p tools/slicer; cd tools/slicer
  curl -fsSL -o ps.AppImage "https://github.com/prusa3d/PrusaSlicer/releases/download/version_2.5.2/PrusaSlicer-2.5.2%2Blinux-x64-GTK3-202303231201.AppImage"
  chmod +x ps.AppImage; ./ps.AppImage --appimage-extract >/dev/null; rm ps.AppImage; echo "PrusaSlicer: OK"
fi
