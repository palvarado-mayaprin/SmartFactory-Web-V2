# 05 — Cálculo de cantidades y tiempos (`cantidadreal`)

> Zona de **máximo riesgo**. Cualquier cambio altera la producción que se reporta y, probablemente, lo que se exporta al ERP (P-05). **No cambies la fórmula sin una decisión aprobada** (P-04).
>
> Revisado contra el código de `c177758` (v20.25.1) el 2026-12-02 (fase 1 de "cantidades negativas"). Líneas = `services/cierres_service.py` salvo que se indique otro archivo. En `smartfactory` no hay triggers ni procedimientos almacenados (confirmado por el usuario): **solo este código escribe `cantidadreal`**.

## 0. Mapa de lectores y escritores [C]

| Archivo:línea | Lee / escribe | Tabla.columna | Cuándo |
|---|---|---|---|
| `mqtt_persistencia_simulada_service.py:201-204, 333` | **Escribe** (INSERT IGNORE) | `datossensados.cantpliegos` (+ `fechatiempo`, `mac`, `numOp`, `actividad`) | Cada mensaje `{mac}-DATOS` con `numOp≠100`, si `ENABLE_REAL_MQTT_DB_WRITES` |
| `mqtt_persistencia_simulada_service.py:192-195, 324` | Escribe | `mensajes_mqtt.cantpliegos`, `unidadesCalculadasConglomerado` | Cada mensaje `-DATOS` (incluido `numOp=100`). **No interviene** en `cantidadreal` |
| `mqtt_persistencia_simulada_service.py:120-126` | Lee | `mensajes_mqtt.cantpliegos` (último por MAC) | Cada mensaje `-DATOS`, solo para el conglomerado |
| `cierres_service.py:173-194` (`_obtener_datos_cierre_datossensados`) | **Lee** | `datossensados.cantpliegos`, `MIN/MAX(fechatiempo)` | Todo cierre (y `/simular-cierre`) |
| `cierres_service.py:351-362` (`_obtener_suma_mt_anterior`) | **Lee** | `SUM(resumenmarcajes.cantidadreal)` `estado='MT'` | Todo cierre |
| `cierres_service.py:613-625, 846` | **Escribe** (INSERT) | `resumenmarcajes.cantidadreal` (fila del operario) | Todo cierre real (FINAL/MD/MT) |
| `cierres_service.py:870-876` | Lee | `SUM(resumenmarcajes.cantidadreal)` (todas las filas) | Solo FINAL |
| `cierres_service.py:907-914` | **Escribe** (INSERT) | `resumenmarcajes.cantidadreal` (fila `F`, `username='SMARTFACTORY'`) | Solo FINAL |
| `cierres_service.py:627-630, 918` | **Borra** | `datossensados` `WHERE numOp+actividad+mac` | Todo cierre real, **también MT** |
| `cierres_service.py:387-403, 436-443` | Lee (`SELECT *`) | `datossensados`, `resumenmarcajes` MT | Solo si el cálculo da < 0 (diagnóstico, §5) |
| `cierres_service.py:70-77` (`obtener_ultimo_resumen_recurso_usuario`) | Lee (`SELECT *`) | `resumenmarcajes` (último por recurso+usuario) | Antes de cerrar un improductivo; solo usa `variable01` |
| `marcajes_estado_service.py:161-169` | Lee el payload (no BD) | `conteo_mqtt_actual`, `delta_ultimo_mensaje` en memoria | Cada `-DATOS`; **solo se muestra** |

- `persistencia_marcajes_service::cerrar_marcaje_real_bd` (endpoint heredado `cerrar-real-bd`, sin botón, R-11) **no** escribe `cantidadreal` ni borra `datossensados`.
- `_obtener_cantreal`, `_obtener_tiempo_min`, `_obtener_tiempo_max`, `_obtener_duracion_minutos` (219-272) son **código muerto**: ningún módulo los llama. No confundirlos con la consulta real (173-194).
- La API (`api/marcajes_api.py:264-306`) solo reenvía; no calcula ni escribe estas columnas.

## 1. Fórmula actual [C]

Un único cálculo, en `simular_cierre_marcaje` (474-720), que el cierre real reutiliza (`ejecutar_cierre_marcaje_real` lo llama en 741-747 y toma sus `valores`): **simulado y real dan el mismo `cantidadreal`**. Pasos:

```
1. datos = _obtener_datos_cierre_datossensados(numOp, actividad, mac)        (540; SQL 173-194)
     cantreal_original = COALESCE((SELECT cantpliegos FROM datossensados
                                    WHERE numOp=? AND actividad=? [AND mac=?]
                                    ORDER BY fechatiempo DESC LIMIT 1), 0)
     tiempo_inicio = MIN(fechatiempo), tiempo_final = MAX(fechatiempo)        (mismo filtro)
     duracion      = COALESCE(TIMESTAMPDIFF(MINUTE, MIN, MAX), 0)
2. suma_mt_anterior = SUM(cantidadreal) FROM resumenmarcajes                 (542; SQL 351-358)
                      WHERE actividad=? AND numOp=? AND estado='MT'          → 0 si NULL
3. cantidadreal = float(cantreal_original or 0) − float(suma_mt_anterior or 0)   (544-549)
                  → int si es entero; SIN límite inferior
```

