# SPDX-License-Identifier: GPL-3.0-only
"""Abre la interfaz de desarrollo directamente en el ejemplo para revisión visual."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from jstat_base.app import JstatApp
from jstat_base import core

root = Path(__file__).resolve().parents[1]
path = root / "ejemplos" / "ejemplo_0.0.2.jstat"
app = JstatApp()
app.project = core.open_project(path)
app.project_path = path
app.dirty = False
app.refresh_workspace()
app.notebook.select(1)
app.mainloop()
