# 07 — Propuestas de mejora (req. §7)

**Recomendaciones no aprobadas.** Ninguna es una regla de negocio ni debe implementarse sin autorización de Pablo. Siguen `CLAUDE.md`: lo que toque cálculos de producción, MQTT o sensores lleva **«requiere aprobación»**. Las purgas de datos se proponen con consulta previa de verificación y **nunca** como acción automática (C-10).

No se repite lo ya decidido o planificado; se enlaza (C-10):
- ADR `15`: v20.26/v20.27 (`cantidadreal`, fila `F`, improductivos solo FINAL) y el proyecto **cierres pendientes con reintento** (D-12, fase 5, `docs/ai/10-decisiones-pendientes.md` §5.1).
- ADR `16`: `tipoActividad` y `catalogo` en v20.28/v20.29, incluido el endurecimiento de `/iniciar-improductivo` (D-6, resuelve AM-03).
- P-09 (`OR recursoalternativo`: sin colisiones hoy, Q-26) y el despliegue de v20.27 en producción (P-32).
- Recomendaciones M-01…M-15 de `docs/ai/10-decisiones-pendientes.md` §2, citadas donde aplican.

## 1. Correcciones críticas (riesgo de pérdida o corrupción)

### PR-01 · Inventariar y retirar el escritor PyQt (AM-16, AM-21; R-08, R-41)

| Campo | Contenido |
|---|---|
| Situación actual | Un cliente PyQt escribe en `datossensados`, `mensajes_mqtt` y `detecciontiempoimproductivo` y su interfaz puede abrir y cerrar marcajes |
| Situación propuesta | 1) Confirmar con Q-35 y la lista de clientes del broker qué equipo lo ejecuta y qué versión. 2) Decidir si `detecciontiempoimproductivo` tiene algún uso (P-02). 3) Apagar el cliente PyQt o dejarlo sin escritura; la web queda como único escritor |
| Componentes | Ninguno de la web. Equipo y app PyQt |
| Tablas | Dejan de crecer `detecciontiempoimproductivo` y los duplicados de `datossensados`. Sin cambios de estructura |
| Riesgos | Que alguien dependa de `detecciontiempoimproductivo` o de las alertas de LBE de PyQt; perder esa función sin sustituto |
| Compatibilidad | Total con la web; requiere aprobación (afecta a un cliente MQTT) |
| Beneficio | Una sola lógica de escritura; fin de R-08; elimina la vía principal de AM-21 |

### PR-02 · Diagnosticar los FINAL sin `F` y hacer visible el fallo (AM-18; R-01)

| Campo | Contenido |
|---|---|
| Situación actual | 36 FINAL sin `F` en la etapa web; el INSERT de la `F` no se comprueba |
| Situación propuesta | 1) Ejecutar Q-33 y clasificar los casos (PyQt, manuales, fallo). 2) Si hay fallos de la web: comprobar el resultado del INSERT `F` y registrarlo (M-02, M-03) como primer paso del proyecto de cierres pendientes (D-12), sin cambiar el cálculo |
| Componentes | `services/cierres_service.py` (paso del INSERT `F`); pruebas |
| Tablas | Ninguna cambia de estructura |
| Riesgos | Bajo; el diseño del reintento es de D-12 |
| Compatibilidad | Compatible con ADR `15`; requiere aprobación (cierre y producción) |
| Beneficio | Totales completos o, al menos, fallos detectables |

## 2. Mejoras de confiabilidad

### PR-03 · Purga controlada del residuo de `datossensados` (AM-09, AM-19; R-42)