Filtros exactos [C]:
- **Lectura de `datossensados`**: `numOp` + `actividad` + `mac` (el `AND mac` solo si `mac` no está vacía, 172). Sin filtro de fecha ni de `idmensaje`. La "última" fila es la de mayor `fechatiempo`, que **viene del payload del ESP** (`fecha`+`tiempo`, `mqtt_persistencia_simulada_service.py:92-94`), no de la hora del servidor. Sin desempate: con dos filas en el mismo segundo, MySQL elige cualquiera.
- `COALESCE(…, 0)` cubre dos casos: ninguna fila y última fila con `cantpliegos` NULL. Como `MIN/MAX` sin `GROUP BY` siempre devuelven una fila, la rama `if not resultado` (197) **solo** se ejecuta si MySQL falla (`None`): entonces `cantreal=0`, tiempos = hora del servidor, duración 0.
- **Suma de MT**: `numOp` + `actividad` + `estado='MT'`. **No** filtra por recurso, MAC, usuario, `wo_number`, fecha ni ciclo (R-02, R-34). Incluye MT de cualquier época, de cualquier máquina y con `cantidadreal` negativa. No incluye el MT que se está cerrando (aún no insertado).
- **No se restan** `MD`, `NULL` (FINAL) ni `F`.
- Tipos: `datossensados.cantpliegos` y `resumenmarcajes.cantidadreal` son `int` (`02-base-de-datos.md`). Si `float()` fallara, la excepción se captura y se guarda `cantreal_original` **sin restar** y sin diagnóstico (548-549); con columnas `int` no debería ocurrir [I].
- Cuando el resultado es < 0 se escribe el diagnóstico (567-605, ver §5). **El cierre continúa sin cambios**: el negativo se guarda (README_V20_20) [C].

**Agregado FINAL** (`ejecutar_cierre_marcaje_real` 869-915) [C]:
```
SELECT SUM(cantidadreal), MIN(tiempoinicio), MAX(tiempofinal), SUM(duracion)
FROM resumenmarcajes WHERE actividad=? AND numOp=?                            (870-876)
```
Se calcula **después** de insertar la fila del operario (846), así que la incluye. No filtra por `estado` (**incluye MT, MD y las filas `F` anteriores**, R-13), ni por recurso, MAC, OT ni fecha. El resultado se inserta como fila `F` con `username='SMARTFACTORY'` (907-914) **sin** comprobar si es negativo y **sin** diagnóstico.

### 1.1 Variantes [C]

| Variante | Fila del operario (`estado`) | `cantidadreal` del operario | Fila `F` | Publica paro | Notas |
|---|---|---|---|---|---|
| **FINAL** | `NULL` (610) | último `cantpliegos` − ΣMT | Sí: `SUM` de todas las filas de numOp+actividad | Sí (608) | |
| **MD** | `'MD'` | último − ΣMT | No | Sí | Los MD **nunca** se restan después |
| **MD pausa improductiva** | `'MD'`, `variable01=1` (612-617) | último − ΣMT | No | Sí | Solo MD (497-501). La UI lo fuerza (`app.js:494`) |
| **MT** | `'MT'` | último − ΣMT (MT **anteriores**) | No | **No** | También borra `datossensados` (918). Devuelve `relevo_pendiente` (927-946) |
| **Improductivo** (OP `12345`) | Según el tipo elegido; la UI permite FINAL, MD **o MT** (`templates/index.html:121-125`) | Misma fórmula con `numOp=12345`, `actividad`=motivo | Si FINAL: suma de **todos** los `12345`+motivo de la planta | Según tipo | `pliegosIncorrectos=NULL` (519-520). ΣMT de toda la planta (R-12) |
| **Sin datos de sensor** | — | `0 − ΣMT` | — | — | Tiempos = hora del servidor, duración 0 |
| **Simulado** (`POST /simular-cierre`, `simular_cierre_marcaje`) | No escribe | Igual que el real | Texto con marcadores `<SUM(...)>` (648-653): **no calcula** el agregado | No | Sí escribe el log de negativos (§5). Sin llamadas desde la UI [C: `grep` en `static/`] |
| **Real** (`POST /ejecutar-cierre-real`) | Escribe | El de la simulación | Calcula el agregado | FINAL/MD | Orden de efectos en §1.3 |

### 1.2 De dónde sale la `mac` [C]

