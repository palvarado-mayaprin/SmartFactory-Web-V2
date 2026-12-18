# 15 — ADR: corrección del cálculo de `cantidadreal` (fase 4a)

> **Estado: APROBADO (2026-12-03). P-31 respondida (D-15) y D-14 añadida el 2026-12-03.**
> - Es la aprobación que exige `CLAUDE.md` para tocar un cálculo de producción.
> - Pablo respondió P-21…P-30 (D-4…D-13, §2).
> - **Iteración 1: implementada (`f106b99`, v20.26.0), revisada (fase 4c-1: APTA CON MENORES) y validada en MySQL** (`resultados_sql/4c1_*.csv`: los 6 casos y la consulta literal dan lo esperado; EXPLAIN: la subconsulta se ejecuta una vez y recorre ~9 762 filas, coste ~1 000).
> - **Iteración 2 implementada en v20.27.0** (fase 4b-2, 2026-12-03): fila `F` (§6.1, bloques 2 y 3), `pliegosIncorrectos` de la `F` con `recurso`, improductivos solo con FINAL (D-14) y menores N-1, N-2, N-3 y N-6 de la 4c-1. Revisión independiente hecha (fase 4c-2, 2026-12-03): APTA CON MENORES, corregidos en `0ccfe24`.
>
> Base: `2fd625b` (fase 3), v20.25.1. Líneas = `services/cierres_service.py` **de v20.25.1** salvo que se indique otro archivo; en v20.26.0 las posteriores a la 351 se desplazan entre +17 y +24. Causa raíz y requisitos R-S1…R-S8: `05-cantidadreal.md` §9. Cifras reproducibles con `.trabajo-ia/cantidades-negativas/simular_regla.py` (carpeta fuera de Git). Sin nombres de usuario.

## 1. Contexto

- **Problema** (`05` §9.1): 234 entradas del log de negativos (2026-09-09 → 2026-12-02, Σ −9 505 182) y 61 filas negativas hoy. Tres causas de código:
  - **CR-1**: la ΣMT no se acota al ciclo (43 casos, 53,4 % de Σ).
  - **CR-2**: la clave `12345 + motivo` es compartida por todas las máquinas (183 casos, 40,8 %).
  - **CR-3**: el agregado `F` no tiene filtro: incluye las `F` anteriores y no se recalcula.
- **Concausas de datos**: CR-4 (pliegos contados en improductivos: filas 4772, 6466 y 8103) y CR-5 (correcciones manuales que realimentan la ΣMT).
- **Fórmula actual** [C] (`05` §1):
  - Operario: `cantidadreal = última cantpliegos − SUM(cantidadreal de TODOS los MT de numOp+actividad)` (540-549; SQL 351-358).
  - Fila `F`: `SUM(cantidadreal)` de **todas** las filas de numOp+actividad, `F` incluidas (870-876).

### 1.1 Contexto de negocio (Pablo, 2026-12-03) [C]

- Litográfica (cajas). **OP** = pedido confirmado. Una **actividad** se identifica por **OP + actividad + máquina (recurso)**.
- Una actividad se cierra en un turno (**FINAL**) o continúa:
  - **MD** (máquina detenida): la máquina se para. Al reabrir, el contador del sensor vuelve a empezar. Lo sensado se guarda tal cual.
  - **MT** (máquina trabajando): solo cambia el operario. La máquina y su contador siguen.
- Puede haber varios MT y MD. El último operario marca **FINAL**. Después de su INSERT se calcula el total y se inserta la fila resumen **`F`**, que resume **todo** lo realizado en la actividad.

## 2. Decisiones de negocio aprobadas (Pablo, 2026-12-03)

Entran como **decisiones**, no como opciones.

| D | Decisión | Responde a |
|---|---|---|
| **D-4** | **Resta de MT**: un cierre (FINAL, MD o MT) resta **solo** los MT de la **misma OP + actividad + recurso** registrados **después del último MD o FINAL** de esa misma clave | P-24a |
| **D-5** | **Reapertura**: si una actividad con FINAL se reabre (misma OP, actividad y máquina, aunque sea meses después), **es la misma actividad** y su total sigue sumándose. La nueva `F` = Σ de **todas las filas de operario** (FINAL, MD, MT) de la clave, **sin** las `F` anteriores, así que la última `F` siempre es el total acumulado. Vale para los **productivos**; los improductivos siguen D-11 (P-28). La resta de MT sigue D-4: tras un FINAL la máquina se detuvo, así que los MT anteriores no se restan | P-24b, P-28 |
| **D-6** | **Recurso en la clave**: la misma OP + actividad puede trabajarse en dos máquinas a la vez. La máquina forma parte de la clave en D-4 y en la `F` | P-24c |
| **D-7** | **Improductivos**: mismas reglas, con la clave OP `12345` + motivo + recurso. El improductivo guarda **lo que contó la máquina durante él**, **sin aviso** de ningún tipo | P-21 |
| **D-8** | **Correcciones manuales**: Pablo corrige `resumenmarcajes` a mano **sin un criterio fijo**. Editó a mano las filas 8103, 2136 y 2866. Las 61 filas negativas **no se corrigen** hasta verificar la solución. La referencia de verificación es la **regla nueva**, no las correcciones manuales | P-22, P-23, P-25 |
| **D-9** | **Consumidores de la `F`**: *"Solo toma la última."* No suman varias `F`. D-5 es compatible: la última `F` es el total. Por qué clave: D-15 | P-26 |
| **D-10** | **Corte de ciclo por la máquina**: *"Una máquina no podrá tener dos actividades distintas abiertas a la vez."* Una fila de operario de **otra clave** (otra OP o actividad) en el **mismo recurso**, insertada después de un MT, también es **frontera** de la ΣMT | P-27 |
| **D-11** | **`F` de improductivos**: *"Para los improductivos no se debería sumar ningún trabajo anterior; solo debe tomarse en cuenta la cantidad sensada durante esa actividad."* La `F` de un improductivo (OP `12345`) suma **solo las filas de operario del evento actual**, no el histórico del motivo. La fila de operario sigue D-4/D-10. Para los productivos, D-5 sin cambios | P-28 |
| **D-12** | **Error de MySQL en el cálculo (E1)**: Pablo **no** quiere rechazar el cierre. Quiere que el operario pueda cerrar, que el marcaje quede en una tabla de **cierres pendientes** con los datos necesarios, que el sistema **reintente** y que, mientras tanto, se siga el **procedimiento MQTT normal** (paro) para que el contador se reinicie. **Fuera del alcance de la fase 4**: es un proyecto aparte (fase 5, con su ADR; `10` §5). Hasta entonces E1 se comporta como hoy (R-03) | P-29 |
| **D-14** | **Improductivos solo con FINAL** (2026-12-03): un marcaje improductivo (OP `12345`) **solo** se cierra con **FINAL**, en la pantalla y en el servidor (`modo` `TIPO_CIERRE_NO_PERMITIDO`, 409). Un improductivo que cruza el turno queda como **dos eventos** (aceptado). Las `F` de improductivos **se suman** en los reportes. La pausa improductiva sigue siendo un MD de la actividad **productiva**; sobre un improductivo, el botón de pausa se oculta (Pablo, 2026-12-03) | — |
| **D-15** | **Clave de la última `F`** (2026-12-03): los consumidores toman la última `F` **por OP + actividad + máquina**. Encaja con D-6; no hay que adaptar ningún consumidor | P-31 |
| **D-13** | **Correcciones dentro del ciclo en curso**: *"De acuerdo."* Se acepta que corregir a mano un MT de un ciclo abierto cambie el cierre siguiente. Sin registro de correcciones por ahora; R-35 sigue como riesgo conocido | P-30 |

