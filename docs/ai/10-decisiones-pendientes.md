# 10 — Decisiones pendientes, recomendaciones y discrepancias

> Nada de este documento es una regla de negocio aprobada, salvo lo registrado en §4 (decisiones aprobadas). Cuando un humano responda una pregunta, anota aquí la **respuesta, la fecha y quién la dio**, y actualiza los documentos afectados. Cambia [?]/[I] por [C] solo con evidencia.

## 1. Preguntas abiertas (P-xx)

| ID | Pregunta | Por qué importa | Cómo verificarlo (solo lectura) | Estado |
|---|---|---|---|---|
| P-01 | **Firmware ESP**: ¿se reinicia `cantpliegos` al recibir un inicio en `{mac}-OP`? ¿También si es la misma OP y actividad (relevo MT)? ¿Qué significan `100`, `0,1`, `0,0` y las fechas del payload? | Determina si los relevos MT y los MD calculan bien (N3, N4) y si es seguro cambiar los payloads | Especificación o código del firmware; prueba controlada en una máquina de pruebas | Abierta |
| P-02 | **Despliegue**: ¿cuántas instancias del backend están activas a la vez y dónde? ¿Alguna PC sigue con PyQt? ¿Qué origina las filas duplicadas en `datossensados`? | Varios procesos que escriben a la vez explicarían los duplicados y el estado desincronizado | Inventario de PCs; procesos activos; conexiones al broker (lista de clientes) | **Respondida en parte (2026-12-03, usuario)**: no hay otro escritor automático de `resumenmarcajes`. Las filas modificadas o con `tiempofinal < tiempoinicio` son correcciones manuales del usuario (P-11). Siguen abiertos el número de instancias y el origen de los duplicados de `datossensados`. **Evidencia SQL, auditoría (2026-12-14, corregida el 2026-12-15, N-1)**: hay un escritor externo activo de `detecciontiempoimproductivo` [C] (Q-07, Q-38); que sea PyQt es [I] y su equipo y versión, [?] (R-41). **No** explica los duplicados de `datossensados`: las versiones PyQt conocidas dejan `idmensaje` nulo y no hay ninguna fila así (Q-32), ni filas con formato PyQt (Q-35). Siguen abiertos el número de instancias, el equipo del escritor externo y el origen de los duplicados. **Addendum (2026-12-15, `auditoria/2026-12-15-servicio-paralelo.md`)**: el segundo escritor es el servicio de Windows `SmartFactoryMQTT` (copia de `C:\smf`), que inserta en `datossensados` y `mensajes_mqtt` en paralelo a la web: explica los duplicados [I fuerte; Q-43, 1,17 filas por mensaje]. **Dato de Pablo (2026-12-18)**: el backend web de producción corre en **un solo servidor**, no en cada PC (`08-configuracion-despliegue.md` §5). **Queda abierto**: si alguna PC sigue con PyQt, si en ese servidor hay más de un proceso del backend y la confirmación de la causa de los duplicados (P-39, P-40) |
| P-03 | **Esquema**: DDL real (`SHOW CREATE TABLE`) de `marcajeactivo`, `mensajes_mqtt`, `datossensados`, `resumenmarcajes`, `macdirectorio`, `superusuarios`. ¿Hay claves UNIQUE? | Define si las carreras R-06 pueden duplicar y si `INSERT IGNORE` en `mensajes_mqtt` deduplica | Consulta de solo lectura **autorizada** por un responsable | Abierta. **Parcial (2026-11-24)**: `marcajeactivo` sin UNIQUE de negocio (solo PK `idRelacion`); `resumenmarcajes.wo_number`/`tk_id` son `int NULL` (`14-resolucion-ot.md` §2.4). **Evidencia SQL, auditoría (2026-12-14)**: DDL de las seis tablas obtenido: ninguna tiene `UNIQUE` de negocio ni FK; `mensajes_mqtt` tiene PK `idmensaje` (`INSERT IGNORE` deduplica allí, por segundo); `datossensados.idmensaje` sin `UNIQUE` (`auditoria/2026-12-14-marcajes/03` §1). **Respondida** |
| P-04 | **Regla correcta de `cantidadreal`**: ¿la resta de MT debe acotarse a la misma sesión, recurso o MAC? ¿El agregado `F` debe excluir los `F` previos? ¿Se permiten negativos? | Corrige R-02 y R-13 | Decisión de negocio, con datos históricos de comparación | **Respondida (2026-12-03, Pablo)**: `15` D-4…D-7, D-10 y D-11 (§4); no se trunca a 0 (R-S4). ADR: `15-adr-cantidadreal.md` |
| P-05 | ¿**Quién consume** `resumenmarcajes` (filas `F`, columna `enviado`)? ¿Se exporta a Optimus? | Impacto de cualquier cambio en el cierre | Revisar procesos y ETL del ERP | **Respondida en parte.** **Evidencia SQL, auditoría (2026-12-14)**: `enviado`, `usuarioFinalizacion` y `produccionUnidad` nunca tienen valor; no hay vistas, triggers, rutinas ni eventos en `smartfactory`. Ningún proceso marca exportaciones en la tabla; quién la lee sigue abierto. **Addendum (2026-12-15)**: un consumidor identificado, el dashboard Node del servicio paralelo (`smf/dashboard/server.js`). Solo lee: suma las filas de operario y **excluye las `F`** (`username NOT IN ('SMARTFACTORY', …)`), y toma el total del día de `historico_mensajes_mqtt` [C código]. No toma «la última `F`» (`15` D-9, D-15). Puede haber otros consumidores [?] |
| P-06 | ¿Cómo deben cerrarse los **improductivos**? ¿Solo FINAL? ¿Deben generar `F` y restar MT? | R-12, N2, N8 | Decisión de negocio | **Respondida (2026-12-03, Pablo)**: `15` D-7, D-11 y D-14; implementada en v20.26 y v20.27 |
| P-07 | ¿Es intencional que el improductivo **ocupe la máquina** y **active el ESP**? | Otros operarios quedan bloqueados en esa máquina | Decisión de negocio | Abierta |
| P-08 | ¿Es intencional poder elegir **cualquier recurso** y no solo los de la OT? | R-10 (regresión respecto a PyQt) | Preguntar a planta y a quien desarrolló la v2 | Abierta |
| P-09 | El cambio `OR recursoalternativo` (`services/marcajes_service.py:32`): ¿está desplegado? ¿Qué significa "recurso alternativo"? ¿Existe la columna `macdirectorio.recursoalternativo` en cada BD? ¿Puede un valor coincidir con `recurso` de una fila y `recursoalternativo` de otra (`LIMIT 1` sin `ORDER BY`)? | Sin la columna, toda apertura se bloquea ("No existe sensor/MAC"); con duplicados, la MAC no es determinista | Autor del cambio; `SHOW COLUMNS FROM smartfactory.macdirectorio` | Abierta. "¿Debe commitearse?" **resuelto** (2026-11-15): sí, en un commit propio. **No modificar**. **Evidencia SQL, auditoría (2026-12-14)**: la columna `macdirectorio.recursoalternativo` existe en la BD de producción y ningún valor coincide con el `recurso` de otra fila (0 colisiones). Siguen abiertos el despliegue y el significado |
| P-10 | ¿El umbral **48** del conglomerado es un límite físico? | 5.167 alertas: ¿ruido o problema real? | Planta e ingeniería del sensor | Abierta |
| P-11 | ¿Hay un **procedimiento manual** para corregir cierres incompletos o negativos? ¿Hay registro de incidencias? | Recuperación ante R-01 | Responsables de operación | **Respondida (2026-12-03, usuario)**: *"Yo corrijo la tabla `resumenmarcajes` a mano cuando es necesario."* No hay registro de las correcciones (quién, cuándo, valor anterior) [I: no consta]. Efecto en ΣMT: R-35. El criterio, en P-22 |
| P-12 | ¿El repositorio de GitHub es **privado**? ¿Se rotarán las credenciales? | R-14 | Propietario del repo | Abierta |
| P-13 | **BD de desarrollo**: ¿dónde vivirá la instancia MySQL aislada (local, Docker, servidor de pruebas)? ¿Quién autoriza obtener el DDL (P-03) y ejecutar la implementación M-15? | Hace falta para probar SQL real y escrituras sin tocar producción | Decisión de infraestructura | Abierta |
| P-14 | **Observaciones E1–E6 de la Fase 4** (validación independiente). El usuario las aportó el 2026-11-13 | Completan la documentación de errores de BD, MQTT, identificación y UI | Contraste estático con el código (§3.3) | **Cerrada (2026-11-13)**: las 6 verificadas contra el código y documentadas (§3.3) |
| P-15 | **Pliegos incorrectos (v20.24)**: (a) confirmar con `SHOW COLUMNS` que `resumenmarcajes.pliegosIncorrectos` existe en **cada** BD a la que apunte un backend; (b) ¿quién consume el dato (P-05)? | Un backend contra una BD sin la columna rechaza todos los cierres (409, sin pérdida) | (a) `SHOW COLUMNS FROM smartfactory.resumenmarcajes`; (b) responsables de reportes y ERP | Abierta. **Evidencia SQL, auditoría (2026-12-14)**: (a) la columna existe en la BD de producción (`SHOW CREATE TABLE`); (b) sigue abierta (P-05) |
| P-16 | **Semántica de la fila `F`** (resumen `SMARTFACTORY` de un FINAL): hoy cada columna usa un alcance distinto (§3.4). ¿Cuál es el alcance correcto de cada una? En particular, ¿`pliegosIncorrectos` debe sumar solo el ciclo actual (desde la última `F`) o todo el histórico de numOp+actividad, como hace ahora? | La fila `F` mezcla un agregado acumulativo (`cantidadreal`, R-13), el último operario (`totalUsuario`) y la suma histórica de operarios (`pliegosIncorrectos`). Un reporte que los combine compara magnitudes incoherentes | Decisión de negocio, junto con P-04 y P-05 | **Respondida en parte** (2026-12-03, `15-adr-cantidadreal.md` D-5, D-6, D-11, D-15; v20.27.0): `cantidadreal`, tiempos, `duracion` y `pliegosIncorrectos` de la `F` usan el mismo alcance (filas de operario de OP + actividad + recurso, sin `F`; en improductivos, solo el evento). `totalUsuario` sigue siendo el del último operario: no se ha decidido otra cosa (§3.4) |
| P-17 | **Tablas de OT en Optimus**: `ordenes_service` lee `wo200` y `cierres_service` lee `wo`. ¿Son la misma tabla o vista? ¿Existen en la que se use `wo_status`, `wo_seq` y `wo_title2`, y en `job200` `j_status`, `j_state`, `j_locked`, y en `act` `act_discont`? | La resolución de OT (`14-resolucion-ot.md`) depende de esas columnas | `SHOW COLUMNS` de solo lectura **autorizado** | **Cerrada (2026-11-24)**: `SHOW COLUMNS` aportado por el usuario; resultado en `14-resolucion-ot.md` §1.1. **Evidencia SQL, auditoría (2026-12-14)**: `wo` es una tabla y `wo200` una **vista** de Optimus; su definición no se consultó |
| P-18 | **Migración de `marcajeactivo`** (`14-resolucion-ot.md` §2.4): ¿quién la aplica y en qué BD? Debe estar en **cada** BD a la que apunte un backend antes de desplegar | Sin las columnas, toda apertura fallaría | `SHOW COLUMNS FROM smartfactory.marcajeactivo` tras aplicarla | **Cerrada (2026-11-24, usuario)**: solo en `smartfactory`. Script `migraciones/2026-11-24_marcajeactivo_resolucion_ot.sql` **ejecutado** por el usuario el 2026-11-24 (verificación: 4 columnas, todas `NULL`) |
| P-19 | **`wo_number`/`tk_id` en `resumenmarcajes`**: con `SIN_TAREA`, ¿`0`/`0` como hoy o `NULL`? Hoy, si la actividad no está, se guarda una OT cualquiera del centro de costo con `tk_id = 0`; ¿algún consumidor (P-05) depende de eso? Marcajes abiertos antes del despliegue: se propone el respaldo `_obtener_wo_tk` | Reportes y exportación a Optimus | Responsables de reportes y ERP | **Cerrada (2026-11-24, usuario)**: `SIN_TAREA` → `0`/`0` en `resumenmarcajes`. Marcajes abiertos antes del despliegue: respaldo `_obtener_wo_tk` |
| P-20 | **Rango de OP 10 000–1 000 000**: ¿se elimina al pasar a la elegibilidad por `job200`? | La especificación de PRODIGOS no lo aplica | Usuario | **Resuelta (2026-11-24, usuario): se elimina.** La OP solo debe ser numérica, existir en `job200` y ser elegible (`services/resolucion_ot_service.py::leer_op`) |
| P-21 | **Pliegos contados durante un improductivo** (fase 3). El usuario: *"La máquina sí puede seguir contando pliegos durante un improductivo, pero es un comportamiento no esperado; idealmente no deberían pasar pliegos."* ¿Qué debe hacer el sistema con esos pliegos? Por ejemplo: guardar siempre 0 en el improductivo, guardarlos sin restarlos a nadie, atribuirlos a la OP anterior o avisar. ¿Debe el ESP dejar de contar? | Decide R-S2 y qué hacer con las filas 4772, 6466 y 8103 (100 % de los negativos improductivos) | Decisión de negocio | **Respondida (2026-12-03, Pablo) → `15` D-7**: mismas reglas que los productivos con la clave `12345` + motivo + recurso; el improductivo guarda lo que contó la máquina durante él, **sin aviso**. `15-adr-cantidadreal.md` §2 |
| P-22 | **Criterio de las correcciones manuales**: los improductivos se corrigen a 0 (164 casos). En productivos, 10 de 20 se aproximan a "última lectura − MT del ciclo", 3 son el mismo valor sin el signo y 7 siguen otro criterio. ¿Qué regla se aplica? ¿Se corrige también la fila `F`? | Define la referencia para verificar la solución (R-S7) y R-S3 | Usuario | **Respondida (2026-12-03, Pablo) → `15` D-8**: **sin un criterio fijo**. La referencia de verificación es la **regla nueva**, no las correcciones manuales. Trazabilidad de las correcciones: P-30 |
| P-23 | ¿Las filas MT **8103** (`12345·MANTO`, 124 915, `fin < inicio`), **2136** y **2866** (productivas, `fin < inicio`) se crearon o editaron a mano? ¿Deben seguir restando? | 8103 explica 18 negativos (Σ −2 245 644) | Usuario | **Respondida (2026-12-03, Pablo) → `15` D-8**: las tres se **editaron a mano**. No se reescriben; con la regla nueva solo influyen en su propio ciclo (`15` §7.1, §8.2) |
| P-24 | **Definición de ciclo**: ¿un MD cierra el ciclo (el contador vuelve a 0 al reabrir)? ¿Y un FINAL? ¿Puede retomarse una OP+actividad meses después (n=172: MT de enero restado en noviembre)? | Base de R-S1. Hoy no existe la noción de sesión (`05` §7) | Usuario, con P-01 | **Respondida (2026-12-03, Pablo)**: (a) `15` **D-4**: un cierre resta solo los MT de la misma OP + actividad + recurso registrados después del último MD o FINAL de esa clave. (b) `15` **D-5**: una actividad con FINAL que se reabre (aunque sea meses después) es la misma actividad y su total sigue sumándose; la interpretación para la `F` está pendiente de confirmar (P-28). (c) `15` **D-6**: la máquina forma parte de la clave. Ciclo abandonado: `15` D-10 (P-27) |
| P-25 | ¿Las **61 filas negativas** de hoy (23 del log, 38 anteriores) se corrigen a mano o se conservan para comparar con la solución? | Compatibilidad histórica (R-S6) y verificación (R-S7) | Usuario | **Respondida (2026-12-03, Pablo) → `15` D-8**: **no se corrigen** hasta verificar la solución |
| P-26 | ¿Se exportaron al ERP filas `F` con negativos incluidos o sin recalcular tras una corrección (F 7329, 8115, 10115)? | R-36; impacto de cualquier cambio en `F` (P-05, P-16) | Revisar el consumidor de `F` | **Respondida (2026-12-03, Pablo) → `15` D-9**: *"Solo toma la última."* Los consumidores toman la **última** `F`; no suman varias. Compatible con `15` D-5. Queda P-31 |
| P-27 | **Ciclo abandonado**: un MT sin relevo ni MD/FINAL posterior de su clave sigue restándose con `15` D-4 (n=172: MT de enero restado en noviembre; quizá n=20, 37 y 143). ¿Debe cortar el ciclo una fila de **otra** OP o actividad en la **misma máquina**? | Único caso que la regla del ADR no corregía (`15` §7.1) | Consulta **h** de `.trabajo-ia/cantidades-negativas/consultas_fase4.sql` (solo SELECT) y decisión de Pablo | **Respondida (2026-12-03, Pablo) → `15` D-10**: *"Una máquina no podrá tener dos actividades distintas abiertas a la vez."* Una fila de operario de otra clave en el mismo recurso también es frontera. Simulación: n=37, 143 y 172 pasan a ≥ 0 |
| P-28 | Confirmar la **interpretación de `15` D-5**: `F` = Σ de las filas de operario de la clave (con máquina), sin `F` anteriores, de todos los ciclos. Incluye `pliegosIncorrectos`, `duracion` y tiempos por clave con máquina. En un improductivo, la `F` suma **todo el histórico** de ese motivo en esa máquina | Iteración 2 del ADR (`15` §6.1, §10) | Pablo, al revisar el ADR | **Respondida (2026-12-03, Pablo) → `15` D-11**: *"Para los improductivos no se debería sumar ningún trabajo anterior; solo debe tomarse en cuenta la cantidad sensada durante esa actividad."* La `F` improductiva = filas del evento actual. Productivos: `15` D-5 sin cambios |
| P-29 | **E1**: si falla MySQL al leer la ΣMT, ¿se rechaza el cierre sin efectos (como `ERROR_BD_OT`) en lugar de tomar 0 sin aviso? | R-S8, R-03 | Pablo | **Respondida (2026-12-03, Pablo) → `15` D-12**: **no** rechazar. El operario cierra, el marcaje queda en una tabla de **cierres pendientes**, el sistema reintenta y se sigue el paro MQTT normal. **Proyecto aparte** (§5); mientras tanto, E1 como hoy (R-03) |
| P-30 | **Correcciones manuales dentro del ciclo en curso**: al corregir un MT de un ciclo abierto, cambia el cierre siguiente. ¿Se acepta? ¿Se registra quién y cuándo corrige (R-35)? | R-S3 | Pablo | **Respondida (2026-12-03, Pablo) → `15` D-13**: *"De acuerdo."* Se acepta; sin registro de correcciones por ahora (R-35 sigue como riesgo conocido) |
| P-31 | Los consumidores toman **la última `F`** (`15` D-9): ¿la última por **OP + actividad** o por **OP + actividad + máquina**? | Con `15` D-6 hay una `F` por máquina. Si se toma la última por OP + actividad con dos máquinas, se pierde la otra (`15` §8.4) | Pablo / responsables del consumidor de la `F` (P-05) | **Respondida** (2026-12-03) → `15` **D-15**: la última `F` **por OP + actividad + máquina**; no hay que adaptar ningún consumidor |
| P-32 | **Versión en producción**: la fila 10542 (MD sobre la OP 12345, 2026-12-09 09:45) no es posible con v20.27, que rechaza en el servidor un MD sobre un improductivo (`15` D-14). ¿Qué versión ejecuta producción? | Si es ≤ v20.26, desplegar v20.28 (`16`) lleva también los cambios de v20.26 y v20.27 (`15`); el plan de despliegue y su verificación cambian | `main.py` / pantalla de la PC de planta; consulta 0_9 de `.trabajo-ia/tipo-actividad/consultas_fase0.sql` | **Resuelta (2026-12-15, Pablo)**: v20.27 en planta desde el jueves 2026-12-10 hacia las 17:00 (hora aproximada). **Discrepancia**: Q-42 (auditoría) ya muestra `F` improductivas que no se acumulan, como manda la regla `15` D-11 de v20.27, con `tiempofinal` del 2026-12-09 a las 19:00. Eso puede no contradecir a Pablo: `tiempofinal` es la última lectura del sensor (reloj del ESP), no la hora del INSERT, así que el cierre pudo hacerse después [I]. La hora real de cada INSERT no se guarda [?] |
| P-33 | **Baja de un motivo con marcajes abiertos** (`16` §9): `activo = 0` deja de ofrecer el motivo y deja de clasificarlo como improductivo. ¿Se acepta que un marcaje abierto con ese motivo se guarde con `tipoActividad = 1`, o TI no da de baja un motivo con marcajes abiertos? | R-40; coherencia de `tipoActividad` | Decisión de Pablo | **Decidida (2026-12-10, Pablo)**: procedimiento de TI. Antes de dar de baja un motivo, TI comprueba que no haya marcajes abiertos con él; la consulta está en el bloque MANTENIMIENTO de `migraciones/2026-12-09_catalogo_tipo_actividad.sql`. Sin código |
| P-34 | **¿Qué debe medir `resumenmarcajes.duracion`?** Hoy es la ventana entre la primera y la última lectura del ESP de la clave + MAC (0 sin lecturas); la hora de apertura no se guarda en ninguna tabla (auditoría 2026-12-14, AM-04) | Define si AM-04 es un defecto y si hace falta guardar la hora de apertura (PR-05); afecta a indicadores históricos | Decisión de Pablo; Q-34 da la magnitud de las duraciones anómalas | Abierta (2026-12-14) |
| P-36 | **BANDERAS de atraso** (addendum 2026-12-15): el servicio `SmartFactoryMQTT` publica `{mac}-BANDERAS` según la programación de EntregasDiarias. ¿Se usan en planta? ¿Quién mantiene esa programación? | Si se usan, retirar el servicio sin sustituto las elimina (PR-01) | Planta, supervisores | Abierta (2026-12-15) |
| P-37 | **`detecciontiempoimproductivo`** (addendum 2026-12-15): ¿quién usa esta tabla y para qué? | Sin uso, se puede dejar de escribir y liberar 1,3 GB (R-41) | Responsables de informes | Abierta (2026-12-15) |
| P-38 | **Latido `conexion` y `-CONFIG`** (addendum 2026-12-15): ¿dependen los ESP del `conexion` = `1` que publica el servicio cada ~5 s y del `-CONFIG` al anunciarse? La web no publica ninguno | Retirar el servicio podría dejar a los ESP sin configuración ni latido; requiere aprobación (MQTT) | Firmware del ESP (P-01) | Abierta (2026-12-15) |
| P-39 | **Escritura duplicada** (addendum 2026-12-15): ¿debe el servicio dejar de insertar en `datossensados` y `mensajes_mqtt`, ahora que la web lo hace? Es condición para que no vuelva el residuo `numOp = 100` (PR-03) | Duplicados (R-08), residuo (R-42) e ids consumidos (R-43) | Pablo; requiere aprobación (MQTT) | Abierta (2026-12-15) |
| P-40 | **Duplicación parcial** (addendum 2026-12-15): Q-43 da 1,17 filas por mensaje, no 2. ¿Está activa la escritura MQTT en la BD (`ENABLE_REAL_MQTT_DB_WRITES`) en la web de producción? ¿Cuántas veces reinicia el watchdog el servicio? | Explicar los duplicados y la carga real de los dos escritores | Configuración de producción; `logs_watchdog/` del servicio | Abierta (2026-12-15) |
| P-35 | **Retención de `mensajes_mqtt`** (42 M filas, +6-7 M ids y ~3,8 M filas al mes, 15,5 GB de índices): ¿quién lee la tabla y con qué índices? ¿Qué proceso escribe `historico_mensajes_mqtt` y puede sustituir al detalle antiguo? (auditoría 2026-12-14, AM-17) | Sin respuesta no se puede purgar ni quitar índices sin romper informes externos (R-43) | Responsables de informes; `sys.schema_unused_indexes` (solo lectura) | Abierta (2026-12-14) |

