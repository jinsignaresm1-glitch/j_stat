# SPDX-License-Identifier: GPL-3.0-only
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2L) stop("Uso: Rscript analisis.R solicitud.json carpeta_salida")
if (!requireNamespace("jsonlite", quietly = TRUE)) stop("Falta jsonlite")
request_path <- normalizePath(args[[1]], mustWork = TRUE)
output_dir <- normalizePath(args[[2]], mustWork = TRUE)
result_path <- file.path(output_dir, "resultado.json")

write_result <- function(status, panels = list(), messages = list()) {
  jsonlite::write_json(list(schema_version = 1L, status = status, panels = panels,
                            messages = messages), result_path, auto_unbox = TRUE,
                       pretty = TRUE, na = "null", digits = NA)
}

table_panel <- function(id, title, rows, columns = c("Estad\u00edstico", "Valor")) {
  list(id = id, type = "table", title = title, columns = columns, rows = rows)
}

chart_panel <- function(id, title, file) {
  list(id = id, type = "chart", title = title, path = file)
}

mode_values <- function(counts, mode) {
  if (is.null(mode)) mode <- "frecuencia"
  if (!mode %in% c("frecuencia", "porcentaje", "acumulada", "porcentaje_acumulado"))
    stop("Modo de gr\u00e1fico no admitido")
  values <- if (mode %in% c("acumulada", "porcentaje_acumulado")) cumsum(counts) else counts
  if (mode %in% c("porcentaje", "porcentaje_acumulado")) values <- values / sum(counts) * 100
  label <- switch(mode, frecuencia = "Frecuencia", porcentaje = "Porcentaje (%)",
                  acumulada = "Frecuencia acumulada", porcentaje_acumulado = "Porcentaje acumulado (%)")
  list(values = values, label = label)
}

style <- function(options, title, xlab, ylab) {
  color <- if (is.null(options$color)) "#4C78A8" else options$color
  background <- if (is.null(options$fondo)) "#FFFFFF" else options$fondo
  col2rgb(color)
  col2rgb(background)
  list(color = color, background = background,
       lines = !identical(options$lineas, FALSE),
       title = if (is.null(options$titulo) || !nzchar(options$titulo)) title else options$titulo,
       x = if (is.null(options$eje_x) || !nzchar(options$eje_x)) xlab else options$eje_x,
       y = if (is.null(options$eje_y) || !nzchar(options$eje_y)) ylab else options$eje_y)
}

draw_histogram <- function(x, label, options) {
  h <- hist(x, plot = FALSE)
  mode <- mode_values(h$counts, options$modo)
  st <- style(options, paste("Histograma de", label), label, mode$label)
  png(file.path(output_dir, "histograma.png"), width = 900, height = 560, bg = st$background)
  tryCatch({
    plot(NA, xlim = range(h$breaks), ylim = c(0, max(mode$values) * 1.12),
         xlab = st$x, ylab = st$y, main = st$title)
    if (st$lines) grid(col = "#D5DDE5")
    for (i in seq_along(h$counts))
      rect(h$breaks[[i]], 0, h$breaks[[i + 1L]], mode$values[[i]],
           col = st$color, border = "white")
  }, finally = dev.off())
  mode$label
}

