# SmartFactory Web v20.30.1

## La máquina elegida ya no cambia sola

Esta versión parte de v20.30.0. No cambia escrituras en BD, cierres, `cantidadreal` ni MQTT. Sin migraciones.

### Por qué

En planta, la máquina elegida cambiaba a otra y el operario tenía que volver a elegirla, a veces varias veces. "Buscar OP" no mostraba ningún aviso de espera: si se pulsaba otra vez, la respuesta atrasada volvía a dibujar el menú y dejaba la máquina sugerida. En "Marcar Tiempo Improductivo" pasaba lo mismo (R-45).

### Qué cambia

- **Buscar OP** y **Marcar Tiempo Improductivo**: el botón se bloquea y avisa mientras consulta. Una respuesta atrasada se descarta.
- **Cambio de máquina**: las actividades de la anterior se retiran al momento; ya no pueden quedar las de otra máquina, tampoco en el tiraje tras un arreglo.
- **Máquina sugerida**: el código más largo que coincide con el del operario. Antes, a uno de `PEG CAJ3.2` se le sugería `PEG CAJ3` (R-17). Sin sugerencia, el menú empieza en "Seleccione la máquina".
- **Improductivo**: se puede elegir la primera máquina de la lista, o la misma otra vez tras cancelar. El siguiente operario no hereda el menú (R-31).
- **Búsquedas pendientes**: se descartan al iniciar un marcaje, al abrir un cierre y al identificar a otro operario, y no bloquean sus botones.
- **Errores**: si falla la búsqueda de la OP, de las máquinas o de las actividades, el operario ve un aviso. Antes solo aparecía en el log de ADMIN.
- **Tiraje tras un arreglo**: podía fallar con "No se pudo preparar el tiraje", porque la OP leída de la BD se enviaba como número y la API exige texto.

### Qué no resuelve

- Si falla la carga de actividades, volver a elegir la misma máquina no reintenta: hay que elegir otra o buscar la OP de nuevo.
- El servidor no comprueba que la actividad pertenezca a la máquina.

### Cómo se validó

- En una copia aislada (Python 3.13, dobles de BD y MQTT): 200 pruebas de pytest y 23 de Node en verde. Nueva: `tests/js/seleccion_maquina.test.js`.
- En Chromium, con datos ficticios y respuestas retrasadas a propósito: 12 escenarios correctos. De los 9 de selección de máquina, 8 fallaban en v20.30.0.
- La primera revisión independiente encontró que el tiraje tras un arreglo conservaba las actividades anteriores; se corrigió con otros tres casos poco frecuentes y una prueba para cada uno.
- **No validado**: la pantalla en planta, con MySQL, Optimus y huella reales. La causa se reprodujo con retrasos simulados.

### Despliegue

1. Copiar `main.py`, `services/ordenes_service.py`, `templates/index.html` y `static/` **completo**. Reiniciar el backend.
2. Recargar la página en cada PC de planta. La cabecera debe mostrar v20.30.1 y, en la consola, `typeof iniciarSeleccionMaquina` devuelve `function`.
3. Reversa: volver al código de v20.30.0. No hay cambios de BD.
