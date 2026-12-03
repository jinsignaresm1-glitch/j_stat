# Preparación para publicar j_stat

Esta copia procede de STAT_G 0.0.4. Se cambió el nombre visible de la aplicación, el lanzador, el archivo de PyInstaller y el instalador a **j_stat** sin editar la carpeta original. El paquete interno `jstat_base/` y `%APPDATA%\Jstat_base` conservan su nombre por compatibilidad con usuarios existentes.

## Contenido

- Código Python, esquemas JSON, dos complementos R y sus ZIP instalables, script de compilación, especificación PyInstaller, instalador Inno Setup, dependencias y pruebas.
- Dos libros abiertos usados por la ayuda, con atribución y licencias en `biblioteca/LICENCIAS_Y_FUENTES.md`.
- Guías `README.md`, `docs/COMPLEMENTOS.md` y `docs/IA_SIN_API.md`, más un proyecto de ejemplo sintético.

Los ZIP de `distribucion/` son paquetes instalables de complementos necesarios cuando se ejecuta la aplicación desde las fuentes; se regeneran con `tools/empaquetar_complemento.py`. No se incluyen ejecutables compilados, entornos virtuales, datos del usuario, cachés, registros, `.git` ni manuales de Statgraphics.

## Antes de subir a GitHub

La copia para publicar declara el código propio de j_stat y sus complementos incluidos bajo GNU GPLv3 (GPL-3.0-only); el texto completo figura en LICENSE y dentro de cada complemento instalable. GPLv3 permite cobrar por distribuir copias, aunque esta publicación se ofrece gratis. Los dos libros tienen licencias independientes, documentadas en la ficha de biblioteca. R debe instalarse por separado. Para compilar en Windows ejecuta `compilar.ps1`; en otros sistemas, sigue `README.md` y compila allí con PyInstaller.

## Verificación de esta copia

El código fuente renombrado pasó `--self-test`: detectó R, ejecutó un análisis y encontró los dos libros. PyInstaller generó `j_stat.exe` desde `j_stat.spec`. La política de Control de aplicaciones de este equipo bloqueó la ejecución de ese binario desde la carpeta temporal; por ello queda pendiente repetir el autodiagnóstico del ejecutable renombrado en un entorno que permita ejecutarlo. El ejecutable original 0.0.4 ya había pasado su autodiagnóstico antes de preparar esta copia.