1. **Apertura**: `obtener_mac_por_recurso` (`marcajes_service.py:22-41`): `SELECT mac FROM macdirectorio WHERE recurso=? OR recursoalternativo=? LIMIT 1`, **sin `ORDER BY`** (P-09; no se toca). `topic = f"{mac}-OP"` (`marcajes_service.py:239`), que se guarda en `marcajeactivo.topic`.
2. **Memoria**: `construir_marcaje_estado_desde_valores` deriva `mac` del `topic` (`persistencia_marcajes_service.py:50-52`), tanto al abrir como al sincronizar desde BD (82-107).
3. **Cierre**: `mac = marcaje.mac or _mac_desde_topic(topic)` (509), con el objeto `marcaje` **que envía el navegador** (`models/schemas.py:65`, `marcaje: dict`; R-05).
4. **Relevo MT y retorno tras improductivo**: **no heredan** la MAC ni el `topic`. `iniciar_relevo_mt_real_bd` arma `payload_inicio` sin `mac`/`topic` (`persistencia_marcajes_service.py:725-733`) y la apertura vuelve a consultar `macdirectorio`; lo mismo hace `reabrirActividadDespuesImproductivo` (`app.js:668-669`, comentario explícito).

Si la MAC cambia entre aperturas (cambio en `macdirectorio`, o varias filas que coinciden por `recurso`/`recursoalternativo` y `LIMIT 1` devuelve otra): el cierre lee `datossensados` de la **MAC nueva**, pero resta los MT registrados con la antigua (la suma de MT no mira la MAC). Escenario N14 (§4).

### 1.3 Orden de efectos del cierre real [C]

| # | Paso | Líneas | Si falla |
|---|---|---|---|
| 1 | Validar tipo, pausa, pliegos, campos | 489-537 | 409 sin efectos |
| 2 | SELECT `datossensados` (cantidad, tiempos) | 540 | `None` → 0 / ahora (E1) |
| 3 | SELECT ΣMT | 542 | `None` → 0 (E1) |
| 4 | Resta | 544-549 | — |
| 5 | SELECT OT fijada en `marcajeactivo` (o Optimus como respaldo) | 555-565 | `None` → `ERROR_BD_OT`; Optimus lanza → 500 (R-28) |
| 6 | **Si < 0**: `logger.error` + 2-4 SELECT de diagnóstico + **append** a `logs/cantidadreal_negativos.log` | 567-605 | Se ignora (try/except) |
| 7 | Flags de escritura y publicación | 757-777 | `PROTEGIDO_*` sin efectos en BD |
| 8 | SELECT de existencia en `marcajeactivo` | 787-805 | `NO_ENCONTRADO` |
| 9 | Publicar paro (FINAL/MD) en `topic` | 823-841 | `MQTT_NO_PUBLICADO`; ⚠️ puede dar éxito con el broker caído (R-04) |
| 10 | INSERT fila del operario | 846-864 | Aborta sin DELETE (v20.24), con el paro ya publicado (R-33) |
| 11 | FINAL: SELECT agregado → SELECT Σpliegos → INSERT `F` | 869-915 | Agregado `None` → valores del operario (E2); INSERT `F` **no se comprueba** |
| 12 | DELETE `datossensados` (`numOp+actividad+mac`) | 918 | No se comprueba |
| 13 | DELETE `marcajeactivo` (`numOp+actividad+username`) | 922 | No se comprueba (R-20) |
| 14 | API: memoria + broadcast | `api/marcajes_api.py:293-306` | — |

**No transaccional** (R-01): cada sentencia usa su propia conexión. En particular:
- Entre el paso 2 y el 12 pueden llegar filas `-DATOS` nuevas (en MT el ESP sigue contando; en FINAL/MD, si el paro tarda o no llega). Se **borran sin contarse** en esta fila. En MT las recupera el relevo si el contador es acumulado [I]; en FINAL/MD se pierden.
- En FINAL/MD, filas `-DATOS` que llegan **después** del paso 12 (ESP sin parar, R-04) quedan huérfanas y las hereda el siguiente marcaje de la misma numOp+actividad+MAC (N7).
- El diagnóstico (paso 6) ocurre **antes** de los pasos 7-10: **una entrada en el log no prueba que se guardó una fila negativa** (§5).

**Si el SELECT del agregado falla** (`None`) [C] (E2, Fase 4): la rama `else` (`cierres_service.py:884-888`) usa los valores del operario actual (`cantreal_calculada`, sus tiempos y su duración) y **la fila `F` se inserta igualmente**, sin aviso. La fila `F` representa entonces solo el último cierre, no el agregado de la actividad.

### 1.4 Errores de MySQL durante el cálculo [C] (E1, Fase 4)

Las lecturas del cálculo usan `dtbSmartFactory`, que devuelve `None` ante `mysql.connector.Error` (`02-base-de-datos.md` §1). Los helpers convierten ese `None` en valores por defecto **sin avisar**, y el cierre continúa con las escrituras:

