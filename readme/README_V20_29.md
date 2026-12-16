# SmartFactory Web v20.29.0

## Motivos improductivos desde el catálogo y validación en el servidor

Esta versión parte de v20.28.0 (desplegada) y aplica la **iteración 2** del ADR `docs/ai/16-adr-tipo-actividad.md` (D-6, D-7; C-7…C-12 de Cowork).

### Qué cambia

- **Endpoint nuevo** `GET /api/catalogo/motivos-improductivos` (`api/catalogo_api.py`, `catalogo_service::listar_motivos_improductivos`):
  - devuelve `{ok: true, motivos: [{codigo, descripcion}]}`: solo activos, ordenados por `orden` y `codigo`;
  - con error de BD → 409 `ERROR_BD_CATALOGO`, nunca una lista vacía.
- **`/api/marcajes/iniciar-improductivo`** (`persistencia_marcajes_service::iniciar_marcaje_improductivo_bd`):
  - usa siempre la OP `12345`, aunque el navegador mande otra (`num_op` se conserva en el esquema por compatibilidad);
  - antes de cualquier efecto, valida el motivo en el catálogo:
    - fuera de él o inactivo → 409 `MOTIVO_NO_PERMITIDO`;
    - error de BD → 409 `ERROR_BD_CATALOGO`.
- **Pantalla** (`templates/index.html`, `static/js/app.js`):
  - el selector de motivos se rellena desde el endpoint al cargar la página y otra vez al pulsar *Marcar Tiempo Improductivo*;
  - la pausa improductiva carga los motivos **antes** del MD y crea un botón por motivo. Si la carga falla, se avisa y no se cierra nada.
  - Los textos del catálogo se insertan con `textContent` o escapados.
- **Una sola `OP_IMPRODUCTIVO`** en Python (`services/resolucion_ot_service.py`); `cierres_service` la importa.
- Versión visible `v20.29` y `main.py` 20.29.0.
- Sin cambios en el cierre, `cantidadreal`, la `F`, `tipoActividad`, MQTT ni `datossensados`.
- `/api/marcajes/iniciar-improductivo-bd` no cambia: es la apertura productiva y la UI no la usa (R-44).

### Cómo se validó

- `pytest` en `.venv-test`: de 181 a **189**, todas en verde. Nuevas en `tests/test_motivos_improductivos.py`.
- Pruebas de Node (`tests/js`): 9 en verde. No hay infraestructura de DOM para probar el selector ni los botones.
- **No validado**: la pantalla en un navegador real ni el endpoint contra MySQL.

### Despliegue

- Backend y frontend **juntos**: `api/catalogo_api.py`, `main.py`, `services/`, `models/schemas.py`, `static/js/app.js` y `templates/index.html`.
- Hay que recargar las PCs de planta.
- Sin migraciones: la tabla `catalogo` ya existe (v20.28).
