# Asistencia de IA con cuentas web en j_stat 0.0.4

## Decisión técnica

j_stat no usa API ni calcula estadísticas con IA. R produce los valores; j_stat arma una consulta a partir de los paneles que el usuario selecciona. La persona revisa el texto, abre su cuenta en la web del proveedor y decide cuándo enviarlo. Las respuestas se pueden pegar en el análisis o en el registro de operacionalización y quedan en el proyecto `.jstat`.

Se usa una ventana acompañante basada en Edge WebView2 mediante pywebview, con almacenamiento propio de sesión. **Abrir o mostrar chat IA** recupera la misma ventana. Las consultas posteriores se entregan a esa ventana mediante una conexión local autenticada; no se recarga la página cuando el proveedor es el mismo, de modo que la conversación continúa. El navegador no comparte automáticamente la sesión del navegador habitual. La aplicación no solicita contraseñas ni lee cookies. Para ChatGPT, Claude y Perplexity se intenta colocar la consulta en el editor visible, **sin pulsar Enviar**. Si el editor contiene un borrador o falla la inserción, la consulta queda en el portapapeles para pegarla. Se admite una dirección HTTPS personalizada, con inserción manual.

**Límite:** no existe un método universal y estable para acceder a cualquier cuenta de IA ni leer sus respuestas a través de la interfaz web. Los proveedores cambian sus páginas y algunos bloquean el inicio de sesión embebido. Google prohíbe dirigir su autorización OAuth a agentes embebidos controlados por una aplicación; por eso Gemini abre el navegador del sistema. [Política de Google](https://developers.google.com/identity/protocols/oauth2/policies), [API de pywebview](https://pywebview.flowrl.com/api/). El inicio de sesión en cuentas reales de proveedores no se ha verificado.

## Interpretación de resultados

1. Ejecutar un análisis en R.
2. Leer la explicación local, que describe el método, los valores pertinentes y sus límites. La pestaña enlaza a la página correspondiente de un libro abierto incluido en la biblioteca.
3. Elegir qué tablas o gráficos mencionar en la consulta. Las cifras de tablas se incluyen en texto; una imagen se debe exportar a PNG y adjuntar manualmente si el proveedor necesita verla.
4. Abrir el chat desde el menú y mantenerlo abierto. Elegir varios análisis desde el menú o los paneles de un análisis individual; revisar la consulta y usar **Copiar análisis al chat** o **Copiar selección al chat**. La ventana y conversación existentes se reutilizan. El usuario inicia sesión y envía el mensaje.
5. Copiar la respuesta útil, contrastarla con los resultados originales y guardarla como nota del análisis si lo desea.

## Operacionalización de variables

La función propone un trabajo guiado, pues la operacionalización requiere decisiones del investigador:

```text
Objetivo y contexto → Variable/constructo → Unidad y población
        ↓
Dimensiones e instrumentos disponibles → Consulta de aclaración a la IA
        ↓
Matriz propuesta: definición operativa, indicador, escala,
instrumento/pregunta, unidad, codificación y calidad
        ↓
Revisión humana → Guardar matriz en el proyecto → Preparar datos
```

La IA debe preguntar cuando falte contexto y distinguir propuestas de decisiones confirmadas. j_stat guarda el borrador, la consulta y la respuesta revisada. La matriz todavía no genera columnas del DataBook automáticamente: definir variables y codificación requiere validar el instrumento y la calidad de medición.