Se mantiene **R-S4**: **no se trunca a 0**. El diagnóstico de negativos (v20.20, `05` §5) sigue activo.

## 3. Regla resultante

Clave **K** = `numOp + actividad + recurso` (D-6; para improductivos, `12345 + motivo + recurso`, D-7).

```
frontera(K)      = idrelacion máximo entre (filas de operario, 0 si no hay):
                     · los MD y FINAL de K                                          (D-4)
                     · cualquier fila de otra clave en el mismo recurso             (D-10)
ΣMT del ciclo(K) = SUM(cantidadreal) de los MT de K con idrelacion > frontera(K)
cantidadreal     = última cantpliegos − ΣMT del ciclo(K)        (FINAL, MD y MT; sin truncar)

F (solo FINAL; se calcula después del INSERT del operario, como hoy, así que lo incluye)
  productivo   (D-5)  = SUM de las filas de operario de K (FINAL, MD, MT), sin filas 'F'
  improductivo (D-11) = SUM de las filas de operario de K posteriores a la frontera del evento:
                        idrelacion máximo entre las 'F' y MD de K y las filas de operario de
                        otra clave en el mismo recurso
```

- **Frontera del evento improductivo**: usa la `F` anterior en lugar del FINAL anterior. Cuando se calcula el agregado, el FINAL actual ya está insertado y el código no conoce su `idrelacion` (`dtbSmartFactory` solo devuelve `"Operación exitosa"`). Cada FINAL va seguido de su `F` (907-914), así que la `F` anterior marca el final del evento anterior. Si aquel INSERT de la `F` falló (no se comprueba, R-01), el corte lo da la fila de otra clave que casi siempre hay entre dos eventos (D-10). Riesgo residual en §8.5.
- **D-14** sustituye la discusión del MD/MT dentro de un improductivo: cada evento es **un único marcaje** cerrado con FINAL, así que su `F` = la fila del FINAL. La frontera del evento se mantiene por robustez frente a las filas históricas con MD/MT (con un MT histórico en el evento, la `F` = MT + FINAL = la última lectura del contador).
- No cambia la lectura de `datossensados` (última `cantpliegos`, tiempos), que ya filtra por MAC.
- **OT** (`wo_number`): **no** forma parte de la clave. La definición de negocio de actividad (§1.1) no la incluye. N17 (R-34) solo persiste si dos OT de la misma clave se alternan sin MD/FINAL entre ellas [I: improbable].

### 3.1 Ejemplo de 5 turnos (misma máquina)

| Turno | Cierre | Contador al cerrar | Hoy (código actual) | Regla nueva |
|---|---|---|---|---|
| 1 | MT | 500 | 500 | 500 |
| 2 | MT | 1 200 | 1 200 − 500 = 700 | 700 |
| 3 | MD | 1 800 | 1 800 − 1 200 = 600 | 600 |
| 4 | MT (contador desde 0 tras el MD) | 400 | 400 − 1 200 = **−800** | 400 (frontera = turno 3) |
| 5 | FINAL | 900 | 900 − (500 + 700 − 800) = **500** | 900 − 400 = 500 |
| `F` | — | — | Σ de todo, `F` anteriores incluidas: 500+700+600−800+500 = **1 500** (+ `F` previas) | 500+700+600+400+500 = **2 700** |

⚠️ **Discrepancia con el prompt de la fase 4a** [C, aritmética del código]: el prompt daba **−700** para el turno 5 "hoy". El código actual da **500**, porque el MT negativo del turno 4 (−800) entra en la ΣMT y la compensa (`05` §5). Solo sale −700 si el turno 4 **se corrige a mano** a 400 antes del turno 5: 900 − (500+700+400) = −700. Es el mecanismo CR-5. Las pruebas usarán los dos valores, cada uno con su supuesto (§8.1). La columna "Regla nueva" coincide con la del prompt.