## 2. Recomendaciones técnicas (NO aprobadas; requieren autorización explícita)

Están ordenadas por relación entre beneficio y riesgo. **Ninguna debe implementarse sin aprobación.** Las que cambian resultados de negocio dependen además de la P-xx indicada.

| # | Recomendación | Mitiga | Depende de | Cambia resultados de negocio |
|---|---|---|---|---|
| M-01 | Pruebas de caracterización con mocks de `db.conexion` y `mqtt_monitor`. **Implementado (núcleo) el 2026-11-13**: ampliar con cada cambio | R-26 | — | No |
| M-02 | Registrar en log cada cierre real (inicio, cada sentencia, resultado) | R-21, R-01 (diagnóstico) | — | No |
| M-03 | **Implementado en parte (2026-11-14, aprobado en la Fase 6)**: el fallo del INSERT de operario aborta el cierre. Pendiente: Comprobar los resultados de INSERT/DELETE y abortar o avisar; usar una sola conexión con transacción en el cierre | R-01 | M-01 | No (solo errores) |
| M-04 | `publicar`: comprobar `is_connected()` y `rc`; valorar QoS 1 | R-04 | P-01 | No |
| M-05 | Distinguir error de "sin filas" en `dtbSmartFactory` (lanzar excepción o devolver un tipo explícito) | R-03 | M-01 | No |
| M-06 | Rotación de logs | R-24 | — | No |
| M-07 | Credenciales a variables de entorno y rotarlas | R-14 | P-12 | No |
| M-08 | Consultas parametrizadas | R-15 | M-01 | No |
| M-09 | UNIQUE en `datossensados.idmensaje` (migración) | R-08 | P-02, P-03 | Indirecto |
| M-10 | Acotar la resta de MT y corregir el agregado `F`. Requisitos de la fase 3 en `05-cantidadreal.md` §9.6 (R-S1…R-S8). **ADR aprobado (2026-12-03)**: `15-adr-cantidadreal.md`, opción A (solo SQL, frontera por `idrelacion`, `15` D-4…D-15), en 2 iteraciones. **Iteración 1 en v20.26.0** (ΣMT del ciclo de OP + actividad + recurso; revisada en la fase 4c-1 y validada en MySQL). **Iteración 2 en v20.27.0** (fila `F` por OP + actividad + recurso sin `F` anteriores; `F` de improductivo = su evento; improductivos solo con FINAL, `15` D-14; revisada en la fase 4c-2, menores corregidos en `0ccfe24`) | R-02, R-12, R-13, R-35, R-36 | Ninguno | **Sí** |
| M-11 | Filtrar recursos por OT | R-10 | **P-08** | **Sí** |
| M-12 | Autenticación y autorización en el servidor | R-05 | Diseño | Flujo de UI |
| M-13 | Persistir el relevo MT en el servidor | R-22 | P-01 | Flujo |
| M-14 | Retirar los endpoints heredados (`cerrar-real-bd`, simulaciones, `iniciar-improductivo-bd`) | R-11 | Confirmar que nadie los usa | No |
| M-15 | Aislamiento de BD por entorno (`db/entorno.py`, `db/consultas.py`, barreras B1-B5), según `13-entorno-desarrollo-bd.md` | R-25, R-03, R-15 | P-03, P-13 | No (producción idéntica por defecto) |