| Lectura que falla | Helper | Valor que se usa | Efecto en `cantidadreal` |
|---|---|---|---|
| Última lectura de `datossensados` | `_obtener_datos_cierre_datossensados` (`if not resultado`, 197) | `cantreal=0`, tiempos = hora del servidor, duración 0 | `0 − MT` → **0 o negativo** |
| Suma de MT | `_obtener_suma_mt_anterior` → `_consulta_un_valor(…, 0)` (157-164) | `suma_mt_anterior=0` | Sin resta → **sobrevalorado** si había MT |
| Agregado FINAL | Rama `else` (884-888) | Valores del operario actual | Fila `F` incorrecta (ver arriba) |

- En ningún caso se distingue el error de "sin filas" (R-03), ni se informa en la respuesta HTTP.
- La lectura de Optimus (`_obtener_wo_tk`) se comporta distinto: `dtbOptimus` **lanza** la excepción y el cierre termina en HTTP 500 sin escribir nada (R-28).

**Lo que NO interviene** [C]:
- `totalUsuario` (cantidad manual): solo se guarda.
- `pliegosIncorrectos` (v20.24, pliegos rechazados declarados): solo se guarda. **No se resta** de `totalUsuario` ni de `cantidadreal`. En la fila `F` es la suma de las filas de operario, calculada con una consulta **aparte**: la consulta del agregado de `cantidadreal` no cambia.
- `mensajes_mqtt.unidadesCalculadasConglomerado`: solo se guarda y genera alertas.
- Los contadores en memoria (`conteo_mqtt_actual`, `delta_ultimo_mensaje`): solo se muestran.
- `cantidadcot`: cantidad cotizada de Optimus (`job200.j_quantity`); solo se guarda.

## 2. Origen de `cantpliegos` y modelo del contador del ESP

### 2.1 Camino MQTT → `datossensados` [C]

1. El ESP publica en `{mac}-DATOS`. Suscripción por cada MAC de `macdirectorio`, calculada **una vez** al iniciar MQTT (`mqtt_service.py:87-100`, R-09).
2. `_on_message` (`mqtt_service.py:200-222`) separa `mac`/`tipo` del topic (solo si `len(topic) ≥ 17` y hay guion) y llama a `procesar_persistencia_mqtt`.
3. `_parsear_payload_datos` (`mqtt_persistencia_simulada_service.py:75-108`): payload `numOp,cantpliegos,actividad,actividadreal,velocidadreal,fecha,tiempo,unidadesSensadasPeriodo`. `numOp="N/A"` → `"100"`. `fechatiempo = fecha + " " + tiempo` **del ESP**. `cantpliegos` se guarda **tal cual** (texto; la columna es `int`). No se valida que sea numérico ni que coincida con el marcaje.
4. `idmensaje = "{mac} {fecha} {tiempo}"` (300). INSERT IGNORE en `mensajes_mqtt` (siempre) y en `datossensados` (salvo `numOp=100`, 312-313). Sin UNIQUE → duplicados posibles (R-08, N9).
5. **No** se comprueba que exista un marcaje activo para esa MAC, ni que `numOp`/`actividad` del payload coincidan con él: la discrepancia solo se avisa en memoria (`marcajes_estado_service.py:173-181`, N6). Las filas se guardan con la `numOp`/`actividad` **que envía el ESP**; el cierre filtra por las del marcaje.
6. El backend **no** reinicia, ajusta ni acumula `cantpliegos`: guarda el valor recibido. La única limpieza es el DELETE del cierre (§1.3 paso 12).

### 2.2 Mensajes que el backend envía al ESP [C]

Solo publica en `{mac}-OP` (únicos `publicar`: `persistencia_marcajes_service.py:333, 489`; `cierres_service.py:826`):

| Mensaje | Payload | Cuándo |
|---|---|---|
| Inicio | `numOp,recurso,actividad,cantidad,100,2024/10/09,08:31:55,2024/10/09,18:30:55,0,1` (`marcajes_service.py:145-151`; fechas fijas, R-16) | Toda apertura: productiva, improductiva, relevo MT, retorno tras improductivo. **Después** del INSERT |
| Paro | `[numOp,recurso,actividad,cantidad,0,fIni,hIni,fFin,hFin,0,0]` (`_construir_mqtt_fin` 454-457; tiempos del cálculo) | FINAL y MD, **antes** de escribir en BD |
| — | Nada | MT |

Diferencias visibles: 5.º campo `100`/`0`, último campo `1`/`0`, y corchetes solo en el paro. **[?] Qué hace el firmware con cada campo** (P-01): si el inicio pone el contador a 0, si lo hace aunque OP y actividad sean las mismas (relevo), y si el paro lo pone a 0.

### 2.3 Modelo implícito

