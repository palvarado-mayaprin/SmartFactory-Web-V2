# 06 — Hallazgos de la auditoría (req. §6)

Base `863e894` (v20.27) · evidencia SQL del 2026-12-14 (`Q-nn`, `03` §5). Según la lectura de Cowork (P-32), producción ejecuta v20.25: los hallazgos describen el código de `863e894`; donde la versión cambia la conclusión, se dice.

**Tipo**: **comprobado** (código o dato que lo demuestra) · **riesgo potencial** (el mecanismo existe; su efecto o la regla de negocio no están confirmados) · **optimización** (no es un defecto). **Nivel**: crítico, alto, medio, bajo. Los R-xx ya registrados en `docs/ai/09-riesgos.md` se citan sin repetirlos (§4). Las propuestas de solución son **recomendaciones no aprobadas**; su detalle está en `07`.

## 1. Resumen

| ID | Título | Categoría (req. §6) | Tipo | Nivel | R-xx / P-xx |
|---|---|---|---|---|---|
| AM-16 | La app PyQt sigue escribiendo en las tablas del marcaje | Integridad · Arquitectura | Comprobado (escritor externo activo) | **Alto** | R-41 (nuevo), R-08, P-02 |
| AM-09 | `datossensados` acumula ~11 M lecturas sin marcaje | Integridad · Rendimiento | Comprobado | Medio | R-42 (nuevo), R-22 |
| AM-17 | `mensajes_mqtt` crece ~7 M filas al mes sin retención; índices de 15,5 GB | Rendimiento | Comprobado | Medio | R-43 (nuevo), P-35 |
| AM-18 | 66 cierres FINAL sin fila `F` posterior | Integridad · Transacciones | Comprobado (dato); causa sin determinar | Medio | R-01 |
| AM-21 | Cierre doble o apertura doble entre procesos | Concurrencia | Riesgo potencial | Medio | R-06, P-02 |
| AM-04 | La duración del resumen mide lecturas del sensor; la hora de apertura no se guarda | Integridad · Trazabilidad | Riesgo potencial (regla no confirmada) | Medio | P-34 (nueva) |
| AM-02 | Endpoints `async` con BD y Optimus síncronos: un proceso atiende una operación cada vez | Rendimiento · Concurrencia | Comprobado (mecanismo) | Bajo | — |
| AM-10 | `mensajes_mqtt` descarta un segundo mensaje de la misma MAC en el mismo segundo | Confiabilidad | Riesgo potencial | Bajo | R-08, P-01 |
| AM-19 | Modo estricto y SQL por texto: fechas cero en `datossensados` | Integridad | Comprobado (dato); origen inferido | Bajo | R-32 |
| AM-03 | `/iniciar-improductivo` guarda la `num_op` que recibe | Integridad | Comprobado | Bajo | `16` D-6 (planificado) |
| AM-06 | El cierre toma `cantidad` y `mac` del objeto del navegador | Integridad | Riesgo potencial | Bajo | R-05, R-18 |
| AM-14 | El relevo escapa dos veces el código de usuario | Integridad | Comprobado | Bajo | R-37 |
| AM-20 | Retorno y frontera de `resumenmarcajes` recorren la tabla | Rendimiento | Optimización | Bajo | — |
| AM-15 | `UNIQUE` que duplica la PK en cinco tablas | Rendimiento | Optimización | Bajo | — |

Descartados (§3): AM-01, AM-05 (unido a AM-04), AM-07, AM-08, AM-11, AM-12, AM-13.

## 2. Fichas

### AM-16 · La app PyQt sigue escribiendo en las tablas del marcaje — comprobado · alto