## 3. Discrepancias resueltas documentalmente

### 3.1 Entre las fases 1 y 2 de la auditoría

| Tema | Fase 1 dijo | Realidad [C] | Resolución |
|---|---|---|---|
| Orden INSERT ↔ MQTT en la apertura | "valida → publica MQTT → INSERT" | **INSERT y después publicar** (`persistencia_marcajes_service.py:305` y luego `273`) | Corregido. Tabla por ruta en `04-flujos-marcajes.md` §0 |
| Orden en el cierre | "publica paro antes de tocar BD" | Correcto para FINAL/MD; MT no publica; el cierre heredado no publica | Documentado por ruta |
| Varios backends | No se mencionaba | Fase 2: "[I fuerte] dos procesos" | **Descartado un backend por PC** (Pablo, 2026-12-18, P-02). Los duplicados son un hecho [C]; causa probable, el servicio `SmartFactoryMQTT` [I fuerte] (R-41) |
| Número de endpoints | Sin número | 27 HTTP + 2 WS (backend) + 5 HTTP (huella) | `03-endpoints-websockets.md` |

### 3.2 Entre comentarios o READMEs y el código (manda el código)

| # | Documento o comentario | Código real | Nivel |
|---|---|---|---|
| D1 | README_V14: añadir `UNIQUE uq_idmensaje` | No existe en el esquema (2026-10-12) | C |
| D2 | Docstring de `MqttMonitorService` (`mqtt_service.py:28-40`): "NO publica… NO modifica marcajes reales" | Publica inicio y paro | C |
| D3 | `publicar`: "Requiere que el servicio MQTT esté iniciado/conectado" | Solo comprueba "iniciado" | C |
| D4 | `procesar_persistencia_mqtt`: "Por defecto solo simula" | El valor por defecto es "1" → escribe | C |
| D5 | `marcajes_estado_service.py:6-7`: "Esta fase es de simulación" | Contiene los marcajes reales | C |
| D6 | `obtener_recursos_de_orden`: "Replica la lógica actual de PyQt" | PyQt filtra por OT; la web no | C |
| D7 | Mensaje de cierre: "Presione Conectar MQTT" | El botón solo es visible para ADMIN | C |
| D8 | README_V20: "el backend principal puede correr en el servidor central" | El CORS y los `.bat` piloto solo permiten un backend local. En producción corre en un servidor (Pablo, 2026-12-18); cómo se resuelven el host y el CORS, [?] | C (configuración y despliegue) / ? (mecanismo) |
| D9 | UI: "Solo el dueño del marcaje podrá cerrarlo con huella" | Solo en la UI | C |
| D10 | `construir_mensaje_mqtt_inicio`: fechas fijas "por ahora" | Siguen en producción | C |
| D11 | `seleccionar_produccion_unidad`: "revisar contra PyQt" | Constante `"UNIDAD"` | C |
| D12 | Nombre `mqtt_persistencia_simulada_service` / funciones `simular_*` | Forman parte del camino real | C |
| D13 | Ruta `/iniciar-improductivo-bd` | Abre un marcaje productivo | C |

