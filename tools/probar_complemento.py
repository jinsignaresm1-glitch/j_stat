# SPDX-License-Identifier: GPL-3.0-only
"""Prueba de integración del complemento ejemplo mediante Rscript."""

import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from validar_complemento import validate

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "distribucion" / "org.statg.resumen_variable-1.1.0.zip"


def run(rscript):
    manifest, _ = validate(PACKAGE)
    with tempfile.TemporaryDirectory(prefix="statg-plugin-") as tmp:
        work = Path(tmp)
        with ZipFile(PACKAGE) as package:
            package.extractall(work)
        plugin = work / manifest["id"]
        data = work / "datos.csv"
        with data.open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(["c1"])
            writer.writerows([[x] for x in (1, 2, 3, 4, "")])
        request = {
            "schema_version": 1,
            "action_id": "resumen_variable",
            "dataset": {"path": str(data), "format": "csv-utf8", "row_count": 5,
                        "columns": [{"id": "c1", "name": "Medición", "type": "numeric"}]},
            "selections": {"variable": "c1"},
            "options": {"histograma": True}
        }
        request_path = work / "solicitud.json"
        request_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        output_dir = work / "salida"
        output_dir.mkdir()
        result = subprocess.run([str(rscript), str(plugin / "R" / "analisis.R"),
                                 str(request_path), str(output_dir)],
                                capture_output=True, text=True, timeout=30)
        response = json.loads((output_dir / "resultado.json").read_text(encoding="utf-8"))
        if result.returncode or response.get("status") != "ok":
            raise RuntimeError(f"Rscript falló: {result.stderr}; {response}")
        panels = response["panels"]
        table = next(p for p in panels if p["type"] == "table")
        values = {row[0]: row[1] for row in table["rows"]}
        assert values["Observaciones"] == 5
        assert values["Valores válidos"] == 4
        assert values["Valores faltantes"] == 1
        assert values["Media"] == 2.5
        chart = next(p for p in panels if p["type"] == "chart")
        image = output_dir / chart["path"]
        assert image.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        print("OK: instalación simulada, media=2.5, 1 faltante e histograma PNG")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Uso: python tools/probar_complemento.py Rscript.exe")
    run(Path(sys.argv[1]))
