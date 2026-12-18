# 05 — Cálculo de cantidades y tiempos (`cantidadreal`)

> Zona de **máximo riesgo**. Cualquier cambio altera la producción que se reporta y, probablemente, lo que se exporta al ERP (P-05). **No cambies la fórmula sin una decisión aprobada** (P-04).
>
> Revisado contra el código de `c177758` (v20.25.1) el 2026-12-02 (fase 1 de "cantidades negativas"). Líneas = `services/cierres_service.py` salvo que se indique otro archivo. En `smartfactory` no hay triggers ni procedimientos almacenados (confirmado por el usuario): **solo este código escribe `cantidadreal` de forma automática**. Además, el usuario **corrige filas de `resumenmarcajes` a mano** cuando lo considera necesario (respuesta a P-02/P-11, 2026-12-03) [C]; esas correcciones entran en cálculos posteriores (§9.3).
>
> Ampliado el 2026-12-03 con el análisis del log y los resultados SQL (fases 2 y 3): causa raíz en **§9**; informe en `auditoria/2026-12-03-cantidades-negativas.md`.
>
> **Solución aprobada (fase 4a; P-31 → `15` D-15)**: `15-adr-cantidadreal.md`. **Iteración 1 en v20.26.0** (2026-12-03, revisada y validada en MySQL): la resta de MT se acota al ciclo de OP + actividad + recurso (§1). **Iteración 2 en v20.27.0** (2026-12-03): fila `F` por OP + actividad + recurso sin `F` anteriores, `F` de improductivo limitada a su evento e improductivos solo con FINAL (`15` D-14) (§1, §1.1). Las líneas citadas de `cierres_service.py` son las de v20.25.1 salvo donde se indica v20.26: en v20.26.0 las posteriores a la 351 se desplazan entre +17 y +24 (por ejemplo, 542 → 566, 870 → 894, 907 → 931). Confírmalas con Grep.

## 0. Mapa de lectores y escritores [C]

| Archivo:línea | Lee / escribe | Tabla.columna | Cuándo |
|---|---|---|---|
| `mqtt_persistencia_simulada_service.py:201-204, 333` | **Escribe** (INSERT IGNORE) | `datossensados.cantpliegos` (+ `fechatiempo`, `mac`, `numOp`, `actividad`) | Cada mensaje `{mac}-DATOS` con `numOp≠100`, si `ENABLE_REAL_MQTT_DB_WRITES` |
| `mqtt_persistencia_simulada_service.py:192-195, 324` | Escribe | `mensajes_mqtt.cantpliegos`, `unidadesCalculadasConglomerado` | Cada mensaje `-DATOS` (incluido `numOp=100`). **No interviene** en `cantidadreal` |
| `mqtt_persistencia_simulada_service.py:120-126` | Lee | `mensajes_mqtt.cantpliegos` (último por MAC) | Cada mensaje `-DATOS`, solo para el conglomerado |
| `cierres_service.py:173-194` (`_obtener_datos_cierre_datossensados`) | **Lee** | `datossensados.cantpliegos`, `MIN/MAX(fechatiempo)` | Todo cierre (y `/simular-cierre`) |
| `cierres_service.py:351-379` en v20.26 (`_obtener_suma_mt_anterior`) | **Lee** | `SUM(resumenmarcajes.cantidadreal)` `estado='MT'` del ciclo de numOp + actividad + recurso | Todo cierre |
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

Un único cálculo, en `simular_cierre_marcaje` (498-744), que el cierre real reutiliza (`ejecutar_cierre_marcaje_real` lo llama en 765-771 y toma sus `valores`): **simulado y real dan el mismo `cantidadreal`**. Pasos (v20.26.0):

```
1. datos = _obtener_datos_cierre_datossensados(numOp, actividad, mac)        (564; SQL 173-194)
     cantreal_original = COALESCE((SELECT cantpliegos FROM datossensados
                                    WHERE numOp=? AND actividad=? [AND mac=?]
                                    ORDER BY fechatiempo DESC LIMIT 1), 0)
     tiempo_inicio = MIN(fechatiempo), tiempo_final = MAX(fechatiempo)        (mismo filtro)
     duracion      = COALESCE(TIMESTAMPDIFF(MINUTE, MIN, MAX), 0)
2. suma_mt_anterior = SUM(cantidadreal) FROM resumenmarcajes                 (566; SQL 351-375)
                      WHERE actividad=? AND numOp=? AND recurso=? AND estado='MT'
                        AND idrelacion > frontera                            → 0 si NULL
     frontera = COALESCE(MAX(idrelacion) de las filas de operario (estado NULL o <> 'F') del mismo
                recurso que sean MD/FINAL de la clave o de otra numOp/actividad, 0)
3. cantidadreal = float(cantreal_original or 0) − float(suma_mt_anterior or 0)   (568-573)
                  → int si es entero; SIN límite inferior
```

Hasta v20.25.1 el paso 2 sumaba **todos** los MT de numOp + actividad, sin recurso ni frontera (R-02). Era la causa CR-1/CR-2 de §9.

