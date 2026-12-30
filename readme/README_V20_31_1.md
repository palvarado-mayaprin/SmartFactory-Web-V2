# SmartFactory Web v20.31.1

## Mantener pulsado Enter ya no inicia un marcaje sin confirmar

Esta versión parte de v20.31.0, que no llegó a desplegarse en planta. Solo cambia el teclado del selector de máquina. Sin migraciones.

### Por qué

En tiempo improductivo, elegir la máquina con Enter abre la confirmación. Si la tecla seguía pulsada más de medio segundo, su repetición aceptaba también "Sí, iniciar marcaje". Lo señaló la revisión de v20.31.0 (N-3) y se reprodujo en navegador.

### Qué cambia

- Con Enter, la máquina se elige al **soltar** la tecla. Ratón y pantalla táctil, igual que antes.
- `docs/ai/09` R-19 cita la línea correcta de `index.html` (N-4).

### Qué queda pendiente

- N-1, en parte: el teclado ya tiene una prueba en el repositorio; el resto del dibujo del selector, no.
- N-2: si dos máquinas se llaman igual, "Recurso sugerido" no muestra el código y la confirmación lo deja en pequeño. La lista sí lo destaca.

### Cómo se validó

- En una copia aislada, con dobles de BD y MQTT: 200 pruebas de pytest y 30 de Node en verde.
- En Chromium, con datos ficticios: Enter pulsado 80, 300, 700 y 1200 ms, desde el buscador y desde una tarjeta. En v20.31.0 se enviaba el marcaje con 700 y 1200 ms; ahora, en ningún caso. Se repitieron también los escenarios de v20.31.0.
- **No validado**: la pantalla en planta y los nombres reales de las máquinas.

### Despliegue (incluye v20.31.0)

1. Copiar `main.py`, `templates/index.html` y `static/` **completo** (`selector_maquina.js` es nuevo en planta). Reiniciar el backend.
2. Recargar la página en cada PC de planta. La cabecera debe mostrar v20.31.1.
3. Reversa: volver al código de v20.30.1. No hay cambios de BD.