tryCatch({
  req <- jsonlite::fromJSON(request_path, simplifyVector = FALSE)
  if (!identical(req$schema_version, 1L)) stop("Contrato incompatible")
  columns <- req$dataset$columns
  data <- read.csv(normalizePath(req$dataset$path, mustWork = TRUE),
                   fileEncoding = "UTF-8", check.names = FALSE,
                   na.strings = "", blank.lines.skip = FALSE,
                   stringsAsFactors = FALSE)
  if (nrow(data) != req$dataset$row_count) stop("N\u00famero de filas incorrecto")
  select <- function(key, numeric = FALSE) {
    id <- req$selections[[key]]
    if (!is.character(id) || length(id) != 1L || !id %in% names(data))
      stop(paste("Falta la variable", key))
    matches <- which(vapply(columns, function(col) identical(col$id, id), logical(1)))
    if (length(matches) != 1L) stop("Variable ausente del esquema")
    col <- columns[[matches]]
    if (numeric && (!identical(col$type, "numeric") || !is.numeric(data[[id]])))
      stop("Se requiere una variable num\u00e9rica")
    list(values = data[[id]], name = col$name)
  }
  action <- req$action_id
  panels <- list()
  if (identical(action, "frecuencias")) {
    variable <- select("variable")
    values <- as.character(variable$values)
    values[is.na(variable$values)] <- "(faltante)"
    frequencies <- table(values)
    if (!length(frequencies)) stop("No hay datos para la tabla de frecuencias")
    counts <- as.integer(frequencies)
    cumulative <- cumsum(counts)
    rows <- lapply(seq_along(frequencies), function(i)
      list(names(frequencies)[[i]], counts[[i]], counts[[i]] / sum(counts) * 100,
           cumulative[[i]], cumulative[[i]] / sum(counts) * 100))
    panels <- list(table_panel("frecuencias", paste("Frecuencias de", variable$name),
                               rows, c("Valor", "Frecuencia", "Porcentaje (%)",
                                       "Acumulada", "Porcentaje acumulado (%)")))
    mode <- mode_values(counts, req$options$modo)
    st <- style(req$options, paste("Frecuencias de", variable$name), variable$name, mode$label)
    png(file.path(output_dir, "frecuencias.png"), width = 900, height = 560, bg = st$background)
    tryCatch({
      barplot(mode$values, names.arg = names(frequencies), col = st$color,
              main = st$title, xlab = st$x, ylab = st$y,
              ylim = c(0, max(mode$values) * 1.12), las = 2)
      if (st$lines) grid(nx = NA, ny = NULL, col = "#D5DDE5")
    }, finally = dev.off())
    panels[[2]] <- chart_panel("frecuencias_grafico", st$title, "frecuencias.png")
  } else if (identical(action, "histograma")) {
    variable <- select("variable", TRUE)
    x <- variable$values[!is.na(variable$values)]
    if (length(x) < 2L) stop("Se requieren al menos dos valores")
    draw_histogram(x, variable$name, req$options)
    panels <- list(chart_panel("histograma", paste("Histograma de", variable$name), "histograma.png"))
  } else if (identical(action, "prueba_t")) {
    x <- select("variable_x", TRUE)
    y <- select("variable_y", TRUE)
    paired <- isTRUE(req$options$pareada)
    if (paired) {
      keep <- complete.cases(x$values, y$values)
      xx <- x$values[keep]
      yy <- y$values[keep]
    } else {
      xx <- x$values[!is.na(x$values)]
      yy <- y$values[!is.na(y$values)]
    }
    if (length(xx) < 2L || length(yy) < 2L) stop("Se requieren al menos dos valores por variable")
    test <- t.test(xx, yy, paired = paired)
    rows <- list(list("Tipo", if (paired) "Pareada" else "Welch independiente"),
                 list(paste("N", x$name), length(xx)), list(paste("N", y$name), length(yy)),
                 list(paste("Media", x$name), mean(xx)), list(paste("Media", y$name), mean(yy)),
                 list("Estad\u00edstico t", unname(test$statistic)),
                 list("Grados de libertad", unname(test$parameter)),
                 list("Valor p", test$p.value),
                 list("IC 95% inferior", test$conf.int[[1]]),
                 list("IC 95% superior", test$conf.int[[2]]))
    panels <- list(table_panel("prueba_t", paste("Prueba t:", x$name, "y", y$name), rows))
  } else if (identical(action, "correlacion")) {
    x <- select("variable_x", TRUE)
    y <- select("variable_y", TRUE)
    keep <- complete.cases(x$values, y$values)
    xx <- x$values[keep]
    yy <- y$values[keep]
    if (length(xx) < 3L) stop("Se requieren al menos tres pares completos")
    test <- cor.test(xx, yy, method = "pearson")
    rows <- list(list("Pares completos", length(xx)),
                 list("Correlaci\u00f3n r", unname(test$estimate)),
                 list("Valor p", test$p.value),
                 list("IC 95% inferior", test$conf.int[[1]]),
                 list("IC 95% superior", test$conf.int[[2]]))
    panels <- list(table_panel("correlacion", paste("Correlaci\u00f3n:", x$name, "y", y$name), rows))
    if (!identical(req$options$dispersion, FALSE)) {
      st <- style(req$options, "Diagrama de dispersi\u00f3n", x$name, y$name)
      png(file.path(output_dir, "dispersion.png"), width = 900, height = 560, bg = st$background)
      tryCatch({
        plot(xx, yy, xlab = st$x, ylab = st$y, main = st$title,
             pch = 19, col = st$color)
        if (st$lines) grid(col = "#D5DDE5")
      }, finally = dev.off())
      panels[[2]] <- chart_panel("dispersion", "Diagrama de dispersi\u00f3n", "dispersion.png")
    }
  } else {
    stop("Acci\u00f3n desconocida")
  }
  write_result("ok", panels, list())
}, error = function(err) {
  write_result("error", list(), list(conditionMessage(err)))
  quit(status = 1L)
})