Filtros exactos [C]:
- **Lectura de `datossensados`**: `numOp` + `actividad` + `mac` (el `AND mac` solo si `mac` no está vacía, 172). Sin filtro de fecha ni de `idmensaje`. La "última" fila es la de mayor `fechatiempo`, que **viene del payload del ESP** (`fecha`+`tiempo`, `mqtt_persistencia_simulada_service.py:92-94`), no de la hora del servidor. Sin desempate: con dos filas en el mismo segundo, MySQL elige cualquiera.
- `COALESCE(…, 0)` cubre dos casos: ninguna fila y última fila con `cantpliegos` NULL. Como `MIN/MAX` sin `GROUP BY` siempre devuelven una fila, la rama `if not resultado` (197) **solo** se ejecuta si MySQL falla (`None`): entonces `cantreal=0`, tiempos = hora del servidor, duración 0.
- **Suma de MT** (v20.26, `15-adr-cantidadreal.md` §3, D-4, D-6, D-7, D-10): `numOp` + `actividad` + `recurso` + `estado='MT'`, solo los insertados **después de la frontera** por `idrelacion` (orden de inserción, no los tiempos del ESP, ADR §4.2). La frontera es la última fila de operario del recurso que sea un MD (incluida la pausa improductiva) o un FINAL de la clave, o una fila de **otra** numOp/actividad (una máquina no tiene dos actividades abiertas a la vez). Las `F` no son frontera. **No** filtra por MAC, usuario ni `wo_number` (R-34: OT fuera de la clave). Incluye MT del ciclo con `cantidadreal` negativa. No incluye el MT que se está cerrando (aún no insertado).
- **No se restan** `MD`, `NULL` (FINAL) ni `F`.
- La subconsulta recorre las filas del recurso; no consta índice por `recurso` (ADR §6.1) [C, EXPLAIN de la fase 4c-1: la subconsulta se ejecuta una vez y recorre ~9 762 filas, coste ~1 000; aceptable].
- Tipos: `datossensados.cantpliegos` y `resumenmarcajes.cantidadreal` son `int` (`02-base-de-datos.md`). Si `float()` fallara, la excepción se captura y se guarda `cantreal_original` **sin restar** y sin diagnóstico (548-549); con columnas `int` no debería ocurrir [I].
- Cuando el resultado es < 0 se escribe el diagnóstico (567-605, ver §5). **El cierre continúa sin cambios**: el negativo se guarda (README_V20_20) [C].

**Agregado FINAL** (v20.27.0, `_construir_query_agregado_final`; `15-adr-cantidadreal.md` §6.1, D-5, D-6, D-11, D-15) [C]:
```
SELECT SUM(cantidadreal), MIN(tiempoinicio), MAX(tiempofinal), SUM(duracion)
FROM resumenmarcajes WHERE actividad=? AND numOp=? AND recurso=?
  AND (estado IS NULL OR estado <> 'F')                                       (filas de operario)
  [solo OP 12345] AND idrelacion > frontera del evento                         (15 D-11)
     frontera del evento = COALESCE(MAX(idrelacion) del mismo recurso: 'F' o MD de la clave,
                           o fila de operario (no 'F') de otra numOp/actividad, 0)
```
Se calcula **después** de insertar la fila del operario, así que la incluye. Productivo: todas las filas de operario de la clave, de todos los ciclos (la última `F` es el total). Improductivo: solo el evento actual; con `15` D-14 es la fila del FINAL. No filtra por MAC, OT ni fecha. El simulado (`sql_completo`) y el real usan la misma consulta. El resultado se inserta como fila `F` con `username='SMARTFACTORY'` **sin** comprobar si es negativo y **sin** diagnóstico. Hasta v20.26 sumaba **todas** las filas de numOp+actividad, `F` anteriores incluidas, sin recurso (R-13, CR-3).

### 1.1 Variantes [C]

