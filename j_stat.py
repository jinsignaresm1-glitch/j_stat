# SPDX-License-Identifier: GPL-3.0-only
"""Entrada de j_stat para Python y PyInstaller."""

import json
import sys
from pathlib import Path

from jstat_base import VERSION, core


def self_test(path):
    core.ensure_builtin()
    plugins = core.installed_plugins()
    rscript = core.find_r_quick()
    report = {"version": VERSION, "plugins": [m["id"] for m, _ in plugins],
              "rscript": rscript, "status": "ok", "analysis_ok": None,
              "books_found": {book_id: bool(core.book_path(book_id)) for book_id in core.BOOK_FILES}}
    if rscript:
        match = next(((m, d) for m, d in plugins if m["id"] == "org.statg.resumen_variable"), None)
        if match:
            manifest, directory = match
            sheet = core.new_sheet()
            sheet["rows"] = [["1"], ["2"], ["3"]]
            result = core.run_action(directory, manifest["actions"][0], sheet,
                                     {"variable": "c1"}, {"histograma": False}, rscript)
            report["analysis_ok"] = result["status"] == "ok"
    Path(path).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        self_test(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--ai-browser":
        from jstat_base.ai_assist import run_browser
        run_browser(sys.argv[2])
    else:
        from jstat_base.app import main
        main()