## 4. Hechos del código que fija la regla [C]

### 4.1 Filas de operario y fila `F`

| Fila | `estado` | `username` | Dónde se escribe |
|---|---|---|---|
| Operario FINAL | `NULL` | el del operario | `insert_usuario_estado = "NULL" if tipo_cierre == "FINAL"` (610); INSERT 613-625 |
| Operario MD | `'MD'` (con `variable01=1` si es pausa improductiva) | operario | 610, 612-617 |
| Operario MT | `'MT'` | operario | 610, 621-625 |
| Resumen | `'F'` | `'SMARTFACTORY'` | 907-914 (texto de la simulación en 648-653) |

- **Fila de operario** = `estado IS NULL OR estado <> 'F'`. Es el criterio que ya usa `_construir_query_suma_pliegos_incorrectos` (49-55), aprobado el 2026-11-14 (`10` §4). Se reutiliza; no se identifica por `username`.
- **Frontera de la clave** = `estado IS NULL OR estado = 'MD'`. La pausa improductiva (MD con `variable01=1`) también es frontera: es un MD y la máquina se detiene (§1.1).
- **Frontera de la máquina** (D-10) = cualquier fila de operario de otra clave con el mismo `recurso`. La premisa de D-10 la impone ya la apertura [C]: rechaza abrir si hay un marcaje activo con el mismo `recurso` o `topic` (`persistencia_marcajes_service.py:165-180`; `marcajes_service.py:46-85`). La validación no es transaccional (R-06).
- El código solo escribe `NULL`, `MD`, `MT` y `F`. [?] Las filas manuales podrían tener otros valores. Con estos filtros, un `estado` desconocido no es frontera, no se resta y entra en la `F` (no es `'F'`). Se comprueba con `g.csv` (§7).

### 4.2 Cómo ordenar "después del último MD/FINAL": por `idrelacion`

`resumenmarcajes.idrelacion` es `int PK AI` (`02-base-de-datos.md`, esquema). Cada cierre inserta su fila de operario (846) **después** de calcular su ΣMT (542), así que el orden de `idrelacion` es el **orden en que se cerraron** los marcajes.

| Criterio | Evidencia en los datos | Veredicto |
|---|---|---|
| `tiempoinicio`/`tiempofinal` | Salen de `MIN/MAX(datossensados.fechatiempo)` (551-553), que es el **reloj del ESP** (N15). En los relevos **se solapan**: 9356 (MT) empieza a las 06:21:13 y 9340 (MD) termina a las 06:21:22; 7846 (FINAL) empieza a las 01:30:05 y 7845 (MT) termina a las 01:30:41; 8106 (FINAL) empieza a las 13:58:59 y 8095 (MT) termina a las 14:00:11; 7578 (MD) empieza a las 06:02:04 y 7552 (MT) termina a las 06:03:01 (`d.csv`). Además, las ediciones manuales dejan `tiempofinal < tiempoinicio` (8103, 2136, 2866; D-8) | **Descartado**: con tiempos solapados o editados, "después de" no es fiable |
| `idrelacion` | Monótono por inserción e independiente de los tiempos y de las ediciones de valores. 8103 (editada a mano) tiene un id entre 8095 (MT cerrado el 26-10 a las 14:00) y 8106 (FINAL cerrado el 26-10 a las 17:56), coherente con sus tiempos (26-10, 17:56-17:58): se insertó en su momento y después se editó [I] | **Elegido** |

- Límite: si alguien **inserta a mano** una fila con fecha antigua, su `idrelacion` será alto y contará como reciente. No consta que ocurra (D-8 habla de ediciones). Riesgo residual §8.5.
- La frontera se busca solo en filas ya insertadas, de modo que no incluye el cierre en curso.
- Los cierres concurrentes de **otra** clave no interfieren. Dos cierres concurrentes de la **misma** clave son N10/N19 y no cambian (R-S8).

## 5. Opciones

| | Opción | Qué cambia | Esquema | Simplicidad | Riesgo | Compatibilidad |
|---|---|---|---|---|---|---|
| **A** | **Solo SQL**: añadir `recurso` y la frontera por `idrelacion` a `_construir_query_suma_mt_anterior` (351-358) y al agregado `F` (870-876, más su texto en 642-645) | 2 consultas (3 con `pliegosIncorrectos`, §6.1) y la firma de 2 helpers | **Ninguno** | Alta: ~25 líneas | Bajo: mismo orden de efectos y mismas conexiones. Una subconsulta más por cierre, sobre la PK | Inmediata: solo lee filas persistidas, así que vale también para los ciclos abiertos al desplegar (§8.3) |
| **B** | **Id de ciclo persistido**: columna nueva en `marcajeactivo` y `resumenmarcajes`. Se asigna al abrir (nuevo ciclo, salvo relevo y retorno) y la resta filtra por él | Apertura, relevo (que hoy vive en el navegador, R-22), retorno tras improductivo, cierre y pruebas de apertura | **2 migraciones** en `smartfactory` | Baja | Medio-alto: toca la apertura y el relevo del navegador; un relevo mal enlazado abre un ciclo nuevo y vuelve a dar sobrevaloración o negativos | Las filas históricas tienen `NULL` y necesitan un respaldo, que sería la opción A |
| C1 | Como A, pero con la frontera **por tiempos** | Igual que A | Ninguno | Alta | **Alto**: tiempos solapados y editados (§4.2) | — |
| C2 | Como A, pero **leer las filas de K y calcular en Python** (función pura) | Consulta de filas + función | Ninguno | Media | Bajo. Cambia la forma de la respuesta del doble de la ΣMT (`preparar`, `tests/test_cierre_marcaje.py:14-23`, 26 usos en 3 archivos) y lee más filas. Su ventaja (probar la regla ejecutándola) también se consigue con A (§6) | Igual que A |
| C3 | **Detectar el reinicio del contador** en `datossensados` (caída de `cantpliegos`) | Cálculo | Ninguno | Baja | Alto: depende del firmware (P-01), y `datossensados` se borra en cada cierre (918) | — |
| C4 | **Guardar la lectura bruta** del contador en cada MT (columna nueva) y restar solo la del último MT del ciclo | Cierre | 1 migración | Media | Medio: sigue necesitando la frontera de A para saber qué MT pertenece al ciclo | Filas históricas sin dato |

