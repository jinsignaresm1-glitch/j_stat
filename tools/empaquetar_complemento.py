# SPDX-License-Identifier: GPL-3.0-only
"""Crea los ZIP instalables de los complementos incluidos."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
TARGET_DIR = ROOT / "distribucion"
TARGET_DIR.mkdir(exist_ok=True)
for source in sorted((ROOT / "complementos").iterdir()):
    if not (source / "manifest.json").exists():
        continue
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    target = TARGET_DIR / f"{manifest['id']}-{manifest['version']}.zip"
    for old in TARGET_DIR.glob(f"{manifest['id']}-*.zip"):
        if old != target:
            old.unlink()
    with ZipFile(target, "w", ZIP_DEFLATED) as package:
        for file in sorted(source.rglob("*")):
            if file.is_file():
                package.write(file, file.relative_to(source.parent).as_posix())
    print(target)