### 3.3 Observaciones E1–E6 de la validación de la Fase 4 (P-14)

Contrastadas el 2026-11-13 con lectura estática del código; no se ejecutó nada contra BD ni MQTT. Ninguna cambia el comportamiento: **solo corrigen o precisan la documentación**.

| ID | Observación | Resultado | Evidencia | Documentado en |
|---|---|---|---|---|
| E1 | Errores de MySQL en el cálculo del cierre → `cantidadreal` o la suma de MT valen 0 sin aviso y el cierre continúa | **Confirmada [C]** | `cierres_service.py:157-164, 197, 361-362` | `05-cantidadreal.md` §1 y N5/N5b; `04` §4; `09` R-03 y matriz |
| E2 | Si falla el SELECT del agregado FINAL, se inserta igualmente una fila `F` con los datos del operario actual | **Confirmada [C]** | `cierres_service.py:879-888, 907-913` | `05` §1; `04` §4; `09` matriz |
| E3 | Si MySQL falla al iniciar, la lista de MAC queda vacía y MQTT sigue sin `-DATOS`; `_on_message` no tiene `try/except` propio | **Confirmada [C]**. Precisión añadida: el error también se borra del estado (124, 171). El efecto en paho se conserva como [I] | `mqtt_service.py:72-85, 87-100, 124, 200-254` | `06` §1 y §4; `09` R-09 y R-30 (nuevo) |
| E4 | `usuario.username` = `staf_name`; en `marcajeactivo`/`resumenmarcajes`, `username` = `staf_code` | **Confirmada [C]** | `usuarios_service.py:46-52`; `marcajes_service.py:386, 428` | `02` §3; `07` §2 |
| E5 | `None` solo ante `mysql.connector.Error`; otras excepciones se propagan | **Confirmada [C]**. Corrige la frase anterior "no lanza excepción" | `db/conexion.py:41-44` | `02` §1; `09` R-03 |
| E6 | El diálogo de éxito del improductivo puede mostrar `OP null` | **Confirmada [C, lectura estática]**; no reproducida en navegador | `app.js:1114, 1209, 1214, 1125-1148` | `04` §3; `09` R-31 (nuevo) |

