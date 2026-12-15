# 06 — Hallazgos de la auditoría (req. §6)

Base `863e894` (v20.27) · evidencia SQL del 2026-12-14 (`Q-nn`, `03` §5). Según la lectura de Cowork (P-32), producción ejecuta v20.25: los hallazgos describen el código de `863e894`; donde la versión cambia la conclusión, se dice.

**Tipo**: **comprobado** (código o dato que lo demuestra) · **riesgo potencial** (el mecanismo existe; su efecto o la regla de negocio no están confirmados) · **optimización** (no es un defecto). **Nivel**: crítico, alto, medio, bajo. Los R-xx ya registrados en `docs/ai/09-riesgos.md` se citan sin repetirlos (§4). Las propuestas de solución son **recomendaciones no aprobadas**; su detalle está en `07`.

## 1. Resumen

| ID | Título | Categoría (req. §6) | Tipo | Nivel | R-xx / P-xx |
|---|---|---|---|---|---|
| AM-16 | Escritor externo activo de `detecciontiempoimproductivo`, sin uso conocido | Arquitectura | Riesgo potencial (escritor comprobado; autor PyQt [I]) | Medio | R-41 (nuevo), P-02 |
| AM-09 | `datossensados` acumula ~11 M lecturas sin marcaje | Integridad · Rendimiento | Comprobado | Medio | R-42 (nuevo), R-22 |
| AM-17 | `mensajes_mqtt` crece sin retención (~6-7 M ids y ~3,8 M filas al mes); índices de 15,5 GB | Rendimiento | Comprobado | Medio | R-43 (nuevo), P-35 |
| AM-18 | 66 cierres FINAL sin fila `F` posterior | Integridad · Transacciones | Comprobado (dato y causa de la etapa web: desbordamiento de la `F` improductiva en v20.25, Q-42) | Medio | R-01, R-13 |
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

### AM-16 · Escritor externo activo de `detecciontiempoimproductivo`, sin uso conocido — riesgo potencial · medio

| Campo | Contenido |
|---|---|
| 1. Problema | Un proceso ajeno a la web escribe hoy en `smartfactory` una tabla que la web no usa. No está inventariado: qué es y qué más hace no está confirmado. `docs/ai` lo trataba como hipótesis (P-02) |
| 2. Evidencia | `detecciontiempoimproductivo` (26,7 M filas) se escribió el 2026-12-14 (Q-07, `UPDATE_TIME`) [C]; sus últimas ~200 000 filas van del 2026-12-11 al 2026-12-14 18:18 y son de seis máquinas (PEG CAJ3, PEG CAJ3.2, PEG CAJ5, TRO PLA CU, TRO PLA EC, TRO PLAN; 37 sin recurso) (Q-38) [C]. Ningún evento ni trigger la escribe (Q-10, Q-11b) [C]. Ningún código de la web la usa; en esta máquina solo la escribe `deteccionTiempoImproductivo` de la app PyQt (`../src/servicios/mqtt_conexion.py`; también la copia `../smartFactoryWeb/servicios/mqtt_conexion.py`): que el escritor sea PyQt es [I]; su versión y su equipo, [?]. **No hay rastro en las tablas del marcaje**: las dos versiones PyQt conocidas insertan en `datossensados` sin `idmensaje` (`../src/servicios/mqtt_conexion.py:342-344`, `../smartFactoryWeb/servicios/mqtt_conexion.py:561-563`; columna `DEFAULT NULL`, Q-02) y Q-32 da 0 filas sin `idmensaje` en los 11,1 M; Q-35 da 0 de 17 311 lecturas abiertas y 0 de 3 410 resúmenes desde 2026-09-07 con formato PyQt [C] |
| 3. Involucrados | `detecciontiempoimproductivo`. Broker MQTT: el código PyQt conocido también **publica** `-CONFIG` a los ESP cuando se anuncia una MAC registrada (`../src/servicios/mqtt_conexion.py:241-247`; `../smartFactoryWeb/servicios/mqtt_conexion.py:279`) [C en ese código / ? si la versión activa lo hace] (N-6) |
| 4. Causa | La web sustituyó a PyQt (`CLAUDE.md`), pero queda al menos un proceso no inventariado con escritura en `smartfactory` [C]; que sea un cliente PyQt, [I] |
| 5. Consecuencia | (a) 26,7 M filas y 1,3 GB en una tabla sin uso conocido [C]. (b) Si es el código PyQt conocido, publica configuración a los ESP fuera de la web [I]. (c) Un escritor no inventariado podría escribir en las tablas del marcaje o abrir y cerrar marcajes (AM-21) [?]; hoy no deja rastro en ellas (Q-32, Q-35). **No** explica los duplicados de R-08 ni el residuo `numOp = 100` de AM-09 (Q-32) |
| 6. Nivel | **Medio**: escritor no controlado comprobado, sin efecto medido en los marcajes |
| 7. Solución | Inventariar el proceso y decidir si se retira (PR-01); si se toca su cliente MQTT, requiere aprobación |
| 8. Beneficio | Escritores de la BD y del broker conocidos; 1,3 GB menos si se retira |
| 9. Complejidad | Baja en código (ninguno en la web); media en operación (localizar el equipo) |

