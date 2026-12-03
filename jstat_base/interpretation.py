# SPDX-License-Identifier: GPL-3.0-only
# Contacto del proyecto: jorgem2005@gmail.com
"""Explicaciones verificables construidas con resultados ya calculados por R."""

BOOKS = {
    "resumen_variable": ("unap", 63, "Medidas descriptivas", "Estadística descriptiva con R"),
    "frecuencias": ("unap", 41, "Distribución de frecuencias", "Estadística descriptiva con R"),
    "histograma": ("unap", 58, "Representaciones gráficas: histograma", "Estadística descriptiva con R"),
    "prueba_t": ("navarro", 532, "The independent samples t-test (Welch test)", "Learning Statistics with R"),
    "correlacion": ("navarro", 193, "Correlations", "Learning Statistics with R"),
}


def _values(analysis):
    for panel in analysis.get("result", {}).get("panels", []):
        if panel.get("type") == "table":
            return {str(row[0]): row[1] for row in panel.get("rows", []) if len(row) >= 2}
    return {}


def explain(analysis):
    action = analysis.get("action_id", "")
    values = _values(analysis)
    book_id, page, topic, book_title = BOOKS.get(action, ("navarro", 158, "Descriptive statistics", "Learning Statistics with R"))
    if action == "prueba_t" and analysis.get("options", {}).get("pareada"):
        page, topic = 536, "The paired-samples t-test"
    description = {
        "resumen_variable": "Describe la distribución de una variable numérica mediante recuentos, tendencia central y dispersión.",
        "frecuencias": "Cuenta cuántas observaciones pertenecen a cada valor o categoría.",
        "histograma": "Agrupa los valores numéricos en intervalos para mostrar su distribución.",
        "prueba_t": "Contrasta si los datos aportan evidencia de una diferencia entre dos medias. La versión independiente usa Welch; la pareada analiza las diferencias dentro de cada par.",
        "correlacion": "Mide la dirección y fuerza de la relación lineal entre dos variables numéricas mediante r de Pearson.",
    }.get(action, "Este procedimiento genera las tablas y gráficos indicados por su complemento.")
    if action == "resumen_variable":
        n = values.get("Valores válidos")
        missing = values.get("Valores faltantes")
        mean = values.get("Media")
        median = values.get("Mediana")
        result = f"Se analizaron {n} valores válidos y {missing} faltantes. La media es {mean} y la mediana {median}." if n is not None else "Revise las tablas del análisis."
        caution = "Media y mediana resumen el centro; la desviación estándar expresa dispersión. Estas cifras no determinan por sí solas la forma de la distribución ni la causa de los valores observados."
    elif action == "frecuencias":
        panel = next((p for p in analysis.get("result", {}).get("panels", []) if p.get("type") == "table"), {})
        rows = panel.get("rows", [])
        peak = max(rows, key=lambda row: row[1]) if rows else None
        result = f"Se muestran {len(rows)} valores o categorías. La categoría con mayor frecuencia es «{peak[0]}» ({peak[1]} observaciones)." if peak else "No hay frecuencias disponibles."
        caution = "Las frecuencias describen estos datos; no permiten inferir diferencias poblacionales sin un diseño de muestreo y un método adecuado."
    elif action == "prueba_t":
        p = values.get("Valor p")
        typ = values.get("Tipo", "")
        if isinstance(p, (int, float)):
            result = (f"Prueba {typ}: p = {p:.4g}. " +
                      ("Con α = 0,05, los datos aportan evidencia de una diferencia entre medias." if p < .05 else
                       "Con α = 0,05, los datos no aportan evidencia suficiente de una diferencia entre medias."))
        else:
            result = "Consulte el valor p, el estadístico t y el intervalo de confianza en la tabla."
        caution = "Un valor p no es la probabilidad de que la hipótesis nula sea verdadera. La significación estadística no demuestra importancia práctica ni causalidad; revise el intervalo de confianza y los supuestos de la prueba."
    elif action == "correlacion":
        r, p = values.get("Correlación r"), values.get("Valor p")
        if isinstance(r, (int, float)) and isinstance(p, (int, float)):
            direction = "positiva" if r > 0 else "negativa" if r < 0 else "nula"
            result = f"r = {r:.3g}: asociación lineal {direction}. p = {p:.4g}; " + ("hay evidencia estadística de asociación lineal con α = 0,05." if p < .05 else "no hay evidencia suficiente de asociación lineal con α = 0,05.")
        else:
            result = "Consulte r, el valor p y el intervalo de confianza en la tabla."
        caution = "Correlación no implica causalidad. Revise el diagrama de dispersión, valores atípicos, no linealidad y el contexto de medición."
    elif action == "histograma":
        result = "La altura de cada barra corresponde a la frecuencia, porcentaje o valor acumulado elegido. Compare la forma general y busque posibles concentraciones, asimetrías y valores extremos."
        caution = "La apariencia cambia con el número y ancho de intervalos. El gráfico por sí solo no constituye una prueba estadística."
    else:
        result = "Revise las tablas y gráficos producidos por el complemento."
        caution = "Interprete el resultado según el diseño del estudio y los supuestos del método."
    return {"description": description, "result": result, "caution": caution,
            "book_id": book_id, "book_page": page, "book_topic": topic,
            "book_title": book_title}
