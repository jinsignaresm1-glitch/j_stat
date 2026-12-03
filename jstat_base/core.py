# SPDX-License-Identifier: GPL-3.0-only
# Contacto del proyecto: jorgem2005@gmail.com
"""Datos, R y complementos; sin dependencia de la interfaz gráfica."""

import base64
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from jsonschema import Draft202012Validator

from . import VERSION


def app_data():
    path = Path(os.environ.get("APPDATA", Path.home())) / "Jstat_base"
    path.mkdir(parents=True, exist_ok=True)
    return path


def resource(name):
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / name


BOOK_FILES = {
    "unap": "estadistica_descriptiva_con_R_UNAP.pdf",
    "navarro": "learning_statistics_with_R_Navarro.pdf",
}


def book_path(book_id):
    """Deja una copia persistente para que el lector PDF pueda abrirla tras cerrar la app."""
    filename = BOOK_FILES.get(book_id)
    if not filename:
        return None
    source = resource("biblioteca") / filename
    if not source.is_file():
        return None
    target = app_data() / "biblioteca" / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or hashlib.sha256(source.read_bytes()).digest() != hashlib.sha256(target.read_bytes()).digest():
        shutil.copy2(source, target)
    return target


def book_sources_path():
    source = resource("biblioteca") / "LICENCIAS_Y_FUENTES.md"
    if not source.is_file():
        return None
    target = app_data() / "biblioteca" / source.name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.read_bytes() != source.read_bytes():
        shutil.copy2(source, target)
    return target


def schema(name):
    return json.loads((resource("schemas") / f"complemento-{name}-v1.schema.json").read_text(encoding="utf-8"))


def validate_document(name, value):
    errors = sorted(Draft202012Validator(schema(name)).iter_errors(value), key=lambda e: list(map(str, e.path)))
    if errors:
        first = errors[0]
        raise ValueError(f"{name}: {'.'.join(map(str, first.path))}: {first.message}")


def load_settings():
    file = app_data() / "settings.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def save_settings(settings):
    (app_data() / "settings.json").write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")


def r_version(rscript):
    try:
        result = subprocess.run([str(rscript), "--version"], capture_output=True, text=True, timeout=8)
        match = re.search(r"(\d+\.\d+\.\d+)", result.stdout + result.stderr)
        return match.group(1) if match else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def find_r_quick():
    candidates = []
    on_path = shutil.which("Rscript")
    if on_path:
        candidates.append(Path(on_path))
    for env in ("ProgramFiles", "ProgramFiles(x86)"):
        base = Path(os.environ.get(env, "C:/Program Files")) / "R"
        if base.exists():
            candidates.extend(sorted(base.glob("R-*/bin/Rscript.exe"), reverse=True))
            candidates.extend(sorted(base.glob("R-*/bin/x64/Rscript.exe"), reverse=True))
    return next((str(p) for p in candidates if r_version(p)), None)