| Variante | Fila del operario (`estado`) | `cantidadreal` del operario | Fila `F` | Publica paro | Notas |
|---|---|---|---|---|---|
| **FINAL** | `NULL` (610) | último `cantpliegos` − ΣMT | Sí: `SUM` de las filas de operario de numOp+actividad+recurso, sin `F` (v20.27) | Sí (608) | |
| **MD** | `'MD'` | último − ΣMT | No | Sí | Los MD **nunca** se restan después |
| **MD pausa improductiva** | `'MD'`, `variable01=1` (612-617) | último − ΣMT | No | Sí | Solo MD (497-501). La UI lo fuerza (`app.js:494`) |
| **MT** | `'MT'` | último − ΣMT (MT **anteriores**) | No | **No** | También borra `datossensados` (918). Devuelve `relevo_pendiente` (927-946) |
| **Improductivo** (OP `12345`) | **Solo FINAL** (`NULL`) desde v20.27 (`15` D-14): la UI solo ofrece FINAL y oculta la pausa improductiva (`app.js`, `mostrarPanelCierreMarcajeUsuario`); el servidor rechaza MD/MT con `TIPO_CIERRE_NO_PERMITIDO` antes de leer, publicar o escribir (409). Hasta v20.26 se permitían MD y MT | Misma fórmula con `numOp=12345`, `actividad`=motivo | Sí: solo las filas de operario del **evento** en su máquina (`15` D-11, v20.27) | Sí | `pliegosIncorrectos=NULL`. ΣMT del ciclo en **su máquina** (v20.26; hasta v20.25.1, de toda la planta, R-12). Un improductivo que cruza el turno son dos eventos (`15` D-14) |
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
| Tras FINAL o MD y un nuevo inicio, el contador **se reinicia** | I | Los MD no se restan; 1.382 alertas de tipo `RESET` en `logs/mqtt_conglomerado_alertas.log`. Fase 3: los 31 N3 muestran un reinicio a ~0 al reabrir tras un hueco, y en 24 casos con secuencia completa (`d.csv`) hubo un MD/FINAL antes (§9.2) |
| Al **reenviar el inicio con la misma OP y actividad** (relevo MT), el contador se mantiene | **I** | Firmware fuera del repo (P-01). *Corregido en la fase 3*: la frase anterior ("desde la v20.19 no se ha registrado ningún negativo productivo") era falsa: el log tiene **49 negativos productivos** (Σ −5 624 588, el mayor −739 122). Pero en **11 de 12** casos que la fase 2 dejó como N3/N4 hubo un MD/FINAL entre los MT restados y el cierre (`resultados_sql/d.csv`), y en n=58 y n=227 el tramo del relevo continúa el acumulado del MT anterior: los datos apuntan a que el relevo **no** reinicia y a que el reinicio ocurre al reabrir tras un MD/FINAL (§9.2). Es inferencia sobre los datos, no confirmación del firmware |
| Si tras un MD y una nueva apertura el contador **no** se reiniciara, la nueva fila sumaría también lo producido antes del MD | ? | Consecuencia de la fórmula (los MD no se restan): **sobrevaloración**, no negativo |
| El ESP envía `-DATOS` de forma periódica aunque no produzca (p. ej. en un improductivo) | ? | Frecuencia y condiciones de envío dependen del firmware. Si no envía, el cierre ve "sin datos" (N5, N13) |
| El reloj del ESP es correcto y monótono | ? | `fechatiempo` sale del payload; el orden "última fila" depende de él (N15) |

Resumen: **acumulado o incremental** → el código trata `cantpliegos` como **acumulado** (toma la última lectura como total y resta lo ya reportado en MT) [C sobre el código, ? sobre el firmware]. `unidadesSensadasPeriodo` sería el incremento, pero **no** se usa en el cálculo [C]. **Quién lo reinicia** → nunca el backend [C]; solo el firmware puede hacerlo [?].

## 3. Ejemplos numéricos

