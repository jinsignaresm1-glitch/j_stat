# SPDX-License-Identifier: GPL-3.0-only
"""Interfaz de escritorio ampliable de j_stat."""

import base64
import csv
import json
import logging
import shutil
import subprocess
import threading
import tkinter as tk
import webbrowser
from io import BytesIO
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from urllib.parse import urlparse

from PIL import Image, ImageTk

from . import VERSION
from . import core
from . import reporting
from . import ai_assist
from .interpretation import explain


class JstatApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"j_stat {VERSION}")
        self.geometry("1200x760")
        self.minsize(850, 560)
        self.settings = core.load_settings()
        self.rscript = self.settings.get("rscript")
        self.project = core.new_project()
        self.project_path = None
        self.dirty = False
        self.sheet_widgets = {}
        self.analysis_tabs = {}
        self.images = []
        self.busy = False
        self.active_sheet = 0
        self._build_ui()
        try:
            core.ensure_builtin()
        except Exception as err:
            logging.exception("No se pudo cargar el complemento incluido")
            messagebox.showwarning("Complemento incluido", str(err), parent=self)
        self.refresh_menus()
        self.refresh_workspace()
        self.after(150, self._startup_r)
        self.protocol("WM_DELETE_WINDOW", self.close_app)

    def _build_ui(self):
        self.menu_bar = tk.Menu(self)
        self.config(menu=self.menu_bar)
        toolbar = ttk.Frame(self, padding=(8, 5))
        toolbar.pack(fill="x")
        for label, command in (("Nuevo", self.new_project), ("Abrir", self.open_project),
                               ("Importar datos", self.import_data), ("Guardar", self.save_project),
                               ("Añadir fila", self.add_row), ("Complementos", self.manage_plugins)):
            ttk.Button(toolbar, text=label, command=command).pack(side="left", padx=2)
        self.r_label = ttk.Label(toolbar, text="R: sin configurar")
        self.r_label.pack(side="right", padx=6)
        frame = ttk.PanedWindow(self, orient="horizontal")
        frame.pack(fill="both", expand=True)
        left = ttk.Frame(frame, padding=6)
        frame.add(left, weight=1)
        ttk.Label(left, text="Proyecto", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))
        self.navigation = ttk.Treeview(left, show="tree", selectmode="browse")
        self.navigation.pack(fill="both", expand=True)
        self.navigation.bind("<<TreeviewSelect>>", self._navigate)
        right = ttk.Frame(frame, padding=6)
        frame.add(right, weight=5)
        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill="both", expand=True)
        self.notebook.bind("<<NotebookTabChanged>>", self._tab_changed)
        self.status = tk.StringVar(value="Listo")
        ttk.Label(self, textvariable=self.status, anchor="w", relief="sunken", padding=3).pack(fill="x")

    def _startup_r(self):
        if self.rscript and core.r_version(self.rscript):
            self._set_r(self.rscript)
            return
        found = core.find_r_quick()
        if found:
            self._set_r(found)
        else:
            self.rscript = None
            self.r_label.config(text="R: no encontrado")
            if messagebox.askyesno("Configurar R", "No se encontró R en las rutas habituales. ¿Desea localizar Rscript.exe manualmente?", parent=self):
                self.choose_r()

    def _set_r(self, path):
        version = core.r_version(path)
        if not version:
            messagebox.showerror("R", "No se pudo ejecutar el archivo seleccionado.", parent=self)
            return
        self.rscript = str(path)
        self.settings["rscript"] = self.rscript
        core.save_settings(self.settings)
        self.r_label.config(text=f"R {version}")
        self.status.set(f"R configurado: {self.rscript}")

    def choose_r(self):
        path = filedialog.askopenfilename(title="Seleccione Rscript.exe", filetypes=[("Rscript", "Rscript.exe"), ("Ejecutables", "*.exe")], parent=self)
        if path:
            self._set_r(path)

    def search_r(self):
        self.status.set("Buscando R en las unidades locales...")
        def task():
            found = core.find_r_deep()
            self.after(0, lambda: self._search_done(found))
        threading.Thread(target=task, daemon=True).start()

    def _search_done(self, found):
        if found:
            self._set_r(found[0])
        else:
            self.status.set("No se encontró R; puede seleccionar Rscript.exe manualmente")
            messagebox.showinfo("Búsqueda de R", "No se encontró R. Use Configurar R → Selección manual.", parent=self)

    def refresh_menus(self):
        self.menu_bar.delete(0, "end")
        menus = {}
        def top(name):
            menu = tk.Menu(self.menu_bar, tearoff=False)
            self.menu_bar.add_cascade(label=name, menu=menu)
            menus[name] = menu
            return menu
        file_menu = top("Archivo")
        for label, command in (("Nuevo proyecto", self.new_project), ("Abrir proyecto...", self.open_project),
                               ("Guardar", self.save_project), ("Guardar como...", self.save_as),
                               ("Importar CSV/Excel...", self.import_data), ("Exportar hoja CSV...", self.export_sheet),
                               ("Exportar análisis...", self.export_current_analysis),
                               ("Exportar gráfico...", self.export_current_graph),
                               ("Salir", self.close_app)):
            file_menu.add_command(label=label, command=command)
        data_menu = top("Datos")
        for label, command in (("Añadir hoja", self.add_sheet), ("Renombrar hoja", self.rename_sheet),
                               ("Añadir fila", self.add_row), ("Eliminar fila seleccionada", self.delete_row),
                               ("Añadir columna", self.add_column), ("Propiedades de columna...", self.column_properties),
                               ("Pegar desde portapapeles", self.paste_data)):
            data_menu.add_command(label=label, command=command)
        for name in ("Gráficos", "Describir", "Comparar", "Relacionar"):
            top(name)
        plugin_menu = top("Complementos")
        plugin_menu.add_command(label="Instalar complemento...", command=self.install_plugin)
        plugin_menu.add_command(label="Administrar complementos...", command=self.manage_plugins)
        ai_menu = top("Asistente IA")
        ai_menu.add_command(label="Abrir o mostrar chat IA", command=self.show_ai_chat)
        ai_menu.add_command(label="Seleccionar análisis y copiar al chat...", command=self.ai_select_analyses)
        ai_menu.add_command(label="Operacionalizar variables...", command=self.operationalize_variables)
        ai_menu.add_command(label="Configurar asistente...", command=self.configure_ai)
        help_menu = top("Ayuda")
        help_menu.add_command(label="Libro: Estadística descriptiva con R...", command=lambda: self.open_book("unap", 1))
        help_menu.add_command(label="Libro: Learning Statistics with R...", command=lambda: self.open_book("navarro", 1))
        help_menu.add_command(label="Fuentes y licencias de los libros...", command=self.open_book_sources)
        help_menu.add_separator()
        help_menu.add_command(label="Configurar R: selección manual...", command=self.choose_r)
        help_menu.add_command(label="Configurar R: buscar en el equipo", command=self.search_r)
        help_menu.add_command(label="Acerca de j_stat", command=lambda: messagebox.showinfo("j_stat", f"j_stat {VERSION}\nInterfaz estadística extensible para R.", parent=self))
        disabled = set(self.settings.get("disabled_plugins", []))
        for manifest, directory in core.installed_plugins():
            if manifest["id"] in disabled:
                continue
            for action in manifest["actions"]:
                route = action["menu"]
                if route[0] in ("Archivo", "Datos", "Complementos", "Ayuda"):
                    continue
                parent = menus.get(route[0]) or top(route[0])
                for segment in route[1:]:
                    child = next((parent.entrycget(i, "menu") for i in range(parent.index("end") + 1)
                                  if parent.type(i) == "cascade" and parent.entrycget(i, "label") == segment), None) if parent.index("end") is not None else None
                    if child:
                        parent = self.nametowidget(child)
                    else:
                        sub = tk.Menu(parent, tearoff=False)
                        parent.add_cascade(label=segment, menu=sub)
                        parent = sub
                parent.add_command(label=action["label"],
                                   command=lambda m=manifest, d=directory, a=action: self.analysis_dialog(m, d, a))

    def refresh_workspace(self):
        self.sheet_widgets.clear()
        self.analysis_tabs.clear()
        self.images.clear()
        for tab in self.notebook.tabs():
            self.notebook.forget(tab)
        self.navigation.delete(*self.navigation.get_children())
        sheets_node = self.navigation.insert("", "end", text="Hojas de datos", open=True)
        analyses_node = self.navigation.insert("", "end", text="Análisis", open=True)
        operational_node = self.navigation.insert("", "end", text="Operacionalización", open=True)
        for i, sheet in enumerate(self.project["sheets"]):
            self.navigation.insert(sheets_node, "end", iid=f"sheet:{i}", text=sheet["name"])
            self._render_sheet(i)
        for i, analysis in enumerate(self.project.get("analyses", [])):
            self.navigation.insert(analyses_node, "end", iid=f"analysis:{i}", text=analysis["title"])
            self._render_analysis(i, analysis)
        for i, record in enumerate(self.project.get("operationalizations", [])):
            self.navigation.insert(operational_node, "end", iid=f"operationalization:{i}",
                                   text=record.get("fields", {}).get("variable") or f"Variable {i+1}")
            self._render_operationalization(i, record)
        if self.project["sheets"]:
            self.active_sheet = min(self.active_sheet, len(self.project["sheets"]) - 1)
            self.notebook.select(self.active_sheet)
        self._update_title()

    def _render_sheet(self, index):
        sheet = self.project["sheets"][index]
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text=sheet["name"])
        ids = [c["id"] for c in sheet["columns"]]
        grid = ttk.Treeview(frame, columns=ids, show="headings", selectmode="browse")
        for col in sheet["columns"]:
            grid.heading(col["id"], text=col["name"])
            grid.column(col["id"], width=145, minwidth=80, stretch=True)
        ybar = ttk.Scrollbar(frame, orient="vertical", command=grid.yview)
        xbar = ttk.Scrollbar(frame, orient="horizontal", command=grid.xview)
        grid.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        grid.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        for row_i, row in enumerate(sheet["rows"]):
            grid.insert("", "end", iid=str(row_i), values=row)
        grid.bind("<Double-1>", lambda event, i=index: self.edit_cell(event, i))
        self.sheet_widgets[index] = grid

    def current_sheet(self):
        return self.project["sheets"][self.active_sheet]

    def _tab_changed(self, _event=None):
        selected = self.notebook.select()
        if selected:
            index = self.notebook.index(selected)
            if index < len(self.project["sheets"]):
                self.active_sheet = index

    def _navigate(self, _event=None):
        selection = self.navigation.selection()
        if selection:
            item = selection[0]
            if ":" in item:
                kind, number = item.split(":")
                offset = (0 if kind == "sheet" else len(self.project["sheets"]) if kind == "analysis"
                          else len(self.project["sheets"]) + len(self.project.get("analyses", [])))
                self.notebook.select(offset + int(number))

    def edit_cell(self, event, sheet_index):
        grid = self.sheet_widgets[sheet_index]
        row_id = grid.identify_row(event.y)
        col_id = grid.identify_column(event.x)
        if not row_id or not col_id:
            return
        column = int(col_id[1:]) - 1
        box = grid.bbox(row_id, col_id)
        if not box:
            return
        row = self.project["sheets"][sheet_index]["rows"][int(row_id)]
        entry = ttk.Entry(grid)
        entry.insert(0, row[column])
        entry.place(x=box[0], y=box[1], width=box[2], height=box[3])
        entry.focus_set()
        entry.select_range(0, "end")
        def finish(save=True):
            if not entry.winfo_exists():
                return
            if save:
                row[column] = entry.get()
                grid.item(row_id, values=row)
                self.mark_dirty()
            entry.destroy()
        entry.bind("<Return>", lambda _: finish())
        entry.bind("<FocusOut>", lambda _: finish())
        entry.bind("<Escape>", lambda _: finish(False))

    def mark_dirty(self):
        self.dirty = True
        self._update_title()

    def _update_title(self):
        name = self.project_path.name if self.project_path else self.project["name"]
        self.title(f"{'*' if self.dirty else ''}{name} — j_stat {VERSION}")

    def _confirm_discard(self):
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel("Guardar cambios", "¿Desea guardar el proyecto antes de continuar?", parent=self)
        if answer is None:
            return False
        return self.save_project() if answer else True

    def new_project(self):
        if self._confirm_discard():
            self.project = core.new_project()
            self.project_path = None
            self.dirty = False
            self.active_sheet = 0
            self.refresh_workspace()

    def open_project(self):
        if not self._confirm_discard():
            return
        path = filedialog.askopenfilename(title="Abrir proyecto", filetypes=[("Proyecto Jstat", "*.jstat"), ("Todos", "*.*")], parent=self)
        if path:
            try:
                self.project = core.open_project(path)
                self.project_path = Path(path)
                self.dirty = False
                self.active_sheet = 0
                self.refresh_workspace()
            except Exception as err:
                messagebox.showerror("Abrir proyecto", str(err), parent=self)

    def save_project(self):
        if not self.project_path:
            return self.save_as()
        try:
            core.save_project(self.project, self.project_path)
            self.dirty = False
            self._update_title()
            self.status.set(f"Proyecto guardado: {self.project_path}")
            return True
        except Exception as err:
            messagebox.showerror("Guardar proyecto", str(err), parent=self)
            return False

    def save_as(self):
        path = filedialog.asksaveasfilename(title="Guardar proyecto", defaultextension=".jstat", filetypes=[("Proyecto Jstat", "*.jstat")], parent=self)
        if not path:
            return False
        self.project_path = Path(path)
        self.project["name"] = self.project_path.stem
        return self.save_project()

    def import_data(self):
        path = filedialog.askopenfilename(title="Importar datos", filetypes=[("Datos CSV y Excel", "*.csv *.xlsx"), ("CSV", "*.csv"), ("Excel", "*.xlsx")], parent=self)
        if not path:
            return
        try:
            sheets = core.sheet_from_xlsx(path) if Path(path).suffix.lower() == ".xlsx" else [core.sheet_from_csv(path)]
            if not sheets:
                raise ValueError("El archivo no contiene hojas con datos")
            if len(self.project["sheets"]) == 1 and not self.project["sheets"][0]["rows"]:
                self.project["sheets"] = sheets
            else:
                self.project["sheets"].extend(sheets)
            self.active_sheet = len(self.project["sheets"]) - len(sheets)
            self.mark_dirty()
            self.refresh_workspace()
        except Exception as err:
            messagebox.showerror("Importar datos", str(err), parent=self)

    def export_sheet(self):
        path = filedialog.asksaveasfilename(title="Exportar hoja", defaultextension=".csv", filetypes=[("CSV", "*.csv")], parent=self)
        if path:
            try:
                core.export_csv(self.current_sheet(), path)
                self.status.set(f"Hoja exportada: {path}")
            except Exception as err:
                messagebox.showerror("Exportar hoja", str(err), parent=self)

    def add_sheet(self):
        name = simpledialog.askstring("Nueva hoja", "Nombre de la hoja:", parent=self)
        if name:
            self.project["sheets"].append(core.new_sheet(name.strip()))
            self.active_sheet = len(self.project["sheets"]) - 1
            self.mark_dirty()
            self.refresh_workspace()

    def rename_sheet(self):
        sheet = self.current_sheet()
        name = simpledialog.askstring("Renombrar hoja", "Nombre:", initialvalue=sheet["name"], parent=self)
        if name:
            sheet["name"] = name.strip()
            self.mark_dirty()
            self.refresh_workspace()

    def add_row(self):
        sheet = self.current_sheet()
        sheet["rows"].append([""] * len(sheet["columns"]))
        self.sheet_widgets[self.active_sheet].insert("", "end", iid=str(len(sheet["rows"]) - 1), values=sheet["rows"][-1])
        self.mark_dirty()

    def delete_row(self):
        grid = self.sheet_widgets[self.active_sheet]
        selected = grid.selection()
        if selected:
            del self.current_sheet()["rows"][int(selected[0])]
            self.mark_dirty()
            self.refresh_workspace()

    def add_column(self):
        sheet = self.current_sheet()
        name = simpledialog.askstring("Nueva columna", "Nombre de la variable:", parent=self)
        if not name:
            return
        used = {c["id"] for c in sheet["columns"]}
        i = 1
        while f"c{i}" in used:
            i += 1
        sheet["columns"].append({"id": f"c{i}", "name": name.strip(), "type": "numeric"})
        for row in sheet["rows"]:
            row.append("")
        self.mark_dirty()
        self.refresh_workspace()

    def column_properties(self):
        sheet = self.current_sheet()
        dialog = tk.Toplevel(self)
        dialog.title("Propiedades de columna")
        dialog.transient(self)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=14)
        body.pack(fill="both", expand=True)
        choices = [f"{c['id']} — {c['name']}" for c in sheet["columns"]]
        selected = tk.StringVar(value=choices[0])
        name = tk.StringVar(value=sheet["columns"][0]["name"])
        kind = tk.StringVar(value=sheet["columns"][0]["type"])
        ttk.Label(body, text="Columna").grid(row=0, column=0, sticky="w")
        combo = ttk.Combobox(body, values=choices, textvariable=selected, state="readonly", width=30)
        combo.grid(row=0, column=1, pady=3)
        ttk.Label(body, text="Nombre").grid(row=1, column=0, sticky="w")
        ttk.Entry(body, textvariable=name).grid(row=1, column=1, sticky="ew", pady=3)
        ttk.Label(body, text="Tipo").grid(row=2, column=0, sticky="w")
        ttk.Combobox(body, textvariable=kind, values=["numeric", "text", "date", "boolean"], state="readonly").grid(row=2, column=1, sticky="ew", pady=3)
        def changed(_=None):
            item = sheet["columns"][choices.index(selected.get())]
            name.set(item["name"])
            kind.set(item["type"])
        combo.bind("<<ComboboxSelected>>", changed)
        def accept():
            item = sheet["columns"][choices.index(selected.get())]
            item["name"] = name.get().strip() or item["name"]
            item["type"] = kind.get()
            self.mark_dirty()
            self.refresh_workspace()
            dialog.destroy()
        ttk.Button(body, text="Guardar", command=accept).grid(row=3, column=1, sticky="e", pady=9)

    def paste_data(self):
        try:
            text = self.clipboard_get()
        except tk.TclError:
            return
        incoming = list(csv.reader(text.splitlines(), delimiter="\t"))
        if not incoming:
            return
        sheet = self.current_sheet()
        grid = self.sheet_widgets[self.active_sheet]
        selected = grid.selection()
        start = int(selected[0]) if selected else len(sheet["rows"])
        for index, values in enumerate(incoming):
            while start + index >= len(sheet["rows"]):
                sheet["rows"].append([""] * len(sheet["columns"]))
            for col, value in enumerate(values[:len(sheet["columns"])]):
                sheet["rows"][start + index][col] = value
        self.mark_dirty()
        self.refresh_workspace()

    def install_plugin(self):
        path = filedialog.askopenfilename(title="Instalar complemento", filetypes=[("Complemento ZIP", "*.zip")], parent=self)
        if not path:
            return
        try:
            manifest = core.inspect_plugin(path)
            core.check_compat(manifest, self.rscript)
            actions = "\n".join(" → ".join(a["menu"] + [a["label"]]) for a in manifest["actions"])
            packages = manifest["requires"]["r_packages"]
            detail = (f"{manifest['name']} v{manifest['version']}\nAutor: {manifest['author']}\n\n"
                      f"Añadirá:\n{actions}\n\nPaquetes R: {', '.join(packages) or 'ninguno'}\n\n¿Instalar?")
            if not messagebox.askyesno("Instalar complemento", detail, parent=self):
                return
            if packages and self.rscript:
                missing = self._missing_r_packages(packages)
                if missing:
                    if not messagebox.askyesno("Dependencias de R", f"Faltan: {', '.join(missing)}. ¿Autoriza instalarlos desde CRAN?", parent=self):
                        return
                    self._install_r_packages(missing)
            core.install_plugin(path, self.rscript)
            self.refresh_menus()
            self.status.set(f"Complemento instalado: {manifest['name']}")
        except Exception as err:
            logging.exception("Error al instalar complemento")
            messagebox.showerror("Instalar complemento", str(err), parent=self)

    def _missing_r_packages(self, packages):
        code = "cat(paste(setdiff(c(" + ",".join(json.dumps(x) for x in packages) + "), rownames(installed.packages())), collapse=','))"
        result = subprocess.run([self.rscript, "-e", code], capture_output=True, text=True, errors="replace", timeout=30)
        if result.returncode:
            raise RuntimeError(result.stderr[-1000:])
        return [x for x in result.stdout.strip().split(",") if x]

    def _install_r_packages(self, packages):
        code = "install.packages(c(" + ",".join(json.dumps(x) for x in packages) + "), repos='https://cloud.r-project.org')"
        result = subprocess.run([self.rscript, "-e", code], capture_output=True, text=True, errors="replace", timeout=300)
        if result.returncode or self._missing_r_packages(packages):
            raise RuntimeError("No se pudieron instalar las dependencias de R. " + result.stderr[-1000:])

    def manage_plugins(self):
        dialog = tk.Toplevel(self)
        dialog.title("Administrar complementos")
        dialog.geometry("630x350")
        dialog.transient(self)
        frame = ttk.Frame(dialog, padding=10)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=("nombre", "version", "estado", "acciones"), show="headings")
        for key, label, width in (("nombre", "Complemento", 240), ("version", "Versión", 90), ("estado", "Estado", 100), ("acciones", "Acciones", 80)):
            tree.heading(key, text=label)
            tree.column(key, width=width)
        tree.pack(fill="both", expand=True)
        names = {}
        disabled = set(self.settings.get("disabled_plugins", []))
        def refill():
            tree.delete(*tree.get_children())
            names.clear()
            for manifest, path in core.installed_plugins():
                ident = manifest["id"]
                names[ident] = (manifest, path)
                tree.insert("", "end", iid=ident, text=manifest["name"],
                            values=(manifest["name"], manifest["version"], "Desactivado" if ident in disabled else "Activo", len(manifest["actions"])))
        refill()
        def toggle():
            selected = tree.selection()
            if not selected:
                return
            ident = selected[0]
            if ident in disabled:
                disabled.remove(ident)
            else:
                disabled.add(ident)
            self.settings["disabled_plugins"] = sorted(disabled)
            core.save_settings(self.settings)
            self.refresh_menus()
            refill()
        def remove():
            selected = tree.selection()
            if not selected:
                return
            ident = selected[0]
            if messagebox.askyesno("Desinstalar", f"¿Desinstalar {ident}?", parent=dialog):
                shutil.rmtree(names[ident][1])
                self.refresh_menus()
                refill()
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Instalar ZIP...", command=lambda: (dialog.destroy(), self.install_plugin())).pack(side="left", padx=3)
        ttk.Button(buttons, text="Activar / desactivar", command=toggle).pack(side="left", padx=3)
        ttk.Button(buttons, text="Desinstalar", command=remove).pack(side="left", padx=3)
        ttk.Button(buttons, text="Cerrar", command=dialog.destroy).pack(side="right", padx=3)

    def analysis_dialog(self, manifest, directory, action, existing=None):
        if not self.rscript:
            messagebox.showwarning("R no configurado", "Configure R antes de ejecutar análisis.", parent=self)
            return
        sheet_index = existing["sheet"] if existing else self.active_sheet
        sheet = self.project["sheets"][sheet_index]
        dialog = tk.Toplevel(self)
        dialog.title("Opciones: " + action["label"])
        dialog.transient(self)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill="both", expand=True)
        selected = {}
        options = {}
        row = 0
        for field in action["inputs"]:
            choices = [c for c in sheet["columns"] if field["kind"] == "any_column" or
                       (field["kind"] == "numeric_column" and c["type"] == "numeric") or
                       (field["kind"] == "text_column" and c["type"] == "text")]
            ttk.Label(body, text=field["label"]).grid(row=row, column=0, sticky="w", pady=5)
            labels = [f"{c['name']} [{c['id']}]" for c in choices]
            old = existing.get("selections", {}).get(field["id"]) if existing else None
            initial = next((f"{c['name']} [{c['id']}]" for c in choices if c["id"] == old),
                           labels[0] if labels else "")
            value = tk.StringVar(value=initial)
            selected[field["id"]] = (value, choices)
            ttk.Combobox(body, values=labels, textvariable=value,
                         state="readonly", width=34).grid(row=row, column=1, sticky="ew", pady=5)
            row += 1
        for option in action["options"]:
            old = existing.get("options", {}).get(option["id"], option["default"]) if existing else option["default"]
            value = tk.BooleanVar(value=old) if option["kind"] == "boolean" else tk.StringVar(value=old)
            options[option["id"]] = value
            if option["kind"] == "boolean":
                ttk.Checkbutton(body, text=option["label"], variable=value).grid(row=row, column=0, columnspan=2, sticky="w", pady=4)
            else:
                ttk.Label(body, text=option["label"]).grid(row=row, column=0, sticky="w", pady=4)
                if option["kind"] == "choice":
                    ttk.Combobox(body, values=option["choices"], textvariable=value,
                                 state="readonly", width=34).grid(row=row, column=1, sticky="ew", pady=4)
                else:
                    holder = ttk.Frame(body)
                    holder.grid(row=row, column=1, sticky="ew", pady=4)
                    ttk.Entry(holder, textvariable=value, width=34).pack(side="left", fill="x", expand=True)
                    if option["kind"] == "color":
                        ttk.Button(holder, text="Color...", command=lambda v=value: self.pick_color(v)).pack(side="left", padx=4)
            row += 1
        def start():
            selections = {}
            for field in action["inputs"]:
                value, choices = selected[field["id"]]
                found = next((c for c in choices if f"{c['name']} [{c['id']}]" == value.get()), None)
                if not found and field["required"]:
                    messagebox.showwarning("Entrada requerida", f"Seleccione {field['label']}", parent=dialog)
                    return
                if found:
                    selections[field["id"]] = found["id"]
            opt_values = {key: value.get() for key, value in options.items()}
            for option in action["options"]:
                if option["kind"] == "choice" and opt_values[option["id"]] not in option["choices"]:
                    messagebox.showwarning("Opción", f"Seleccione un valor válido para {option['label']}", parent=dialog)
                    return
            dialog.destroy()
            self.execute_analysis(manifest, directory, action, sheet, selections, opt_values,
                                  sheet_index=sheet_index,
                                  replace_index=self.project["analyses"].index(existing) if existing else None)
        ttk.Button(body, text="Ejecutar", command=start).grid(row=row, column=1, sticky="e", pady=(12, 0))

    def pick_color(self, variable):
        chosen = colorchooser.askcolor(color=variable.get() or "#FFFFFF", parent=self)
        if chosen[1]:
            variable.set(chosen[1])

    def execute_analysis(self, manifest, directory, action, sheet, selections, options,
                         sheet_index=None, replace_index=None):
        if self.busy:
            messagebox.showinfo("Análisis", "Ya hay un análisis en curso.", parent=self)
            return
        self.busy = True
        self.status.set(f"Ejecutando {action['label']}...")
        if sheet_index is None:
            sheet_index = self.active_sheet
        snapshot = json.loads(json.dumps(sheet))
        def task():
            try:
                result = core.run_action(directory, action, snapshot, selections, options, self.rscript)
                self.after(0, lambda: self._analysis_done(manifest, action, selections, options,
                                                         result, sheet_index, replace_index))
            except Exception as err:
                logging.exception("Error de análisis")
                self.after(0, lambda message=str(err): self._analysis_error(message))
        threading.Thread(target=task, daemon=True).start()

    def _analysis_done(self, manifest, action, selections, options, result, sheet_index, replace_index):
        self.busy = False
        analysis = {"title": action["label"], "plugin_id": manifest["id"],
                    "plugin_version": manifest["version"], "action_id": action["id"],
                    "sheet": sheet_index, "selections": selections, "options": options,
                    "result": result}
        if replace_index is not None:
            previous = self.project["analyses"][replace_index]
            analysis["zoom"] = previous.get("zoom", 1.0)
            analysis["table_style"] = previous.get("table_style", {})
            analysis["ai_notes"] = previous.get("ai_notes", "")
        if replace_index is None:
            self.project["analyses"].append(analysis)
            selected_index = len(self.project["analyses"]) - 1
        else:
            self.project["analyses"][replace_index] = analysis
            selected_index = replace_index
        self.mark_dirty()
        self.refresh_workspace()
        self.notebook.select(len(self.project["sheets"]) + selected_index)
        self.status.set(f"Análisis terminado: {action['label']}")

    def _analysis_error(self, message):
        self.busy = False
        self.status.set("Error de análisis")
        messagebox.showerror("Análisis", message, parent=self)

    def _render_analysis(self, index, analysis):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text=analysis["title"])
        ttk.Label(frame, text=f"{analysis['title']}  ·  {analysis['plugin_id']} {analysis['plugin_version']}",
                  padding=(8, 5)).pack(anchor="w")
        header = ttk.Frame(frame, padding=(6, 2))
        header.pack(fill="x")
        first_row = ttk.Frame(header)
        first_row.pack(fill="x")
        second_row = ttk.Frame(header)
        second_row.pack(fill="x", pady=(2, 0))
        controls = (("Recalcular", lambda a=analysis: self.recalculate(a)),
                    ("Opciones / gráfico", lambda a=analysis: self.edit_analysis_options(a)),
                    ("Estilo de tabla", lambda a=analysis: self.customize_table(a)),
                    ("Exportar análisis", lambda a=analysis: self.export_analysis(a)),
                    ("Exportar gráfico", lambda a=analysis: self.export_graph_dialog(a)),
                    ("Libro de consulta", lambda a=analysis: self.open_analysis_book(a)),
                    ("Consultar IA", lambda a=analysis: self.ai_analysis(a)))
        for i, (label, command) in enumerate(controls):
            ttk.Button(first_row if i < 4 else second_row, text=label, command=command).pack(side="left", padx=2)
        ttk.Button(second_row, text="−", width=3, command=lambda a=analysis: self.zoom_analysis(a, -0.2)).pack(side="right")
        ttk.Label(second_row, text=f"{round(analysis.get('zoom', 1.0) * 100)} %").pack(side="right", padx=4)
        ttk.Button(second_row, text="+", width=3, command=lambda a=analysis: self.zoom_analysis(a, 0.2)).pack(side="right")
        tabs = ttk.Notebook(frame)
        tabs.pack(fill="both", expand=True)
        self.analysis_tabs[index] = tabs
        explanation = ttk.Frame(tabs, padding=12)
        tabs.add(explanation, text="Interpretación")
        self._render_explanation(explanation, analysis)
        for panel in analysis["result"]["panels"]:
            area = ttk.Frame(tabs, padding=8)
            tabs.add(area, text=panel["title"])
            if panel["type"] == "table":
                self._render_table(area, panel, analysis)
            elif panel["type"] == "chart" and panel.get("image_base64"):
                self._render_chart(area, panel, analysis)
            elif panel["type"] == "text":
                text = tk.Text(area, wrap="word")
                text.insert("1.0", panel["content"])
                text.config(state="disabled")
                text.pack(fill="both", expand=True)

    def _render_explanation(self, parent, analysis):
        info = explain(analysis)
        text = tk.Text(parent, wrap="word", font=("Segoe UI", max(10, round(11 * analysis.get("zoom", 1.0)))))
        text.pack(fill="both", expand=True)
        for title, key in (("Qué hace el análisis", "description"),
                           ("Lectura de los resultados", "result"),
                           ("Qué conviene revisar", "caution")):
            text.insert("end", title + "\n", "heading")
            text.insert("end", info[key] + "\n\n")
        if analysis.get("ai_notes"):
            text.insert("end", "Notas de la IA revisadas por el usuario\n", "heading")
            text.insert("end", analysis["ai_notes"] + "\n\n")
        text.insert("end", f"Libro: {info['book_title']}; {info['book_topic']}, página PDF {info['book_page']}.\n", "link")
        text.tag_configure("heading", font=("Segoe UI", 12, "bold"))
        text.tag_configure("link", foreground="#075DAA", underline=True)
        text.tag_bind("link", "<Button-1>", lambda _: self.open_analysis_book(analysis))
        text.config(state="disabled")

    def _render_table(self, parent, panel, analysis):
        style = {"background": "#FFFFFF", "header": "#DCE8F2", "text": "#17212B",
                 "lines": True, "decimals": 4, **analysis.get("table_style", {})}
        zoom = analysis.get("zoom", 1.0)
        canvas = tk.Canvas(parent, background=style["background"], highlightthickness=0)
        ybar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        xbar = ttk.Scrollbar(parent, orient="horizontal", command=canvas.xview)
        canvas.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        table = tk.Frame(canvas, background=style["background"])
        canvas.create_window((0, 0), window=table, anchor="nw")
        border = 1 if style["lines"] else 0
        for row_i, values in enumerate([panel["columns"]] + panel["rows"][:500]):
            for col_i, value in enumerate(values):
                if isinstance(value, (float, int)) and not isinstance(value, bool):
                    places = int(style["decimals"])
                    display = (f"{value:.3e}" if isinstance(value, float) and value != 0 and abs(value) < 10 ** (-places)
                               else f"{value:,.{places}f}".rstrip("0").rstrip("."))
                else:
                    display = "" if value is None else str(value)
                tk.Label(table, text=display, anchor="w", justify="left", wraplength=round(260 * zoom),
                         font=("Segoe UI", max(8, round(10 * zoom)), "bold" if row_i == 0 else "normal"),
                         fg=style["text"], bg=style["header"] if row_i == 0 else style["background"],
                         relief="solid" if border else "flat", bd=border,
                         padx=round(7 * zoom), pady=round(5 * zoom),
                         width=max(14, min(28, round(22 * zoom)))).grid(row=row_i, column=col_i, sticky="nsew")
        if len(panel["rows"]) > 500:
            tk.Label(table, text="Se muestran 500 filas; la exportación incluye todas.",
                     bg=style["background"]).grid(row=501, column=0, columnspan=len(panel["columns"]))
        table.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))

    def _render_chart(self, parent, panel, analysis):
        zoom = analysis.get("zoom", 1.0)
        raw = base64.b64decode(panel["image_base64"])
        picture = Image.open(BytesIO(raw))
        if zoom != 1.0:
            picture = picture.resize((max(1, round(picture.width * zoom)),
                                      max(1, round(picture.height * zoom))), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(picture)
        self.images.append(photo)
        canvas = tk.Canvas(parent, background="white", highlightthickness=0)
        ybar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        xbar = ttk.Scrollbar(parent, orient="horizontal", command=canvas.xview)
        canvas.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        canvas.create_image(0, 0, image=photo, anchor="nw")
        canvas.configure(scrollregion=(0, 0, picture.width, picture.height))

    def zoom_analysis(self, analysis, delta):
        analysis["zoom"] = round(max(0.4, min(3.0, analysis.get("zoom", 1.0) + delta)), 2)
        index = self.project["analyses"].index(analysis)
        self.mark_dirty()
        self.refresh_workspace()
        self.notebook.select(len(self.project["sheets"]) + index)

    def customize_table(self, analysis):
        current = {"background": "#FFFFFF", "header": "#DCE8F2", "text": "#17212B",
                   "lines": True, "decimals": 4, **analysis.get("table_style", {})}
        dialog = tk.Toplevel(self)
        dialog.title("Personalizar tablas")
        dialog.transient(self)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=14)
        body.pack(fill="both", expand=True)
        variables = {}
        for row, (key, label) in enumerate((("background", "Fondo"), ("header", "Cabecera"), ("text", "Texto"))):
            var = tk.StringVar(value=current[key])
            variables[key] = var
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=4)
            ttk.Entry(body, textvariable=var, width=18).grid(row=row, column=1, pady=4)
            ttk.Button(body, text="Color...", command=lambda v=var: self.pick_color(v)).grid(row=row, column=2, padx=5)
        lines = tk.BooleanVar(value=current["lines"])
        decimals = tk.IntVar(value=current["decimals"])
        ttk.Checkbutton(body, text="Mostrar líneas", variable=lines).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Label(body, text="Decimales").grid(row=4, column=0, sticky="w")
        ttk.Spinbox(body, from_=0, to=10, textvariable=decimals, width=5).grid(row=4, column=1, sticky="w")
        def accept():
            try:
                for var in variables.values():
                    self.winfo_rgb(var.get())
                count = decimals.get()
                if not 0 <= count <= 10:
                    raise ValueError("Los decimales deben estar entre 0 y 10")
                analysis["table_style"] = {**{k: v.get() for k, v in variables.items()},
                                           "lines": lines.get(), "decimals": count}
                index = self.project["analyses"].index(analysis)
                dialog.destroy()
                self.mark_dirty()
                self.refresh_workspace()
                self.notebook.select(len(self.project["sheets"]) + index)
            except Exception as err:
                messagebox.showerror("Estilo de tabla", str(err), parent=dialog)
        ttk.Button(body, text="Aplicar", command=accept).grid(row=5, column=2, pady=8)

    def current_analysis(self):
        selected = self.notebook.select()
        if not selected:
            return None
        index = self.notebook.index(selected) - len(self.project["sheets"])
        return self.project["analyses"][index] if 0 <= index < len(self.project["analyses"]) else None

    def export_current_analysis(self):
        analysis = self.current_analysis()
        if analysis:
            self.export_analysis(analysis)
        else:
            messagebox.showinfo("Exportar", "Abra un análisis para exportarlo.", parent=self)

    def export_analysis(self, analysis):
        path = filedialog.asksaveasfilename(title="Exportar análisis", defaultextension=".pdf",
                                            filetypes=[("Documento PDF", "*.pdf"), ("Página HTML", "*.html")], parent=self)
        if not path:
            return
        try:
            if Path(path).suffix.lower() == ".html":
                reporting.export_html(analysis, path)
            else:
                reporting.export_pdf(analysis, path)
            self.status.set(f"Análisis exportado: {path}")
        except Exception as err:
            messagebox.showerror("Exportar análisis", str(err), parent=self)

    def export_current_graph(self):
        analysis = self.current_analysis()
        if analysis:
            self.export_graph_dialog(analysis)
        else:
            messagebox.showinfo("Exportar", "Abra un análisis con gráfico.", parent=self)

    def export_graph_dialog(self, analysis):
        charts = [p for p in analysis["result"]["panels"] if p["type"] == "chart"]
        if not charts:
            messagebox.showinfo("Exportar gráfico", "Este análisis no contiene gráficos.", parent=self)
            return
        panel = charts[0]
        if len(charts) > 1:
            name = simpledialog.askstring("Exportar gráfico", "Elija el título:\n" + "\n".join(p["title"] for p in charts),
                                          initialvalue=panel["title"], parent=self)
            panel = next((p for p in charts if p["title"] == name), None)
            if panel is None:
                return
        path = filedialog.asksaveasfilename(title="Exportar gráfico", defaultextension=".png",
                                            filetypes=[("Imagen PNG", "*.png")], parent=self)
        if path:
            try:
                reporting.export_graph(panel, path)
                self.status.set(f"Gráfico exportado: {path}")
            except Exception as err:
                messagebox.showerror("Exportar gráfico", str(err), parent=self)

    def open_book(self, book_id, page=1):
        path = core.book_path(book_id)
        if not path:
            messagebox.showerror("Biblioteca", "No se encontró el libro incluido.", parent=self)
            return
        webbrowser.open(path.as_uri() + f"#page={page}")

    def open_analysis_book(self, analysis):
        info = explain(analysis)
        self.open_book(info["book_id"], info["book_page"])

    def open_book_sources(self):
        path = core.book_sources_path()
        if path:
            webbrowser.open(path.as_uri())
        else:
            messagebox.showerror("Biblioteca", "No se encontró la ficha de fuentes y licencias.", parent=self)

    def edit_analysis_options(self, analysis):
        match = next(((m, d, a) for m, d in core.installed_plugins() for a in m["actions"]
                      if m["id"] == analysis["plugin_id"] and a["id"] == analysis["action_id"]), None)
        if not match:
            messagebox.showerror("Opciones", "El complemento requerido no está instalado.", parent=self)
            return
        self.analysis_dialog(*match, existing=analysis)

    def configure_ai(self):
        dialog = tk.Toplevel(self)
        dialog.title("Configurar asistente IA")
        dialog.transient(self)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill="both", expand=True)
        provider = tk.StringVar(value=self.settings.get("ai_provider", "ChatGPT"))
        address = tk.StringVar(value=self.settings.get("ai_url", ai_assist.PROVIDERS["ChatGPT"]))
        ttk.Label(body, text="Proveedor").grid(row=0, column=0, sticky="w", pady=4)
        combo = ttk.Combobox(body, textvariable=provider,
                             values=list(ai_assist.PROVIDERS) + ["Otro"], state="readonly", width=35)
        combo.grid(row=0, column=1, sticky="ew", pady=4)
        combo.bind("<<ComboboxSelected>>", lambda _: address.set(ai_assist.PROVIDERS.get(provider.get(), address.get())))
        ttk.Label(body, text="Dirección HTTPS").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(body, textvariable=address, width=45).grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(body, text="Inicia sesión en la página del proveedor. j_stat no solicita ni guarda contraseñas ni claves API.",
                  wraplength=420).grid(row=2, column=0, columnspan=2, pady=8)
        def accept():
            if not ai_assist.valid_url(address.get()):
                messagebox.showerror("Dirección", "Use una dirección HTTPS válida.", parent=dialog)
                return
            self.settings["ai_provider"] = provider.get()
            self.settings["ai_url"] = address.get()
            core.save_settings(self.settings)
            dialog.destroy()
        ttk.Button(body, text="Guardar", command=accept).grid(row=3, column=1, sticky="e")

    def _open_ai_with_prompt(self, prompt):
        url = self.settings.get("ai_url", ai_assist.PROVIDERS["ChatGPT"])
        provider = self.settings.get("ai_provider", "ChatGPT")
        if not ai_assist.valid_url(url):
            self.configure_ai()
            return
        if prompt:
            self.clipboard_clear()
            self.clipboard_append(prompt)
            self.update_idletasks()
        if provider == "Gemini" or urlparse(url).hostname in {"gemini.google.com", "accounts.google.com"}:
            if not prompt or not getattr(self, "_external_ai_opened", False):
                webbrowser.open(url)
                self._external_ai_opened = True
            self.status.set("Gemini: consulta copiada; péguela en la conversación abierta" if prompt else
                            "Gemini abierto en el navegador habitual")
            return
        try:
            action = ai_assist.launch_internal(url, prompt)
            self.status.set("Chat IA abierto" if not prompt else
                            f"Chat IA {'reutilizado' if action == 'reused' else 'abierto'}; consulta copiada y preparada para insertar")
        except Exception as err:
            webbrowser.open(url)
            messagebox.showwarning("Navegador integrado", f"No se pudo abrir el navegador integrado: {err}\nSe abrió el navegador habitual. La consulta quedó copiada si había una preparada.", parent=self)

    def show_ai_chat(self):
        self._open_ai_with_prompt("")

    def ai_current_analysis(self):
        analysis = self.current_analysis()
        if analysis:
            self.ai_analysis(analysis)
        else:
            messagebox.showinfo("Asistente IA", "Abra un análisis para seleccionar sus resultados.", parent=self)

    def ai_select_analyses(self):
        analyses = self.project.get("analyses", [])
        if not analyses:
            messagebox.showinfo("Asistente IA", "Ejecute un análisis antes de solicitar su explicación.", parent=self)
            return
        current = self.current_analysis()
        dialog = tk.Toplevel(self)
        dialog.title("Seleccionar análisis para el chat")
        dialog.geometry("780x650")
        dialog.transient(self)
        body = ttk.Frame(dialog, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Seleccione los análisis calculados que quiere explicar en la conversación abierta:").pack(anchor="w")
        chosen = []
        for analysis in analyses:
            var = tk.BooleanVar(value=analysis is current or (current is None and len(analyses) == 1))
            chosen.append(var)
            ttk.Checkbutton(body, text=analysis["title"], variable=var).pack(anchor="w", pady=2)
        ttk.Label(body, text="Consulta editable:").pack(anchor="w", pady=(10, 2))
        prompt_text = tk.Text(body, wrap="word")
        prompt_text.pack(fill="both", expand=True)
        def refresh():
            selected = [analysis for analysis, flag in zip(analyses, chosen) if flag.get()]
            prompt_text.delete("1.0", "end")
            if selected:
                prompt_text.insert("1.0", ai_assist.analyses_prompt(selected))
        refresh()
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=8)
        ttk.Button(buttons, text="Actualizar selección", command=refresh).pack(side="left", padx=3)
        ttk.Button(buttons, text="Abrir o mostrar chat", command=self.show_ai_chat).pack(side="left", padx=3)
        def copy_to_chat():
            if not any(flag.get() for flag in chosen):
                messagebox.showwarning("Selección", "Seleccione al menos un análisis.", parent=dialog)
                return
            prompt = prompt_text.get("1.0", "end").strip()
            if not prompt:
                refresh()
                prompt = prompt_text.get("1.0", "end").strip()
            self._open_ai_with_prompt(prompt)
        ttk.Button(buttons, text="Copiar análisis al chat", command=copy_to_chat).pack(side="right", padx=3)

    def ai_analysis(self, analysis):
        dialog = tk.Toplevel(self)
        dialog.title("Preparar interpretación con IA")
        dialog.geometry("780x760")
        dialog.transient(self)
        body = ttk.Frame(dialog, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Seleccione los resultados que desea compartir con su asistente:").pack(anchor="w")
        selected = {}
        check_frame = ttk.Frame(body)
        check_frame.pack(fill="x", pady=5)
        for panel in analysis["result"]["panels"]:
            var = tk.BooleanVar(value=True)
            selected[panel["id"]] = var
            ttk.Checkbutton(check_frame, text=f"{panel['title']} ({panel['type']})", variable=var).pack(anchor="w")
        ttk.Label(body, text="Consulta editable (los gráficos se describen; adjunte el PNG exportado si la IA debe ver la imagen):").pack(anchor="w", pady=(8, 3))
        text = tk.Text(body, wrap="word")
        text.pack(fill="both", expand=True)
        def refresh():
            prompt = ai_assist.analysis_prompt(analysis, {k for k, v in selected.items() if v.get()})
            text.delete("1.0", "end")
            text.insert("1.0", prompt)
        refresh()
        ttk.Label(body, text="Respuesta de la IA (péguela y revísela antes de guardarla en el proyecto):").pack(anchor="w", pady=(8, 3))
        notes = tk.Text(body, height=7, wrap="word")
        notes.pack(fill="both", expand=True)
        notes.insert("1.0", analysis.get("ai_notes", ""))
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=8)
        ttk.Button(buttons, text="Actualizar selección", command=refresh).pack(side="left", padx=3)
        ttk.Button(buttons, text="Configurar IA", command=self.configure_ai).pack(side="left", padx=3)
        def open_chat():
            if not any(v.get() for v in selected.values()):
                messagebox.showwarning("Selección", "Seleccione al menos un resultado.", parent=dialog)
                return
            self._open_ai_with_prompt(text.get("1.0", "end").strip())
        ttk.Button(buttons, text="Copiar selección al chat", command=open_chat).pack(side="right", padx=3)
        def save_notes():
            analysis["ai_notes"] = notes.get("1.0", "end").strip()
            index = self.project["analyses"].index(analysis)
            dialog.destroy()
            self.mark_dirty()
            self.refresh_workspace()
            self.notebook.select(len(self.project["sheets"]) + index)
        def paste_note():
            try:
                notes.insert("insert", self.clipboard_get())
            except tk.TclError:
                pass
        ttk.Button(buttons, text="Pegar respuesta", command=paste_note).pack(side="right", padx=3)
        ttk.Button(buttons, text="Guardar nota", command=save_notes).pack(side="right", padx=3)

    def operationalize_variables(self, existing=None):
        dialog = tk.Toplevel(self)
        dialog.title("Operacionalizar variables con ayuda de IA")
        dialog.geometry("850x760")
        dialog.transient(self)
        body = ttk.Frame(dialog, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="1. Defina el estudio; 2. revise la consulta; 3. converse con la IA; 4. pegue y guarde la matriz propuesta.",
                  wraplength=790).pack(anchor="w", pady=(0, 7))
        labels = (("objetivo", "Objetivo"), ("variable", "Variable/constructo"),
                  ("poblacion", "Población y contexto"), ("unidad", "Unidad de análisis"),
                  ("dimensiones", "Dimensiones iniciales"), ("fuentes", "Fuentes/instrumentos"))
        fields = {}
        grid = ttk.Frame(body)
        grid.pack(fill="x")
        for row, (key, label) in enumerate(labels):
            ttk.Label(grid, text=label).grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar(value=existing.get("fields", {}).get(key, "") if existing else "")
            fields[key] = var
            ttk.Entry(grid, textvariable=var, width=74).grid(row=row, column=1, sticky="ew", pady=3)
        grid.columnconfigure(1, weight=1)
        ttk.Label(body, text="Consulta para el chat:").pack(anchor="w", pady=(8, 2))
        prompt_text = tk.Text(body, height=9, wrap="word")
        prompt_text.pack(fill="both", expand=True)
        ttk.Label(body, text="Respuesta de la IA / matriz revisada:").pack(anchor="w", pady=(8, 2))
        response = tk.Text(body, height=9, wrap="word")
        response.pack(fill="both", expand=True)
        if existing:
            response.insert("1.0", existing.get("response", ""))
        def refresh_prompt():
            prompt_text.delete("1.0", "end")
            prompt_text.insert("1.0", ai_assist.operationalization_prompt({k: v.get() for k, v in fields.items()}))
        refresh_prompt()
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=7)
        ttk.Button(controls, text="Actualizar consulta", command=refresh_prompt).pack(side="left", padx=2)
        ttk.Button(controls, text="Abrir chat", command=lambda: self._open_ai_with_prompt(prompt_text.get("1.0", "end").strip())).pack(side="left", padx=2)
        ttk.Button(controls, text="Guía de operacionalización", command=lambda: self.open_book("navarro", 38)).pack(side="left", padx=2)
        def paste_response():
            try:
                response.insert("insert", self.clipboard_get())
            except tk.TclError:
                pass
        ttk.Button(controls, text="Pegar respuesta", command=paste_response).pack(side="left", padx=2)
        def save():
            if not fields["variable"].get().strip():
                messagebox.showwarning("Variable", "Escriba la variable o constructo.", parent=dialog)
                return
            record = {"fields": {k: v.get() for k, v in fields.items()},
                      "prompt": prompt_text.get("1.0", "end").strip(),
                      "response": response.get("1.0", "end").strip()}
            if existing:
                self.project["operationalizations"][self.project["operationalizations"].index(existing)] = record
            else:
                self.project.setdefault("operationalizations", []).append(record)
            self.mark_dirty()
            dialog.destroy()
            self.refresh_workspace()
            index = self.project["operationalizations"].index(record)
            self.notebook.select(len(self.project["sheets"]) + len(self.project.get("analyses", [])) + index)
        ttk.Button(controls, text="Guardar en proyecto", command=save).pack(side="right", padx=2)

    def _render_operationalization(self, index, record):
        frame = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(frame, text=record.get("fields", {}).get("variable") or f"Variable {index+1}")
        ttk.Button(frame, text="Editar / continuar con IA",
                   command=lambda r=record: self.operationalize_variables(r)).pack(anchor="e")
        text = tk.Text(frame, wrap="word")
        text.pack(fill="both", expand=True)
        for key, value in record.get("fields", {}).items():
            text.insert("end", f"{key.title()}: {value}\n")
        text.insert("end", "\nConsulta enviada/preparada:\n" + record.get("prompt", "") +
                    "\n\nMatriz y respuesta revisada:\n" + record.get("response", ""))
        text.config(state="disabled")

    def recalculate(self, analysis):
        match = next(((m, d, a) for m, d in core.installed_plugins() for a in m["actions"]
                      if m["id"] == analysis["plugin_id"] and a["id"] == analysis["action_id"]), None)
        if not match:
            messagebox.showerror("Recalcular", "El complemento requerido no está instalado.", parent=self)
            return
        if analysis["sheet"] >= len(self.project["sheets"]):
            messagebox.showerror("Recalcular", "La hoja original no existe.", parent=self)
            return
        self.execute_analysis(*match, self.project["sheets"][analysis["sheet"]], analysis["selections"],
                              analysis["options"], sheet_index=analysis["sheet"],
                              replace_index=self.project["analyses"].index(analysis))

    def close_app(self):
        if self._confirm_discard():
            self.destroy()


def main():
    log_file = core.app_data() / "jstat_base.log"
    logging.basicConfig(filename=log_file, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    JstatApp().mainloop()
