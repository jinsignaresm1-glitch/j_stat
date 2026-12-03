# Complementos instalables de j_stat — contrato v1

Esta guía fija el primer contrato entre la interfaz, el gestor de complementos y R. Los esquemas normativos están en `schemas/complemento-manifest-v1.schema.json`, `schemas/complemento-solicitud-v1.schema.json` y `schemas/complemento-resultado-v1.schema.json`. Los complementos ejecutables están en `complementos/` y sus ZIP en `distribucion/`. La aplicación gráfica **j_stat 0.0.4** instala y ejecuta estos paquetes; `README.md` explica su uso y compilación.

## Paquete y manifiesto

Un complemento se distribuye como ZIP con **una sola carpeta raíz**:

```text
org.statg.resumen_variable/
  manifest.json
  README.md
  R/analisis.R
```

`manifest.json` contiene identidad, versión, dependencias y acciones. Cada acción declara `id`, `label`, `menu`, `entrypoint`, `inputs` y `options`. La ruta de `menu` contiene los niveles padres; `label` es la opción final. Si el primer nivel no existe, j_stat creará ese menú. Para el ejemplo: **Describir → Resumen de datos → Resumen de variable**.

En v1 las entradas de columna son `numeric_column`, `text_column` o `any_column`; las opciones de formulario son `boolean`, `choice`, `text` o `color`. Las opciones `choice` declaran `choices` y un `default` incluido en esa lista. La interfaz crea un diálogo estándar a partir de estas declaraciones. El gestor debe validar el esquema, IDs únicos, compatibilidad de j_stat y R, dependencias y archivos antes de instalar. Debe mostrar al usuario las acciones que aparecerán y los paquetes de R requeridos; instalar paquetes requiere su autorización. Los scripts se ejecutan con la instalación de R elegida en j_stat.

## Solicitud que entrega j_stat

Al ejecutar una acción, j_stat crea una carpeta de trabajo por ejecución con `datos.csv` y `solicitud.json`. El CSV es UTF-8 sin BOM, separado por comas y con encabezados que son **identificadores estables de columna** (`c1`, `c2`, etc.), no nombres visibles. Las cadenas con comas, saltos o comillas siguen el entrecomillado CSV habitual. Una celda vacía representa un dato faltante en v1. Los números usan punto decimal y las fechas, ISO 8601. La selección de filas se aplica **antes** de crear el CSV; `row_count` describe las filas entregadas al complemento.

Ejemplo de `solicitud.json`:

```json
{
  "schema_version": 1,
  "action_id": "resumen_variable",
  "dataset": {
    "path": "C:/trabajo/datos.csv", "format": "csv-utf8", "row_count": 5,
    "columns": [{"id": "c1", "name": "Medición", "type": "numeric"}]
  },
  "selections": {"variable": "c1"},
  "options": {"histograma": true}
}
```

`dataset.path` es una ruta absoluta. `dataset.columns` define los tipos `numeric`, `text`, `date` o `boolean`. Las claves de `selections` y `options` corresponden a los IDs declarados en la acción del manifiesto. j_stat debe comprobar que las columnas elegidas existen y tienen el tipo adecuado antes de ejecutar R.

## Ejecución y resultado

j_stat inicia un proceso separado:

```text
Rscript ruta/al/entrypoint.R ruta/solicitud.json ruta/carpeta_salida
```

La carpeta de salida existe y está vacía al comenzar. El script debe escribir `resultado.json` allí. `status` es `ok` o `error`; `messages` es una lista de textos; `panels` es una lista ordenada. Los paneles v1 admiten:

| Tipo | Campos obligatorios | Presentación |
|---|---|---|
| `table` | `id`, `type`, `title`, `columns`, `rows` | Tabla; cada fila tiene tantas celdas como columnas |
| `chart` | `id`, `type`, `title`, `path` | PNG o SVG dentro de la carpeta de salida |
| `text` | `id`, `type`, `title`, `content` | Texto plano |

Ejemplo abreviado de `resultado.json`:

```json
{
  "schema_version": 1, "status": "ok",
  "panels": [
    {"id": "resumen", "type": "table", "title": "Resumen de Medición",
     "columns": ["Estadístico", "Valor"], "rows": [["Media", 2.5]]},
    {"id": "histograma", "type": "chart", "title": "Histograma de Medición",
     "path": "histograma.png"}
  ],
  "messages": []
}
```

Las rutas de gráficos son **relativas a la carpeta de salida** y no pueden escapar de ella. j_stat debe validar esquema, longitud de filas, existencia de archivos, rutas y código de salida antes de presentar los resultados. Si R falla o `status` es `error`, debe mostrar `messages` y conservar datos y proyecto. Debe registrar la salida estándar, errores, código de salida e identidad/versión del complemento. La aplicación no aceptará cambios silenciosos al DataBook: las columnas derivadas se incorporarán solo mediante una operación explícita en una versión posterior del contrato.

El proyecto debe guardar el ID y versión del complemento, acción, variables, opciones y origen de datos para permitir recalcular. Los resultados pueden conservarse como caché, pero el origen y las opciones son la definición del análisis.

## Cómo crear otro complemento

1. Copiar la estructura del ejemplo y asignar un ID estable y una versión semántica.
2. Declarar las dependencias en `requires`; `jsonlite` es necesaria para los scripts que usan este protocolo JSON. Los cálculos pueden usar R base.
3. Definir acciones, rutas de menú, entradas, opciones y scripts en el manifiesto.
4. Leer `solicitud.json` y `datos.csv`; comprobar entradas y escribir `resultado.json` con los paneles admitidos.
5. Comprimir la carpeta raíz completa. `tools/empaquetar_complemento.py` muestra el empaquetado correcto del ejemplo.
6. Validar el ZIP y elegir **Complementos → Instalar complemento** en j_stat. El gestor permite activar, desactivar, reemplazar y desinstalar sin modificar el código principal.

La instalación de un complemento ejecuta código R proporcionado por su autor. Antes de instalar, el gestor debe mostrar nombre, autor, versión, scripts y dependencias; un ZIP desconocido no queda aislado ni seguro por el solo hecho de pasar la validación de formato.

## Prueba reproducible disponible hoy

Con Python y Rscript instalados:

```text
python tools/empaquetar_complemento.py
python tools/validar_complemento.py distribucion/org.statg.resumen_variable-1.1.0.zip
python tools/probar_complemento.py "C:/Program Files/R/R-4.6.2/bin/Rscript.exe"
```

La última prueba extrae el ZIP a una carpeta temporal, prepara cinco filas (una faltante), ejecuta R, comprueba que la media es 2,5 y verifica que existe un PNG válido. `tools/probar_jstat_base.py` ejercita además el gestor y los cinco procedimientos incluidos.