Valores inventados. Aritmética según el código **hasta v20.25.1** [C]; comportamiento del contador según el supuesto indicado [?]. Se parte de una numOp+actividad **sin filas previas** en `resumenmarcajes`, salvo que se diga otra cosa. Con v20.26 cambian E-B (el FINAL tras reabrir da 300: el MD es frontera) y E-C (el MT de otra máquina no se resta: 0). E-A, E-A' y E-D no cambian. La fila `F` sigue la fórmula anterior hasta la iteración 2.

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
| N1 | Filas MT de **otro recurso, usuario o fecha** con el mismo numOp+actividad | Hasta v20.25.1: se restan → negativo o infravalorado. **v20.26**: los de otro recurso o de un ciclo cerrado ya no se restan; los del mismo ciclo, sí (son del mismo contador) | **C** | *Corregido en la fase 3*: no es un "único evento". El log tiene **234 entradas** (2026-09-09 → 2026-12-02). Hay MT de otro recurso en 152 improductivos, pero N1 no es el escenario dominante en ningún caso (§9) |
| N2 | Los improductivos comparten OP 12345 y motivo → **contaminación en toda la planta** | Hasta v20.25.1: negativos recurrentes. **v20.26**: la ΣMT se limita al ciclo en su máquina; 4772, 6466 y 8103 ya no se restan (`15` D-10) | C | **183 casos** dominantes (Σ −3 880 592). Los 185 negativos improductivos salen de **3 filas MT**: 4772, 6466 y 8103 (§9.1, CR-2) |
| N3 | MT → MD → reapertura de la misma OP y actividad: los MT anteriores siguen restando sobre un contador nuevo | Hasta v20.25.1: negativo o infravalorado. **v20.26**: el MD/FINAL es frontera; también un ciclo abandonado si la máquina hizo otra actividad (`15` D-10, n=172) | C (fórmula; datos: `d.csv`) / I (contador) | **31 + 11** casos (los 11 venían de N3/N4). MD/FINAL entre los MT y el cierre confirmado en 24 casos con `d.csv` (§9.2, CR-1) |
| N4 | MT → relevo: se reenvía el inicio; si el firmware reinicia el contador → (nuevo − MT) | Negativo o infravalorado | ? | P-01. **Ningún caso** confirmado en la fase 3: de los 12 N3/N4, 11 son N3 y el otro (n=172) resta un MT de hace 10 meses (§9.2) |
| N5 | Sin filas DATOS (inicio no publicado, ESP apagado o desconectado, MQTT caído) **o error de MySQL en esa lectura** (E1) | 0, tiempos = ahora, duración 0; con MT previos → negativo | C | — |
| N5b | Error de MySQL en la suma de MT (E1) | Se toma 0 → cantidad sobrevalorada | C (mecanismo) | — |
| N6 | El ESP envía una numOp o actividad distinta de la del marcaje (solo se avisa en memoria, `marcajes_estado_service.py:173-181`) | Cantidad 0 y filas huérfanas que el DELETE no borra | C (mecanismo) | — |
| N7 | Filas huérfanas en `datossensados` (DELETE fallido, DATOS después del paro, hueco tras un MT) | `tiempoinicio` antiguo → duración inflada; cantidad incorrecta si la última fila es huérfana | C (mecanismo) / I (frecuencia) | — |
| N8 | Segundo FINAL de la misma numOp+actividad (también cualquier FINAL de un improductivo) | La nueva fila `F` suma las `F` anteriores → **doble conteo acumulativo**; `duracion` crece | C (código) / ? (magnitud) | El selector de tipo de cierre tiene FINAL por defecto |
| N9 | Filas duplicadas en `datossensados` (sin UNIQUE) | **Sin efecto** en cantidad ni tiempos (se usa la última fila y MIN/MAX) | C | 774 mensajes × 2 filas en el log |
| N10 | Doble cierre concurrente del mismo marcaje | 2 filas de resumen; la segunda puede ser 0 | C (sin guarda) / I (probabilidad) | — |
| N11 | Reintento tras un cierre parcial (DELETE de `marcajeactivo` fallido) | Segunda fila `0 − MT`, tiempos = ahora | C | — |
| N12 | El ESP se reinicia en mitad de la sesión | Infravalorado; con MT previos → negativo | ? / C (no se detecta) | — |
| N13 | **Relevo sin `-DATOS` nuevos**: el MT borra `datossensados` (918) y el operario del relevo cierra antes de que llegue una lectura, o el ESP deja de enviar | `0 − ΣMT` → negativo (E-D). **Sigue igual en v20.26**: los MT son del ciclo en curso | C (mecanismo) / ? (frecuencia de envío del ESP) | R-02; caso particular de N5 |
| N14 | **MAC distinta entre el MT y el cierre siguiente**: el relevo y el retorno tras improductivo vuelven a resolver la MAC (`LIMIT 1` sin `ORDER BY`, `OR recursoalternativo`) | Lee el contador de otra MAC (o ninguno) y resta los MT del ciclo → negativo o erróneo | C (mecanismo) / ? (si hay filas ambiguas en `macdirectorio`) | §1.2; P-09. **No verificado** en la fase 3: las consultas por MAC sobre `mensajes_mqtt` se cancelaron por el volumen de la tabla. En el log, TRO PLA EC y PEG CAJ5 aparecen con 2 MAC, pero solo en improductivos de −1; no domina en ningún caso |
| N15 | **Reloj del ESP** desfasado o reiniciado, o dos lecturas en el mismo segundo: la "última" fila por `fechatiempo` no es la más reciente | Se toma un `cantpliegos` antiguo (menor) → infravalorado o negativo | C (mecanismo) / ? (firmware) | §1, §2.3 |
| N16 | **Fila `F` negativa** sin entrada en el log: el agregado suma filas negativas anteriores (de este u otro ciclo, o anteriores a v20.20) y no se comprueba | `F` < 0 aunque la fila del operario sea ≥ 0 | C | R-13; §5. Hoy solo hay **1** fila `F` negativa (2025-10, anterior al log). Lo frecuente es otra cosa: una `F` positiva pero **infravalorada**, porque incluye el negativo del operario y no se recalcula al corregirlo (§9.4, R-36) |
| N17 | **Misma OP y actividad en otra OT** (`ELEGIDA`, v20.25): los MT de la OT A se restan en el cierre de la OT B | Negativo o infravalorado. **v20.26**: solo si las dos OT se alternan en la misma máquina sin MD/FINAL entre ellas (la OT no está en la clave, ADR §3) [I: improbable] | C (mecanismo) / I (frecuencia) | R-34 |
| N18 | **Fallo parcial no transaccional**: el INSERT de la fila del operario se hace, pero el DELETE de `marcajeactivo` no (con o sin el de `datossensados`), y se vuelve a cerrar | El reintento pasa la comprobación de existencia y recalcula: sin lecturas → `0 − ΣMT`; si el primer intento fue un MT, ese MT **se resta de su propio reintento**. (Si falla el INSERT, v20.24 aborta sin borrar y el reintento recalcula igual: no da negativo por sí mismo, R-33) | C | R-01, R-33; amplía N11 |
| N19 | Doble cierre (N10) visto desde el log: el segundo cálculo ve `datossensados` ya borrado y, si el primero fue MT, su MT ya sumado | Entrada en el log aunque el segundo cierre termine en `NO_ENCONTRADO` (no se guarda) | C | §5; la UI evita el doble clic desde v20.24, el servidor no |
| N20 | Lecturas con `numOp`/`actividad` del ESP distintas de las del marcaje (N6) cuando la del marcaje no tiene filas | `0 − ΣMT` → negativo con MT previos | C (mecanismo) | N6 |

Relación con riesgos: R-02 (N1-N4, N13, N14), R-12 (N2), R-13 (N8, N16), R-35 (correcciones manuales que realimentan ΣMT), R-36 (`F` no recalculada), R-34 (N17), R-01/R-33 (N11, N18), R-03 (N5, N5b), R-04 (N7: paro "publicado" con el ESP sin parar), R-08 (N9), R-16/P-01 (N4, N12, N15). Este documento **no** propone soluciones (fase 4).