### 3.4 Semántica de la fila `F` (v20.27) [C] — P-16 respondida en parte

Una fila `F` se inserta en cada cierre FINAL, después de la fila del operario (`cierres_service::ejecutar_cierre_marcaje_real`). Desde v20.27.0 (`15-adr-cantidadreal.md` §3, D-5, D-6, D-11, D-15) el agregado y `pliegosIncorrectos` filtran `numOp` + `actividad` + **`recurso`** y solo las **filas de operario** (`estado` NULL, `MD` o `MT`). Consulta: `_construir_query_agregado_final`, que usan el texto simulado y el cierre real. No filtra por MAC ni OT.

| Columna de la fila `F` | Valor (v20.27) | Incluye filas `F` anteriores | Si falla la consulta |
|---|---|---|---|
| `cantidadreal` | Productivo: `SUM(cantidadreal)` de las filas de operario de la clave, **de todos los ciclos** (`15` D-5: la última `F` es el total). Improductivo: solo las del **evento** actual (`15` D-11) | **No** | Valor del operario actual (E2, sin cambios) |
| `tiempoinicio` / `tiempofinal` | `MIN` / `MAX` del mismo conjunto de filas | No | Tiempos del operario actual |
| `duracion` | `SUM(duracion)` del mismo conjunto | No | Duración del operario actual |
| `totalUsuario` (pliegos buenos) | **Solo el valor del operario que cierra**, no una suma (sin cambios; no decidido) | No aplica | — |
| `pliegosIncorrectos` (v20.24) | `SUM(pliegosIncorrectos)` de las filas de operario de la clave **con `recurso`** (v20.27), de todos los ciclos | **No** | `NULL` |
| `cantidadcot`, `wo_number`, `tk_id` | Los del cierre actual | — | — |

