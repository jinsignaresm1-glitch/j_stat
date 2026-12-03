# SPDX-License-Identifier: GPL-3.0-only
"""Crea un proyecto demostrativo reproducible para inspección visual."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from jstat_base import core

ROOT = Path(__file__).resolve().parents[1]
rscript = core.find_r_quick()
if not rscript:
    raise SystemExit("Se requiere R para crear el ejemplo")
core.ensure_builtin()
plugins = {m["id"]: (m, path) for m, path in core.installed_plugins()}
sheet = core.new_sheet("Mediciones")
sheet["columns"] = [{"id": "c1", "name": "Antes", "type": "numeric"},
                    {"id": "c2", "name": "Después", "type": "numeric"}]
sheet["rows"] = [["5", "6"], ["7", "8"], ["6", "7"], ["9", "11"],
                 ["8", "9"], ["10", "12"], ["", ""]]
project = core.new_project()
project["name"] = "Ejemplo 0.0.2"
project["sheets"] = [sheet]
project["analyses"] = []
for plugin_id, action_id, selections, options in [
    ("org.statg.resumen_variable", "resumen_variable", {"variable": "c1"},
     {"histograma": True, "modo": "porcentaje", "color": "#3F80B8", "fondo": "#FFFFFF",
      "lineas": True, "titulo": "Distribución de mediciones", "eje_x": "Antes", "eje_y": "Porcentaje (%)"}),
    ("org.statg.basicos", "prueba_t", {"variable_x": "c1", "variable_y": "c2"},
     {"pareada": True})
]:
    manifest, folder = plugins[plugin_id]
    action = next(a for a in manifest["actions"] if a["id"] == action_id)
    result = core.run_action(folder, action, sheet, selections, options, rscript)
    project["analyses"].append({"title": action["label"], "plugin_id": plugin_id,
                                "plugin_version": manifest["version"], "action_id": action_id,
                                "sheet": 0, "selections": selections, "options": options,
                                "result": result, "zoom": 1.0})
project["operationalizations"] = [{"fields": {"objetivo": "Describir cambios en mediciones",
                                                  "variable": "Cambio", "poblacion": "Muestra piloto",
                                                  "unidad": "Participante", "dimensiones": "Magnitud",
                                                  "fuentes": "Registro de medición"},
                                   "prompt": "Borrador de operacionalización",
                                   "response": "Revisar indicador, unidad, escala y codificación con el equipo."}]
target = ROOT / "ejemplos" / "ejemplo_0.0.2.jstat"
target.parent.mkdir(exist_ok=True)
core.save_project(project, target)
print(target)