## 5. Diagnóstico de negativos: `logs/cantidadreal_negativos.log` (v20.20) [C]

Guía para leer el log en la fase 2. Este documento **no** reproduce su contenido.

**Cuándo se escribe**: en `simular_cierre_marcaje` (567-605), si `float(cantreal_calculada) < 0`, después de leer la OT fijada (paso 5 de §1.3) y **antes** de los flags, la comprobación de existencia, la publicación y los INSERT. Consecuencias:
- Una entrada **no prueba** que se guardara una fila negativa: el cierre pudo terminar en `PROTEGIDO_*`, `NO_ENCONTRADO`, `MQTT_NO_PUBLICADO`, `INSERT_RESUMEN_FALLIDO` o venir de `POST /simular-cierre`. Hay que buscar la fila en `resumenmarcajes` (§5.2).
- Un **segundo cierre** del mismo marcaje (doble envío, reintento) se calcula después de que el primero borrara `datossensados` y, si el primero fue MT, con su MT ya sumado → suele dar `0 − ΣMT` < 0 y deja entrada aunque luego acabe en `NO_ENCONTRADO`.
- **No** generan entrada: una fila `F` negativa (el agregado no se comprueba, N16); un cierre que falla antes (validación, `ERROR_BD_OT`, excepción de Optimus); el caso `float()` fallido (548-549); filas anteriores a v20.20.
- **Solo se registra la fila que se calcula** [C, fase 3]. Un **MT negativo guardado** entra después en ΣMT de todos los cierres de su numOp+actividad **sin nueva alerta sobre su origen**: los 18 MT negativos del log se guardaron; 7 aparecen restándose en 11 entradas posteriores, y 3 siguen negativos hoy (ids 9998, 10101, 10166). Un MT negativo **reduce** ΣMT y "compensa" los cierres siguientes. Si luego se **corrige a mano** a un valor ≥ 0, ΣMT sube y los cierres siguientes salen **más negativos** (§9.3). El log no registra las correcciones manuales; solo se ven al comparar las fotos de `mt_anteriores` de entradas sucesivas.
- Resultado de la fase 3 (`resultados_sql/a.csv`): de las 234 entradas, **226 se guardaron** y 8 no (5 dobles cierres N19, 2 N13, 1 N2). De las 226, **203 están corregidas a mano** y **23 siguen negativas** (n=212-234, Σ −1 408 065).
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
| `mt_anteriores.nota` | Texto fijo. Hasta v20.25.1: "no filtra recurso ni MAC". Desde v20.26: describe la regla del ciclo y avisa de que `detalle_completo` lista todos los MT de numOp+actividad, también los que **no** se restaron | 444 (464 en v20.26) |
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

- **Regla aprobada** (Pablo, 2026-12-03; `15-adr-cantidadreal.md` §2-§3, D-4…D-13): un cierre resta solo los MT de la misma OP + actividad + recurso registrados después del último MD/FINAL de esa clave o de la última fila de otra actividad en la máquina. Sin truncar a 0 (R-S4). **Implementada en v20.26.0** (iteración 1). El texto de la regla en el diagnóstico está en `cierres_service.py:445-448`.
- La fila `F` (`15` D-5, D-6, D-11, D-15) e improductivos solo con FINAL (`15` D-14): **implementados en v20.27.0** (iteración 2).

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

## 9. Causa raíz (fase 3, 2026-12-03)

Fuentes: copia local del log (234 entradas, 2026-09-09 → 2026-12-02; fase 2) y consultas SQL de solo lectura que ejecutó el usuario: `a` (¿se guardó cada entrada?), `b` (negativos de hoy), `d` (secuencia de resúmenes de 11 OP+actividad), `e` (MT anómalos) y `f`. Las consultas `c`/`c2` (MAC y reinicios en `mensajes_mqtt`) **se cancelaron** por el volumen de la tabla: **la MAC por mensaje no se ha verificado** (N14 queda [?]). Cifras reproducibles con los scripts de `.trabajo-ia/cantidades-negativas/` (carpeta fuera de Git); detalle en `auditoria/2026-12-03-cantidades-negativas.md`. Este apartado **no** propone soluciones: fija causas y requisitos (§9.6) para el ADR de la fase 4.

Total: **234 casos, Σ −9 505 182**. Cada caso se asigna a **un** escenario dominante (fase 2). Las causas de datos u operación (CR-4, CR-5) son **concausas**: se solapan con las de código y no se suman a ellas.

### 9.1 Enunciado