| Supuesto | Nivel | Base |
|---|---|---|
| `cantpliegos` es un **contador acumulado** de la sesión del ESP | I | Se toma "la última lectura" como total; `_calcular_unidades_conglomerado` (`mqtt_persistencia_simulada_service.py:157-187`) resta lecturas consecutivas |
| En un MT el contador **no** se reinicia (el ESP no se detiene) | I | No se publica paro en MT; por eso se restan los MT anteriores |
| Tras FINAL o MD y un nuevo inicio, el contador **se reinicia** | I | Los MD no se restan; 1.382 alertas de tipo `RESET` en `logs/mqtt_conglomerado_alertas.log` |
| Al **reenviar el inicio con la misma OP y actividad** (relevo MT), el contador se mantiene | **?** | Firmware fuera del repo (P-01). Desde la v20.19 (2026-09-07) no se ha registrado ningún negativo productivo, lo que apunta a que **no** se reinicia o a que el caso es raro [I] |
| Si tras un MD y una nueva apertura el contador **no** se reiniciara, la nueva fila sumaría también lo producido antes del MD | ? | Consecuencia de la fórmula (los MD no se restan): **sobrevaloración**, no negativo |
| El ESP envía `-DATOS` de forma periódica aunque no produzca (p. ej. en un improductivo) | ? | Frecuencia y condiciones de envío dependen del firmware. Si no envía, el cierre ve "sin datos" (N5, N13) |
| El reloj del ESP es correcto y monótono | ? | `fechatiempo` sale del payload; el orden "última fila" depende de él (N15) |

Resumen: **acumulado o incremental** → el código trata `cantpliegos` como **acumulado** (toma la última lectura como total y resta lo ya reportado en MT) [C sobre el código, ? sobre el firmware]. `unidadesSensadasPeriodo` sería el incremento, pero **no** se usa en el cálculo [C]. **Quién lo reinicia** → nunca el backend [C]; solo el firmware puede hacerlo [?].

## 3. Ejemplos numéricos

Valores inventados. Aritmética según el código [C]; comportamiento del contador según el supuesto indicado [?]. Se parte de una numOp+actividad **sin filas previas** en `resumenmarcajes`, salvo que se diga otra cosa.

**E-A · MT → MT → FINAL** (misma máquina, el contador **no** se reinicia en el relevo):

| Paso | Último `cantpliegos` | ΣMT leída | `cantidadreal` guardada | Efecto extra |
|---|---|---|---|---|
| A cierra MT | 500 | 0 | 500 (`MT`) | DELETE `datossensados` |
| B (relevo) cierra MT | 1 200 | 500 | 700 (`MT`) | DELETE |
| C (relevo) cierra FINAL | 1 800 | 1 200 | 600 (`NULL`) | Fila `F` = 500+700+600 = **1 800** |

**E-A' · Igual, pero el firmware reinicia el contador en cada inicio** [?]: B termina en 700 → 700 − 500 = 200 (infravalorado); C termina en 600 → 600 − 700 = **−100**. `F` = 500+200−100 = 600 (real: 1 800).

**E-B · MD** (y MT previo): A cierra MT con 500 → `MT 500`. B (relevo) cierra **MD** con 800 → 800 − 500 = `MD 300`. Días después se reabre la misma numOp+actividad (contador reiniciado tras el paro [I]) y se cierra FINAL con 300 → 300 − **500** (el MT sigue sumando) = **−200**. `F` = 500+300−200 = 600 (real: 1 100). Escenario N3.

**E-C · Improductivo** (OP `12345`, motivo `COMIDA`, máquina parada): sin filas `-DATOS` o con `cantpliegos=0` → `cantreal_original=0`. Si en **cualquier máquina y fecha** hubo un cierre MT de `12345/COMIDA` con `cantidadreal=1`, ΣMT = 1 → **−1**. Si el cierre es FINAL, `F` = suma de **todas** las filas `12345/COMIDA` de la planta (incluidas las `F` anteriores). Es el caso del log del 2026-10-12 (N1/N2).

**E-D · Sin datos tras un MT**: A cierra MT con 500 (se borra `datossensados`). B abre el relevo y cierra antes de que llegue ningún `-DATOS` → 0 − 500 = **−500**, tiempos = hora del servidor, duración 0. Escenario N13.

## 4. Escenarios de valores negativos, duplicados o inconsistentes