**B** resolvería además el "ciclo abandonado" si la apertura de un ciclo nuevo se marcara explícitamente. Con D-10, la opción A también lo resuelve sin migración (§7), así que B queda descartada.

## 6. Recomendación: **opción A** (solo SQL, frontera por `idrelacion`)

Es la más simple que cumple D-4…D-11, sin migración, y la simulación la respalda (§7). La semántica de la SQL se **prueba ejecutándola**: el doble de BD ya acepta respuestas *callable* (`tests/conftest.py:92, 102-103`). Una prueba puede dirigir las consultas y los INSERT de `smartfactory.resumenmarcajes` a `sqlite3` en memoria (biblioteca estándar, `ATTACH ':memory:' AS smartfactory`) y encadenar cierres reales con `ejecutar_cierre_marcaje_real`, sin cambiar `conftest.py` ni `preparar` (§8.1). Diferencia de dialecto que hay que tener en cuenta: en producción, `actividad`, `estado` y `recurso` usan `utf8mb3_general_ci` **PAD SPACE**, que no distingue mayúsculas ni espacios finales, y no hay variantes de escritura [C: fase 4c-1, `resultados_sql/4c1_*.csv`]; `numOp` es `int`. SQLite sí los distingue. Las pruebas usan valores exactos.

### 6.1 Consultas propuestas

`dtbSmartFactory` no admite parámetros (`02` §1). Se sigue el patrón actual: f-strings con `limpiar_sql` (R-15, M-08).

```sql
-- ΣMT del ciclo  (_construir_query_suma_mt_anterior(num_op, actividad, recurso)) · D-4, D-6, D-7, D-10
SELECT SUM(cantidadreal)
FROM smartfactory.resumenmarcajes
WHERE actividad = '{actividad}' AND numOp = '{num_op}' AND recurso = '{recurso}'
  AND estado = 'MT'
  AND idrelacion > COALESCE((
        SELECT MAX(p.idrelacion) FROM smartfactory.resumenmarcajes p
        WHERE p.recurso = '{recurso}'
          AND (p.estado IS NULL OR p.estado <> 'F')
          AND (   (p.numOp = '{num_op}' AND p.actividad = '{actividad}'
                   AND (p.estado IS NULL OR p.estado = 'MD'))
               OR p.numOp <> '{num_op}' OR p.actividad <> '{actividad}')), 0)

-- Agregado F productivo (real 870-876 y texto simulado 642-645) · D-5, D-6
SELECT SUM(cantidadreal), MIN(tiempoinicio), MAX(tiempofinal), SUM(duracion)
FROM smartfactory.resumenmarcajes
WHERE actividad = '{actividad}' AND numOp = '{num_op}' AND recurso = '{recurso}'
  AND (estado IS NULL OR estado <> 'F')

-- Agregado F improductivo (num_op == OP_IMPRODUCTIVO, línea 30) · D-11: añade la frontera del evento
  AND idrelacion > COALESCE((
        SELECT MAX(p.idrelacion) FROM smartfactory.resumenmarcajes p
        WHERE p.recurso = '{recurso}'
          AND (   (p.numOp = '{num_op}' AND p.actividad = '{actividad}' AND p.estado IN ('F', 'MD'))
               OR ((p.numOp <> '{num_op}' OR p.actividad <> '{actividad}')
                   AND (p.estado IS NULL OR p.estado <> 'F')))), 0)
```

- MySQL admite la subconsulta sobre la misma tabla en un SELECT (la restricción es solo para UPDATE/DELETE).
- Con D-10, la subconsulta recorre las filas del **recurso**. No consta un índice por `recurso` (`02`: solo `numOp` MUL), así que es un recorrido de la tabla (~10 000 filas hoy) por cierre: despreciable [I]. No se propone un índice. **Medido (4c-1)** [C]: EXPLAIN muestra que se ejecuta una vez y recorre ~9 762 filas (coste ~1 000).
- Una ΣMT `NULL` (no hay MT en el ciclo) → 0, como hoy (`_consulta_un_valor`, 157-164).
- **`pliegosIncorrectos` de la `F`** (49-55): D-6 pone la máquina en la clave de la `F`, así que se añade `AND recurso = '{recurso}'`. Su alcance "todos los ciclos" coincide con D-5. En los improductivos guarda `NULL` (519-520) y no le afecta D-11.
- `duracion` y `MIN/MAX` de la `F` dejan de duplicarse con las `F` anteriores (R-13). En los improductivos se limitan al evento (D-11).
- Diagnóstico (365-451): se actualizan la `regla` (428), la `query_suma` (441, nueva firma) y la `nota` (444). `detalle_completo` (396-403) **sigue** listando todos los MT de numOp+actividad: es contexto para diagnosticar.

### 6.2 Orden de efectos

**No cambia** (`04-flujos-marcajes.md` §0 y `05` §1.3). Los pasos 3 y 11 siguen siendo un SELECT cada uno, con otro contenido. No se añaden escrituras, publicaciones ni conexiones.

### 6.3 Lo que **no** cambia