| Campo | Contenido |
|---|---|
| 1. Problema | Un segundo sistema, con lógica propia, escribe hoy en las tablas que usa la web. `docs/ai` lo trataba como hipótesis (P-02) |
| 2. Evidencia | `detecciontiempoimproductivo` (26,7 M filas) se escribió el 2026-12-14 (Q-07, `UPDATE_TIME`); ningún código de la web la usa y en esta máquina solo la escribe `deteccionTiempoImproductivo` de la app PyQt (`../src/servicios/mqtt_conexion.py`; también la copia `../smartFactoryWeb/servicios/mqtt_conexion.py`), que se ejecuta **por cada mensaje DATOS** junto con `gestion_datos`, que inserta en `datossensados` y `mensajes_mqtt`. Las conexiones abiertas en el servidor (Q-31) no permiten separar los dos sistemas |
| 3. Involucrados | `datossensados` (INSERT **sin** `idmensaje`; la versión de `../src` tampoco omite `numOp = 100`), `mensajes_mqtt` (INSERT IGNORE, misma PK), `detecciontiempoimproductivo`; la interfaz PyQt también inserta en `marcajeactivo` y `resumenmarcajes` (`../src/widgets/acciones_botones.py:750`, `1111`, `1159`) |
| 4. Causa | La web sustituyó a PyQt (`CLAUDE.md`) pero al menos un cliente PyQt sigue conectado al broker y a la BD |
| 5. Consecuencia | (a) Explica las filas duplicadas de `datossensados` (R-08) [I fuerte]: no cambian `cantidadreal` (último valor y `MIN`/`MAX` iguales, N9) pero duplican volumen. (b) Lecturas `numOp = 100` que nadie borra (AM-09) si la versión activa es la de `../src`. (c) Si su interfaz se usa, abre y cierra marcajes con otras reglas (sin `duracion` ni `totalUsuario` en la fila del operario; `F` aparte): resúmenes incoherentes con v20.26/v20.27 y carreras con la web (AM-21). (d) 26,7 M filas y 1,3 GB en una tabla sin uso conocido. Qué equipo, qué versión y si la interfaz se usa: [?] (Q-35, P-02) |
| 6. Nivel | **Alto**: escritor no controlado en las tablas de producción; su alcance real está por medir |
| 7. Solución | Inventariar y retirar o neutralizar el cliente PyQt (PR-01) |
| 8. Beneficio | Una sola fuente de escritura; fin de duplicados; base para AM-09 y AM-17 |
| 9. Complejidad | Baja en código (ninguno en la web); media en operación (localizar el equipo) |

### AM-09 · `datossensados` acumula ~11 M lecturas sin marcaje — comprobado · medio

| Campo | Contenido |
|---|---|
| 1. Problema | La tabla es temporal (se vacía al cerrar cada clave + MAC) pero tiene ~11 M filas y 2,5 GB con 5 marcajes abiertos |
| 2. Evidencia | Q-07, Q-17; Q-16: 11,1 M filas sin marcaje abierto que las reclame (34 615 de < 1 día, 185 697 de 1-7 días); Q-16b: residuo de todos los meses desde 2026-05 (1,2 M en sep., 0,9 M en nov.). Código: la persistencia no comprueba el marcaje (`services/mqtt_persistencia_simulada_service.py:323-342`); el único DELETE es el del cierre (`services/cierres_service.py:692-695`, `975`), sin comprobar el resultado |
| 3. Involucrados | `datossensados`; `mqtt_persistencia_simulada_service::procesar_persistencia_mqtt`; `cierres_service::ejecutar_cierre_marcaje_real`; app PyQt (AM-16) |
| 4. Causa | Causas posibles, sin reparto medido (Q-32): DATOS tras un MT sin relevo (no se publica paro, R-22); DATOS con `numOp`/`actividad` que no coinciden con el marcaje (firmware, P-01); `numOp = 100` de PyQt; duplicados PyQt de claves que ya no se cierran; DELETE fallido. Antes de 2026-09 (app PyQt) la limpieza era otra [?] |
| 5. Consecuencia | (a) Volumen y tiempo de copia de seguridad. (b) **Las lecturas residuales con la misma `numOp + actividad + mac` entran en el cierre de un marcaje posterior de esa clave**: `MIN(fechatiempo)` puede ser de días antes y la duración crece (`services/cierres_service.py:204-225`); la cantidad no cambia si el contador del ESP se reinició [I, P-01]. Magnitud: [?] (Q-34) |
| 6. Nivel | Medio |
| 7. Solución | Medir con Q-32/Q-34 y purgar a mano con consulta previa (PR-03); evitar nuevo residuo según la decisión de P-01/M-13 |
| 8. Beneficio | Tabla pequeña como se diseñó; duraciones sin lecturas ajenas |
| 9. Complejidad | Baja (purga manual por lotes); media (prevención) |

### AM-17 · `mensajes_mqtt` crece sin retención; índices de 15,5 GB — comprobado · medio

