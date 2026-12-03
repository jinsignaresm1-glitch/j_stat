# SPDX-License-Identifier: GPL-3.0-only
"""Exportación de análisis y gráficos sin modificar los resultados."""

import base64
import html
import re
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image

from . import core
from .interpretation import explain


def _style(analysis):
    given = analysis.get("table_style", {})
    def color(key, default):
        value = given.get(key, default)
        return value if isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value) else default
    return {"background": color("background", "#FFFFFF"),
            "header": color("header", "#DCE8F2"),
            "text": color("text", "#17212B"),
            "lines": bool(given.get("lines", True)),
            "decimals": min(10, max(0, int(given.get("decimals", 4))))}


def _cell(value, decimals):
    if value is None:
        return ""
    if isinstance(value, float):
        if value != 0 and abs(value) < 10 ** (-decimals):
            return f"{value:.3e}"
        return f"{value:,.{decimals}f}".rstrip("0").rstrip(".")
    return str(value)


def export_graph(panel, path):
    if panel.get("type") != "chart" or not panel.get("image_base64"):
        raise ValueError("El panel no contiene un gráfico exportable")
    Path(path).write_bytes(base64.b64decode(panel["image_base64"]))


def export_html(analysis, path):
    info = explain(analysis)
    style = _style(analysis)
    book = core.book_path(info["book_id"])
    parts = ["<!doctype html><html lang='es'><meta charset='utf-8'>",
             f"<style>body{{font:16px Arial;max-width:950px;margin:35px auto;color:#17212b}}table{{border-collapse:collapse;width:100%;margin:16px 0;background:{style['background']};color:{style['text']}}}th,td{{border:{'1px solid #9aa9b5' if style['lines'] else '0'};padding:7px}}th{{background:{style['header']}}}img{{max-width:100%}}.note{{background:#f1f6fa;padding:14px}}</style>",
             f"<title>{html.escape(analysis['title'])}</title><body>",
             f"<h1>{html.escape(analysis['title'])}</h1>",
             f"<p><b>Complemento:</b> {html.escape(analysis['plugin_id'])} {html.escape(analysis['plugin_version'])}</p>",
             "<section class='note'><h2>Descripción e interpretación</h2>"]
    for key in ("description", "result", "caution"):
        parts.append(f"<p>{html.escape(info[key])}</p>")
    book_label = f"Libro de consulta: {html.escape(info['book_title'])}; {html.escape(info['book_topic'])}, página PDF {info['book_page']}"
    book_url = book.as_uri() + f"#page={info['book_page']}" if book else None
    parts.append(f"<p><a href='{html.escape(book_url, quote=True)}'>{book_label}</a></p></section>" if book_url else f"<p>{book_label}</p></section>")
    if analysis.get("ai_notes"):
        parts.append("<section class='note'><h2>Notas de IA revisadas por el usuario</h2><p>" +
                     html.escape(analysis["ai_notes"]).replace("\n", "<br>") + "</p></section>")
    for panel in analysis["result"]["panels"]:
        parts.append(f"<h2>{html.escape(panel['title'])}</h2>")
        if panel["type"] == "table":
            parts.append("<table><thead><tr>" + "".join(f"<th>{html.escape(str(c))}</th>" for c in panel["columns"]) + "</tr></thead><tbody>")
            for row in panel["rows"]:
                parts.append("<tr>" + "".join(f"<td>{html.escape(_cell(c, style['decimals']))}</td>" for c in row) + "</tr>")
            parts.append("</tbody></table>")
        elif panel["type"] == "chart" and panel.get("image_base64"):
            parts.append(f"<img alt='{html.escape(panel['title'])}' src='data:image/png;base64,{panel['image_base64']}'>")
        elif panel["type"] == "text":
            parts.append(f"<p>{html.escape(panel['content'])}</p>")
    parts.append("</body></html>")
    Path(path).write_text("\n".join(parts), encoding="utf-8")


def export_pdf(analysis, path):
    info = explain(analysis)
    style = _style(analysis)
    book = core.book_path(info["book_id"])
    styles = getSampleStyleSheet()
    story = [Paragraph(html.escape(analysis["title"]), styles["Title"]), Spacer(1, 12)]
    for key in ("description", "result", "caution"):
        story.extend([Paragraph(html.escape(info[key]), styles["BodyText"]), Spacer(1, 8)])
    book_label = f"Libro de consulta: {html.escape(info['book_title'])}; {html.escape(info['book_topic'])}, página PDF {info['book_page']}"
    if book:
        url = book.as_uri() + f"#page={info['book_page']}"
        book_label = f"<link href='{html.escape(url, quote=True)}' color='blue'>{book_label}</link>"
    story.extend([Paragraph(book_label, styles["Italic"]), Spacer(1, 18)])
    if analysis.get("ai_notes"):
        story.extend([Paragraph("Notas de IA revisadas por el usuario", styles["Heading2"]),
                      Paragraph(html.escape(analysis["ai_notes"]).replace("\n", "<br/>"), styles["BodyText"]),
                      Spacer(1, 14)])
    for panel in analysis["result"]["panels"]:
        story.extend([Paragraph(html.escape(panel["title"]), styles["Heading2"]), Spacer(1, 7)])
        if panel["type"] == "table":
            rows = [[str(c) for c in panel["columns"]]] + [[_cell(c, style["decimals"]) for c in row] for row in panel["rows"]]
            table = Table(rows, repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle(([ ("GRID", (0, 0), (-1, -1), .4, colors.grey) ] if style["lines"] else []) + [
                                       ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(style["header"])),
                                       ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor(style["background"])),
                                       ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor(style["text"])),
                                       ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                       ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
            story.append(table)
        elif panel["type"] == "chart" and panel.get("image_base64"):
            data = base64.b64decode(panel["image_base64"])
            image = Image(BytesIO(data), width=500, height=310)
            story.append(image)
        elif panel["type"] == "text":
            story.append(Paragraph(html.escape(panel["content"]), styles["BodyText"]))
        story.append(Spacer(1, 16))
    SimpleDocTemplate(str(path), pagesize=A4, rightMargin=44, leftMargin=44,
                      topMargin=48, bottomMargin=48).build(story)