- **MQTT**: ni el inicio ni el paro (FINAL/MD publican antes de la BD; MT no publica).
- **Apertura**, relevo MT, retorno tras improductivo, `marcajeactivo` y memoria/WebSocket.
- **`totalUsuario`** y **`pliegosIncorrectos`** del operario: solo se guardan y no se restan. En la `F` solo cambia el filtro de `pliegosIncorrectos` (recurso).
- **OT y tarea**: se fijan al abrir y se copian al cerrar (v20.25).
- **Lectura de `datossensados`**, tiempos y duración del operario, DELETE de `datossensados` y de `marcajeactivo`, rama E2 del agregado (884-888).
- **No truncar** (R-S4). El diagnóstico sigue escribiéndose cuando el resultado es < 0.
- **E1** (error de MySQL tomado como 0, R-03): sin cambios. La solución de Pablo (D-12, cierres pendientes) es un proyecto aparte (fase 5).
- **Filas históricas**: no se reescriben (R-S6, D-8).

## 7. Simulación histórica (R-S7)

Script `simular_regla.py`: biblioteca estándar, `.venv-test -I`, sin importar el proyecto. Salidas: `simulacion_fase4a.txt` y `.csv`. Sus funciones `suma_mt_del_ciclo` y `agregado_f` aplican la regla de §3 a las 234 entradas del log:
- **MT**: los de la foto de `mt_anteriores` de cada entrada, que contiene todos los MT de numOp+actividad que vio el cierre, con su valor de ese momento. Los MT que son a su vez entradas del log llevan **su valor con la regla nueva**, en orden cronológico.
- **Fronteras de la clave**: `g.csv` (las 750 filas de las 27 OP+actividad del log, todas las máquinas), `d.csv` y las filas guardadas del log (`a.csv`).
- **Fronteras de la máquina (D-10)**: `h.csv` (primera fila de operario de otra clave en el mismo recurso después de cada uno de los 51 MT) y las filas de otras claves de `g.csv` en el mismo recurso.
- **Orden**: `idrelacion`. Para las 8 entradas que no se guardaron, las filas anteriores a la última entrada guardada, y las del hueco hasta la siguiente filtradas por tiempo.
- **Autoprueba** (`assert` en cada ejecución): el ejemplo de §3.1, la otra máquina y la reapertura, D-10 (MT abandonado: 325 en lugar de −541) y D-11 (dos eventos improductivos: `F` 10 y 8, no 18).

### 7.1 Resultado (simulación completa, con `g.csv` y `h.csv`)

| Clase | Casos | Σ calculado hoy | Detalle |
|---|---|---|---|
| **≥ 0** | **233** | −9 337 046 | Todos los escenarios de código (N2, N3, N3/N4, N13, N19) |
| **< 0** | **1** | −168 136 | **n=4** (E1): MySQL falló al leer `datossensados` y el cierre tomó la lectura como 0. Resta su MT 5980, que sí es del ciclo (frontera 5819). Su causa no es la regla, sino D-12 (cierres pendientes, fase 5) |

| Escenario (fase 2) | Total | ≥ 0 | < 0 |
|---|---|---|---|
| N2 (improductivos) | 183 | 183 | 0 |
| N3 | 31 | 31 | 0 |
| N3/N4 | 12 | 12 | 0 |
| N19 | 5 | 5 | 0 |
| N13 | 2 | 2 | 0 |
| N5(E1) | 1 | 0 | 1 (n=4) |

- **Efecto de D-10**:
  - Con D-4 sola quedarían 4 negativos: n=4, **37, 143 y 172**.
  - D-10 cambia el resultado **solo** en esas 3 entradas, que eran ciclos abandonados: n=37 (−65 498 → 0), n=143 (−124 910 → 5) y n=172 (−541 → 325).
  - En las otras 231, D-10 adelanta la frontera, pero no cambia qué MT se restan.
- **R-S7**: las 28 entradas de `05` §9.2 dan **≥ 0 (28/28)**. En la fase 4a eran 27/28; n=172 queda resuelto por D-10.
- **Filas contaminantes (CR-4)**: hoy, 4772 se resta en 142 entradas, 6466 en 25 y 8103 en 18. Con la regla, en **ninguna** (CR-2 y CR-4 resueltos).
- **n=21 (N13)**: no tenía lecturas (`original = 0`); con la regla da 0, no negativo. **No recupera la producción**: el ESP enviaba, pero `datossensados` estaba vacío (`05` §9.7).
- **Valores de hoy frente a la regla** (solo informativo; D-8 fija la regla como referencia), sobre 226 entradas guardadas: 150 iguales (sobre todo improductivos corregidos a 0), 18 a ±5 %, 14 corregidas a 0 donde la regla da otro valor y 44 distintas.

**¿Corta D-10 alguna cadena de relevos legítima?** El script busca MT seguidos, en su clave y recurso, de otra fila de su clave, con una fila de otra clave en el recurso entre ambas. Encuentra **4**:

| MT | Clave | Fila de otra clave | Siguiente fila de la clave | Lectura [I] |
|---|---|---|---|---|
| 1389 | 47250·D-ARR-F·PEG CAJ3.2 (2026-01-16) | 1393 | 9329 FINAL (2026-11-15) | Ciclo abandonado (n=172) |
| 8103 | 12345·MANTO·PEG CAJ3 (editada a mano, D-8) | 8114 | 8652 FINAL (2026-11-04) | Ciclo abandonado (n=143) |
| 4772 | 12345·COMIDA·PEG CAJ3 (2026-08-21 18:31) | 4773 | 4856 MD, inicio 18:31:16, **3 672 min** | Relevo no abierto. El MT no publica paro, así que el ESP sigue enviando `-DATOS` y la apertura siguiente hereda las lecturas huérfanas (N7): por eso su inicio "continúa" el MT |
| 6466 | 12345·CAMBIO·PEG CAJ3.2 (2026-10-01 06:12) | 6467 | 6967 FINAL (n=37), inicio 06:12:31, **8 709 min** (6 días), lectura 0 | Ídem (N7) |

