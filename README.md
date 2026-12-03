# j_stat 0.0.4

Programa base de escritorio para análisis estadístico con R. La aplicación conserva los datos, proyectos, menús, formularios, resultados y gestión de complementos; los cálculos estadísticos se añaden mediante complementos instalables. La versión 0.0.4 mantiene abierto el chat de IA y reutiliza su ventana al copiar nuevos análisis seleccionados.

## Licencia

El código propio de j_stat y los complementos incluidos se distribuyen bajo la **GNU General Public License, versión 3** (GPL-3.0-only). El texto completo está en LICENSE y se incluye también en cada ZIP de complemento. Esta licencia permite usar, estudiar, modificar y redistribuir el programa, incluso cobrando por entregar copias; la descarga oficial de j_stat se ofrece gratuitamente.

Los libros de biblioteca/ tienen licencias independientes, documentadas en biblioteca/LICENCIAS_Y_FUENTES.md. R y las dependencias de Python conservan sus respectivas licencias.

## Ejecutables

- [Descargar j_stat 0.0.4 para Windows de 64 bits (.exe)](https://github.com/jinsignaresm1-glitch/j_stat/raw/refs/heads/main/descargas/j_stat-0.0.4-windows-x64.exe). [SHA-256](descargas/j_stat-0.0.4-windows-x64.exe.sha256). R se instala por separado para ejecutar los análisis.
- El ZIP original contiene solo las fuentes; el ejecutable portable publicado está en `descargas/`.
- `dist/0.0.4/j_stat.exe`: aplicación portable de un solo archivo para Windows de 64 bits.
- `dist/0.0.4/j_stat_instalador.exe`: instalador por usuario, con acceso directo en Inicio y desinstalación desde Windows. No requiere permisos de administrador.

El nombre público de esta copia es **j_stat**. El paquete Python `jstat_base/` y la carpeta `%APPDATA%\Jstat_base` conservan sus nombres internos para que la versión renombrada encuentre los ajustes y complementos de instalaciones anteriores. El instalador conserva el identificador de actualización del programa anterior.

**R se instala por separado.** En el inicio, j_stat comprueba la ruta guardada, busca R en ubicaciones habituales y en `PATH`, y permite búsqueda amplia o selección manual de `Rscript.exe` desde **Ayuda**. El gestor de complementos funciona aunque aún no esté configurado R. Los análisis requieren una instalación de R compatible y los paquetes que declare cada complemento.

## Uso básico

1. Abrir la aplicación y comprobar la versión de R mostrada arriba a la derecha. Si no aparece, usar **Ayuda → Configurar R**.
2. Introducir datos en una hoja: **Datos → Añadir fila**, doble clic en una celda para editar, y **Datos → Añadir columna** o **Propiedades de columna** para ajustar nombre y tipo. También se pueden importar CSV o XLSX y pegar datos tabulados desde el portapapeles.
3. Elegir un procedimiento en **Gráficos**, **Describir**, **Comparar** o **Relacionar**. El formulario solicita las columnas y opciones declaradas por el complemento.
4. Consultar tablas y gráficos en pestañas de resultados. **Recalcular** actualiza ese análisis con los datos actuales.
5. Guardar en **Archivo → Guardar** (`.jstat`). El proyecto conserva hojas, variables, parámetros y resultados, incluidos los gráficos. Se puede exportar la hoja activa a CSV, un análisis a PDF/HTML y cada gráfico a PNG.
6. Usar **Complementos → Instalar complemento** para seleccionar un ZIP compatible. **Administrar complementos** permite activarlos, desactivarlos y desinstalarlos.

La primera distribución incluye dos complementos:

| Menú | Acción |
|---|---|
| Describir → Resumen de datos | Resumen de variable e histograma opcional |
| Describir | Tabla de frecuencias |
| Gráficos | Histograma |
| Comparar | Prueba t de dos variables, independiente o pareada |
| Relacionar | Correlación de Pearson y dispersión opcional |

La prueba t independiente usa la variante de Welch; la pareada usa pares completos. La correlación también usa pares completos. No se calculan resultados si faltan datos suficientes. Los histogramas y gráficos de frecuencias admiten frecuencia, porcentaje y acumulados; las opciones del análisis permiten ajustar color, fondo, cuadrícula, título y ejes. En resultados se puede cambiar el zoom, personalizar el aspecto de las tablas y abrir la explicación con un enlace a un libro de consulta incluido.

## Biblioteca de ayuda

**Ayuda** permite abrir los libros *Estadística descriptiva con R* y *Learning Statistics with R*. Cada análisis lleva a una página pertinente del PDF. Las copias se incluyen en el ejecutable y se guardan bajo `%APPDATA%\Jstat_base\biblioteca` cuando se abren; no requieren conexión. Autores, licencias, enlaces originales, huellas SHA-256 y mapa de temas están en [biblioteca/LICENCIAS_Y_FUENTES.md](biblioteca/LICENCIAS_Y_FUENTES.md). Los manuales de Statgraphics se excluyeron de esta copia y no se usan en la ayuda.

## Asistente IA sin API

En **Asistente IA → Abrir o mostrar chat IA** se abre una única ventana web acompañante con perfil propio. Se deja abierta para mantener la conversación. **Seleccionar análisis y copiar al chat** permite elegir varios análisis calculados, revisar una consulta conjunta y copiarla a esa misma ventana. Desde un análisis individual se pueden elegir tablas y gráficos concretos. j_stat copia la consulta al portapapeles e intenta colocarla en el editor visible sin pulsar Enviar. El usuario inicia sesión directamente en el proveedor y decide qué compartir. Los gráficos se describen en texto; para que la IA vea la imagen hay que exportar el PNG y adjuntarlo manualmente. Si el editor ya contiene un borrador, j_stat lo respeta y la consulta queda disponible para pegarla.

La función **Operacionalizar variables** guía la descripción del objetivo, variable, población, unidad de análisis, dimensiones y fuentes. Genera una consulta para obtener de la IA preguntas de aclaración y una matriz de indicadores, escalas, instrumentos y codificación. La respuesta se pega de nuevo en j_stat para revisarla y guardarla en el proyecto. La IA orienta la interpretación y el diseño metodológico; los cálculos siguen ejecutándose en R.

La respuesta de la IA para un análisis también se puede pegar y guardar como nota, incluida en las exportaciones. [Diseño y límites de la integración sin API](docs/IA_SIN_API.md).

Algunos proveedores pueden impedir el inicio de sesión en navegadores integrados. Gemini se abre en el navegador habitual porque Google no permite iniciar OAuth en agentes embebidos controlados por una aplicación; la consulta queda copiada para pegarla. [Política oficial de Google](https://developers.google.com/identity/protocols/oauth2/policies). No se ha verificado el inicio de sesión de todas las plataformas ni la inserción automática en sus interfaces cambiantes.

## Compilar en Windows

Se necesita Python 3.15 o una versión compatible con las dependencias fijadas en `requirements-build.txt`. Desde PowerShell, en esta carpeta:

```powershell
.\compilar.ps1
```

El script crea `.build_env`, instala las dependencias, empaqueta los complementos y ejecuta PyInstaller sobre `j_stat.spec`. Si encuentra Inno Setup 6, también compila `j_stat_instalador.iss`. Los resultados quedan en `dist/<versión>/` para poder compilar sin cerrar una versión anterior en uso. Para compilar solo la aplicación:

```powershell
py -3 -m venv .build_env
.\.build_env\Scripts\python.exe -m pip install -r requirements-build.txt
.\.build_env\Scripts\python.exe tools\empaquetar_complemento.py
.\.build_env\Scripts\python.exe -m PyInstaller --clean --noconfirm j_stat.spec
```

El código fuente está en `j_stat.py` y `jstat_base/`. `schemas/` contiene el protocolo JSON; `complementos/` contiene los complementos incluidos; `distribucion/` contiene sus ZIP. El archivo `.spec` añade los esquemas y ZIP al ejecutable. Para otros sistemas operativos, crear un entorno Python, instalar `requirements-build.txt` y ejecutar PyInstaller **en ese mismo sistema** con el `.spec`; PyInstaller no genera binarios de otra plataforma desde Windows. El instalador `.iss` es específico de Windows. [Documentación oficial de PyInstaller](https://pyinstaller.org/en/stable/).

## Verificación

```powershell
.\.build_env\Scripts\python.exe tools\probar_jstat_base.py "C:\Program Files\R\R-4.6.2\bin\Rscript.exe"
.\dist\0.0.4\j_stat.exe --self-test .\dist\0.0.4\comprobacion.json
```

La primera prueba ejecuta las cinco acciones, comprueba tablas, gráficos y guardado del proyecto. La segunda verifica los recursos incluidos en el `.exe` y ejecuta un análisis si localiza R; escribe el informe en `comprobacion.json`.

## Límites de esta versión

- El contrato de formularios v1 admite columnas y opciones booleanas, de selección, texto y color; procedimientos con formularios más complejos requerirán ampliarlo.
- La hoja usa una cuadrícula sencilla. Está pensada para conjuntos pequeños o medianos; faltan paginación y edición masiva avanzada.
- Los complementos son scripts R con acceso normal al equipo. La validación del ZIP comprueba estructura y rutas, pero no aísla código no confiable.
- El proyecto guarda una copia de los datos y resultados; la sincronización automática con archivos de origen aún no está implementada.
- La interfaz web de cada proveedor puede cambiar; la inserción de texto en el navegador acompañante es una ayuda opcional y el usuario puede pegarlo manualmente. Las respuestas no se leen automáticamente.
- La interfaz y el instalador fueron comprobados en Windows 11. La compilación en otros sistemas queda preparada en fuentes, pero no se ha probado allí.
