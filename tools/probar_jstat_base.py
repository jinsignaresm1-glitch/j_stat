# SPDX-License-Identifier: GPL-3.0-only
"""Prueba de integración del núcleo sin abrir la interfaz."""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from jstat_base import core
from jstat_base import reporting
from jstat_base import ai_assist
from jstat_base.interpretation import explain


def main(rscript):
    core.ensure_builtin()
    matches = [(manifest, path) for manifest, path in core.installed_plugins()
               if manifest["id"] == "org.statg.resumen_variable"]
    assert matches, "No está instalado el complemento incluido"
    manifest, path = matches[0]
    sheet = core.new_sheet("Ensayo")
    sheet["rows"] = [["1"], ["2"], ["3"], ["4"], [""]]
    result = core.run_action(path, manifest["actions"][0], sheet,
                             {"variable": "c1"}, {"histograma": True}, rscript)
    table = next(p for p in result["panels"] if p["type"] == "table")
    values = {row[0]: row[1] for row in table["rows"]}
    assert values["Media"] == 2.5 and values["Valores faltantes"] == 1
    assert any(p["type"] == "chart" and p.get("image_base64") for p in result["panels"])
    basics = next((m, d) for m, d in core.installed_plugins() if m["id"] == "org.statg.basicos")
    basic_manifest, basic_path = basics
    second = {"id": "c2", "name": "Comparación", "type": "numeric"}
    sheet["columns"].append(second)
    for row, value in zip(sheet["rows"], ["2", "3", "5", "8", ""]):
        row.append(value)
    by_id = {a["id"]: a for a in basic_manifest["actions"]}
    checks = [
        ("frecuencias", {"variable": "c1"}, {}, "table"),
        ("histograma", {"variable": "c1"}, {}, "chart"),
        ("prueba_t", {"variable_x": "c1", "variable_y": "c2"}, {"pareada": False}, "table"),
        ("correlacion", {"variable_x": "c1", "variable_y": "c2"}, {"dispersion": True}, "chart"),
    ]
    for ident, selections, options, expected in checks:
        output = core.run_action(basic_path, by_id[ident], sheet, selections, options, rscript)
        assert any(panel["type"] == expected for panel in output["panels"]), ident
    for mode in ("frecuencia", "porcentaje", "acumulada", "porcentaje_acumulado"):
        output = core.run_action(basic_path, by_id["histograma"], sheet,
                                 {"variable": "c1"},
                                 {"modo": mode, "color": "#E08020", "fondo": "#F9F9F9",
                                  "lineas": False, "titulo": "Ensayo", "eje_x": "Medición", "eje_y": "Valor"}, rscript)
        assert output["panels"][0]["type"] == "chart", mode
        freq_output = core.run_action(basic_path, by_id["frecuencias"], sheet,
                                      {"variable": "c1"}, {"modo": mode, "color": "#227799",
                                      "fondo": "#FAFAFA", "lineas": False}, rscript)
        assert len(freq_output["panels"]) == 2 and len(freq_output["panels"][0]["columns"]) == 5
    scatter = core.run_action(basic_path, by_id["correlacion"], sheet,
                              {"variable_x": "c1", "variable_y": "c2"},
                              {"dispersion": True, "color": "#AA4422", "fondo": "#FAFAFA",
                               "lineas": False, "titulo": "Relación", "eje_x": "Primera", "eje_y": "Segunda"}, rscript)
    assert any(p["type"] == "chart" for p in scatter["panels"])
    analysis = {"title": "Resumen de variable", "plugin_id": manifest["id"],
                "plugin_version": manifest["version"], "action_id": "resumen_variable",
                "result": result, "ai_notes": "Revisar el contexto de medición.",
                "table_style": {"background": "#F9F9F9", "header": "#88CCDD",
                                "text": "#112233", "lines": False, "decimals": 3}}
    assert "media" in explain(analysis)["result"].lower()
    prompt = ai_assist.analysis_prompt(analysis, {"resumen"})
    assert "no vuelvas a calcular" in prompt and "Media" in prompt and "Histograma" not in prompt
    combined = ai_assist.analyses_prompt([analysis, analysis])
    assert "Análisis 2" in combined and "no hagas cálculos nuevos" in combined
    assert not ai_assist.valid_url("javascript:alert(1)")
    matrix = ai_assist.operationalization_prompt({"variable": "Edad", "objetivo": "Describir"})
    assert "Edad" in matrix and "matriz" in matrix
    project = core.new_project()
    project["sheets"] = [sheet]
    project["analyses"] = [{"title": "Resumen", "result": result}]
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp) / "prueba.jstat"
        core.save_project(project, target)
        restored = core.open_project(target)
        assert restored["analyses"][0]["result"]["panels"][0]["rows"] == table["rows"]
        pdf = Path(temp) / "analisis.pdf"
        web = Path(temp) / "analisis.html"
        graph = Path(temp) / "grafico.png"
        reporting.export_pdf(analysis, pdf)
        reporting.export_html(analysis, web)
        reporting.export_graph(next(p for p in result["panels"] if p["type"] == "chart"), graph)
        assert pdf.read_bytes().startswith(b"%PDF")
        html_text = web.read_text(encoding="utf-8")
        assert "<!doctype html>" in html_text and "Revisar el contexto" in html_text
        assert "#88CCDD" in html_text and "estadistica_descriptiva_con_R_UNAP.pdf#page=" in html_text
        assert core.book_path("unap").read_bytes().startswith(b"%PDF")
        assert core.book_path("navarro").read_bytes().startswith(b"%PDF")
        assert core.book_sources_path().is_file()
        assert graph.read_bytes().startswith(b"\x89PNG")
        assert reporting._cell(1e-8, 4) == "1.000e-08"
    print("OK: cinco acciones, cuatro modos, estilo, IA guiada, PDF/HTML/PNG y proyecto")


if __name__ == "__main__":
    main(sys.argv[1])