def find_r_deep():
    """Busca Rscript en unidades locales; se llama desde un hilo de interfaz."""
    matches = []
    roots = [Path.home(), Path(os.environ.get("ProgramFiles", "C:/Program Files")),
             Path(os.environ.get("LOCALAPPDATA", Path.home()))]
    if os.name == "nt":
        roots.extend(Path(f"{letter}:/") for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ" if Path(f"{letter}:/").exists())
    seen = set()
    skip = {"Windows", "$Recycle.Bin", "System Volume Information", "node_modules", ".git"}
    for root in roots:
        if not root.exists():
            continue
        for directory, folders, files in os.walk(root, onerror=lambda _: None):
            if directory in seen:
                folders[:] = []
                continue
            seen.add(directory)
            folders[:] = [f for f in folders if f not in skip]
            if "Rscript.exe" in files:
                candidate = Path(directory) / "Rscript.exe"
                if r_version(candidate):
                    matches.append(str(candidate))
                    return matches
    return matches


def version_tuple(text):
    return tuple(int(x) for x in text.split("."))


def check_compat(manifest, rscript=None):
    need_app = manifest["requires"]["stat_g"][2:]
    if version_tuple(VERSION) < version_tuple(need_app):
        raise ValueError(f"Requiere j_stat {need_app} o posterior")
    if rscript:
        current = r_version(rscript)
        need_r = manifest["requires"]["r"][2:]
        if not current or version_tuple(current) < version_tuple(need_r):
            raise ValueError(f"Requiere R {need_r} o posterior")


def inspect_plugin(zip_path):
    with ZipFile(zip_path) as archive:
        infos = [i for i in archive.infolist() if not i.is_dir()]
        names = [i.filename for i in infos]
        if not names or len(names) != len(set(names)) or sum(i.file_size for i in infos) > 50 * 1024 * 1024:
            raise ValueError("ZIP vacío, duplicado o mayor de 50 MB descomprimidos")
        for info in infos:
            name = info.filename
            parts = name.split("/")
            if (name.startswith("/") or "\\" in name or ":" in name or
                    any(x in ("", ".", "..") for x in parts) or
                    ((info.external_attr >> 16) & 0o170000) == 0o120000):
                raise ValueError(f"Ruta insegura: {name}")
        roots = {n.split("/")[0] for n in names}
        if len(roots) != 1:
            raise ValueError("El ZIP debe tener una sola carpeta raíz")
        root = roots.pop()
        manifest_path = f"{root}/manifest.json"
        if manifest_path not in names or f"{root}/README.md" not in names:
            raise ValueError("Falta manifest.json o README.md")
        manifest = json.loads(archive.read(manifest_path).decode("utf-8"))
        validate_document("manifest", manifest)
        if root != manifest["id"]:
            raise ValueError("La carpeta raíz debe coincidir con el ID")
        action_ids = set()
        for action in manifest["actions"]:
            if f"{root}/{action['entrypoint']}" not in names:
                raise ValueError(f"Falta {action['entrypoint']}")
            if action["id"] in action_ids:
                raise ValueError("ID de acción duplicado")
            action_ids.add(action["id"])
            field_ids = [field["id"] for field in action["inputs"]] + [option["id"] for option in action["options"]]
            if len(field_ids) != len(set(field_ids)):
                raise ValueError("ID de entrada u opción duplicado")
            for option in action["options"]:
                if option["kind"] == "choice" and option["default"] not in option["choices"]:
                    raise ValueError(f"El valor inicial de {option['id']} no está entre sus opciones")
        return manifest


def install_plugin(zip_path, rscript=None):
    manifest = inspect_plugin(zip_path)
    check_compat(manifest, rscript)
    dest = app_data() / "plugins" / manifest["id"]
    with tempfile.TemporaryDirectory(prefix="jstat-install-") as temp:
        with ZipFile(zip_path) as archive:
            archive.extractall(temp)
        source = Path(temp) / manifest["id"]
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, dest)
    return manifest


def installed_plugins():
    parent = app_data() / "plugins"
    result = []
    if parent.exists():
        for file in sorted(parent.glob("*/manifest.json")):
            try:
                manifest = json.loads(file.read_text(encoding="utf-8"))
                validate_document("manifest", manifest)
                result.append((manifest, file.parent))
            except (OSError, ValueError, json.JSONDecodeError):
                continue
    return result


def ensure_builtin():
    folder = resource("bundled")
    if not folder.exists():
        folder = resource("distribucion")
    if folder.exists():
        selected = {}
        for zip_path in folder.glob("*.zip"):
            manifest = inspect_plugin(zip_path)
            ident = manifest["id"]
            if ident not in selected or version_tuple(manifest["version"]) > version_tuple(selected[ident][0]["version"]):
                selected[ident] = (manifest, zip_path)
        for manifest, zip_path in selected.values():
            current_file = app_data() / "plugins" / manifest["id"] / "manifest.json"
            current = json.loads(current_file.read_text(encoding="utf-8")) if current_file.exists() else None
            if current is None or version_tuple(manifest["version"]) > version_tuple(current["version"]):
                install_plugin(zip_path)


def new_sheet(name="Hoja 1"):
    return {"name": name, "columns": [{"id": "c1", "name": "Variable 1", "type": "numeric"}], "rows": []}


def new_project():
    return {"format": 1, "name": "Sin título", "sheets": [new_sheet()],
            "analyses": [], "operationalizations": []}


def infer_type(values):
    present = [v for v in values if str(v).strip()]
    if present:
        try:
            for value in present:
                float(value)
            return "numeric"
        except ValueError:
            pass
    return "text"


def sheet_from_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as source:
        reader = csv.reader(source)
        header = next(reader)
        rows = list(reader)
    width = len(header)
    rows = [(row + [""] * width)[:width] for row in rows]
    columns = [{"id": f"c{i+1}", "name": name or f"Variable {i+1}",
                "type": infer_type([row[i] for row in rows])} for i, name in enumerate(header)]
    return {"name": Path(path).stem, "columns": columns, "rows": rows}