| # | Escenario | Resultado | Nivel | Evidencia |
|---|---|---|---|---|
| N1 | Filas MT de **otro recurso, usuario o fecha** con el mismo numOp+actividad | Se restan → negativo o infravalorado | **C** | Único evento del log (2026-10-12 16:12, FINAL `12345/COMIDA`, recurso PEG CAJ2): restó un MT de `12345/COMIDA` del **2026-08-21** en otro recurso y con otro usuario → `0 − 1 = −1` |
| N2 | Los improductivos comparten OP 12345 y motivo → **contaminación en toda la planta** | Negativos recurrentes | C | Igual que N1 |
| N3 | MT → MD → reapertura de la misma OP y actividad: los MT anteriores siguen restando sobre un contador nuevo | Negativo o infravalorado | C (fórmula) / ? (contador) | — |
| N4 | MT → relevo: se reenvía el inicio; si el firmware reinicia el contador → (nuevo − MT) | Negativo o infravalorado | ? | P-01 |
| N5 | Sin filas DATOS (inicio no publicado, ESP apagado o desconectado, MQTT caído) **o error de MySQL en esa lectura** (E1) | 0, tiempos = ahora, duración 0; con MT previos → negativo | C | — |
| N5b | Error de MySQL en la suma de MT (E1) | Se toma 0 → cantidad sobrevalorada | C (mecanismo) | — |
| N6 | El ESP envía una numOp o actividad distinta de la del marcaje (solo se avisa en memoria, `marcajes_estado_service.py:173-181`) | Cantidad 0 y filas huérfanas que el DELETE no borra | C (mecanismo) | — |
| N7 | Filas huérfanas en `datossensados` (DELETE fallido, DATOS después del paro, hueco tras un MT) | `tiempoinicio` antiguo → duración inflada; cantidad incorrecta si la última fila es huérfana | C (mecanismo) / I (frecuencia) | — |
| N8 | Segundo FINAL de la misma numOp+actividad (también cualquier FINAL de un improductivo) | La nueva fila `F` suma las `F` anteriores → **doble conteo acumulativo**; `duracion` crece | C (código) / ? (magnitud) | El selector de tipo de cierre tiene FINAL por defecto |
| N9 | Filas duplicadas en `datossensados` (sin UNIQUE) | **Sin efecto** en cantidad ni tiempos (se usa la última fila y MIN/MAX) | C | 774 mensajes × 2 filas en el log |
| N10 | Doble cierre concurrente del mismo marcaje | 2 filas de resumen; la segunda puede ser 0 | C (sin guarda) / I (probabilidad) | — |
| N11 | Reintento tras un cierre parcial (DELETE de `marcajeactivo` fallido) | Segunda fila `0 − MT`, tiempos = ahora | C | — |
| N12 | El ESP se reinicia en mitad de la sesión | Infravalorado; con MT previos → negativo | ? / C (no se detecta) | — |
| N13 | **Relevo sin `-DATOS` nuevos**: el MT borra `datossensados` (918) y el operario del relevo cierra antes de que llegue una lectura, o el ESP deja de enviar | `0 − ΣMT` → negativo (E-D) | C (mecanismo) / ? (frecuencia de envío del ESP) | R-02; caso particular de N5 |
| N14 | **MAC distinta entre el MT y el cierre siguiente**: el relevo y el retorno tras improductivo vuelven a resolver la MAC (`LIMIT 1` sin `ORDER BY`, `OR recursoalternativo`) | Lee el contador de otra MAC (o ninguno) y resta los MT del ciclo → negativo o erróneo | C (mecanismo) / ? (si hay filas ambiguas en `macdirectorio`) | §1.2; P-09 |
| N15 | **Reloj del ESP** desfasado o reiniciado, o dos lecturas en el mismo segundo: la "última" fila por `fechatiempo` no es la más reciente | Se toma un `cantpliegos` antiguo (menor) → infravalorado o negativo | C (mecanismo) / ? (firmware) | §1, §2.3 |
| N16 | **Fila `F` negativa** sin entrada en el log: el agregado suma filas negativas anteriores (de este u otro ciclo, o anteriores a v20.20) y no se comprueba | `F` < 0 aunque la fila del operario sea ≥ 0 | C | R-13; §5 |
| N17 | **Misma OP y actividad en otra OT** (`ELEGIDA`, v20.25): los MT de la OT A se restan en el cierre de la OT B | Negativo o infravalorado | C (mecanismo) / I (frecuencia) | R-34 |
| N18 | **Fallo parcial no transaccional**: el INSERT de la fila del operario se hace, pero el DELETE de `marcajeactivo` no (con o sin el de `datossensados`), y se vuelve a cerrar | El reintento pasa la comprobación de existencia y recalcula: sin lecturas → `0 − ΣMT`; si el primer intento fue un MT, ese MT **se resta de su propio reintento**. (Si falla el INSERT, v20.24 aborta sin borrar y el reintento recalcula igual: no da negativo por sí mismo, R-33) | C | R-01, R-33; amplía N11 |
| N19 | Doble cierre (N10) visto desde el log: el segundo cálculo ve `datossensados` ya borrado y, si el primero fue MT, su MT ya sumado | Entrada en el log aunque el segundo cierre termine en `NO_ENCONTRADO` (no se guarda) | C | §5; la UI evita el doble clic desde v20.24, el servidor no |
| N20 | Lecturas con `numOp`/`actividad` del ESP distintas de las del marcaje (N6) cuando la del marcaje no tiene filas | `0 − ΣMT` → negativo con MT previos | C (mecanismo) | N6 |