| Campo | Contenido |
|---|---|
| 1. Problema | Tabla histórica sin purga que crece ~7 M filas al mes; sus índices ocupan 2,6 veces los datos |
| 2. Evidencia | Q-07 (42,2 M filas, 6,0 GB de datos, 15,5 GB de índices); Q-18b (7,1 M, 6,8 M, 6,1 M filas en sep., oct., nov.); Q-03/Q-08: PK `idmensaje varchar(45)` (cada índice secundario la repite), 5 índices secundarios, `idx_mac_fecha` es prefijo de `idx_mac_fecha_idrelacion`. La web solo usa `idx_mqtt_mac_fechatiempo_fecha_dia` (Q-23b) |
| 3. Involucrados | `mensajes_mqtt`; `historico_mensajes_mqtt` (resumen diario por MAC de un proceso no identificado, Q-29) |
| 4. Causa | Sin política de retención; índices añadidos para consultas que no están en este repositorio [?] |
| 5. Consecuencia | ~85 M filas al año; más disco, copias más lentas, cada INSERT mantiene 7 índices (dentro del hilo de paho, R-23). Rendimiento actual de la web: correcto (Q-23b, 1 fila) |
| 6. Nivel | Medio (crecimiento, no fallo actual) |
| 7. Solución | Política de retención acordada y revisión de índices con evidencia de uso (PR-06) |
| 8. Beneficio | Disco y mantenimiento acotados |
| 9. Complejidad | Media: requiere saber quién lee la tabla (P-35) |

### AM-18 · 66 cierres FINAL sin fila `F` posterior — comprobado (dato) · medio

| Campo | Contenido |
|---|---|
| 1. Problema | Hay filas FINAL de operario sin ninguna `F` posterior de su clave |
| 2. Evidencia | Q-19: 66 filas; 30 entre 2025-05 y 2026-05 (antes de la web) y 36 desde 2026-09 (4, 11, 17 y 4 de sep. a dic.). Código: el INSERT de la `F` no se comprueba (`services/cierres_service.py:971`) y la web siempre lo intenta después del del operario (`908`, también en v20.25) |
| 3. Involucrados | `resumenmarcajes`; `cierres_service::ejecutar_cierre_marcaje_real`; interfaz PyQt (inserta la `F` aparte, tras un diálogo, `../src/widgets/acciones_botones.py:1159`); correcciones manuales (P-11) |
| 4. Causa | Sin determinar. Candidatas: INSERT `F` fallido (R-01); cierres de la interfaz PyQt (AM-16); filas insertadas a mano. Los cambios de regla de la `F` (v20.25 → v20.27) **no** explican la falta: cambian la suma, no si se inserta. Pocos huecos de `idrelacion` (2, Q-15) sugieren que no se borraron `F` [I]. Q-33 separa los casos |
| 5. Consecuencia | Los consumidores toman la última `F` (D-9, D-15): para esas claves el total no incluye el último cierre |
| 6. Nivel | Medio |
| 7. Solución | Diagnóstico con Q-33 y comprobación del INSERT `F` dentro del proyecto de cierres pendientes (PR-02, D-12) |
| 8. Beneficio | Totales completos y fallo visible |
| 9. Complejidad | Baja (diagnóstico); media (comprobación y reintento, D-12) |

### AM-21 · Cierre doble o apertura doble entre procesos — riesgo potencial · medio

| Campo | Contenido |
|---|---|
| 1. Problema | No hay idempotencia ni bloqueo en la BD: si dos procesos operan sobre el mismo marcaje, los dos pueden escribir |
| 2. Evidencia | Sin `UNIQUE` en `marcajeactivo` (Q-01); validación e INSERT, y existencia y DELETE, en conexiones separadas (R-06, `docs/ai/04-flujos-marcajes.md` §10). Dentro de **un** proceso las operaciones se serializan porque los servicios son síncronos y no hay `await` en medio (`api/marcajes_api.py:79`, `282`; `01` §2.2). La guarda `cierreEnCurso` solo vale para una pestaña (`static/js/app.js:774-788`) |
| 3. Involucrados | `marcajeactivo`, `resumenmarcajes`; varias instancias del backend o la interfaz PyQt (AM-16, P-02) |
| 4. Causa | La exclusión depende de que solo haya un proceso escritor |
| 5. Consecuencia | Cierre doble: dos filas de operario y, en FINAL, una segunda `F` que suma las dos (el total consumido sobrecuenta). Apertura doble: dos marcajes en la misma máquina. Hoy no hay duplicados abiertos (Q-17) |
| 6. Nivel | Medio (probabilidad baja con un solo backend; depende de P-02) |
| 7. Solución | Un solo proceso escritor (PR-01, PR-04); `UNIQUE` en `marcajeactivo` como mejora futura |
| 8. Beneficio | Exclusión garantizada por la BD y no por el despliegue |
| 9. Complejidad | Baja (operativa); media (`UNIQUE`, cambia la BD) |

### AM-04 · La duración mide lecturas del sensor; la hora de apertura no se guarda — riesgo potencial · medio