def sheet_from_xlsx(path):
    from openpyxl import load_workbook
    book = load_workbook(path, read_only=True, data_only=True)
    sheets = []
    for ws in book.worksheets:
        data = list(ws.values)
        if not data:
            continue
        header = [str(v) if v is not None else "" for v in data[0]]
        width = len(header)
        rows = [["" if v is None else str(v) for v in row[:width]] for row in data[1:]]
        columns = [{"id": f"c{i+1}", "name": name or f"Variable {i+1}",
                    "type": infer_type([row[i] for row in rows])} for i, name in enumerate(header)]
        sheets.append({"name": ws.title, "columns": columns, "rows": rows})
    book.close()
    return sheets


def export_csv(sheet, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as target:
        writer = csv.writer(target)
        writer.writerow([col["name"] for col in sheet["columns"]])
        writer.writerows(sheet["rows"])


def save_project(project, path):
    target = Path(path)
    temp = target.with_suffix(target.suffix + ".tmp")
    temp.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(target)


def open_project(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("format") != 1 or not isinstance(data.get("sheets"), list):
        raise ValueError("Formato de proyecto incompatible")
    return data


def run_action(plugin_dir, action, sheet, selections, options, rscript):
    if not rscript or not r_version(rscript):
        raise ValueError("Configure R antes de ejecutar un análisis")
    manifest = json.loads((Path(plugin_dir) / "manifest.json").read_text(encoding="utf-8"))
    check_compat(manifest, rscript)
    columns = {column["id"]: column for column in sheet["columns"]}
    for field in action["inputs"]:
        chosen = selections.get(field["id"])
        if field["required"] and chosen not in columns:
            raise ValueError(f"Falta seleccionar {field['label']}")
        if chosen in columns:
            actual = columns[chosen]["type"]
            if ((field["kind"] == "numeric_column" and actual != "numeric") or
                    (field["kind"] == "text_column" and actual != "text")):
                raise ValueError(f"Tipo de columna incorrecto para {field['label']}")
    normalized_options = {}
    for option in action["options"]:
        value = options.get(option["id"], option["default"])
        kind = option["kind"]
        if kind == "boolean" and not isinstance(value, bool):
            raise ValueError(f"La opción {option['label']} debe ser booleana")
        if kind == "choice" and value not in option["choices"]:
            raise ValueError(f"Valor inválido para {option['label']}")
        if kind == "color" and (not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value)):
            raise ValueError(f"Color inválido para {option['label']}")
        if kind == "text" and (not isinstance(value, str) or len(value) > 200):
            raise ValueError(f"Texto inválido para {option['label']}")
        normalized_options[option["id"]] = value
    if any(len(row) != len(sheet["columns"]) for row in sheet["rows"]):
        raise ValueError("La hoja contiene filas con distinto número de columnas")
    with tempfile.TemporaryDirectory(prefix="jstat-run-") as temp:
        work = Path(temp)
        data_file = work / "datos.csv"
        with data_file.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow([c["id"] for c in sheet["columns"]])
            writer.writerows(sheet["rows"])
        request = {"schema_version": 1, "action_id": action["id"],
                   "dataset": {"path": str(data_file), "format": "csv-utf8", "row_count": len(sheet["rows"]),
                               "columns": sheet["columns"]},
                   "selections": selections, "options": normalized_options}
        validate_document("solicitud", request)
        request_file = work / "solicitud.json"
        request_file.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        output = work / "salida"
        output.mkdir()
        process = subprocess.run([str(rscript), str(Path(plugin_dir) / action["entrypoint"]),
                                  str(request_file), str(output)], capture_output=True, text=True,
                                 errors="replace", timeout=120)
        result_file = output / "resultado.json"
        if not result_file.exists():
            raise RuntimeError(f"El complemento no devolvió resultado.json. {process.stderr[-1000:]}")
        result = json.loads(result_file.read_text(encoding="utf-8"))
        validate_document("resultado", result)
        if process.returncode or result["status"] != "ok":
            raise RuntimeError("; ".join(result["messages"]) or process.stderr[-1000:] or "Falló el análisis")
        for panel in result["panels"]:
            if panel["type"] == "table" and any(len(row) != len(panel["columns"]) for row in panel["rows"]):
                raise ValueError("Una tabla tiene filas de longitud incorrecta")
            if panel["type"] == "chart":
                chart = (output / panel["path"]).resolve()
                if not chart.is_relative_to(output.resolve()) or not chart.is_file():
                    raise ValueError("Ruta de gráfico inválida")
                panel["image_base64"] = base64.b64encode(chart.read_bytes()).decode("ascii")
        return result