| CR | Tipo | Mecanismo | Escenarios | Casos | Σ | % casos | % Σ | Nivel |
|---|---|---|---|---|---|---|---|---|
| **CR-1** | Código | ΣMT **no acotada al ciclo** en productivos: `_construir_query_suma_mt_anterior` (`cierres_service.py:351-358`) suma todos los MT de numOp+actividad y la resta (544-549). Cuando un MD/FINAL cierra el ciclo y la reapertura arranca un contador nuevo, los MT del ciclo anterior se restan de un contador que ya no los contiene | N3 (31), N3/N4 (12: 11 N3 + n=172) | 43 | −5 079 738 | 18,4 % | 53,4 % | C (fórmula y secuencia en `d.csv` para 24 casos) / I (los 18 N3 sin `d.csv`, por el reinicio visible en el log) |
| **CR-2** | Código | ΣMT por **clave compartida en improductivos**: misma consulta; con OP 12345 + motivo, un MT de cualquier recurso y fecha se resta en todos los cierres posteriores de la planta | N2 | 183 | −3 880 592 | 78,2 % | 40,8 % | C |
| **CR-3** | Código | **Agregado `F` sin filtro** (`cierres_service.py:870-876`, insert 907-914): suma todas las filas, incluidas las `F` anteriores y los negativos del operario; no se comprueba ni se recalcula | N16, R-13 | 1 fila `F` negativa hoy (anterior al log), 0 en el log | −279 069 | — | — | C |
| **CR-4** | Datos / operación | **Pliegos contados durante un improductivo**: MT 6466 (`12345·CAMBIO`, 65 498 pliegos en 8 h) y MT 8103 (`12345·MANTO`, 124 915), más MT 4772 (`12345·COMIDA`, 1). Siguen en la tabla y alimentan CR-2 | Concausa de N2 (+2 N19 improductivos) | 185 | −3 880 594 | 79,1 % | 40,8 % | C (filas, `e.csv`) / I (si 8103 es una fila manual, ver CR-5) |
| **CR-5** | Datos / operación | **Correcciones manuales que realimentan ΣMT**: corregir a ≥ 0 un MT que se guardó negativo sube ΣMT de los cierres posteriores | Concausa de N3/N3-N4 (3) y N2 (5) | 8 | −1 423 870 | 3,4 % | 15,0 % | C (aritmética de las fotos del log) |
| Menor | Código (mitigado) | **Doble o triple cierre** del mismo marcaje: guarda solo en la UI desde v20.24; ninguno se guardó | N19 | 5 | −19 597 | 2,1 % | 0,2 % | C |
| Menor | Operación / [?] | **Sin lecturas** en `datossensados` al cerrar (`0 − ΣMT`); ninguno se guardó | N13 | 2 | −357 119 | 0,9 % | 3,8 % | C (efecto) / ? (causa en n=21) |
| Menor | Código | **Error de MySQL** en la lectura del cálculo (E1, R-03): se usa 0 sin avisar | N5(E1) | 1 | −168 136 | 0,4 % | 1,8 % | C |

Los casos dominantes suman 43 + 183 + 5 + 2 + 1 = **234** y −9 505 182. Además hay **38 filas negativas anteriores al log** (Σ −3 925 635), sin diagnóstico (§9.5).

### 9.2 N3 frente a N4 (`d.csv`)

Para cada entrada productiva cuya OP+actividad está en `d.csv` se comprobó si hubo un MD o un FINAL (fila de operario, no `F`) **después** de alguno de los MT restados y **antes** del cierre negativo. Hay 28 entradas cubiertas:

| Escenario (fase 2) | Resultado | Casos | Σ |
|---|---|---|---|
| N3/N4 | Todos los MT restados terminaron antes de un MD/FINAL → **N3** | 9 | −1 222 781 |
| N3/N4 | Un MT antes de un MD/FINAL y otro dentro del ciclo (n=58, n=59) → **N3**. Su MT del ciclo es el que se **corrigió a mano** (CR-5) | 2 | −201 913 |
| N3/N4 | n=172 (47250·D-ARR-F): resta un único MT del **2026-01-16** (866) sin ningún MD/FINAL registrado después; el cierre es del 2026-11-15. Ciclo abandonado sin parada [I] (¿relevo perdido? R-22); **no** es un reinicio del firmware dentro del ciclo | 1 | −541 |
| N3 | MD/FINAL confirmado | 13 de 31 | −1 929 530 |
| N13, N19 (n=109-111) | También restan MT de antes de un MD/FINAL | 3 | −5 238 |

- **N4 confirmados: 0** [I]. Los 12 N3/N4 se reclasifican: **11 N3 [C]** y 1 N3 de ciclo abandonado [I]. Los otros 18 N3 no tienen secuencia en `d.csv`; siguen como N3 [I] por la firma del log (cola con el acumulado antiguo, hueco y reinicio a ~0).
- **Prueba de dominancia**: con solo los MT posteriores a la última parada ("ΣMT del ciclo"), **27 de las 28** entradas cubiertas dan ≥ 0. La excepción es n=172.
- **Valores corregidos a mano** en esas entradas (20 corregidas): en 10 (n=38, 80, 86, 88, 90, 93, 96, 98, 181, 185) se **aproximan** a `original − ΣMT del ciclo`, con diferencias de 102 a 3 202 pliegos. En las otras 10 no: n=55, 56, 58, 59, 108 y 180 son mayores; n=112 es menor (5 381 frente a 146 238); en n=136, 172 y 174 el corregido es el **mismo número sin el signo**. El criterio de corrección es **[?]** (P-22).

### 9.3 Efecto de las correcciones manuales (CR-5) [C]

