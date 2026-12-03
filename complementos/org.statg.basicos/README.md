# Análisis estadísticos básicos

Complemento incluido con j_stat. Añade cuatro acciones: tabla de frecuencias, histograma, prueba t de dos variables y correlación de Pearson. Los cálculos usan R base y el protocolo usa `jsonlite`. La prueba t ofrece muestras independientes (Welch) o pareadas. Para correlación se usan pares completos de datos.

Ejecutar: `Rscript R/analisis.R solicitud.json carpeta_salida`. El archivo de salida es `resultado.json`; los gráficos son PNG. El contrato está en `docs/COMPLEMENTOS.md`.

## Licencia

Este complemento incluido se distribuye bajo GNU GPLv3 (GPL-3.0-only). Consulte LICENSE.
