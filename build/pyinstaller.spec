# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller one-folder build, no console. Run from the project root:
    uv run pyinstaller build/pyinstaller.spec
Result: dist/MusicToolbox/
"""

import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent  # noqa: F821 — provided by PyInstaller
BUILD = ROOT / "build"
ICON = BUILD / ("icon.ico" if sys.platform == "win32" else "icon.png")

a = Analysis(  # noqa: F821
    [str(ROOT / "app" / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    # icon.png next to the executable is picked up by app.ui.main_window.app_icon()
    datas=[(str(BUILD / "icon.png"), ".")],
    hiddenimports=["PySide6.QtMultimedia"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.Qt3DCore",
        "PySide6.QtQuick",
        "PySide6.QtQml",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtPdf",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MusicToolbox",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ICON) if ICON.exists() else None,
)
coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="MusicToolbox",
)
