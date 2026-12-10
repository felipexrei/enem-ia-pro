# -*- mode: python ; coding: utf-8 -*-
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

kivy_trees = []
try:
    from kivy_deps import sdl2, glew
    kivy_trees.extend(Tree(p) for p in (sdl2.dep_bins + glew.dep_bins))
except Exception:
    pass

try:
    from kivy_deps import angle
    kivy_trees.extend(Tree(p) for p in angle.dep_bins)
except Exception:
    pass

datas = [(os.path.join(ROOT, "static"), "static")]
db_file = os.path.join(ROOT, "enem_ia_pro.db")
if os.path.exists(db_file):
    datas.append((db_file, "."))

hiddenimports = [
    "db",
    "enem_core",
    "sqlite3",
    "smtplib",
    "ssl",
    "email.message",
    "plyer",
    "plyer.platforms.win.tts",
    "kivy.core.window.window_sdl2",
    "kivy.core.text.text_sdl2",
    "kivy.core.image.img_sdl2",
    "kivy.core.clipboard.clipboard_winctypes",
]

a = Analysis(
    [os.path.join(ROOT, "enem_app_native.py")],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "scipy", "pandas"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ENEM_IA_PRO",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=os.path.join(ROOT, "static", "icon.ico"),
    version=os.path.join(ROOT, "desktop", "version_info.txt"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    *kivy_trees,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="ENEM_IA_PRO",
)
