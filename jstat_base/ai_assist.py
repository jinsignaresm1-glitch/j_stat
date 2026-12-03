# SPDX-License-Identifier: GPL-3.0-only
"""Preparación de consultas para cuentas web de IA, sin API ni cálculos."""

import json
import os
import secrets
import subprocess
import sys
import threading
import time
import uuid
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client, Listener
from pathlib import Path
from urllib.parse import urlparse

from . import core
from .interpretation import explain

PROVIDERS = {
    "ChatGPT": "https://chatgpt.com/",
    "Claude": "https://claude.ai/new",
    "Perplexity": "https://www.perplexity.ai/",
    "Gemini": "https://gemini.google.com/app",
}

AUTOFILL_HOSTS = {"chatgpt.com", "claude.ai", "www.perplexity.ai", "perplexity.ai"}


def valid_url(url):
    parsed = urlparse(url)
    return parsed.scheme == "https" and bool(parsed.netloc) and not parsed.username and not parsed.password


def analysis_prompt(analysis, selected_ids):
    info = explain(analysis)
    lines = [
        "Actúa como asesor metodológico y estadístico. Interpreta resultados ya calculados por R; no vuelvas a calcular ni inventes cifras.",
        "Separa descripción, interpretación, supuestos, limitaciones y posibles siguientes pasos. Si falta información, indícalo.",
        "No deduzcas causalidad de una correlación ni confundas significación estadística con importancia práctica.",
        f"Procedimiento: {analysis['title']}", f"Contexto: {info['description']}",
        f"Interpretación inicial de j_stat: {info['result']}",
        f"Advertencia: {info['caution']}", "Resultados seleccionados:",
    ]
    for panel in analysis.get("result", {}).get("panels", []):
        if panel["id"] not in selected_ids:
            continue
        lines.append(f"\n[{panel['title']}]")
        if panel["type"] == "table":
            lines.append(" | ".join(map(str, panel["columns"])))
            for row in panel["rows"][:200]:
                lines.append(" | ".join("" if value is None else str(value) for value in row))
            if len(panel["rows"]) > 200:
                lines.append("(Se omitieron filas adicionales del texto; revise el archivo exportado si son necesarias.)")
        elif panel["type"] == "chart":
            lines.append("Gráfico seleccionado. La imagen no se adjunta automáticamente; el usuario puede exportarla y adjuntarla en el chat.")
            lines.append(f"Modo del gráfico: {analysis.get('options', {}).get('modo', 'frecuencia')}")
        elif panel["type"] == "text":
            lines.append(panel["content"])
    return "\n".join(lines)


def analyses_prompt(analyses):
    """Prepara una sola consulta para varios análisis elegidos por el usuario."""
    if not analyses:
        raise ValueError("Seleccione al menos un análisis")
    if len(analyses) == 1:
        parts = ["Interpreta el siguiente análisis ya calculado por R; no hagas cálculos nuevos ni inventes cifras."]
    else:
        parts = [f"Interpreta conjuntamente {len(analyses)} análisis ya calculados por R. "
                 "Explica cada uno y luego sus relaciones pertinentes; no hagas cálculos nuevos ni inventes cifras."]
    for index, analysis in enumerate(analyses, 1):
        panel_ids = {panel["id"] for panel in analysis.get("result", {}).get("panels", [])}
        parts.append(f"\n=== Análisis {index}: {analysis['title']} ===\n" +
                     analysis_prompt(analysis, panel_ids))
    return "\n".join(parts)


def operationalization_prompt(fields):
    return "\n".join([
        "Ayúdame a operacionalizar una variable de investigación. No inventes datos ni realices cálculos.",
        "Trabaja en pasos: aclara el concepto, propone dimensiones observables, indicadores, forma de medición, escala, unidad, fuente y codificación. Señala decisiones que debo validar y posibles sesgos.",
        "Entrega primero preguntas de aclaración si falta información. Después presenta una matriz con columnas: concepto, dimensión, indicador, definición operativa, instrumento/pregunta, escala, unidad, codificación y criterio de calidad.",
        f"Objetivo de investigación: {fields.get('objetivo', '')}",
        f"Variable o constructo: {fields.get('variable', '')}",
        f"Población y contexto: {fields.get('poblacion', '')}",
        f"Unidad de análisis: {fields.get('unidad', '')}",
        f"Dimensiones o ideas iniciales: {fields.get('dimensiones', '')}",
        f"Fuentes o instrumentos disponibles: {fields.get('fuentes', '')}",
        "Distingue propuestas de decisiones confirmadas. No sugieras inferencias estadísticas antes de definir los datos necesarios."
    ])


def _session_file():
    return core.app_data() / "ai_browser_session.json"


def _send_to_browser(request):
    """Envía una orden a la ventana ya abierta; el puerto solo escucha en localhost."""
    try:
        session = json.loads(_session_file().read_text(encoding="utf-8"))
        with Client(("127.0.0.1", int(session["port"])),
                    authkey=bytes.fromhex(session["secret"])) as connection:
            connection.send(request)
            if connection.poll(3):
                reply = connection.recv()
                return reply if isinstance(reply, dict) and reply.get("ok") else None
    except (OSError, ValueError, KeyError, EOFError, AuthenticationError):
        pass
    return None