En los 4 casos, la duración o la distancia en el tiempo indican un **ciclo abandonado**, no un relevo continuo. Además, la apertura impide dos marcajes en el mismo recurso (§4.1). **No se observa ningún caso que contradiga D-10** [I: no se conocen las horas de 4773 y 6467].

### 7.2 Filas `F` (D-5 y D-11) con `g.csv`

"Con la regla" = la regla aplicada a los valores de hoy, sustituyendo las entradas del log por su valor con la regla nueva.

| Tipo | Filas `F` | Σ actual | Σ con la regla | Distintas |
|---|---|---|---|---|
| Productivas (D-5) | 32 | 15 686 440 | 18 551 894 | 24 |
| Improductivas (D-11) | 64 | **10 533 867 879** | **425 336** | 60 |

- **Improductivas**: la Σ actual se dispara porque cada `F` suma todas las filas del motivo en la planta, **incluidas las `F` anteriores**, y el doble conteo se acumula en cada FINAL (R-13, N8). Con D-11, cada `F` es lo sensado en su evento. En la simulación, la frontera "otra clave" solo se conoce para los MT de `h.csv` y las filas de `g.csv`. En el resto se usa la `F` o el MD anterior de la clave y máquina, lo que no cambia el resultado si el evento no tiene MT.
- **Productivas**, ejemplos:

| `F` | Clave | Actual | D-5 con valores de hoy | D-5 con la regla | Nota |
|---|---|---|---|---|---|
| 8115 | 51228·D-TIR-L·PEG CAJ3 | 2 204 681 | 1 802 669 | 1 937 591 | Hoy suma la `F` 7905 (doble conteo) y el −597 427 de n=112 |
| 7029 | 51146·D-TIR-F2·PEG CAJ3.2 | 32 147 | 29 445 | 29 445 | Hoy suma la `F` 6991 |
| 7329 | 51203·D-TIR-L·PEG CAJ3 | 474 843 | 762 807 | 611 910 | Hoy incluye el −125 519 de n=58 |
| 10113 | 51831·D-TIR-L2·PEG CAJ3.2 | 171 614 | 168 866 | 594 153 | n=220, 223 y 226 (−165 268, −4 659, −50 070) pasan a 86 673, 82 014 y 36 603 |
| 10115 | 51831·D ARR·PEG CAJ3 | 140 409 | 139 783 | 412 547 | n=227: −148 960 → 123 804 |
| 9330 | 47250·D-ARR-F·PEG CAJ3.2 | 325 | 1 407 | 1 191 | n=172 pasa de −541 a 325 (D-10) |
| 8736 | 51544·D-TIR-L·PEG CAJ3 | 1 360 815 | 941 311 | 940 983 | Hoy suma la `F` 8725 |
| 10011 | 51707·D-REVISADO·PEG CAJ3 | 1 357 169 | 850 037 | 1 009 179 | Hoy suma la `F` 9990; n=216 pasa de −94 896 a ≥ 0 |

Detalle de las 32 `F` productivas en `simulacion_fase4a.txt` §6.

### 7.3 Límites

- La simulación está **completa**: `g.csv` y `h.csv` (`consultas_fase4.sql`, solo SELECT) los exportó Pablo.
- Los MT que **no** son entradas del log se toman con el valor de la foto: lo calculó la regla actual (o una corrección manual). Si la regla nueva les hubiera dado otro valor, los cierres siguientes de su ciclo también cambiarían. No se puede reconstruir sin la lectura bruta del contador, que no se guarda.
- La simulación no reproduce el efecto de las correcciones manuales futuras (D-8).

## 8. Impacto

### 8.1 Pruebas

**Cambian de expectativa** (con esta decisión aprobada; `CLAUDE.md`, pruebas `caracterizacion`):

| Prueba | Marca | Hoy fija | Pasará a fijar | Iteración |
|---|---|---|---|---|
| `tests/test_cierre_marcaje.py::test_cantidadreal_resta_mt_del_ciclo_por_recurso_y_puede_ser_negativa` (antes `…_sin_filtrar_recurso_…`) | `caracterizacion` | La consulta de MT **no** contenía `recurso` | La consulta filtra `recurso` y la frontera por `idrelacion`. Se conserva la parte "el negativo se guarda y se registra" (R-S4). **Hecho en v20.26.0** | 1 |
| `tests/test_cierre_marcaje.py::test_agregado_final_excluye_filas_f_y_filtra_recurso` (antes `…_no_excluye_filas_f`) | `caracterizacion` | El agregado no contenía `estado` ni `recurso` | Excluye `F` y filtra `recurso`. **Hecho en v20.27.0** | 2 |
| `tests/test_pliegos_incorrectos.py::test_cantidadreal_y_agregado_no_cambian` | — (regresión) | Texto exacto del agregado histórico en `sql_completo` | Texto nuevo (`_construir_query_agregado_final`). **Hecho en v20.27.0** | 2 |
| `tests/test_pliegos_incorrectos.py::test_fila_f_suma_solo_filas_de_operario` | — | `estado <> 'F'` y `numOp` | Igual, y además `recurso` (D-6). **Hecho en v20.27.0** | 2 |
| `tests/test_pliegos_incorrectos.py::test_improductivo_guarda_null` | — | Cerraba un improductivo con MD | Lo cierra con FINAL (D-14). **Hecho en v20.27.0** | 2 |

- El helper `preparar` (`tests/test_cierre_marcaje.py:14-23`) **no cambia**: su regla `estado = 'MT'` sigue reconociendo la consulta nueva y devuelve un único valor.
- El resto de la suite no debería cambiar [I]: comprobarlo con `pytest` en cada iteración.