| Campo | Contenido |
|---|---|
| 1. Problema | `duracion` = minutos entre la primera y la última lectura del ESP de la clave + MAC; sin lecturas es 0. La hora de apertura no se guarda en ninguna tabla; la memoria la reinicia en cada sincronización |
| 2. Evidencia | `services/cierres_service.py:218-245`; `marcajeactivo` sin columna de fecha (Q-01); `services/persistencia_marcajes_service.py:58` |
| 3. Involucrados | `resumenmarcajes.tiempoinicio/tiempofinal/duracion`; `marcajeactivo`; reloj del ESP |
| 4. Causa | El diseño toma el tiempo de las lecturas del sensor |
| 5. Consecuencia | Un marcaje abierto horas sin lecturas guarda duración 0; las lecturas residuales la alargan (AM-09); un reloj del ESP desfasado desplaza los tiempos; no hay registro de cuándo se abrió ni de quién cerró (R-21). Si eso es un error depende de lo que deba medir `duracion` (**P-34**) |
| 6. Nivel | Medio |
| 7. Solución | Decidir P-34; si hace falta, guardar la hora de apertura (PR-05) |
| 8. Beneficio | Tiempos de marcaje verificables |
| 9. Complejidad | Media (columna nueva en `marcajeactivo` y en el cierre) |

### Hallazgos de nivel bajo

| ID | 1. Problema · 2. Evidencia · 3. Involucrados | 4. Causa · 5. Consecuencia | 7. Solución · 8. Beneficio · 9. Complejidad |
|---|---|---|---|
| AM-02 · comprobado | Aperturas, relevos y cierres son `async def` que llaman a BD, Optimus y MQTT síncronos (`api/marcajes_api.py:79`, `105`, `163`, `282`) | Bloquean el *event loop*: mientras dura una operación no se atiende otra petición ni los WebSockets del proceso [I]. Efecto lateral útil: serializa las escrituras (AM-21) | No cambiar a `def` ni añadir workers sin antes asegurar la exclusión (PR-09). Beneficio: evitar abrir carreras. Complejidad baja (documental) |
| AM-10 · riesgo potencial | `mensajes_mqtt` tiene PK `idmensaje = "{mac} {fecha} {tiempo}"` (Q-03; `services/mqtt_persistencia_simulada_service.py:300`) | Un segundo mensaje de la misma MAC en el mismo segundo se descarta en silencio (`INSERT IGNORE`); en `datossensados` se guarda (sin `UNIQUE`). No afecta a `cantidadreal`; sí al histórico y al conglomerado. Frecuencia: depende del ESP (P-01, Q-36) | Medir con Q-36 antes de decidir; M-09 (UNIQUE en `datossensados`) heredaría el problema. Complejidad media |
| AM-19 · comprobado (dato) | 5 840 filas de `datossensados` con fecha cero (Q-16b); servidor en `STRICT_TRANS_TABLES` (Q-24); la persistencia usa `INSERT IGNORE` con valores de texto (`services/mqtt_persistencia_simulada_service.py:199-205`) | Con `IGNORE`, una fecha o un número no convertible se guarda como cero en lugar de fallar [I: origen de esas filas, Q-32]. Una fila con fecha cero de la clave sería el `MIN(fechatiempo)` de su cierre; qué guarda entonces `tiempoinicio` es [I] (depende del conector). Los `INSERT` normales del cierre sí fallan ante `''` (R-32, mitigado: `''` → 0, `services/cierres_service.py:575`) | Validar el payload antes de insertar (PR-08). Complejidad baja; toca MQTT: requiere aprobación |
| AM-03 · comprobado | `/iniciar-improductivo` inserta la `num_op` del payload y fija `SIN_TAREA` sin mirarla (`services/persistencia_marcajes_service.py:411`; `services/marcajes_service.py:177`) | Un cliente puede abrir un improductivo con otra OP | **Planificado**: `16` D-6 (v20.29) |
| AM-06 · riesgo potencial | El cierre toma `cantidad` (→ `cantidadcot`) y `mac` del objeto que envía el navegador (`services/cierres_service.py:571`, `574`) | Un objeto desactualizado o manipulado cambia `cantidadcot` o la MAC de la lectura y del DELETE. Mismo origen que R-05 y R-18 | Se resuelve con M-12 (autenticación) o leyendo esos datos de `marcajeactivo`. Complejidad baja |
| AM-14 · comprobado | `codigo_usuario` del relevo pasa dos veces por `limpiar_sql` (`services/persistencia_marcajes_service.py:681` y `services/marcajes_service.py:182`) | Solo cambia códigos con apóstrofo (`'` → `''` guardado); mismo patrón que R-37 | Escapar una sola vez, con M-08. Complejidad baja |
| AM-20 · optimización | La frontera del agregado `F` y la consulta del retorno recorren `resumenmarcajes` (Q-21b, Q-23: 10 346 filas, filesort) | Hoy barato (~10 k filas, ~550 al mes [I]) | Índice por `recurso` solo si crece (PR-07). Complejidad baja; cambia la BD |
| AM-15 · optimización | `UNIQUE` sobre la PK en `marcajeactivo`, `resumenmarcajes`, `datossensados`, `macdirectorio`, `superusuarios` (Q-08) | Escritura y espacio duplicados; relevante solo en `datossensados` | Eliminar con PR-07. Complejidad baja; cambia la BD |

