# SPDX-License-Identifier: GPL-3.0-only
"""Valida un ZIP de complemento v1 sin instalarlo en la aplicación."""

import argparse
import json
import re
import stat
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


ID = re.compile(r"^[a-z][a-z0-9]*(\.[a-z][a-z0-9_-]*)+$")
ACTION_ID = re.compile(r"^[a-z][a-z0-9_]*$")
VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def safe_member(name):
    path = PurePosixPath(name)
    return (not name.startswith(("/", "\\")) and "\\" not in name
            and ":" not in name and all(part not in ("", ".", "..") for part in path.parts))


def validate(path):
    with ZipFile(path) as package:
        files = [info for info in package.infolist() if not info.is_dir()]
        names = [info.filename for info in files]
        check(files and len(names) == len(set(names)), "ZIP vacío o con nombres duplicados")
        check(sum(info.file_size for info in files) <= 50 * 1024 * 1024,
              "ZIP supera el límite de 50 MB descomprimidos")
        check(all(not stat.S_ISLNK(info.external_attr >> 16) for info in files),
              "El ZIP contiene un enlace simbólico")
        check(all(safe_member(name) for name in names), "Ruta insegura en el ZIP")
        roots = {PurePosixPath(name).parts[0] for name in names}
        check(len(roots) == 1, "El ZIP debe tener una sola carpeta raíz")
        root = next(iter(roots))
        manifest_name = f"{root}/manifest.json"
        check(manifest_name in names, "Falta manifest.json en la carpeta raíz")
        check(f"{root}/README.md" in names, "Falta README.md en la carpeta raíz")
        manifest = json.loads(package.read(manifest_name).decode("utf-8"))
        check(manifest.get("schema_version") == 1, "schema_version debe ser 1")
        check(ID.fullmatch(manifest.get("id", "")), "ID de complemento inválido")
        check(VERSION.fullmatch(manifest.get("version", "")), "Versión inválida")
        for key in ("name", "description", "author"):
            check(isinstance(manifest.get(key), str) and manifest[key].strip(), f"Falta {key}")
        requires = manifest.get("requires", {})
        check(isinstance(requires, dict), "requires inválido")
        for key in ("stat_g", "r"):
            check(re.fullmatch(r">=[0-9]+\.[0-9]+\.[0-9]+", requires.get(key, "")),
                  f"Versión mínima {key} inválida")
        packages = requires.get("r_packages")
        check(isinstance(packages, list) and all(isinstance(x, str) for x in packages),
              "r_packages inválido")
        actions = manifest.get("actions")
        check(isinstance(actions, list) and actions, "No hay acciones")
        action_ids = set()
        for action in actions:
            aid = action.get("id", "")
            check(isinstance(aid, str) and ACTION_ID.fullmatch(aid), "ID de acción inválido")
            check(aid not in action_ids, f"Acción duplicada: {aid}")
            action_ids.add(aid)
            check(isinstance(action.get("label"), str) and action["label"].strip(), "Etiqueta vacía")
            menu = action.get("menu")
            check(isinstance(menu, list) and menu and all(isinstance(x, str) and x.strip() for x in menu),
                  "Ruta de menú inválida")
            entry = action.get("entrypoint", "")
            check(isinstance(entry, str) and re.fullmatch(r"R/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.R", entry)
                  and safe_member(entry), "Entrypoint inseguro o inválido")
            check(f"{root}/{entry}" in names, f"Falta script: {entry}")
            fields = set()
            for field in action.get("inputs", []):
                check(ACTION_ID.fullmatch(field.get("id", "")), "ID de entrada inválido")
                check(field["id"] not in fields, "Entrada duplicada")
                fields.add(field["id"])
                check(field.get("kind") in ("numeric_column", "text_column", "any_column")
                      and isinstance(field.get("required"), bool), "Entrada inválida")
            for option in action.get("options", []):
                check(ACTION_ID.fullmatch(option.get("id", "")), "ID de opción inválido")
                check(option["id"] not in fields, "Opción duplicada")
                fields.add(option["id"])
                kind = option.get("kind")
                default = option.get("default")
                check(kind in ("boolean", "choice", "text", "color"), "Tipo de opción inválido")
                if kind == "boolean":
                    check(isinstance(default, bool), "Opción booleana inválida")
                elif kind == "choice":
                    check(isinstance(default, str) and default in option.get("choices", []),
                          "Opción de selección inválida")
                else:
                    check(isinstance(default, str), "Opción de texto/color inválida")
        return manifest, len(files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zip", type=Path)
    args = parser.parse_args()
    item, count = validate(args.zip)
    print(f"Válido: {item['id']} v{item['version']}, {len(item['actions'])} acción(es), {count} archivo(s)")