Consecuencias que hay que conocer antes de usar la fila `F` en reportes:
- Los consumidores toman la **última `F` por OP + actividad + máquina** (`15` D-9, D-15). Con dos máquinas, hay una `F` por máquina.
- Las `F` de **improductivos** son un evento cada una y los reportes **las suman** (`15` D-14).
- `totalUsuario` y `pliegosIncorrectos` de la misma fila `F` **no son comparables**: el primero es de un operario y el segundo es una suma.
- Los `NULL` (filas históricas o clientes antiguos) no cuentan en la suma: una `F` con 0 o un número bajo puede reflejar falta de registro, no ausencia de rechazos.
- En un improductivo (OP 12345), las filas de operario guardan `NULL`, así que la `F` también queda en `NULL`.
- Las `F` **históricas** (hasta v20.26) no se reescriben (`15` D-8): pueden tener doble conteo (R-13).

Pruebas: `tests/test_pliegos_incorrectos.py::test_fila_f_suma_solo_filas_de_operario`, `tests/test_cierre_marcaje.py::test_agregado_final_excluye_filas_f_y_filtra_recurso` y las de la `F` en `tests/test_cantidadreal_ciclo.py`.

### 3.5 Revisión de `cantidadreal` contra el código (2026-12-02, fase 1 de "cantidades negativas") — manda el código

Base `c177758` (v20.25.1). Solo lectura estática; sin BD, MQTT ni `logs/`. Detalle en `05-cantidadreal.md`.

| # | Documento | Decía | Código real [C] | Resolución |
|---|---|---|---|---|
| DC1 | `05` §1 | Fórmula en `cierres_service.py:499-508`; suma MT 310-321; diagnóstico 324-410; agregado 815-861; rama `else` 830-834 | 544-549 (cálculo 540-549); 351-362; 365-451; 869-915; 884-888 | Corregido en `05` |
| DC2 | `09` R-02 | Evidencia `499-508` | `540-549` | Corregido |
| DC3 | `02` §2 | DELETE de `datossensados` en la línea 864 | 918 | Corregido |
| DC4 | `05` §1 | "Si `cantidadreal < 0`, se escribe en `logs/cantidadreal_negativos.log`… el cierre continúa" (implica que la entrada corresponde a un cierre guardado) | El diagnóstico se escribe en `simular_cierre_marcaje` (567-605), **antes** de flags, existencia, publicación e INSERT; también desde `POST /simular-cierre`. Una entrada no prueba una fila guardada | `05` §1.3 y §5; nota en `04` §0 |
| DC5 | `05` §1 | La fila `F` no se trataba como fuente de negativos | El agregado `F` no se comprueba ni se registra si es < 0 | `05` N16 |
| DC6 | — (omisión) | `05` no mencionaba que el relevo MT y el retorno tras improductivo **vuelven a resolver la MAC** | `persistencia_marcajes_service.py:725-733`; `app.js:668-669` | `05` §1.2 y N14 |
| DC7 | — (omisión) | Helpers `_obtener_cantreal`, `_obtener_tiempo_min/max`, `_obtener_duracion_minutos` | Código muerto (219-272), sin llamadores | `05` §0 |
| DC8 | Comentario `cierres_service.py:815-816` "evita cerrar… mientras el ESP sigue enviando datos" | En MT no se publica paro y el DELETE (918) borra `datossensados` con el ESP enviando | Documentado en `05` §1.3; sin cambio de código |

Sin discrepancias en los "hechos que no se deben olvidar" de `CLAUDE.md`: siguen siendo ciertos (`CLAUDE.md` no se modifica).

### 3.6 Fase 3 de "cantidades negativas" (2026-12-03): documentación desmentida por los datos

Fuentes: log local (234 entradas) y resultados SQL de solo lectura (`a`, `b`, `d`, `e`, `f`). Detalle en `05-cantidadreal.md` §9.

