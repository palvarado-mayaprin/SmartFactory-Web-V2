# SmartFactory Web v20.31.0

## El operario elige la máquina por su nombre

Esta versión parte de v20.30.1. Solo cambia la pantalla: no cambia SQL, cierres, `cantidadreal` ni MQTT. Sin migraciones.

### Por qué

El menú mostraba "CÓDIGO - Nombre" con el mismo peso y ordenado por código, y el operario no conoce los códigos.

### Qué cambia

- **Nombre primero**: en grande y negrita; el código queda debajo, pequeño y en gris. Si dos máquinas se llaman igual, el código se destaca solo en ellas.
- **Buscador**: por una o varias palabras, sin importar tildes ni mayúsculas. También acepta el código. Enter elige solo si queda una.
- **Orden**: por nombre, con la máquina del operario primero, marcada "Sugerida".
- **Tiempo improductivo**: usa el mismo selector. La máquina sugerida no queda elegida de antemano.
- **Confirmación** y "Recurso sugerido": muestran el nombre; la confirmación añade el código en pequeño.

### Qué no cambia

Los `select` originales siguen en la página, ocultos, y guardan el código. Al iniciar un marcaje se envía el mismo código que antes. El control de respuestas atrasadas de v20.30.1 (R-45) no se modificó.

### Cómo se validó

- En una copia aislada (Python 3.13, dobles de BD y MQTT): 200 pruebas de pytest y 29 de Node en verde.
- En Chromium, con datos ficticios: elección con ratón y teclado, buscador, código enviado en marcaje productivo e improductivo, cancelar y repetir la misma máquina, cambio rápido de máquina con respuesta atrasada, y pantalla táctil estrecha.
- **No validado**: la pantalla en planta y los nombres reales de Optimus (`cc_name`) y de `macdirectorio.descripcion`. Si una máquina no tiene nombre, se muestra su código.

### Despliegue

1. Copiar `main.py`, `templates/index.html` y `static/` **completo** (hay un archivo nuevo, `selector_maquina.js`). Reiniciar el backend.
2. Recargar la página en cada PC de planta. La cabecera debe mostrar v20.31.0.
3. Reversa: volver al código de v20.30.1. No hay cambios de BD.