**Pruebas nuevas** (las de comportamiento ejecutan la SQL en `sqlite3` mediante un *callable* del doble, §6). Las de la iteración 1 están en `tests/test_cantidadreal_ciclo.py` (v20.26.0). En la reapertura y las dos máquinas solo comprueban la fila del operario:

| Prueba | Comprueba | Iteración |
|---|---|---|
| Ejemplo de 5 turnos (§3.1) encadenando `ejecutar_cierre_marcaje_real` | Filas 500, 700, 600, **400**, 500 y `F` = **2 700** | 1 (operario) y 2 (`F`) |
| Improductivo con un MT antiguo en **otra máquina** (`12345·COMIDA`, MT = 1 en otra máquina) | Cierre con lectura 0 → **0**, no −1; no se escribe el log de negativos | 1 |
| **Reapertura tras FINAL** (MT → FINAL → `F` → reapertura → MT → FINAL) | Los MT anteriores al FINAL no se restan; la `F` nueva = Σ de las filas de operario, sin la `F` anterior | 1 y 2 |
| **Dos máquinas** con la misma OP+actividad, intercaladas | Cada máquina resta solo sus MT y tiene su propia `F` | 1 y 2 |
| La pausa improductiva (MD, `variable01=1`) es frontera | Tras el retorno no se restan los MT previos a la pausa | 1 |
| Un MT negativo **del ciclo en curso** se sigue restando, y un resultado < 0 se guarda y se registra | R-S4: sin truncar | 1 |
| Corrección manual de un MT **del ciclo en curso** | Cambia el cierre siguiente del ciclo (aceptado, D-13) | 1 |
| **D-10**: MT abandonado; la máquina hace **otra actividad**; se reabre la clave y se cierra | El MT no se resta (325, no −541; caso n=172) | 1 |
| **D-11**: dos eventos improductivos del mismo motivo en la misma máquina (FINAL; otra actividad; MT + FINAL) | La segunda `F` = solo su evento (MT + FINAL), no el histórico del motivo | 2 |

### 8.2 Filas históricas (R-S6, D-8)

- **No se reescribe ninguna fila**: ni las 61 negativas, ni las 203 corregidas, ni las `F` históricas, ni 4772/6466/8103.
- Lo que cambia es **qué filas leen los cierres futuros**:
  - Los MT de ciclos cerrados y de otras máquinas dejan de restarse.
  - 4772, 6466 y 8103 ya no las resta ningún cierre: con D-10 las corta la fila de otra clave que hay después de cada una en su máquina (4773, 6467, 8114; `h.csv`).
  - Las `F` improductivas dejan de arrastrar el histórico del motivo (D-11).
- ⚠️ **Con D-5, los negativos históricos entran en las `F` productivas futuras** si la actividad se reabre: la `F` suma todas las filas de operario de la clave. Por ejemplo, reabrir 51831·D-TIR-L2·PEG CAJ3.2 arrastraría −165 268, −4 659 y −50 070. Lo decide Pablo cuando verifique la solución y corrija (D-8). Las correcciones de filas de operario sí llegarán a la `F` siguiente, porque se recalcula desde las filas (mitiga R-36 hacia delante).

### 8.3 Actividades abiertas al desplegar

- **Sin procedimiento de transición**. La regla solo lee filas persistidas. Los MT del ciclo abierto ya están guardados y después de su última frontera, así que se siguen restando como hoy. Solo dejan de restarse los MT de ciclos anteriores o de otras máquinas, que es la corrección buscada.
- No cambia la apertura, ni `marcajeactivo`, ni el relevo del navegador, ni el frontend: **solo el backend**.
- Si hay **varias instancias** del backend (P-02), deben actualizarse a la vez. Durante la convivencia, la misma clave se calcularía con dos reglas.

### 8.4 Consumidores de la `F` (P-05, P-26)

- Hoy cada `F` ya es acumulativa, pero **con doble conteo** (suma las `F` anteriores). Con D-5, la **última `F` de la clave es el total** y las anteriores quedan **sustituidas**.
- **D-9**: los consumidores **toman solo la última `F`**; no suman varias. Es compatible con D-5.
- **D-15 (respuesta a P-31)**: con D-6 la `F` pasa a ser **por máquina**, y los consumidores toman la última `F` **por OP + actividad + máquina**. No hay que adaptar ningún consumidor.
- En los improductivos (D-11), cada `F` es **un evento**: la última `F` de un motivo ya no es un total acumulado. Los reportes **suman** las `F` de improductivos (D-14).
- En la API, `agregado_final` solo se devuelve en la respuesta del cierre. La UI no lo usa [C: `grep` en `static/`, `templates/` y `api/`].

### 8.5 Riesgos residuales