| # | Documento | Decía | Datos | Resolución |
|---|---|---|---|---|
| DC9 | `05` N1, `09` R-02 | "Único evento del log (2026-10-12)" | 234 entradas, 2026-09-09 → 2026-12-02 | Corregido |
| DC10 | `05` §2.3 | "Desde v20.19 no se ha registrado ningún negativo productivo" | 49 productivos (Σ −5 624 588) | Corregido; la conclusión sobre el relevo se mantiene como [I] con otra base (§9.2) |
| DC11 | `05` §5 | El log solo registra la fila que se calcula (implícito) | 18 MT negativos guardados que se restan después sin nueva alerta; 9 corregidos más tarde | Añadido a §5 |
| DC12 | `05` cabecera | "Solo este código escribe `cantidadreal`" | Además hay correcciones manuales (P-11) | Matizado: solo este código escribe **de forma automática** |
| DC13 | `05` N4 | Posible reinicio del firmware en el relevo | 0 casos confirmados; 11 de 12 N3/N4 son N3 | Corregido en N3/N4 |

Sin efecto en los "hechos que no se deben olvidar" de `CLAUDE.md`: siguen siendo ciertos.

## 4. Decisiones aprobadas

| Fecha | Quién | Decisión | Implementación |
|---|---|---|---|
| 2026-11-14 | Usuario (Fase 6) | Registrar **pliegos incorrectos** al cerrar, como dato independiente de los pliegos buenos (`totalUsuario`) y de `cantidadreal`. No se restan | v20.24: `pliegosIncorrectos` en `resumenmarcajes` |
| 2026-11-14 | Usuario | Columna `pliegosIncorrectos INT DEFAULT NULL` creada por el usuario en `smartfactory.resumenmarcajes`. `NULL` = no registrado | Declarado; no verificado por el asistente (P-15 a) |
| 2026-11-14 | Usuario | Se pide y guarda en **FINAL, MD y MT** (incluida la pausa improductiva, que es un MD). En tiempos improductivos (OP 12345) no se pide y se guarda `NULL` para no cambiar su comportamiento (criterio técnico) | `docs/ai/04-flujos-marcajes.md` §4 |
| 2026-11-14 | Usuario | Fila `F` = **suma de las filas de operario** (excluye `F` anteriores). El alcance por ciclo queda pendiente (P-16, §3.4) | `_construir_query_suma_pliegos_incorrectos` |
| 2026-11-14 | Usuario | Si falla el INSERT del resumen del operario → **abortar** sin DELETE (mitigación parcial de R-01, M-03) | `ejecutar_cierre_marcaje_real`; prueba `test_insert_resumen_fallido_aborta_sin_delete` |
| 2026-11-15 | Usuario | Versionar el `OR recursoalternativo` en un commit propio, previo a v20.24, con su prueba. Sus preguntas de semántica y columna siguen abiertas (P-09) | `test_mac_por_recurso_incluye_recurso_alternativo` |
| 2026-11-15 | Usuario | Versión **20.24.0** (`main.py`, `templates/index.html`) y `readme/README_V20_24.md`. Despliegue productivo **no autorizado** | — |
| 2026-11-24 | Usuario | Adaptar la resolución de OT y tarea de PRODIGOS V2: OT y tarea se fijan al abrir en columnas nuevas de `marcajeactivo`; se mantiene el centro de costo como recurso; sin caché de contingencia; se conserva el botón de actividades no cotizadas | Diseño en `14-resolucion-ot.md`; no implementado |
| 2026-11-24 | Usuario | Migración de `marcajeactivo` solo en `smartfactory` (P-18); `SIN_TAREA` → `0`/`0` en `resumenmarcajes` (P-19); columnas nuevas `INT` para OT y tarea | Script en `migraciones/`; ejecutado el 2026-11-24 |
| 2026-11-24 | Usuario | Versión **20.25.0** (`main.py`, `templates/index.html`) y `readme/README_V20_25.md`: resolución de OT y tarea (`14-resolucion-ot.md`, iteraciones 1-6). Relevo `SIN_TAREA` acepta 0/0 como vacío. Despliegue de backend y frontend **juntos**; prueba en planta pendiente | `tests/test_resolucion_ot*.py`, `tests/test_ot_fijada.py`, `tests/js/resolucion_ot.test.js` |
| 2026-11-24 | Usuario | Elección de OT con **select**, mostrando solo la descripción (`wo_title2`); el número de OT solo si no hay título o si el título se repite. Sustituye a los radios, que se salían del diálogo. Versión **20.25.1** (`main.py`) y `readme/README_V20_25_1.md`; sin cambios de backend ni BD | `tests/js/resolucion_ot.test.js` |
| 2026-12-03 | Pablo | Reglas de `cantidadreal` `15` **D-4…D-8** (respuestas a P-21…P-25): resta de MT acotada a la clave OP + actividad + recurso y al ciclo posterior al último MD/FINAL (D-4); la reapertura tras un FINAL es la misma actividad (D-5, interpretación de la `F` en P-28); la máquina forma parte de la clave (D-6); los improductivos siguen las mismas reglas, sin aviso (D-7); correcciones manuales sin criterio fijo y las 61 negativas no se corrigen hasta verificar (D-8). Se mantiene no truncar (R-S4) | ADR `15-adr-cantidadreal.md` (**no implementado**) |
| 2026-12-03 | Pablo | Reglas `15` **D-9…D-13** (respuestas a P-26…P-30): los consumidores toman la última `F` (D-9; queda P-31); una fila de otra clave en el mismo recurso corta el ciclo (D-10); la `F` de un improductivo = solo su evento (D-11); E1 → proyecto de cierres pendientes, no rechazar el cierre (D-12, §5); se aceptan las correcciones dentro del ciclo en curso (D-13). **ADR aprobado salvo P-31**, que solo afecta a la iteración 2 | ADR `15-adr-cantidadreal.md` (iteración 1 en v20.26.0; iteración 2 sin implementar) |
| 2026-12-03 | Implementación (fase 4b-1; versión propuesta, Pablo puede cambiarla) | **Iteración 1 del ADR**: la ΣMT de `cantidadreal` resta solo los MT del ciclo de OP + actividad + recurso (`15` D-4, D-6, D-7, D-10). Versión **20.26.0** (`main.py`) y `readme/README_V20_26.md`; sin migraciones ni cambios de frontend | `tests/test_cantidadreal_ciclo.py`; `tests/test_cierre_marcaje.py::test_cantidadreal_resta_mt_del_ciclo_por_recurso_y_puede_ser_negativa` |
| 2026-12-03 | Pablo | `15` **D-15** (respuesta a P-31): la última `F` se toma por OP + actividad + máquina. `15` **D-14**: los improductivos solo se cierran con FINAL, en pantalla y en servidor; un improductivo que cruza el turno son dos eventos; los reportes suman las `F` de improductivos. Sobre un improductivo se oculta el botón de pausa improductiva | ADR `15-adr-cantidadreal.md` §2 |
| 2026-12-03 | Implementación (fase 4b-2) | **Iteración 2 del ADR**: fila `F` (`15` D-5, D-6, D-11, D-15), `pliegosIncorrectos` de la `F` con `recurso` y `15` D-14. Versión **20.27.0** (`main.py`, `templates/index.html`) y `readme/README_V20_27.md`; sin migraciones | `tests/test_cantidadreal_ciclo.py`; `tests/test_cierre_marcaje.py::test_agregado_final_excluye_filas_f_y_filtra_recurso` |
| 2026-12-07 | Pablo | **`tipoActividad`** (1 = productiva, 2 = improductiva) en `resumenmarcajes`: tabla **`catalogo` genérica** (`16` D-1); lo que no es improductivo es productivo, sin `NULL` en filas nuevas (`16` D-2). La columna ya existe (`int NULL`, creada por Pablo) | ADR `16-adr-tipo-actividad.md` (propuesto, no implementado) |
| 2026-12-09 | Pablo | `16` **D-3…D-9**: criterio solo por actividad (D-3); la pausa improductiva es 1 y las pausas con la OP 12345 son 2 (D-4); escribe el servidor (D-5); endurecimiento de `/iniciar-improductivo` y una sola `OP_IMPRODUCTIVO` (D-6); la pantalla lee los motivos del catálogo (D-7); `UPDATE` del histórico después del despliegue, lo ejecuta Pablo (D-8); TI mantiene el catálogo por SQL (D-9). Propuestas C-1…C-6 de Cowork pendientes de revisión. Preguntas: P-32, P-33 | ADR `16-adr-tipo-actividad.md`; `migraciones/2026-12-09_*.sql` (no ejecutadas) |
| 2026-12-15 | Pablo | ADR `16` **aprobado** (C-1…C-6 incluidas); P-32 resuelta (v20.27 en planta) y P-33 decidida (procedimiento de TI) | `16-adr-tipo-actividad.md` |
| 2026-12-15 | Implementación (fase 2) | **Iteración 1 del ADR `16`**: `services/catalogo_service.py` (C-2), `ERROR_BD_CATALOGO` y `tipoActividad` en la fila del operario y en la `F` (C-3). Versión **20.28.0** (`main.py`, `templates/index.html`) y `readme/README_V20_28.md`. Migración del catálogo pendiente de ejecutar **antes** del despliegue (C-5, R-39) | `tests/test_tipo_actividad.py` |
| 2026-12-16 | Implementación (fase 3) | **Iteración 2 del ADR `16`** (D-6, D-7; C-7…C-12 de Cowork): `GET /api/catalogo/motivos-improductivos`; `/iniciar-improductivo` rechaza motivos fuera del catálogo (409 `MOTIVO_NO_PERMITIDO`, `ERROR_BD_CATALOGO`) y fija la OP 12345; una sola `OP_IMPRODUCTIVO` (`resolucion_ot_service`); la pantalla carga los motivos (selector y pausa). `/iniciar-improductivo-bd` no se toca (Pablo, 2026-12-16; R-44). Versión **20.29.0** | `tests/test_motivos_improductivos.py` |
| 2026-12-16 | Pablo | **R-44, mitigación**: la OP 12345 queda reservada a los improductivos; la apertura productiva (`/iniciar-real-bd`, `/iniciar-improductivo-bd`, relevo MT) la rechaza con 409 `OP_RESERVADA_IMPRODUCTIVO`. Con los menores R3-1…R3-7 de la revisión de la fase 3; versión 20.29.0 sin cambios | `tests/test_motivos_improductivos.py::test_apertura_productiva_rechaza_op_12345_sin_efectos` |
| 2026-12-18 | Pablo | **Cierre de P-06** (cómo se cierran los improductivos): ya la respondían `15` D-7, D-11 y D-14 (2026-12-03) | v20.26.0 y v20.27.0; `15-adr-cantidadreal.md` §2 |
| 2026-12-18 | Pablo | **Respuesta parcial a P-02**: en producción, el backend web corre en un solo servidor; cada PC con lector ejecuta solo el servicio de huella | `08-configuracion-despliegue.md` §5 |