Relación con riesgos: R-02 (N1-N4, N13, N14), R-12 (N2), R-13 (N8, N16), R-34 (N17), R-01/R-33 (N11, N18), R-03 (N5, N5b), R-04 (N7: paro "publicado" con el ESP sin parar), R-08 (N9), R-16/P-01 (N4, N12, N15). Este documento **no** propone soluciones (fase 4).

## 5. Diagnóstico de negativos: `logs/cantidadreal_negativos.log` (v20.20) [C]

Guía para leer el log en la fase 2. Este documento **no** reproduce su contenido.

**Cuándo se escribe**: en `simular_cierre_marcaje` (567-605), si `float(cantreal_calculada) < 0`, después de leer la OT fijada (paso 5 de §1.3) y **antes** de los flags, la comprobación de existencia, la publicación y los INSERT. Consecuencias:
- Una entrada **no prueba** que se guardara una fila negativa: el cierre pudo terminar en `PROTEGIDO_*`, `NO_ENCONTRADO`, `MQTT_NO_PUBLICADO`, `INSERT_RESUMEN_FALLIDO` o venir de `POST /simular-cierre`. Hay que buscar la fila en `resumenmarcajes` (§5.2).
- Un **segundo cierre** del mismo marcaje (doble envío, reintento) se calcula después de que el primero borrara `datossensados` y, si el primero fue MT, con su MT ya sumado → suele dar `0 − ΣMT` < 0 y deja entrada aunque luego acabe en `NO_ENCONTRADO`.
- **No** generan entrada: una fila `F` negativa (el agregado no se comprueba, N16); un cierre que falla antes (validación, `ERROR_BD_OT`, excepción de Optimus); el caso `float()` fallido (548-549); filas anteriores a v20.20.
- Además se emite `logger.error("ANOMALIA: cantidadreal negativa …")` (571-582) al logger estándar; su destino depende de la configuración de logging de uvicorn [?].
- El fallo del diagnóstico o del archivo nunca interrumpe el cierre (try/except en 569-605 y 121-130).

**Formato de cada entrada** (`_log_cantidadreal_negativa` 116-130): línea de 120 `=`, línea `AAAA-MM-DD HH:MM:SS | ALERTA_CANTIDADREAL_NEGATIVA` (hora del servidor al escribir) y el JSON de `_obtener_diagnostico_cantidadreal_negativa` (365-451) con `indent=2`, `ensure_ascii=False` y `default=str`: **`Decimal` y `datetime` aparecen como cadenas** y las filas de BD como listas.

### 5.1 Campos del JSON

| Campo | Significado | Origen |
|---|---|---|
| `evento` | Siempre `ALERTA_CANTIDADREAL_NEGATIVA` | 406 |
| `fecha_diagnostico` | Hora del servidor al armar el diagnóstico (≈ momento del cálculo, **antes** del INSERT) | 407 |
| `tipo_cierre` / `tipo_cierre_nombre` | `FINAL`/`MD`/`MT` pedido (en mayúsculas) y su descripción | 408-409 |
| `marcaje_recibido` | El objeto `marcaje` **tal como lo envió el navegador** (estado en memoria). Útiles: `id`, `modo`, `topic`, `mac`, `conteo_mqtt_actual` (último `cantpliegos` visto **por ese proceso** desde la apertura o la última sincronización), `ultimo_num_op_mqtt`, `ultima_actividad_mqtt`, `ultima_advertencia_mqtt` (N6), `ultimo_mqtt_fecha_hora`. ⚠️ `fecha_inicio` es la hora en que se construyó el objeto en memoria (apertura **o** sincronización, `persistencia_marcajes_service.py:58`), no necesariamente la apertura | 410 |
| `contexto_operativo.numOp/recurso/actividad/username/topic` | Valores limpiados que usa el cálculo | 411-422 |
| `contexto_operativo.mac` | MAC usada en el filtro de `datossensados` y en el DELETE | 418 |
| `contexto_operativo.cantidadcot` | `marcaje.cantidad` (cantidad cotizada; `12345` en improductivos) | 415 |
| `contexto_operativo.totalUsuario` | Pliegos buenos declarados (texto limpiado); no interviene | 419 |
| `contexto_operativo.wo_number/tk_id` | OT y tarea que se guardarán (fijadas o respaldo) | 420-421 |
| `calculo_cantidadreal.cantreal_original` | Último `cantpliegos` (0 si no había filas o si falló MySQL) | 424 |
| `calculo_cantidadreal.suma_mt_anterior` | ΣMT restada (0 si NULL o error) | 425 |
| `calculo_cantidadreal.formula` / `cantreal_calculada` | `"original - suma"` y el resultado (< 0) | 426-427 |
| `calculo_cantidadreal.regla` | Texto fijo de la regla | 428 |
| `datos_cierre_datossensados.cantreal/tiempo_inicio/tiempo_final/duracion` | Lo que se guardará en la fila del operario. `tiempo_inicio == tiempo_final ==` hora del servidor y `duracion=0` ⇒ **no había filas** (o error de MySQL) | 431-434 |
| `datos_cierre_datossensados.query_calculo` | SQL exacto de la lectura (muestra si llevaba `AND mac`) | 435 |
| `datos_cierre_datossensados.estructura_tabla` | `{ok, query, resultado}` de `SHOW COLUMNS FROM datossensados`: da el orden de columnas para leer `detalle_completo` | 436 |
| `datos_cierre_datossensados.detalle_completo` | `{ok, query, resultado}` de `SELECT *` con el mismo filtro, `ORDER BY fechatiempo ASC`: todas las lecturas **antes** del DELETE | 387-394, 437 |
| `mt_anteriores.suma_utilizada` | = `suma_mt_anterior` | 440 |
| `mt_anteriores.query_suma` | SQL de la suma de MT | 441 |
| `mt_anteriores.estructura_tabla` | `SHOW COLUMNS FROM resumenmarcajes` | 442 |
| `mt_anteriores.detalle_completo` | `SELECT *` de los MT de numOp+actividad, `ORDER BY tiempoinicio ASC`: **qué filas se restaron** (recurso, usuario, fecha, MAC no consta en `resumenmarcajes`) | 396-403, 443 |
| `mt_anteriores.nota` | Texto fijo: no filtra recurso ni MAC | 444 |
| `optimus_wo_tk.wo_number/tk_id/query` | OT/tarea y la consulta usada (`marcajeactivo` si estaba fijada; Optimus si fue respaldo) | 446-450 |