| Campo | Contenido |
|---|---|
| Situación actual | ~11 M filas sin marcaje; pueden alargar la duración de cierres posteriores de la misma clave |
| Situación propuesta | 1) Medir con Q-32 (causas) y Q-34 (duraciones anómalas). 2) Pablo, fuera de turno y por lotes, borra filas **sin marcaje abierto que las reclame** y anteriores a un umbral acordado, tras un `SELECT COUNT(*)` con el mismo `WHERE` y una copia. 3) Para que no vuelva: decidir qué hacer con DATOS sin marcaje (descartar, o guardarlos solo en `mensajes_mqtt`), con P-01 y M-13 |
| Componentes | Ninguno para la purga; `services/mqtt_persistencia_simulada_service.py` para la prevención |
| Tablas | `datossensados` (datos, no estructura) |
| Riesgos | Borrar lecturas de un marcaje abierto o de un relevo en curso: el `WHERE` debe excluir todas las claves de `marcajeactivo` y lo reciente |
| Compatibilidad | La purga no cambia el código; la prevención **requiere aprobación** (MQTT y cálculo) |
| Beneficio | ~2,5 GB menos; duraciones sin lecturas ajenas |

### PR-04 · Un solo proceso escritor como regla de despliegue (AM-21; R-06)

| Campo | Contenido |
|---|---|
| Situación actual | La exclusión entre aperturas y cierres depende de que haya un solo backend (serializa por construcción, AM-02) y ningún otro escritor |
| Situación propuesta | Documentar en `docs/ai/08` que solo puede haber una instancia del backend con escritura y ningún cliente PyQt (PR-01); comprobarlo al desplegar. A futuro, `UNIQUE` en `marcajeactivo` (`username`; `topic`) tras verificar con Q-17 que no hay duplicados |
| Componentes | Documentación de despliegue; a futuro, migración y manejo del error de clave duplicada en la apertura |
| Tablas | `marcajeactivo` solo en la parte futura |
| Riesgos | La parte futura cambia la estructura y convierte una carrera en un 409 que la UI debe explicar |
| Compatibilidad | Total la parte documental |
| Beneficio | Sin dobles cierres ni dobles aperturas |

### PR-05 · Guardar la hora de apertura (AM-04; depende de P-34)

| Campo | Contenido |
|---|---|
| Situación actual | Ninguna tabla guarda cuándo se abrió el marcaje; `duracion` mide lecturas del sensor |
| Situación propuesta | Solo si P-34 lo pide: columna con `DEFAULT CURRENT_TIMESTAMP` en `marcajeactivo` (el INSERT no cambia) y su uso en la memoria; qué hace el resumen con ella, según P-34 |
| Componentes | Migración; `persistencia_marcajes_service::construir_marcaje_estado_desde_valores`; cierre si P-34 lo pide |
| Tablas | `marcajeactivo` (columna nueva); quizá `resumenmarcajes` |
| Riesgos | Cambiar `duracion` altera indicadores históricos: requiere aprobación |
| Compatibilidad | La columna con `DEFAULT` es compatible con el INSERT actual y con PyQt |
| Beneficio | Tiempo de marcaje verificable; pantalla estable tras sincronizar |

Ya propuestas en `docs/ai/10` y vigentes: M-02 (log de cierres, R-21), M-03 (comprobar INSERT/DELETE), M-04 (`publicar` con `rc`, R-04), M-05 (error frente a "sin filas", R-03), M-13 (relevo MT en el servidor, R-22).

## 3. Mejoras de rendimiento

### PR-06 · Retención e índices de `mensajes_mqtt` (AM-17; R-43)

| Campo | Contenido |
|---|---|
| Situación actual | 42 M filas, +7 M al mes, 15,5 GB de índices, un índice que es prefijo de otro |
| Situación propuesta | 1) Saber quién lee la tabla y con qué índices (P-35; `sys.schema_unused_indexes` o `performance_schema`, solo lectura). 2) Acordar retención (p. ej. conservar N meses y apoyarse en `historico_mensajes_mqtt` para lo antiguo). 3) Purga por lotes con consulta previa. 4) Eliminar `idx_mac_fecha` si se confirma que no se usa |
| Componentes | Ninguno de la web (solo usa `idx_mqtt_mac_fechatiempo_fecha_dia`) |
| Tablas | `mensajes_mqtt` (datos; un índice) |
| Riesgos | Romper informes externos que lean el histórico o un índice |
| Compatibilidad | Compatible con la web; requiere aprobación (datos MQTT) |
| Beneficio | Decenas de GB y mantenimiento acotado |

### PR-07 · Índices de `resumenmarcajes` y `UNIQUE` duplicados (AM-20, AM-15) — no urgente