## 5. Proyectos fuera de alcance (pendientes de su propio ADR)

### 5.1 Cierres pendientes (`15` D-12, fase 5) — **no diseñado**

**Idea de Pablo (2026-12-03, respuesta a P-29):**
- Si falla MySQL durante el cálculo del cierre (E1, R-03), **no** se rechaza el cierre: el operario puede cerrar.
- El marcaje se guarda en una tabla de **cierres pendientes** con todos los datos necesarios, y el sistema **reintenta** el cierre.
- Mientras tanto, se sigue el **procedimiento MQTT normal** (paro) para que el contador se reinicie.

**Mientras no exista**, E1 se comporta como hoy: el valor que falla se toma como 0 sin aviso (`05` §1.4). En el log hay 1 caso: n=4, −168 136 (`15` §7.1).

**Puntos que su ADR tendrá que resolver** (enumerados, no diseñados):
- Dónde se guarda el pendiente si el fallo es de la propia BD `smartfactory`: otra BD, archivo local o memoria. Durabilidad ante un reinicio de uvicorn.
- Esquema y migración de la tabla.
- Qué datos se **congelan** antes de que se pierdan: última `cantpliegos` y tiempos de `datossensados` (el cierre los borra, 918; el paro reinicia el contador), OT/tarea, ΣMT del ciclo y frontera (puede cambiar si se cierran otros marcajes del recurso), `totalUsuario` y `pliegosIncorrectos`.
- **Orden de efectos** distinto de `04` §0: publicar el paro sin haber escrito el resumen. Qué pasa con `marcajeactivo` y con la memoria/WebSocket mientras está pendiente. Si la máquina queda libre para otro marcaje.
- Reintentos: quién los ejecuta, cada cuánto, con qué límite y qué aviso hay si nunca se completan.
- **Idempotencia**: no duplicar el resumen ni la `F` (N10, N18, R-01). Cómo se detecta un cierre ya aplicado.
- Interacción con `15` D-10/D-4: un pendiente que se aplica tarde se inserta con un `idrelacion` posterior a filas de otros marcajes. Su posición en el ciclo y en la frontera de la máquina.
- El relevo MT (que vive en el navegador, R-22) cuando el MT queda pendiente.
- Distinguir el error de "sin filas" en `dtbSmartFactory` (M-05, R-03), que es la condición que lo dispara.
