# SmartFactory Web v20.32.0

## "Buscar OP" ya no espera la lista completa de máquinas

Parte de v20.31.1. Solo cambia el servidor: la pantalla es la misma. Sin migraciones ni cambios de configuración.

### Por qué

Cada "Buscar OP" volvía a pedir a Optimus la lista de máquinas. Esa consulta recorre las tareas de **todas** las órdenes y no usa el número de OP: el resultado es el mismo para cualquiera. En Optimus, la columna por la que se cruza (`wo_task200.tk_code`) no tiene índice.

### Qué cambia

- La lista de máquinas se carga al arrancar el backend, en segundo plano, y se guarda en memoria 10 minutos. Las búsquedas la toman de ahí.
- Al caducar, se renueva en segundo plano; el operario no espera. Si Optimus falla al renovar, se conserva la anterior.
- La OP y su estado, el operario y las actividades se siguen consultando en Optimus en **cada** búsqueda.
- La lista y su orden son los mismos. Se quita un `print` que volcaba la lista completa en la consola en cada búsqueda.

### Qué hay que saber

- Una máquina recién creada en Optimus no aparece hasta que caduca la lista (10 minutos como máximo) y se hacen dos búsquedas: la primera lanza la renovación y la siguiente, unos segundos después, ya la muestra (R-46). Con urgencia, reiniciar el backend.
- Si se busca una OP nada más reiniciar el backend, esa búsqueda espera a que termine la carga, 60 segundos como máximo. Después muestra un aviso y se puede volver a intentar.

### Cómo se validó

- En una copia aislada, con dobles de BD y MQTT: 213 pruebas de pytest (13 nuevas) y 30 de Node en verde.
- Con una base ficticia de 3 millones de tareas en MariaDB: de unos 10 s a menos de 10 ms por búsqueda, con respuestas idénticas. Esos tiempos **no** son los de Optimus.
- **No validado**: el tiempo real en Optimus. Se mide con `.trabajo-ia/validacion-buscar-op/medir_buscar_op.py` (solo lectura).

### Despliegue (incluye v20.31.0 y v20.31.1)

1. Copiar `main.py`, `services/ordenes_service.py`, `templates/index.html` y `static/` **completo**. `main.py` y `ordenes_service.py` van siempre juntos: el `main.py` nuevo no arranca con el `ordenes_service.py` anterior. Reiniciar el backend.
2. Recargar la página en cada PC de planta. La cabecera debe mostrar v20.32.0.
3. Reversa: volver al código anterior. No hay cambios de BD.