### AM-09 · `datossensados` acumula ~11 M lecturas sin marcaje — comprobado · medio

| Campo | Contenido |
|---|---|
| 1. Problema | La tabla es temporal (se vacía al cerrar cada clave + MAC) pero tiene ~11 M filas y 2,5 GB con 5 marcajes abiertos |
| 2. Evidencia | Q-07, Q-17; Q-16: 11,1 M filas sin marcaje abierto que las reclame (34 615 de < 1 día, 185 697 de 1-7 días); Q-16b: residuo de todos los meses desde 2026-05 (1,2 M en sep., 0,9 M en nov.). Código: la persistencia no comprueba el marcaje (`services/mqtt_persistencia_simulada_service.py:323-342`); el único DELETE es el del cierre (`services/cierres_service.py:692-695`, `975`), sin comprobar el resultado |
| 3. Involucrados | `datossensados`; `mqtt_persistencia_simulada_service::procesar_persistencia_mqtt`; `cierres_service::ejecutar_cierre_marcaje_real` |
| 4. Causa | Reparto medido (Q-32, 11 117 449 filas): **87,9 % con `numOp = 100`** (9 767 905), que el cierre nunca borra porque el DELETE filtra la OP del marcaje (`services/cierres_service.py:692-695`) [C]. Q-41 (por `fechatiempo`, reloj del ESP) las sitúa en **todos los meses de 2026-05 a 2026-12**: 1,5 M en may., 2,8 M en jun., 1,2 M en jul., 1,7 M en ago., 1,1 M en sep., 0,3 M en oct., 0,9 M en nov. y 0,4 M del 1 al 14 de dic.; 5 694 con fecha cero [C]. El código del repositorio no las inserta desde su primer commit (`40e9a29`, 2026-09-07; `services/mqtt_persistencia_simulada_service.py:309-313`) y PyQt dejaría `idmensaje` nulo (Q-32: 0 filas): **el residuo sigue creciendo con un escritor no identificado** [C]. Dos lecturas, sin medir [?]: otra instancia con una versión anterior a v20.18 (P-02; `readme/README_V13.md:45`), o payloads cuyo `numOp` no es el texto exacto `100` pero se guarda como 100 (la comparación es de texto, `services/mqtt_persistencia_simulada_service.py:312`; la columna es `int`, Q-02). El **12,1 %** restante (1 349 544) tiene otra OP: DATOS tras un MT sin relevo (no se publica paro, R-22), DATOS con `numOp`/`actividad` que no coinciden con el marcaje (firmware, P-01) o DELETE fallido; su reparto, [?] |
| 5. Consecuencia | (a) Volumen y tiempo de copia de seguridad (todo el residuo). (b) **Solo el 12 % sin `numOp = 100`** puede afectar a un cierre: las lecturas residuales con la misma `numOp + actividad + mac` entran en el cierre **siguiente** de esa clave, que después las borra; `MIN(fechatiempo)` puede ser de días antes y la duración crece (`services/cierres_service.py:204-225`) [C mecanismo]; la cantidad no cambia si el contador del ESP se reinició [I, P-01]. Las filas `numOp = 100` no entran en ningún cierre [C]. Magnitud [I]: Q-34 da un 10-12 % de filas de operario de más de 24 h (máximo 95 días), compatible con (b) pero también con un marcaje abierto varios días o con el reloj del ESP (N-8) |
| 6. Nivel | Medio |
| 7. Solución | Purgar a mano con consulta previa, primero `numOp = 100` (no depende de PR-01 ni de ningún cierre) y después el resto (PR-03); evitar nuevo residuo según la decisión de P-01/M-13 |
| 8. Beneficio | Tabla pequeña como se diseñó; duraciones sin lecturas ajenas |
| 9. Complejidad | Baja (purga manual por lotes); media (prevención) |

