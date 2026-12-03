# SPDX-License-Identifier: GPL-3.0-only
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2L) {
  stop("Uso: Rscript analisis.R solicitud.json carpeta_salida")
}
if (!requireNamespace("jsonlite", quietly = TRUE)) {
  stop("Falta el paquete R 'jsonlite' declarado en el manifiesto")
}

request_path <- normalizePath(args[[1]], mustWork = TRUE)
output_dir <- normalizePath(args[[2]], mustWork = TRUE)
result_path <- file.path(output_dir, "resultado.json")

write_result <- function(status, panels = list(), messages = list()) {
  jsonlite::write_json(
    list(schema_version = 1L, status = status, panels = panels, messages = messages),
    result_path, auto_unbox = TRUE, pretty = TRUE, na = "null", digits = NA
  )
}

draw_histogram <- function(x, label, options) {
  h <- hist(x, plot = FALSE)
  mode <- options$modo
  if (is.null(mode)) mode <- "frecuencia"
  if (!mode %in% c("frecuencia", "porcentaje", "acumulada", "porcentaje_acumulado"))
    stop("Modo de gr\u00e1fico no admitido")
  values <- if (mode %in% c("acumulada", "porcentaje_acumulado")) cumsum(h$counts) else h$counts
  if (mode %in% c("porcentaje", "porcentaje_acumulado")) values <- values / sum(h$counts) * 100
  ylabel <- switch(mode, frecuencia = "Frecuencia", porcentaje = "Porcentaje (%)",
                   acumulada = "Frecuencia acumulada", porcentaje_acumulado = "Porcentaje acumulado (%)")
  color <- if (is.null(options$color)) "#4C78A8" else options$color
  background <- if (is.null(options$fondo)) "#FFFFFF" else options$fondo
  col2rgb(color)
  col2rgb(background)
  title <- if (is.null(options$titulo) || !nzchar(options$titulo)) paste("Histograma de", label) else options$titulo
  xlab <- if (is.null(options$eje_x) || !nzchar(options$eje_x)) label else options$eje_x
  ylab <- if (is.null(options$eje_y) || !nzchar(options$eje_y)) ylabel else options$eje_y
  png(file.path(output_dir, "histograma.png"), width = 900, height = 560, bg = background)
  tryCatch({
    plot(NA, xlim = range(h$breaks), ylim = c(0, max(values) * 1.12),
         xlab = xlab, ylab = ylab, main = title)
    if (!identical(options$lineas, FALSE)) grid(col = "#D5DDE5")
    for (i in seq_along(h$counts))
      rect(h$breaks[[i]], 0, h$breaks[[i + 1L]], values[[i]], col = color, border = "white")
  }, finally = dev.off())
}

tryCatch({
  req <- jsonlite::fromJSON(request_path, simplifyVector = FALSE)
  if (!identical(req$schema_version, 1L) || !identical(req$action_id, "resumen_variable")) {
    stop("Versi\u00f3n de contrato o acci\u00f3n incorrecta")
  }
  column_id <- req$selections$variable
  if (!is.character(column_id) || length(column_id) != 1L) {
    stop("Debe seleccionar una variable num\u00e9rica")
  }
  columns <- req$dataset$columns
  match_index <- which(vapply(columns, function(x) identical(x$id, column_id), logical(1)))
  if (length(match_index) != 1L || !identical(columns[[match_index]]$type, "numeric")) {
    stop("La variable seleccionada no est\u00e1 declarada como num\u00e9rica")
  }
  source_path <- normalizePath(req$dataset$path, mustWork = TRUE)
  data <- read.csv(source_path, fileEncoding = "UTF-8", check.names = FALSE,
                   na.strings = "", blank.lines.skip = FALSE,
                   stringsAsFactors = FALSE)
  if (!column_id %in% names(data) || nrow(data) != req$dataset$row_count) {
    stop("El CSV no coincide con el esquema o n\u00famero de filas declarado")
  }
  x <- data[[column_id]]
  if (!is.numeric(x)) stop("La columna contiene valores no num\u00e9ricos")
  valid <- x[!is.na(x)]
  if (length(valid) == 0L) stop("La variable no tiene valores num\u00e9ricos disponibles")
  label <- columns[[match_index]]$name
  stat_rows <- list(
    list("Observaciones", nrow(data)),
    list("Valores v\u00e1lidos", length(valid)),
    list("Valores faltantes", sum(is.na(x))),
    list("Media", mean(valid)),
    list("Mediana", median(valid)),
    list("Desviaci\u00f3n est\u00e1ndar muestral", if (length(valid) > 1L) sd(valid) else NA_real_),
    list("M\u00ednimo", min(valid)),
    list("Cuartil 1", unname(quantile(valid, 0.25))),
    list("Cuartil 3", unname(quantile(valid, 0.75))),
    list("M\u00e1ximo", max(valid))
  )
  panels <- list(list(id = "resumen", type = "table",
                      title = paste("Resumen de", label),
                      columns = c("Estad\u00edstico", "Valor"), rows = stat_rows))
  show_histogram <- req$options$histograma
  if (is.null(show_histogram)) show_histogram <- TRUE
  if (!is.logical(show_histogram) || length(show_histogram) != 1L) {
    stop("La opci\u00f3n histograma debe ser booleana")
  }
  if (show_histogram) {
    draw_histogram(valid, label, req$options)
    panels[[length(panels) + 1L]] <- list(id = "histograma", type = "chart",
                                          title = paste("Histograma de", label),
                                          path = "histograma.png")
  }
  write_result("ok", panels, list())
}, error = function(err) {
  write_result("error", list(), list(conditionMessage(err)))
  quit(status = 1L)
})