| Riesgo | Efecto | Mitigación |
|---|---|---|
| Ciclo abandonado **sin** otra actividad posterior en la máquina | Se sigue restando el MT antiguo (no hay frontera) | 0 casos en el log; la máquina casi siempre hace otra cosa entre medias |
| Dos marcajes a la vez en el mismo recurso (carrera de la apertura, R-06) | D-10 cortaría un relevo legítimo → relevo **sobrevalorado** (no negativo) | La apertura lo impide salvo carrera; 0 casos en el log (§7.1) |
| `F` improductiva cuya `F` anterior no se insertó (INSERT de `F` no comprobado, R-01) y sin otra actividad entre los dos eventos | La `F` suma también el evento anterior | Improbable; aceptado |
| Fila insertada a mano con fecha antigua | Su `idrelacion` alto la hace parecer reciente | D-8 (Pablo edita, no inserta); documentarlo |
| Corrección manual de un MT del ciclo en curso | Cambia el cierre siguiente sin rastro (CR-5 dentro del ciclo, R-35) | Aceptado (D-13) |
| Negativos históricos en las `F` de actividades reabiertas | `F` infravalorada | §8.2; corrección manual posterior (D-8) |
| Collation de MySQL frente a SQLite en las pruebas | Una prueba en verde no garantiza igualdad con mayúsculas o espacios distintos | **Cerrado (4c-1)** [C]: `utf8mb3_general_ci` PAD SPACE y 0 variantes de escritura; los 6 casos dan lo mismo en MySQL |
| Doble `limpiar_sql` (N-4 de 4c-1) y filas manuales con `numOp`/`actividad` `NULL` (N-5) | Un apóstrofo en la clave impide que coincida; una fila `NULL` no es frontera | Riesgos conocidos R-37 y R-38 (`09`); no se tocan |
| E1 (error de MySQL tomado como 0) | Sobrevalora o da negativo sin aviso (n=4) | Proyecto de cierres pendientes (D-12, fase 5) |

## 9. Plan de implementación (fase 4b)

Una iteración por commit. Cada una lleva sus pruebas, `pytest` en verde, revisión del diff, actualización de `docs/ai` y una **revisión independiente obligatoria** (fase 4c) antes de la siguiente. Sin migraciones. Vuelta atrás: revertir el commit.

| # | Alcance | Código | Docs | Requisito previo |
|---|---|---|---|---|
| **1** | **Resta de MT del ciclo** (D-4, D-6, D-7, D-10). **Implementada en v20.26.0** (2026-12-03): 163 pruebas en verde; la SQL da en `sqlite3` los mismos resultados que `suma_mt_del_ciclo` de la simulación (ejemplo de 5 turnos, D-10). **Revisada (4c-1) y validada en MySQL** | `_construir_query_suma_mt_anterior` y `_obtener_suma_mt_anterior` con `recurso` (351-362; en v20.26, 351-379); llamada en 542 (566); diagnóstico 428, 441, 444 (445, 461, 464) | `05` §1, §4 (N1-N3, N13, N17), §6, §9; `09` R-02, R-12, R-34; `10` M-10; `11`; `CLAUDE.md` (hecho "`cantidadreal = …` sin acotar") | **Ninguno**: ADR aprobado y simulación completa (§7) |
| **2** | **Agregado `F`** (D-5, D-6, D-11, D-15) e **improductivos solo con FINAL** (D-14). **Implementada en v20.27.0** (2026-12-03): 168 pruebas en verde; la SQL de la `F` da en `sqlite3` lo mismo que `agregado_f` de la simulación (5 turnos 2 700, reapertura, otra máquina, D-11; 167 536 historias aleatorias sin diferencias). Revisada (4c-2), menores corregidos en `0ccfe24` | `_construir_query_agregado_final` (nuevo; lo usan el texto simulado y el agregado real), `_construir_query_suma_pliegos_incorrectos` con `recurso`; validación D-14 al inicio de `simular_cierre_marcaje`; `templates/index.html` y `static/js/app.js` (`mostrarPanelCierreMarcajeUsuario`: solo FINAL y sin botón de pausa en improductivos) | `05` §1, §1.1; `10` §3.4, P-16, P-31; `09` R-13, R-36, R-37, R-38; `04` (agregado FINAL y validación); `11`; `CLAUDE.md` | **Hecho**: P-31 respondida (D-15), sin adaptar consumidores |
| — | ~~Iteración 3 (E1)~~ → **proyecto "cierres pendientes"** (D-12): fuera de la fase 4, con su propio ADR en la fase 5 (`10` §5) | — | — | — |

- **Versión**: iteración 1 → 20.26.0 (`readme/README_V20_26.md`); iteración 2 → 20.27.0 (`readme/README_V20_27.md`).
- Despliegue solo con autorización: todas las instancias a la vez (§8.3).
- **Fase 4c** (revisión independiente con datos de producción, solo lectura):
  1. Contrastar `simular_regla.py` con el código implementado: mismos resultados en los casos del log.
  2. Tras desplegar, comparar los cierres de los primeros días con la regla recalculada mediante un SELECT.
  3. Seguir la frecuencia de entradas en `logs/cantidadreal_negativos.log`, solo en la máquina.
  4. Comprobar que no aparecen `F` con doble conteo.

### 9.1 Cobertura de los requisitos de la fase 3 (`05` §9.6)

| R-S | Cómo queda |
|---|---|
| R-S1 ámbito | Clave con recurso y frontera MD/FINAL (D-4, D-6). Ciclo abandonado: frontera de máquina (D-10). OT fuera de la clave (§3) |
| R-S2 improductivos | D-7: clave con recurso, sin heredar de otras máquinas, sin aviso. `F` = evento (D-11) |
| R-S3 correcciones | Ordenar por `idrelacion` las hace inocuas en el **orden**. Dentro del ciclo siguen influyendo, sin rastro: aceptado (D-13) |
| R-S4 no ocultar | Sin truncar; el diagnóstico sigue |
| R-S5 `F` y ERP | D-5/D-11 sin `F` anteriores, recalculada desde las filas; consumidores: D-9 y D-15 (última `F` por OP + actividad + máquina) |
| R-S6 histórico | Sin reescrituras (§8.2) |
| R-S7 verificación | 28/28 de §9.2; **233/234 ≥ 0**; el restante es E1 (§7) |
| R-S8 menores | N19 sin cambios; E1 → proyecto de cierres pendientes (D-12) |

## 10. Preguntas abiertas

Ninguna. Respondidas el 2026-12-03 (§2): P-26 → D-9; P-27 → D-10; P-28 → D-5 y D-11; P-29 → D-12 (proyecto aparte); P-30 → D-13; **P-31 → D-15**.

