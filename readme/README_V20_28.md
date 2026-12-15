# SmartFactory Web v20.28.0

## `tipoActividad` en el cierre a partir del catálogo

Esta versión parte de v20.27.0 y aplica la **iteración 1** del ADR `docs/ai/16-adr-tipo-actividad.md`, aprobado por Pablo el 2026-12-15.

### Regla

- Al cerrar, `resumenmarcajes.tipoActividad` = **2** si la actividad del marcaje es un código **activo** de `smartfactory.catalogo` con `tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA'`; si no, **1**. Con el catálogo vacío, todo es 1.
- El criterio es solo la actividad, no la OP (D-3). La pausa improductiva (MD de la actividad productiva) guarda 1 (D-4).
- Se calcula una vez por cierre y se escribe el mismo valor en la fila del operario (normal y pausa) y en la `F` (C-3).

### Qué cambia técnicamente

- `services/catalogo_service.py` (nuevo): `es_actividad_improductiva(actividad)` → `True` / `False` / `None` (error de BD). Consulta concatenada con `limpiar_sql`, como el resto del cierre (C-6, R-15).
- `services/cierres_service.py`:
  - `simular_cierre_marcaje` lee el catálogo justo después de la OT fijada, antes de cualquier MQTT o escritura. Si la consulta falla → `{ok: False, modo: "ERROR_BD_CATALOGO"}` y la API responde 409;
  - `tipoActividad` en el INSERT del operario (con y sin pausa), en el texto simulado de la `F` y en el INSERT real de la `F`;
  - `valores` añade `tipoActividad`.
- Versión `v20.28` (`templates/index.html`) y `main.py` 20.28.0.
- Sin cambios en `cantidadreal`, la `F` y sus fronteras, MQTT, `datossensados`, la apertura ni la UI. El orden de efectos no cambia; solo se añade una lectura al paso de cálculo.

### Cómo se validó

- `pytest` en `.venv-test`: de 172 a **180** pruebas, todas en verde. Nuevas en `tests/test_tipo_actividad.py`. En `tests/test_cantidadreal_ciclo.py` solo se añadió la columna al esquema `sqlite3`.
- **No validado**: la consulta en MySQL real (intercalación, tabla creada) ni el cierre en planta.

### Despliegue (C-5, D-8)

1. Pablo ejecuta `migraciones/2026-12-09_catalogo_tipo_actividad.sql` y comprueba el bloque DESPUÉS. **Sin la tabla, todos los cierres se rechazan** con `ERROR_BD_CATALOGO` (R-39); el marcaje sigue abierto.
2. Se despliega v20.28.0 (solo backend: `services/cierres_service.py`, `services/catalogo_service.py`, `main.py`; `templates/index.html` solo cambia la versión visible).
3. Pablo ejecuta `migraciones/2026-12-09_tipo_actividad_historico.sql` (idempotente).

Reversa: volver a v20.27.0; después, si hace falta, `DROP TABLE` (comentado en la migración).

### Pendiente

- Revisión independiente.
- Iteración 2 (v20.29.0): motivos desde el catálogo en la pantalla y endurecimiento de `/iniciar-improductivo`.