Se compararon el valor que escribió el código (entradas MT del log) con el que aparece en las fotos de `mt_anteriores` de entradas posteriores y con el valor actual (`d.csv`, `e.csv`, `a.csv`). **9 MT cambiaron después de guardarse**, todos de negativo a ≥ 0: 7312, 7313, 7658, 7784, 7860, 8095, 9355, 9367 y 9393. De los 18 MT negativos del log, **15 están corregidos** hoy (los otros 6 corregidos no aparecen en fotos posteriores) y 3 siguen negativos. Recalculando cada entrada con los valores originales del código:

| Entradas | Corrección previa | Calculado | Sin la corrección |
|---|---|---|---|
| n=58 (FINAL 51203·D-TIR-L, 2026-10-12) | 7312: −29 873 → 255 996, **el mismo día**, entre n=55 (05:58) y n=58 (13:07) | −125 519 | **+160 350** |
| n=59 (MT 51223·D-TIR-L2, 2026-10-12) | 7313: −2 394 → 239 870 | −76 394 | **+165 870** |
| n=112 (FINAL 51228·D-TIR-L, 2026-10-26) | 7658, 7784, 7860 (Σ −111 955 → 497 186), entre n=98 y n=112 | −597 427 | **+11 714** |
| n=211, 221, 222, 231, 234 (FINAL `12345·MANTO`, 2026-11-26 → 12-02) | 9355: −124 915 → 0, entre n=178 (2026-11-16) y n=211 | −124 915 … −124 884 | 0 … +31 |

- **8 negativos (Σ −1 423 870) no habrían existido sin una corrección anterior**: 3 productivos (−799 340) y 5 improductivos (−624 530).
- Caso MANTO: el MT n=178 (9355) se guardó como −124 915 y **neutralizó** la fila 8103 (ΣMT = 124 915 + 0 − 124 915 = 0). Entre el 16 y el 26 de noviembre no hubo negativos MANTO en el log. Al corregir 9355 a 0, ΣMT volvió a 124 915 y reaparecieron.
- Las filas MT improductivas **4772, 6466 y 8103 siguen en la tabla** con 1, 65 498 y 124 915. Explican el 100 % de los negativos improductivos: 142, 25 y 18 entradas.
- **Filas que este código no puede escribir** [C]: el INSERT usa `MIN/MAX(fechatiempo)` (551-552), así que `tiempofinal ≥ tiempoinicio` siempre. Hay MT con `tiempofinal < tiempoinicio`: **8103** (2026-10-26, la contaminante MANTO) y 2136 y 2866 (2026-05/06, productivos, anteriores al log). Son filas creadas o editadas a mano [I]. `usuarioFinalizacion` es `NULL` en todas: **las correcciones no dejan rastro** de quién ni cuándo (R-35).
- Mecanismo general [I]: la fórmula supone que cada MT guarda la **lectura acumulada** del contador menos los MT anteriores. Una corrección que pone en un MT la producción "real" del tramo rompe esa suposición para los cierres siguientes del mismo ciclo, y también para los de ciclos posteriores (CR-1).

### 9.4 Fila `F` (CR-3) [C]

Recalculadas con `d.csv`:
- **F 7329** (51203·D-TIR-L) = 474 843 = 64 082 + 137 067 + 143 217 + 255 996 **− 125 519**. Incluye el negativo de n=58. La fila del operario se corrigió después a 162 445, pero la `F` no se recalculó: con el valor corregido serían 762 807.
- **F 8115** (51228·D-TIR-L) = 2 204 681. Incluye la `F` anterior 7905 (1 004 820), **doble conteo** (R-13), y la fila del operario con −597 427 (n=112, corregida después a 5 381).
- **F 10115** (51831·D ARR) = 140 409. Incluye la `F` anterior 10094 (626) y el −148 960 de n=227, que sigue negativo.
- **F 7029** (51146·D-TIR-F2) suma la `F` 6991 (2 702) dos veces.

Una `F` negativa es rara (1 fila hoy). Lo habitual es una **`F` positiva pero falseada**: arrastra los negativos y las `F` anteriores, y las correcciones de las filas de operario no le llegan (R-36). No se sabe si las `F` afectadas se exportaron al ERP (P-05) [?]. `F 7847` no cuadra ni con los valores originales ni con los corregidos (difiere en 91 986 = MT 7552): ¿corrección manual de la `F`? [?].

### 9.5 Negativos fuera del log (`b.csv`)

- Hoy hay **61 filas** con `cantidadreal < 0`, Σ **−5 333 700**.
- **23** son exactamente las 23 entradas del log que siguen negativas (coinciden mes, estado, tipo y Σ −1 408 065).
- Las otras **38** (Σ −3 925 635) son **anteriores al log** (`tiempofinal` de 2025-10 a 2026-08): 1 `F`, 15 FINAL, 17 MD y 5 MT. **Todas productivas**: no queda ningún negativo improductivo anterior al log [I: puede que se corrigieran a 0, como los 164 del log].
- **1 fila `F` negativa** (2025-10, −279 069). Ese mes tiene además un MD y un FINAL con **el mismo valor**; patrón sin explicar [?].
- Relación con los mecanismos [I]: el perfil (MD/FINAL/MT productivos) es el de CR-1, y 2136 y 2866 (MT de 2026-05/06 con `fin < inicio`) indican correcciones manuales también antes del log (CR-5). Sin diagnóstico no se puede probar.