## 3. Descartados

| ID | Motivo |
|---|---|
| AM-01 | El relevo MT recalcula MAC y topic con `macdirectorio`, igual que una apertura (`services/persistencia_marcajes_service.py:725-735`). No es un defecto: era una discrepancia con `docs/ai/04` (DS-01), ya corregida (C-9) |
| AM-05 | Unido a AM-04 |
| AM-07 | La lectura sin `mac` solo ocurre con `mac` vacía; `mac` sale del objeto o de `topic`, que es obligatorio (`services/cierres_service.py:574`, `588-603`, `182-185`) y siempre es `{mac}-OP` con `mac` PK de `macdirectorio` (Q-04). No explica el residuo de AM-09 |
| AM-08 | Ya registrado: R-28 (vigente) |
| AM-11 | La consulta por mensaje usa un índice y lee 1 fila (Q-23b) |
| AM-12 | Solo 2 huecos de `idrelacion` entre 457 y 10 855 (Q-15); los ids < 457 no existen (purga antigua [I]) |
| AM-13 | `SELECT *` y `SHOW COLUMNS` leen la misma tabla con el mismo orden (`services/cierres_service.py:101-128`); solo fallaría con un `ALTER` entre las dos lecturas |

## 4. Cobertura de las seis categorías del req. §6

| Categoría | Hallazgos nuevos | Riesgos ya registrados y vigentes en `863e894` |
|---|---|---|
| Integridad de datos | AM-16, AM-09, AM-18, AM-04, AM-19, AM-03, AM-06, AM-14 | R-03, R-08, R-18, R-32, R-35, R-36, R-38. R-02, R-12 (mitigados en v20.26/v20.27) y R-13 (v20.27) siguen activos en producción si ejecuta v20.25 (P-32) |
| Concurrencia | AM-21, AM-02 | R-06 (sin `UNIQUE`, Q-01; solo entre procesos), R-07, R-20, R-29 |
| Transacciones y consistencia | AM-18 | R-01, R-33 |
| Rendimiento | AM-17, AM-09, AM-20, AM-15, AM-02 | R-23, R-24 |
| Arquitectura y mantenibilidad | AM-16 | R-05, R-11, R-14, R-15, R-21, R-25, R-26 |
| Confiabilidad operativa | AM-10 | R-04, R-09, R-22, R-30 |

Ninguna categoría queda sin hallazgos. No hay hallazgos **críticos**: ninguno demuestra pérdida o corrupción generalizada; AM-16 puede llegar a serlo según lo que confirme Q-35.

## 5. Para la revisión independiente (fase C)

| Prioridad | Hallazgo | Qué verificar |
|---|---|---|
| 1 | AM-16 (alto) | Que el único escritor de `detecciontiempoimproductivo` es PyQt; Q-35 |
| 2 | AM-09 (medio, comprobado) | Cálculo del residuo y efecto en `tiempoinicio` (Q-32, Q-34) |
| 3 | AM-18 (medio, comprobado) | Clasificación de las 36 filas de la etapa web (Q-33) |
| 4 | AM-17 (medio, comprobado) | Crecimiento e índices (Q-07, Q-08, Q-18b) |

## 6. Deuda de documentación (DS-02…DS-04, no corregidas, C-9)

| ID | Dónde | Qué |
|---|---|---|
| DS-02 | `docs/ai/02`, `04`, `06`, `09` | Números de línea de `services/cierres_service.py` desfasados (misma lógica) |
| DS-03 | `docs/ai/01`, `04`, `CLAUDE.md` | Números de línea de `static/js/app.js` desfasados (criterio `12345` hoy en `344`, `609`, `803`) |
| DS-04 | `docs/ai/05-cantidadreal.md` | Desfase de líneas que el propio documento declara; la fórmula coincide con `services/cierres_service.py:382-410`, `605-614`, `60-86` |