### AM-17 · `mensajes_mqtt` crece sin retención; índices de 15,5 GB — comprobado · medio

| Campo | Contenido |
|---|---|
| 1. Problema | Tabla histórica sin purga que consume ~6-7 M ids al mes (cota superior de las filas; ~3,8 M filas en noviembre); sus índices ocupan 2,6 veces los datos |
| 2. Evidencia | Q-07 (42,2 M filas, 6,0 GB de datos, 15,5 GB de índices); Q-18b mide `AUTO_INCREMENT`, no filas: 7,1 M, 6,8 M y 6,1 M ids en sep., oct. y nov. (un `INSERT IGNORE` descartado también consume id); Q-40: 3 826 485 filas en noviembre, el 62,7 % de su delta de ids (Q-07: 42,2 M filas frente a `AUTO_INCREMENT` de 68,7 M, 61 %). Lectura de la diferencia (~2,3 M ids sin fila en noviembre), sin resolver [?]: o un segundo escritor de `mensajes_mqtt` que repite parte de los mensajes (sería ≈ 50 %), o descartes de la propia web (misma MAC en el mismo segundo, AM-10; reentregas) y huecos de `AUTO_INCREMENT`; Q-03/Q-08: PK `idmensaje varchar(45)` (cada índice secundario la repite), 5 índices secundarios, `idx_mac_fecha` es prefijo de `idx_mac_fecha_idrelacion`. La web solo usa `idx_mqtt_mac_fechatiempo_fecha_dia` (Q-23b) |
| 3. Involucrados | `mensajes_mqtt`; `historico_mensajes_mqtt` (resumen diario por MAC de un proceso no identificado, Q-29) |
| 4. Causa | Sin política de retención; índices añadidos para consultas que no están en este repositorio [?] |
| 5. Consecuencia | ~45 M filas al año al ritmo de noviembre [I] (~75-85 M ids); más disco, copias más lentas, cada INSERT mantiene 7 índices (dentro del hilo de paho, R-23). Rendimiento actual de la web: correcto (Q-23b, 1 fila) |
| 6. Nivel | Medio (crecimiento, no fallo actual) |
| 7. Solución | Política de retención acordada y revisión de índices con evidencia de uso (PR-06) |
| 8. Beneficio | Disco y mantenimiento acotados |
| 9. Complejidad | Media: requiere saber quién lee la tabla (P-35) |

### AM-18 · 66 cierres FINAL sin fila `F` posterior — comprobado (dato) · medio