### 9.6 Requisitos para la solución (entrada del ADR de la fase 4; **no** eligen opción)

| R-S | Requisito | Origen |
|---|---|---|
| R-S1 | **Ámbito de los MT restados**: un cierre no debe restar MT de un ciclo ya cerrado por MD/FINAL ni de otro recurso, otra OT o una fecha ajena. Hay que definir "ciclo" con datos que se persistan (hoy no hay id de sesión, §7). La definición debe cubrir el ciclo abandonado sin parada (n=172) | CR-1, CR-2, N17, R-34 |
| R-S2 | **Improductivos**: un improductivo no debe heredar pliegos de otros improductivos de la planta. La regla para los pliegos contados **durante** un improductivo es una decisión de negocio pendiente (P-21) | CR-2, CR-4 |
| R-S3 | **Correcciones manuales**: corregir una fila no debe cambiar el resultado de otros cierres sin que se vea. La regla debe decir qué valor manda en un MT corregido y cómo se registra la corrección (quién, cuándo, valor anterior) | CR-5, R-35 |
| R-S4 | **No ocultar errores** (README_V20_20): nada de truncar a 0 en silencio. Un resultado anómalo (negativo, sin lecturas, error de MySQL) debe seguir siendo visible y distinguible | §7, E1, N13 |
| R-S5 | **Fila `F` y ERP**: decidir su alcance (P-16) y qué pasa con ella cuando se corrige una fila de operario; valorar el doble conteo de `F` anteriores; saber quién la consume antes de cambiarla (P-05) | CR-3, R-13, R-36 |
| R-S6 | **Compatibilidad histórica**: el cambio no debe reescribir filas históricas (61 negativas, 203 corregidas). Hay que fijar qué pasa con los ciclos abiertos en el momento del despliegue y con las 3 filas contaminantes (4772, 6466, 8103) | §9.3, §9.5 |
| R-S7 | **Verificación con datos históricos**: reproducir las 234 entradas del log con la regla nueva y compararlas con el valor actual y con las correcciones manuales. Esperado mínimo: 27 de 28 casos de §9.2 ≥ 0; improductivos según P-21. Las pruebas `caracterizacion` solo cambian con la decisión aprobada | §9.2, `11-pruebas.md` |
| R-S8 | **No reintroducir** los menores: doble cierre (N19, guarda solo en la UI) y error de MySQL tomado como 0 (E1, R-03) | Menores |

### 9.6.1 Estado tras la iteración 1 (v20.26.0, 2026-12-03)

| CR | Estado |
|---|---|
| CR-1 | **Mitigado**: frontera MD/FINAL de la clave y, para el ciclo abandonado, fila de otra actividad en la máquina (`15` D-10) |
| CR-2 | **Mitigado**: la ΣMT de un improductivo se limita al ciclo en su máquina (`15` D-7) |
| CR-3 | **Mitigado en v20.27.0** (iteración 2): la `F` excluye las `F` anteriores, filtra `recurso` y se recalcula desde las filas de operario; la de un improductivo es su evento. Las `F` históricas no se reescriben (`15` D-8) |
| CR-4 | 4772, 6466 y 8103 siguen en la tabla (`15` D-8), pero ningún cierre futuro las resta (`15` D-10) |
| CR-5 | Fuera del ciclo en curso, las correcciones ya no influyen. Dentro de él siguen influyendo: aceptado (`15` D-13) |
| E1 | Sin cambios (proyecto de cierres pendientes, `15` D-12) |

Verificado con pruebas en `sqlite3` (`tests/test_cantidadreal_ciclo.py`) y con la equivalencia frente a `simular_regla.py` (233/234 entradas del log ≥ 0; 28/28 de §9.2). **Validado en MySQL** (fase 4c-1) [C]: los 6 casos y la consulta literal dan lo esperado; `actividad`, `estado` y `recurso` usan `utf8mb3_general_ci` PAD SPACE (sin distinguir mayúsculas ni espacios finales) y no hay variantes de escritura; la subconsulta se ejecuta una vez y recorre ~9 762 filas (coste ~1 000). La `F` de la iteración 2 está probada en `sqlite3` y frente a `agregado_f` de la simulación, **no** en MySQL (fase 4c-2).

### 9.7 Queda sin verificar [?]

- N14 (MAC distinta): sin MAC por mensaje (consultas `c`/`c2` canceladas). Opcional: repetir `c2` para **un** caso, con índice por `fechatiempo` y una ventana de pocos minutos alrededor del reinicio.
- Firmware (P-01): el reinicio al reabrir tras MD/FINAL y la continuidad en el relevo son inferencias sobre los datos.
- n=21 (N13): el ESP enviaba `50921·D-TIR-L2` hasta las 14:09:34 (`f.csv`, 2 592 mensajes, máximo 1 779 676), pero `datossensados` estaba vacío al cerrar a las 14:09:45. No se sabe por qué.
- Criterio de las correcciones manuales (P-22) y si las filas 8103, 2136 y 2866 son manuales (P-23).
- Si se exportaron `F` con negativos o desactualizadas (P-05).