Lectura de `{ok, query, resultado}` (`_consultar_diagnostico` 133-148): `ok:false` + `error` ⇒ excepción; **`ok:true` con `resultado:null` ⇒ MySQL falló y `dtbSmartFactory` devolvió `None`** (no es "sin filas"); `resultado: []` ⇒ sin filas.

⚠️ Los `detalle_completo` son lecturas **posteriores** al cálculo y en otra conexión: pueden incluir filas `-DATOS` llegadas entre medias, o MT insertados por otro cierre concurrente. Si `detalle_completo` contradice `cantreal_original`/`suma_mt_anterior`, el cálculo vio un estado anterior.

### 5.2 Reconstrucción paso a paso de una entrada

1. ¿Se guardó? Buscar en `resumenmarcajes` una fila con `numOp`, `actividad`, `username` del contexto, `cantidadreal = cantreal_calculada` y `tiempoinicio/tiempofinal` = los de `datos_cierre_datossensados`, y `estado` = `tipo_cierre` (`NULL` si FINAL). Si FINAL, la fila `F` siguiente con `username='SMARTFACTORY'`.
2. `cantreal_original`: comprobar que es el `cantpliegos` de la **última** fila de `detalle_completo` (por `fechatiempo`). Si `detalle_completo` está vacío → caso "sin datos" (N5/N13); revisar `marcaje_recibido.conteo_mqtt_actual` para ver si el ESP sí estaba enviando.
3. `suma_mt_anterior`: sumar `cantidadreal` de `mt_anteriores.detalle_completo` y clasificar cada MT por recurso, usuario y fecha frente al marcaje actual (N1/N2/N3/N17).
4. Comparar `mac` con la de los MT del mismo ciclo (en `mensajes_mqtt`, que conserva la MAC) para detectar N14.
5. Comparar `fechatiempo` de las lecturas con `fecha_diagnostico` para detectar reloj del ESP desfasado (N15).

## 6. Esperado

- Regla vigente declarada en el código: "cantidadreal = último cantpliegos de datossensados − SUM(cantidadreal de MT anteriores)" (`cierres_service.py:428`) [C].
- [?] El ámbito correcto de "MT anteriores" (misma sesión, recurso, MAC, OT, fecha). **No hay una regla aprobada** (P-04).

## 7. Riesgos al modificar

- Filtrar la suma de MT por recurso o MAC cambia los resultados de los relevos **legítimos** si un relevo cambiara de recurso (no debería, porque se reutiliza el recurso [C]). Hay que validarlo con datos históricos.
- Acotar a la "misma sesión" exige una noción de sesión que **no existe** en el esquema. No hay id de sesión ni hora de inicio en `marcajeactivo` [C].
- Truncar a 0 (`max(0, …)`) **oculta** errores. README_V20_20 dice expresamente que hoy no existe tal truncado.
- El agregado `F` probablemente lo consume otro sistema (P-05). Cambiarlo afecta a los reportes ya exportados.

## 8. Recomendaciones (NO aprobadas)

Detalle en `10-decisiones-pendientes.md`:
- Resolver P-01 y P-04 antes de tocar nada.
- Añadir pruebas de caracterización (`11-pruebas.md`) que fijen el comportamiento actual de N1-N11.
- Considerar un identificador de sesión del marcaje.