| Campo | Contenido |
|---|---|
| 1. Problema | Hay filas FINAL de operario sin ninguna `F` posterior de su clave |
| 2. Evidencia | Q-19: 66 filas; 30 entre 2025-05 y 2026-05 (antes de la web) y 36 desde 2026-09 (4, 11, 17 y 4 de sep. a dic.). Código: el INSERT de la `F` no se comprueba (`services/cierres_service.py:971`) y la web siempre lo intenta después del del operario (`908`, también en v20.25) |
| 3. Involucrados | `resumenmarcajes`; `cierres_service::ejecutar_cierre_marcaje_real` (v20.25 en producción, P-32); correcciones manuales (P-11) |
| 4. Causa | **36 de la etapa web**: los 36 son improductivos (`12345`) con una `F` anterior y sin formato PyQt (Q-33) [C]. En v20.25 el agregado suma **todas** las filas de OP + actividad, `F` incluidas y sin recurso (`c177758:services/cierres_service.py:869-875`): cada `F` de un motivo duplica la anterior (R-13). `cantidadreal` es `int` (Q-06) y el servidor está en `STRICT_TRANS_TABLES` (Q-24): por encima de 2 147 483 647 el INSERT `F` falla y nadie lo comprueba (`c177758:services/cierres_service.py:914`). Q-42 lo muestra en los cuatro motivos: la `F` se duplica exactamente hasta su máximo (COMIDA 2 105 992 102 el 2026-08-25, el 98,1 % del límite; FALLA 1 244 336 640 el 2026-08-26; MANTO 1 622 295 580 el 2026-09-03; CAMBIO 1 538 873 732 el 2026-10-03; también Q-39), la siguiente pasaría el límite y después **no hay ninguna `F`** del motivo hasta el 2026-12-09/10, con 577 filas FINAL de operario en medio → causa **[C]** (Q-42). Los 36 de Q-19/Q-33 son solo los que no tienen ninguna `F` posterior en su recurso: son una **cota inferior** [C]. Desde el 2026-12-09 19:00 las `F` vuelven con valores pequeños que no se acumulan (0 a 845, Q-42): **reinicio de la suma no explicado** [?]. Explicaciones posibles, ninguna medida: la regla de v20.27 (D-11) desplegada ese día (P-32 sitúa a las 09:45 una versión anterior), correcciones manuales de las `F` históricas (P-11) o dos instancias con versiones distintas (P-02). La regla de la `F` sí puede impedir el INSERT (corrige la fase B). **30 anteriores a la web** (2025-05 a 2026-05): causa [?] |
| 5. Consecuencia | Los consumidores toman la última `F` (D-9, D-15): para esas claves el total no incluye el último cierre |
| 6. Nivel | Medio |
| 7. Solución | Desplegar v20.27 (D-11: la `F` de un improductivo solo suma su evento), que elimina el desbordamiento hacia delante; las `F` históricas afectadas quedan bajo D-8 (no se reescriben). Después, comprobar el INSERT `F` dentro del proyecto de cierres pendientes (PR-02, D-12) |
| 8. Beneficio | Totales completos y fallo visible |
| 9. Complejidad | Baja (diagnóstico); media (comprobación y reintento, D-12) |

### AM-21 · Cierre doble o apertura doble entre procesos — riesgo potencial · medio

