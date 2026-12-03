# Resumen de variable

Complemento de ejemplo para STAT_G. Añade **Describir → Resumen de datos → Resumen de variable**. Calcula recuentos, media, mediana, desviación estándar muestral, cuartiles y extremos; opcionalmente dibuja un histograma. Los cálculos usan R base; `jsonlite` se declara como dependencia para leer y escribir el protocolo JSON.

## Ejecución

```text
Rscript R/analisis.R solicitud.json carpeta_salida
```

`solicitud.json` debe respetar `schemas/complemento-solicitud-v1.schema.json` del proyecto. El script escribe `carpeta_salida/resultado.json` y, si se pide, `carpeta_salida/histograma.png`. No modifica los datos de entrada.

La opción `histograma` es booleana. La selección `variable` debe contener el identificador de una columna numérica del CSV. Los nombres de columna del CSV son los identificadores declarados en `dataset.columns`, no los nombres visibles. Las filas ya filtradas por STAT_G son las únicas que recibe el complemento.

Para distribuirlo, comprima la carpeta `org.statg.resumen_variable` completa como raíz única del ZIP. Se podrá elegir desde **Complementos → Instalar complemento** cuando exista el gestor gráfico. Mientras tanto, `tools/validar_complemento.py` comprueba el paquete y `tools/probar_complemento.py` ensaya el contrato mediante Rscript.

## Licencia

Este complemento incluido se distribuye bajo GNU GPLv3 (GPL-3.0-only). Consulte LICENSE.