| Campo | Contenido |
|---|---|
| Situación actual | Recorridos completos en la frontera y el retorno; `UNIQUE` duplicado de la PK en cinco tablas |
| Situación propuesta | Índice `(recurso, idrelacion)` en `resumenmarcajes` cuando el volumen lo justifique; quitar los `UNIQUE` duplicados (sobre todo en `datossensados`) |
| Componentes | Solo migraciones |
| Tablas | `resumenmarcajes`, `datossensados` y otras |
| Riesgos | Bajos; cambian la estructura |
| Compatibilidad | Total |
| Beneficio | Pequeño hoy |

### PR-08 · Validar el payload DATOS antes de insertar (AM-19)

| Campo | Contenido |
|---|---|
| Situación actual | `INSERT IGNORE` con texto: los valores no convertibles se guardan como cero |
| Situación propuesta | Comprobar fecha, hora y enteros al parsear y registrar el mensaje rechazado |
| Componentes | `mqtt_persistencia_simulada_service::_parsear_payload_datos` y pruebas |
| Tablas | Ninguna cambia de estructura |
| Riesgos | Rechazar mensajes que hoy se aceptan: requiere aprobación (MQTT) |
| Compatibilidad | Depende del formato real del ESP (P-01) |
| Beneficio | Sin fechas cero en el cálculo |

## 4. Mejoras arquitectónicas

### PR-09 · Mantener la serialización de las escrituras (AM-02, AM-21)

| Campo | Contenido |
|---|---|
| Situación actual | La exclusión entre operaciones se debe a un efecto lateral: servicios síncronos dentro de `async def` |
| Situación propuesta | Documentarlo como invariante en `docs/ai/01` y `08`. Si algún día se pasan a `def` (hilos) o se añaden workers, antes añadir un `threading.Lock` por operación de escritura o los `UNIQUE` de PR-04 |
| Componentes | Documentación; a futuro, `api/marcajes_api.py` |
| Tablas | Ninguna |
| Riesgos | Ninguno en la parte documental |
| Compatibilidad | Total |
| Beneficio | Evita abrir R-06 por una mejora de rendimiento |

Ya propuestas y vigentes: M-07 (credenciales, R-14), M-08 (SQL parametrizado, R-15; resolvería AM-14), M-12 (autenticación, R-05; resolvería AM-06), M-14 (endpoints heredados, R-11), M-15 (BD por entorno, R-25).

## 5. Mejoras futuras

- M-09 (`UNIQUE` en `datossensados.idmensaje`): esperar a PR-01 y a Q-36; con la resolución de segundo heredaría AM-10.
- `idmensaje` con más resolución o con un número de secuencia del ESP (AM-10, P-01).
- Rotación de logs (M-06, R-24).

## 6. Orden recomendado

| Orden | Qué | Por qué primero | Depende de |
|---|---|---|---|
| 1 | Q-32…Q-36 (solo lectura) | Dan el tamaño real de AM-09, AM-16, AM-18 y AM-10 sin tocar nada | — |
| 2 | PR-01 (retirar PyQt) | Elimina un escritor no controlado antes de cualquier limpieza | Q-35, P-02 |
| 3 | Desplegar v20.27 (P-32) | Corrige R-02, R-12, R-13 en producción; ya aprobado | Pruebas en verde |
| 4 | PR-02 (FINAL sin `F`) | Diagnóstico barato; la parte de código encaja con D-12 | Q-33 |
| 5 | PR-03 (purga de `datossensados`) | Reduce el residuo cuando ya no se genera desde PyQt | PR-01, Q-32, Q-34 |
| 6 | v20.28 / v20.29 (ADR `16`) | Ya planificadas; incluyen AM-03 | `catalogo` creado |
| 7 | PR-04 y PR-09 (documentales) | Fijan la regla de un solo escritor | PR-01 |
| 8 | PR-06 (retención de `mensajes_mqtt`) | Necesita saber quién lee la tabla | P-35 |
| 9 | PR-05, PR-07, PR-08, M-09 | No urgentes o con decisión pendiente | P-34, P-01 |