| Campo | Contenido |
|---|---|
| 1. Problema | No hay idempotencia ni bloqueo en la BD: si dos procesos operan sobre el mismo marcaje, los dos pueden escribir |
| 2. Evidencia | Sin `UNIQUE` en `marcajeactivo` (Q-01); validación e INSERT, y existencia y DELETE, en conexiones separadas (R-06, `docs/ai/04-flujos-marcajes.md` §10). Dentro de **un** proceso las operaciones se serializan porque los servicios son síncronos y no hay `await` en medio (`api/marcajes_api.py:79`, `282`; `01` §2.2). La guarda `cierreEnCurso` solo vale para una pestaña (`static/js/app.js:774-788`) |
| 3. Involucrados | `marcajeactivo`, `resumenmarcajes`, `datossensados`; varias instancias del backend o un escritor externo (AM-16 [?], P-02); el hilo de paho del propio proceso |
| 4. Causa | La exclusión depende de que solo haya un proceso escritor |
| 5. Consecuencia | Cierre doble: dos filas de operario y, en FINAL, una segunda `F` que suma las dos (el total consumido sobrecuenta). Apertura doble: dos marcajes en la misma máquina. Hoy no hay duplicados abiertos (Q-17). Dentro de un proceso, el hilo de paho (`services/mqtt_service.py:129`, `loop_start`) inserta en `datossensados` (`:217`) mientras el cierre la lee y la borra (`services/cierres_service.py:204-225` → `975`): una lectura que llega entre la lectura y el DELETE se borra sin contarse. Efecto menor porque `cantpliegos` es acumulado; se da sobre todo en MT, que no publica paro (N-5) [C mecanismo / ? frecuencia] |
| 6. Nivel | Medio (probabilidad baja con un solo backend; depende de P-02) |
| 7. Solución | Un solo proceso escritor (PR-04; PR-01 si el escritor externo resulta ser PyQt con interfaz); `UNIQUE` en `marcajeactivo` como mejora futura |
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
| AM-02 · comprobado | Aperturas, relevos y cierres son `async def` que llaman a BD, Optimus y MQTT síncronos (`api/marcajes_api.py:79`, `105`, `163`, `282`) | Bloquean el *event loop*: mientras dura una operación no se atiende otra petición ni los WebSockets del proceso [I]. Efecto lateral útil: serializa las escrituras del *event loop* (AM-21), no las del hilo de paho, que inserta mientras el cierre lee y borra `datossensados` (`services/mqtt_service.py:129`, `217`; N-5) | No cambiar a `def` ni añadir workers sin antes asegurar la exclusión (PR-09). Beneficio: evitar abrir carreras. Complejidad baja (documental) |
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
| Integridad de datos | AM-09, AM-18, AM-04, AM-19, AM-03, AM-06, AM-14 | R-03, R-08, R-18, R-32, R-35, R-36, R-38. R-02, R-12 (mitigados en v20.26/v20.27) y R-13 (v20.27) siguen activos en producción si ejecuta v20.25 (P-32) |
| Concurrencia | AM-21, AM-02 | R-06 (sin `UNIQUE`, Q-01; solo entre procesos), R-07, R-20, R-29 |
| Transacciones y consistencia | AM-18 | R-01, R-33 |
| Rendimiento | AM-17, AM-09, AM-20, AM-15, AM-02 | R-23, R-24 |
| Arquitectura y mantenibilidad | AM-16 | R-05, R-11, R-14, R-15, R-21, R-25, R-26 |
| Confiabilidad operativa | AM-10 | R-04, R-09, R-22, R-30 |

Ninguna categoría queda sin hallazgos. No hay hallazgos **críticos** ni **altos** (AM-16 bajó a medio tras la revisión C, N-1): ninguno demuestra pérdida o corrupción generalizada. Q-35 no encontró escrituras PyQt en las tablas del marcaje.

## 5. Para la re-revisión (fase C2, correcciones N-1…N-8)

| Prioridad | Hallazgo | Qué verificar |
|---|---|---|
| 1 | AM-16 (medio, potencial) | Que ninguna frase atribuye a PyQt escrituras en `datossensados` o `mensajes_mqtt` (Q-32, Q-35); Q-38; N-6 |
| 2 | AM-18 (medio) | Causa del desbordamiento: [C] por Q-42 (fase B3); reinicio de diciembre [?] |
| 3 | AM-09 (medio) | Reparto de Q-32, purga de `numOp = 100` separada, magnitud de Q-34 en [I]; fechas del residuo con Q-41 (fase B3) |
| 4 | AM-17 (medio) | Ids frente a filas (Q-18b, Q-40) y las dos lecturas de la diferencia |
| 5 | `07` | Título de §1 y orden de §6 (N-7) |

## 6. Deuda de documentación (DS-02…DS-04, no corregidas, C-9)

| ID | Dónde | Qué |
|---|---|---|
| DS-02 | `docs/ai/02`, `04`, `06`, `09` | Números de línea de `services/cierres_service.py` desfasados (misma lógica) |
| DS-03 | `docs/ai/01`, `04`, `CLAUDE.md` | Números de línea de `static/js/app.js` desfasados (criterio `12345` hoy en `344`, `609`, `803`) |
| DS-04 | `docs/ai/05-cantidadreal.md` | Desfase de líneas que el propio documento declara; la fórmula coincide con `services/cierres_service.py:382-410`, `605-614`, `60-86` |
