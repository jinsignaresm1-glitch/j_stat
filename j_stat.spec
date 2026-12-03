# SPDX-License-Identifier: GPL-3.0-only
# -*- mode: python ; coding: utf-8 -*-
"""Compilación de un solo archivo. Ejecutar: python -m PyInstaller j_stat.spec"""

a = Analysis(
    ["j_stat.py"],
    pathex=[],
    binaries=[],
    datas=[("schemas", "schemas"), ("distribucion", "bundled"),
           ("biblioteca/estadistica_descriptiva_con_R_UNAP.pdf", "biblioteca"),
           ("biblioteca/learning_statistics_with_R_Navarro.pdf", "biblioteca"),
           ("biblioteca/LICENCIAS_Y_FUENTES.md", "biblioteca")],
    hiddenimports=["openpyxl"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas,
    [],
    name="j_stat",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
