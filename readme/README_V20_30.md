# SmartFactory Web v20.30.0

## Marcajes activos para el operario y hora real de apertura

Esta versión parte de v20.29.1. No cambia el INSERT de la apertura, el procesamiento de los cierres, `cantidadreal` ni MQTT.

### Por qué

El operario veía datos técnicos que no usa. Además, "Inicio" no era la hora de apertura: cada carga de página o "Sincronizar BD" lo sustituía por la hora actual.

### Qué cambia

- **Operario**: cada tarjeta empieza con una franja oscura con el código del operario y la máquina, para localizar el marcaje propio. Debajo, OP, actividad, "Abierta hace…" y "Preparar cierre". El tiempo se actualiza cada 30 segundos.
- **SU y ADMIN**: además, "Detalle técnico" (inicio, MAC, conteos y mensajes MQTT, avisos y modo) y el cierre SU / ADMIN, que funciona igual que antes.
- **"Sincronizar BD"**: visible solo para ADMIN.
- **Hora de apertura**: columna nueva `marcajeactivo.fechaApertura`, que pone MySQL al insertar. Los marcajes ya abiertos al migrar muestran "Sin hora" hasta que se cierren.

- **Panel de cierre**: siempre se abre en "Finalización de actividad" y con el total vacío. Antes, si no se recargaba la página, conservaba el tipo y el total del cierre anterior, también al entrar con huella.
- **Botón "Cancelar"**: en pantallas estrechas queda sobre una franja propia al pie y ya no tapa las tarjetas. En las demás hay espacio al final de la página.

### Qué no resuelve

- Los permisos siguen aplicándose solo en el navegador (R-05): el servidor envía los mismos datos a todos.
- La hora de apertura se borra con el marcaje al cerrar. No se guarda en `resumenmarcajes` ni cambia `duracion` (P-34).
- El tiempo se calcula con el reloj de cada PC: si está desajustado, el tiempo mostrado también.

### Cómo se validó

- En una copia aislada (Python 3.13, dobles de BD y MQTT, sin `test_docs_referencias.py`): 195 pruebas de pytest y 12 de Node en verde. Nuevas: `tests/test_hora_apertura.py` y `tests/js/tiempo_marcaje.test.js`.
- Pantalla comprobada en Chrome con datos ficticios como operario, SU y ADMIN.
- En la PC de desarrollo (`.venv-test`, 2026-12-28): 196 pruebas de pytest, con `test_docs_referencias.py`, y 12 de Node en verde. Con Playwright, datos ficticios y sin MySQL ni MQTT: vistas de operario, SU y ADMIN, apertura y cierres MT y FINAL correctos.
- Después se corrigieron el panel de cierre y el botón "Cancelar" (prueba nueva: `tests/js/panel_cierre.test.js`). En la copia aislada: 195 pruebas de pytest y 14 de Node en verde, y panel comprobado en Chrome con lector de huella simulado y con cierre SU.
- Por último, el panel de cierre se lleva a la vista al abrirse: con varios marcajes activos quedaba fuera de la pantalla. En la PC de desarrollo: 196 pruebas de pytest y 15 de Node en verde, y panel comprobado con Playwright a 1366x768, 1920x1080, 800x1280 y 480x800, con datos ficticios.
- **No validado**: la migración en el MySQL de producción, la huella real, los cambios en vivo entre varias PC y la pantalla en planta.

### Despliegue

1. Ejecutar `migraciones/2026-12-28_marcajeactivo_fecha_apertura.sql` **antes** del código. Sin la columna, la pantalla muestra "Sin marcajes activos".
2. Copiar `main.py`, `services/persistencia_marcajes_service.py`, `templates/index.html` y `static/` **completo** (hay un archivo nuevo, `static/js/tiempo_marcaje.js`). Reiniciar el backend.
3. Ctrl+F5 en **cada** PC de planta, justo después del reinicio: una pestaña ya abierta conserva la vista anterior, y los marcajes no aparecen hasta que alguien carga la página. La cabecera debe mostrar v20.30.0. En la consola del navegador, `typeof textoTiempoAbierto` devuelve `function`.
4. Abrir un marcaje, esperar unos minutos y recargar la página: el tiempo no debe volver a cero.
5. Reversa: volver al código de v20.29.1. La columna puede quedarse.