def launch_internal(url, prompt=""):
    """Abre una sola ventana web y reutiliza su chat en las consultas siguientes."""
    if not valid_url(url):
        raise ValueError("La dirección del asistente debe ser HTTPS")
    request = {"kind": "show", "url": url, "prompt": prompt}
    if _send_to_browser(request):
        return "reused"
    handoff = core.app_data() / "ai_handoff"
    handoff.mkdir(exist_ok=True)
    file = handoff / f"{uuid.uuid4().hex}.json"
    file.write_text(json.dumps({"url": url, "prompt": prompt}, ensure_ascii=False), encoding="utf-8")
    if getattr(sys, "frozen", False):
        command = [sys.executable, "--ai-browser", str(file)]
    else:
        command = [sys.executable, str(Path(__file__).resolve().parents[1] / "j_stat.py"),
                   "--ai-browser", str(file)]
    subprocess.Popen(command, close_fds=True)
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if _send_to_browser({"kind": "ping"}):
            return "opened"
        time.sleep(0.2)
    raise RuntimeError("No se inició la ventana web integrada")


def run_browser(handoff_path):
    file = Path(handoff_path)
    request = json.loads(file.read_text(encoding="utf-8"))
    file.unlink(missing_ok=True)
    url, prompt = request["url"], request["prompt"]
    if not valid_url(url):
        raise ValueError("Dirección de IA inválida")
    try:
        import webview
    except ImportError:
        raise RuntimeError("Falta pywebview para abrir el chat integrado")
    window = webview.create_window("j_stat · Asistente IA", url,
                                   width=1100, height=780, zoomable=True)
    pending = {"prompt": prompt, "url": url}
    state_lock = threading.Lock()
    retry_lock = threading.Lock()
    secret = secrets.token_bytes(32)
    listener = Listener(("127.0.0.1", 0), authkey=secret)
    session_id = uuid.uuid4().hex
    session = {"pid": os.getpid(), "port": listener.address[1],
               "secret": secret.hex(), "id": session_id}
    session_file = _session_file()
    temporary = session_file.with_suffix(".tmp")
    temporary.write_text(json.dumps(session), encoding="utf-8")
    os.replace(temporary, session_file)

    def bring_forward():
        try:
            window.show()
            native = getattr(window, "native", None)
            if native is not None and hasattr(native, "Activate"):
                native.Activate()
        except Exception:
            pass

    def try_insert():
        with state_lock:
            current = pending["prompt"]
        if not current:
            return "done"
        try:
            host = window.evaluate_js("window.location.hostname")
            if host not in AUTOFILL_HOSTS:
                return "waiting"
            script = """
            (function(prompt) {
              const candidates = [...document.querySelectorAll('[contenteditable="true"],textarea')]
                .filter(e => e.getClientRects().length && !e.disabled);
              const el = candidates[candidates.length - 1];
              if (!el) return 'waiting';
              if ((el.innerText || el.value || '').trim()) return 'occupied';
              el.focus();
              if (el.tagName === 'TEXTAREA') {
                const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
                setter.call(el, prompt);
                el.dispatchEvent(new Event('input', {bubbles:true}));
              } else if (!document.execCommand('insertText', false, prompt)) {
                el.textContent = prompt;
                el.dispatchEvent(new InputEvent('input', {bubbles:true, inputType:'insertText', data:prompt}));
              }
              return 'inserted';
            })(%s)
            """ % json.dumps(current)
            result = window.evaluate_js(script)
            if result in ("inserted", "occupied"):
                with state_lock:
                    if pending["prompt"] == current:
                        pending["prompt"] = ""
            return result
        except Exception:
            return "waiting"

    def retry_insert():
        if not retry_lock.acquire(blocking=False):
            return
        try:
            for _ in range(24):
                if try_insert() in ("inserted", "occupied", "done"):
                    return
                time.sleep(0.5)
        finally:
            retry_lock.release()

    def handle_connection():
        while True:
            try:
                connection = listener.accept()
                with connection:
                    request = connection.recv()
                    if request.get("kind") == "ping":
                        connection.send({"ok": True})
                        continue
                    if request.get("kind") != "show" or not valid_url(request.get("url", "")):
                        connection.send({"ok": False})
                        continue
                    with state_lock:
                        changed_provider = pending["url"] != request["url"]
                        pending["url"] = request["url"]
                        if request.get("prompt"):
                            pending["prompt"] = request["prompt"]
                    connection.send({"ok": True})
                    bring_forward()
                    if changed_provider:
                        window.load_url(request["url"])
                    elif request.get("prompt"):
                        threading.Thread(target=retry_insert, daemon=True).start()
            except (OSError, EOFError):
                return
            except Exception:
                continue

    window.events.loaded += lambda: threading.Thread(target=retry_insert, daemon=True).start()
    threading.Thread(target=handle_connection, daemon=True).start()
    try:
        webview.start(gui="edgechromium", private_mode=False,
                      storage_path=str(core.app_data() / "ai_browser_profile"))
    finally:
        listener.close()
        try:
            current = json.loads(session_file.read_text(encoding="utf-8"))
            if current.get("id") == session_id:
                session_file.unlink(missing_ok=True)
        except (OSError, ValueError):
            pass
