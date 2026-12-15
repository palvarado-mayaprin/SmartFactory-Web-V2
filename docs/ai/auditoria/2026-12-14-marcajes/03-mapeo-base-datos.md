# 03 — Mapeo de base de datos (auditoría de marcajes)

Base `863e894` · etiquetas [C]/[I]/[?] · req. §4. Sin conexión a ninguna BD (C-4): el esquema sale del SQL del código, `migraciones/`, `docs/ai/02-base-de-datos.md` y las consultas de solo lectura que ejecutó Pablo el 2026-12-14 (`Q-nn` de `.trabajo-ia/auditoria-marcajes/consultas_auditoria.sql` y `consultas_complementarias.sql`; resultados en `resultados_sql/`, fuera de Git).

Fuentes de esquema (fase B):
- DDL real (`SHOW CREATE TABLE`) de `marcajeactivo` (Q-01), `datossensados` (Q-02), `mensajes_mqtt` (Q-03), `macdirectorio` (Q-04), `resumenmarcajes` (Q-06), `detecciontiempoimproductivo` (Q-28), `historico_mensajes_mqtt` (Q-29), `resumenmarcajestmp`, `usersfingerprints`, `recursoinfo` (Q-30a-c); columnas de `superusuarios` (Q-05) [C].
- Todas las tablas son InnoDB; `utf8mb3`, salvo las cinco más recientes no usadas por la web (`utf8mb4`) (Q-07). MySQL 8.4.3 [C].
- Índices (Q-08), claves foráneas (Q-09), triggers, eventos, rutinas y vistas (Q-10…Q-13): ver §3.

## 1. Inventario

### 1.1 SmartFactory (`smartfactory`) usadas por la web

| Tabla | Propósito | Tipo | Identificador | Relaciones | Escrituras | Lecturas | Ciclo de vida |
|---|---|---|---|---|---|---|---|
| `marcajeactivo` | Marcajes abiertos ahora | Operativa (estado) | PK `idRelacion int AI` + `UNIQUE` sobre la misma columna; **ninguna otra clave** (Q-01). Clave lógica: `username` (un marcaje por operario), `recurso`/`topic` (uno por máquina); el cierre identifica la fila por `numOp+recurso+actividad+username+topic` y borra por `numOp+actividad+username` | Lógicas: `topic = macdirectorio.mac + '-OP'`; `numOp+actividad+mac` ↔ `datossensados`; se copia a `resumenmarcajes` | INSERT apertura (`services/persistencia_marcajes_service.py:305`, `461`); DELETE cierre (`services/cierres_service.py:979`); DELETE heredado (`services/persistencia_marcajes_service.py:605`). El código de la interfaz PyQt también la escribe; uso actual [?] (Q-35 no encuentra resúmenes con su formato desde 2026-09-07) | V1, V3, V6, V7, identificación, sincronización, OT fijada, existencia (§4) | INSERT al abrir → **nunca UPDATE** → DELETE al cerrar [C]. 5 filas el 2026-12-14, sin duplicados (Q-17) |
| `resumenmarcajes` | Resultado contable de cada cierre y agregado `F` | Histórica / consolidación | `idrelacion int AI` PK + `UNIQUE` duplicado (Q-06) | Sin FK (Q-09). Lógicas: `numOp`→`job200.j_number`, `wo_number`→`wo`, `tk_id`→`wo_task200`, `username`→`staf.staf_code` (salvo `'SMARTFACTORY'`), `recurso`→`act.act_cc`; la `F` agrega las filas de operario de su clave | INSERT operario (`services/cierres_service.py:908`), INSERT `F` (`971`). Fuera del código: interfaz PyQt (§1.3), correcciones manuales (P-11, D-8), migración de `tipoActividad` (pendiente) | ΣMT, agregado `F`, suma de pliegos, último resumen (retorno), diagnóstico; consumidores externos [?] (P-05) | Solo se añade desde el código. Ids 457…10 855, 10 397 filas, 2 huecos (Q-15) |
| `datossensados` | Lecturas del sensor del ciclo en curso | Temporal operativa | PK `idrelacion int AI` + `UNIQUE` duplicado; `idmensaje varchar(100)` **sin** `UNIQUE` (Q-02) | Lógica: `numOp+actividad+mac` ↔ marcaje; `mac` ↔ `macdirectorio` | INSERT IGNORE por mensaje (`services/mqtt_persistencia_simulada_service.py:333`); DELETE en todo cierre (`services/cierres_service.py:975`). El código PyQt conocido inserta sin `idmensaje`, y no hay ninguna fila así (Q-32): hoy no escribe aquí | Cierre: cantidad y tiempos (`services/cierres_service.py:198-247`); diagnóstico (`435-442`) | Debería vaciarse al cerrar cada clave + MAC; **tiene ~11 M filas con 5 marcajes abiertos** (Q-07, Q-16b, §5) |
| `mensajes_mqtt` | Histórico de mensajes DATOS (incluido `numOp=100`) | Histórica / auditoría | PK `idmensaje varchar(45)` = `"{mac} {fecha} {tiempo}"`; `idrelacion int AI` con `UNIQUE` (Q-03) | `mac` ↔ `macdirectorio` | INSERT IGNORE por mensaje (`services/mqtt_persistencia_simulada_service.py:324`); un segundo escritor es posible y no está confirmado (§5, Q-40) [?] | Último `cantpliegos` por MAC para el conglomerado (`120-126`) | Crece sin borrado: ~42 M filas, ~6-7 M ids y ~3,8 M filas al mes (§5) |
| `macdirectorio` | Recurso ↔ MAC del sensor | Maestra / configuración | PK `mac varchar(12)` + `UNIQUE` duplicado; `recurso` **sin** `UNIQUE` (Q-04) | `recurso` y `recursoalternativo` ↔ centro de costo; `mac` → topics | **Ninguna** en el código [C]; mantenimiento manual [?] | V2 (`services/marcajes_service.py:28-34`); recursos improductivos (`services/ordenes_service.py:64-68`); suscripciones (`services/mqtt_service.py:81`) | 9 filas; `recursoalternativo` existe y sin colisiones con otro `recurso` (Q-04, Q-26). Columna `banderaactivo` que el código no usa |
| `superusuarios` | Usuarios elevados | Maestra / seguridad | PK `idUsuario` + `UNIQUE` duplicado (Q-08) | Referenciada por `relacionalsurecurso` (única FK del esquema, Q-09) | Ninguna | `auth_service::validar_usuario_elevado` | 9 columnas; la 9.ª (`fila[8]`) es `tipousuario`; `password varchar(50)` (Q-05) |
| `catalogo` | Motivos improductivos (`ACTIVIDAD_IMPRODUCTIVA`) | Maestra (prevista) | `idcatalogo` PK, `UNIQUE (tipoCatalogo, codigo)` | `codigo` ↔ `actividad` de la OP `12345` | Migración `migraciones/2026-12-09_catalogo_tipo_actividad.sql` | Prevista en v20.28/v20.29 (`docs/ai/16-adr-tipo-actividad.md`) | **No existe** el 2026-12-14 (Q-14) [C] |

### 1.2 Optimus (solo lectura) [C]

| Tabla | Uso en el marcaje | Lectores |
|---|---|---|
| `staf` | Operario (`staf_code`, `staf_name`, `staf_resource`, `staf_discontinued`) | `services/usuarios_service.py:34-43` |
| `job200` | Existencia y elegibilidad de la OP; descripción y cantidad | `resolucion_ot_service::leer_op` |
| `wo`, `wo_task200` | OT y tarea de la actividad; actividades cotizadas/no cotizadas; respaldo de OT en el cierre | `resolucion_ot_service::resolver_desde_optimus`, `ordenes_service::obtener_actividades_por_recurso`, `cierres_service::_obtener_wo_tk` |
| `wo200` | Lista de recursos (sin filtrar por OP) | `services/ordenes_service.py:21-28` |
| `act`, `cc` | Actividades vigentes del centro de costo; nombre del recurso | `services/ordenes_service.py:21-28`, 165-178, 196-209 |

`wo` es una tabla (~101 k filas) y `wo200` una **vista** (Q-20) [C]; su definición, [?] (P-17).

### 1.3 Tablas de `smartfactory` que la web no usa (Q-07, Q-14)

| Tabla | Filas / tamaño | Última escritura | Quién la escribe | Nivel |
|---|---|---|---|---|
| `detecciontiempoimproductivo` | 26,7 M / 1,3 GB, solo PK (Q-08, Q-28) | 2026-12-14; últimas ~200 000 filas del 2026-12-11 al 2026-12-14, seis máquinas (Q-38) | Escritor externo activo (AM-16). En esta máquina solo la escribe `deteccionTiempoImproductivo` de `../src/servicios/mqtt_conexion.py` y de la copia `../smartFactoryWeb/servicios/mqtt_conexion.py` (una fila por mensaje DATOS repetido) | C (escrita hoy) / I (autor PyQt) / ? (equipo y versión) |
| `historico_mensajes_mqtt` | 1 274 filas / 0,5 GB (`labels_json`, `valores_json`); `UNIQUE (mac, fecha)` (Q-29) | 2026-12-14 | Proceso Python diario según `fuente`: en este equipo hasta el 2026-07-04, en otro servidor desde el 2026-07-05 (Q-37). Ningún código de la máquina la nombra | C (`fuente`) / ? (código) |
| `resumenmarcajestmp` | 130 filas; copia antigua de columnas de `resumenmarcajes`, sin PK (Q-30a) | Sin fecha (Q-07) | — | ? (restos) |
| `usersfingerprints` | 41 filas; plantillas de huella (Q-30b) | Sin fecha | Formularios de enrolamiento C# de `../src/servicios/Enrollment` | I |
| `recursoinfo`, `relacionalsurecurso`, `relacionalcomputadorarecursos` | 3-6 filas | Sin fecha | Configuración de la app PyQt (`../src/servicios/mqtt_conexion.py`, `../src/widgets/acciones_botones.py`) | I |

## 2. Campos relevantes y significado en el proceso

### 2.1 `marcajeactivo` [C, Q-01]

| Campo | Tipo | Origen al abrir | Uso |
|---|---|---|---|
| `idRelacion` | int AI PK | — | No lo usa la web |
| `numOp` | int | `job200.j_number`; el código lo inserta como texto (`'{num_op}'`), MySQL lo convierte | Clave lógica; filtro de `datossensados` y del DELETE |
| `descrip`, `cantidad` | varchar(100), int | `j_title1`, `j_quantity` (en `12345`: texto fijo y `12345`) | Solo visual; `cantidad` **no** se lee al cerrar: el cierre usa la del objeto del navegador (`services/cierres_service.py:571`) |
| `recurso` | varchar(50) | Centro de costo elegido | V3, V7, OT fijada, existencia |
| `actividad` | varchar(50) | `tk_code` de Optimus o motivo improductivo | Clave lógica |
| `username` | varchar(45) | `staf_code` | V1, V6; DELETE del cierre |
| `topic` | varchar(100) | `{mac}-OP` de `macdirectorio` | V3, V7, existencia; la MAC del cierre sale de aquí o del objeto del navegador |
| `produccionUnidad` | varchar(100) | Siempre `'UNIDAD'` (`services/marcajes_service.py:122-131`) | No se copia al resumen |
| `wo_number`, `tk_id`, `estadoResolucion`, `tituloOt` | int, int, varchar(12), varchar(60) | Resolución de OT (desde 2026-11-24) | Copiados al resumen por `_obtener_ot_fijada`; **no** los lee la sincronización (`services/persistencia_marcajes_service.py:83-87`). Abiertos hoy: 4 `AUTOMATICA`, 1 `SIN_TAREA` (Q-27) |
| Hora de apertura | — | **No existe columna** (Q-01) | La memoria usa la hora del servidor al construir el objeto |

### 2.2 `resumenmarcajes` [C, Q-06]

| Campo | Tipo | Fila de operario | Fila `F` |
|---|---|---|---|
| `idrelacion` | int AI PK | Orden de inserción; define la frontera de ciclo de ΣMT y de la `F` improductiva | Ídem |
| `numOp`, `recurso`, `actividad` | int / varchar(50) / varchar(50) | Clave del marcaje | Clave del agregado |
| `cantidadcot` | int | `marcaje.cantidad` del navegador (0 si falta) | La del cierre actual |
| `cantidadreal` | int | Último `cantpliegos` − ΣMT del ciclo (puede ser negativa) | `SUM` de filas de operario de la clave (en `12345`, del evento) |
| `username` | varchar(50) | `staf_code` | `'SMARTFACTORY'` |
| `tiempoinicio`, `tiempofinal` | datetime | `MIN`/`MAX(fechatiempo)` de `datossensados` (reloj del ESP) o hora del servidor | `MIN`/`MAX` de las filas sumadas |
| `duracion` | bigint | Minutos entre esos tiempos | `SUM(duracion)` |
| `estado` | varchar(2) | `NULL` (FINAL), `'MD'`, `'MT'` | `'F'` |
| `totalUsuario` | int | Pliegos buenos declarados (`totalUsuarioCierre`; `''` → 0, `services/cierres_service.py:575`; sin más validación, R-32) | **El del operario que cierra**, no una suma |
| `wo_number`, `tk_id` | int | OT fijada al abrir (0/0 en `SIN_TAREA`; respaldo Optimus si no hay estado) | Los del cierre actual |
| `pliegosIncorrectos` | int | Declarado (NULL en `12345` o clientes antiguos) | `SUM` de filas de operario de la clave |
| `variable01` | int | `1` solo en el MD de la pausa improductiva | No se escribe |
| `enviado`, `produccionUnidad`, `usuarioFinalizacion` | int / varchar / varchar | **No las escribe nadie**: 0 filas con valor (Q-25) | No |
| `tipoActividad` | int | No se escribe hasta v20.28 (prevista) | No |

Las filas que escribe la interfaz PyQt llevan menos columnas: la del operario solo `numOp, recurso, actividad, cantidadcot, cantidadreal, username, tiempoinicio, tiempofinal` (`../src/widgets/acciones_botones.py:1111`, `1777`) y la `F` se inserta aparte (`1159`) [C en ese código].

### 2.3 `datossensados` y `mensajes_mqtt` [C, Q-02, Q-03]

| Campo | Origen | Uso |
|---|---|---|
| `idmensaje` | `"{mac} {fecha} {tiempo}"` (`services/mqtt_persistencia_simulada_service.py:300`) | En `mensajes_mqtt` es la **PK**: un segundo mensaje de la misma MAC en el mismo segundo se descarta por `INSERT IGNORE`. En `datossensados` no tiene `UNIQUE` (R-08); el código PyQt lo deja `NULL`, y no hay ninguna fila así (Q-32) |
| `numOp` | Payload del ESP (`int` en ambas tablas) | Filtro del cierre (debe coincidir con `marcajeactivo`) |
| `actividad` | Payload | Filtro del cierre |
| `cantpliegos` | Contador del ESP | El **último** por `fechatiempo` es la base de `cantidadreal` |
| `fecha`, `tiempo`, `fechatiempo` | Reloj del ESP | Orden de lecturas, tiempos y duración del resumen. `mensajes_mqtt.fecha_dia` es una columna generada (`CAST(fecha AS DATE)`) |
| `mac` | Topic | Filtro del cierre (lectura condicionada, DELETE siempre con `mac`) |
| `actividadreal`, `velocidadreal`, `unidadesSensadasPeriodo` | Payload | No intervienen en el marcaje [C] |
| `unidadesCalculadasConglomerado` (solo `mensajes_mqtt`) | Diferencia con el mensaje anterior de la MAC | Alertas; no interviene en `cantidadreal` |
| `flagcorreo` (ambas) | — | No la usa la web; la app PyQt la lee (`d[9]`) para la comparación con el LBE [I] |

### 2.4 `macdirectorio` y `superusuarios` [C]

- `macdirectorio` (Q-04): `mac` (PK), `recurso`, `descripcion`, `banderaactivo` (sin uso en la web), `recursoalternativo`.
- `superusuarios` (Q-05): `idUsuario`, cuatro columnas de nombre, `username`, `password` (comparada en texto en el SQL), `correo`, `tipousuario` (rol, 9.ª columna).

## 3. Relaciones, claves, índices y dependencias

### 3.1 Relaciones sin clave foránea

La única FK del esquema es la de `relacionalsurecurso` hacia `superusuarios` y `recursoinfo` (Q-09), tablas que la web no usa. **Ninguna tabla del marcaje tiene FK** [C]. Todas las relaciones son **lógicas por valor** [C]:

| De | A | Campos | Dónde se usa |
|---|---|---|---|
| `marcajeactivo` | `macdirectorio` | `topic` = `mac` + `-OP` | Apertura (V2) |
| `datossensados` | `marcajeactivo` | `numOp`, `actividad`, `mac` ↔ prefijo de `topic` | Cierre (lectura y DELETE) |
| `resumenmarcajes` (operario) | `marcajeactivo` | Copia de `numOp, recurso, actividad, username, wo_number, tk_id` | Cierre |
| `resumenmarcajes` (`F`) | `resumenmarcajes` (operario) | `numOp + actividad + recurso`, `estado <> 'F'`, (`12345`) `idrelacion` > frontera | FINAL |
| `resumenmarcajes` (MT) | siguiente cierre de la clave | `numOp + actividad + recurso`, `estado = 'MT'`, `idrelacion` > frontera | ΣMT |
| `resumenmarcajes` (MD pausa) | improductivo posterior | `recurso + username`, `variable01 = 1`, `ORDER BY tiempofinal` | Retorno |
| `marcajeactivo`, `resumenmarcajes` | Optimus | `numOp`, `wo_number`, `tk_id`, `username`, `recurso`, `actividad` | Copias sin verificación posterior |

### 3.2 Campos usados como clave de relación

`numOp` (`int` en las cuatro tablas, Q-01…Q-06; el código lo compara e inserta como texto y MySQL lo convierte [C]) · `actividad` · `recurso` · `username` · `topic`/`mac` · `idrelacion` (orden de inserción) · `estado` (rol de la fila) · `variable01` · `wo_number`/`tk_id`.

### 3.3 Índices [C, Q-08] y planes [C, Q-21b…Q-23b]

| Tabla | Índices | Consultas del proceso y plan |
|---|---|---|
| `resumenmarcajes` | PK `idrelacion`; `UNIQUE idrelacion_UNIQUE` (duplica la PK); `idx_resumenmarcajes_numop_tiempoinicio (numOp, tiempoinicio)` | Agregado `F` improductivo: la consulta usa el índice de `numOp` (951 filas estimadas) y la subconsulta de la frontera por `recurso` **recorre la tabla** (10 346 filas, Q-21b). Retorno por `recurso + username ORDER BY tiempofinal`: **recorrido completo + filesort** (Q-23). Con ~10 k filas es barato |
| `datossensados` | PK `idrelacion`; `UNIQUE` duplicado; `idx_datossensados_cierre (numOp, actividad, mac, fechatiempo)` | Lectura del cierre: `ref` sobre `idx_datossensados_cierre`, 1 fila (Q-22). El DELETE del cierre usa los mismos tres primeros campos |
| `marcajeactivo` | PK `idRelacion`; `UNIQUE` duplicado | Por `username`, `recurso`, `topic` y las 5 columnas: recorren la tabla, que tiene ≤ 5 filas |
| `mensajes_mqtt` | PK `idmensaje`; `UNIQUE idrelacion`; `idx_mac_fecha (mac, fecha)`, `idx_mac_fecha_idrelacion (mac, fecha, idrelacion)` (el anterior es prefijo de este), `idx_mqtt_mac_fechatiempo_fecha_dia (mac, fechatiempo, fecha_dia)`, `idx_fecha_idrelacion (fecha, idrelacion)`, `idx_mac_numop_idrelacion (mac, numOp, idrelacion)` | La consulta por mensaje (`WHERE mac ORDER BY fechatiempo DESC LIMIT 1`) usa `idx_mqtt_mac_fechatiempo_fecha_dia`, 1 fila (Q-23b). El resto de índices no los usa la web; quién los usa, [?]. **Índices: 15,5 GB frente a 6 GB de datos** (Q-07) |
| `macdirectorio` | PK `mac`; `UNIQUE` duplicado | `recurso OR recursoalternativo` sobre 9 filas |

### 3.4 Campos redundantes [C]

- `mensajes_mqtt` y `datossensados` guardan el mismo mensaje (salvo `numOp = 100`); el origen de los duplicados de `datossensados` (R-08) es [?]: no son del escritor de AM-16 (Q-32: 0 filas sin `idmensaje`).
- `fecha` + `tiempo` + `fechatiempo` en ambas tablas; `mensajes_mqtt.fecha_dia` generada desde `fecha`.
- `marcajeactivo.topic` es derivable de `macdirectorio`; `descrip`, `cantidad`, `tituloOt` son copias de Optimus.
- `marcajeactivo.produccionUnidad` siempre `'UNIDAD'`; `resumenmarcajes.enviado`, `produccionUnidad`, `usuarioFinalizacion` siempre `NULL` (Q-25).
- La fila `F` repite sumas de las filas de operario; la última `F` de la clave es el total (D-5, D-9, D-15).
- `UNIQUE` sobre la PK en `marcajeactivo`, `resumenmarcajes`, `datossensados`, `macdirectorio`, `superusuarios` (Q-08).

### 3.5 Registros huérfanos

| Registro | Cómo | Medido el 2026-12-14 |
|---|---|---|
| `datossensados` sin marcaje | DATOS que no coinciden con ningún marcaje abierto: llegan tras un MT sin relevo (no hay paro), con otra `numOp`/`actividad`, o `numOp = 100`, que el cierre nunca borra (`services/cierres_service.py:692-695`) y que el código del repositorio no inserta (`40e9a29`, 2026-09-07) aunque siguen llegando cada mes (Q-41): escritor no identificado [?]; DELETE del cierre fallido (sin comprobar) | ~11,1 M filas sin marcaje que las reclame (Q-16): 34 615 de < 1 día, 185 697 de 1-7 días, el resto de > 7 días; desde 2026-05 (Q-16b). Reparto (Q-32): 87,9 % `numOp = 100` (no entra en ningún cierre), 12,1 % con otra OP; las `numOp = 100` son de todos los meses de 2026-05 a 2026-12 (Q-41) |
| `marcajeactivo` sin dueño real | DELETE del cierre fallido; marcajes del endpoint heredado o de otra instancia | 5 abiertos, sin duplicados ni topics sin MAC (Q-17) |
| Fila FINAL de operario sin `F` posterior | INSERT `F` sin comprobar (R-01) que falla por desbordamiento `int` de la `F` improductiva acumulada de v20.25 (`06` AM-18); filas manuales (P-11) | **66** (Q-19): 30 entre 2025-05 y 2026-05 (antes de la web, causa [?]) y 36 desde 2026-09, todos improductivos con `F` anterior (Q-33); en los cuatro motivos la `F` se duplica hasta rozar el límite y después falta durante meses (Q-39, Q-42) [C]; los 36 son una cota inferior: entre la `F` máxima y el 2026-12-09/10 hay 577 FINAL improductivos sin `F` (Q-42) |
| `mensajes_mqtt`/`marcajeactivo.topic` de una MAC dada de baja en `macdirectorio` | Sin FK ni limpieza | I (0 topics abiertos sin MAC, Q-17) |
| `resumenmarcajes` con `numOp`, OT o usuario que ya no existen en Optimus | Copias sin FK | I |

### 3.6 Dependencias no evidentes

1. `datossensados` se asocia al marcaje solo si el ESP envía la misma `numOp` y `actividad` que recibió en el inicio [I: depende del firmware, P-01].
2. Las filas residuales de `datossensados` con la misma `numOp + actividad + mac` que un marcaje posterior **entran en su cierre**: `MIN(fechatiempo)` puede ser de días antes y la duración crece (`services/cierres_service.py:204-225`) [C mecanismo / I magnitud, Q-34]. Solo el cierre **siguiente** de esa clave las absorbe y después las borra; las `numOp = 100` no entran en ninguno.
3. ΣMT y `F` improductiva dependen del **orden de inserción** (`idrelacion`) y de filas de **otras** claves en el mismo recurso (frontera, D-10).
4. Tiempos y duración dependen del **reloj del ESP**; el retorno ordena por ese reloj.
5. La OT del resumen depende de que la fila de `marcajeactivo` coincida en 5 columnas, `topic` incluido; si no, se recalcula en Optimus.
6. Las suscripciones MQTT dependen de `macdirectorio` **en el arranque**.
7. Corregir a mano `resumenmarcajes` cambia los cierres posteriores (ΣMT, R-35) pero no las `F` ya escritas (R-36).
8. `username` = `staf_code` en las tablas, `staf_name` en la respuesta de identificación.
9. Un escritor externo activo comparte la BD con la web: escribe `detecciontiempoimproductivo` y no deja rastro en las tablas del marcaje (§1.3, Q-32, Q-35, AM-16); que sea PyQt es [I] (P-02).

## 4. SQL que lee o escribe durante el marcaje

### 4.1 Escrituras [C]

| Archivo:línea (ejecución) | Texto SQL | Tipo | Tabla | Campos |
|---|---|---|---|---|
| `services/persistencia_marcajes_service.py:305` | `services/marcajes_service.py:195-210` | INSERT | `marcajeactivo` | numOp, descrip, cantidad, recurso, actividad, username, topic, produccionUnidad, wo_number, tk_id, estadoResolucion, tituloOt |
| `services/persistencia_marcajes_service.py:461` | ídem | INSERT | `marcajeactivo` | ídem (`SIN_TAREA`) |
| `services/cierres_service.py:908` | `services/cierres_service.py:677-690` | INSERT | `resumenmarcajes` | numOp, recurso, actividad, cantidadcot, cantidadreal, username, tiempoinicio, tiempofinal, estado, totalUsuario, wo_number, tk_id, duracion, pliegosIncorrectos [, variable01] |
| `services/cierres_service.py:971` | `services/cierres_service.py:964-970` | INSERT | `resumenmarcajes` | ídem con `username='SMARTFACTORY'`, `estado='F'` (sin `variable01`) |
| `services/cierres_service.py:975` | `services/cierres_service.py:692-695` | DELETE | `datossensados` | `WHERE numOp, actividad, mac` |
| `services/cierres_service.py:979` | `services/cierres_service.py:697-700` | DELETE | `marcajeactivo` | `WHERE numOp, actividad, username` |
| `services/persistencia_marcajes_service.py:605` | `services/persistencia_marcajes_service.py:585-589` | DELETE … LIMIT 1 | `marcajeactivo` | `WHERE username, numOp, recurso, actividad [, topic]` (heredado) |
| `services/mqtt_persistencia_simulada_service.py:324` | `services/mqtt_persistencia_simulada_service.py:190-196` | INSERT IGNORE | `mensajes_mqtt` | 12 campos (§2.3) |
| `services/mqtt_persistencia_simulada_service.py:333` | `services/mqtt_persistencia_simulada_service.py:199-205` | INSERT IGNORE | `datossensados` | 11 campos (§2.3) |

Todos los valores se insertan como texto entre comillas, también en columnas `int`; con `STRICT_TRANS_TABLES` (Q-24) un `''` o un texto no numérico hace **fallar** los `INSERT` del cierre, mientras que los `INSERT IGNORE` de MQTT guardan un valor truncado o una fecha cero [C]. No hay ningún `UPDATE` en el código de la aplicación [C]. Fuera del código: `migraciones/2026-11-24_marcajeactivo_resolucion_ot.sql` (ALTER, aplicada: las columnas están en Q-01), `migraciones/2026-12-09_catalogo_tipo_actividad.sql` (CREATE + INSERT, pendiente: no hay `catalogo`, Q-14), `migraciones/2026-12-09_tipo_actividad_historico.sql` (UPDATE de `tipoActividad`, pendiente).

### 4.2 Lecturas de SmartFactory [C]

| Función | Tabla | Filtro |
|---|---|---|
| `usuarios_service::consultar_marcaje_activo` | `marcajeactivo` | `username` |
| `marcajes_service::obtener_mac_por_recurso` | `macdirectorio` | `recurso OR recursoalternativo` |
| `marcajes_service::consultar_marcaje_activo_por_recurso_o_topic` | `marcajeactivo` | `recurso OR topic` |
| `persistencia_marcajes_service::validar_apertura_marcaje_real` | `marcajeactivo` | `username`; `topic OR recurso` |
| `persistencia_marcajes_service::listar_marcajes_activos_bd` | `marcajeactivo` | todas |
| `cierres_service::_obtener_datos_cierre_datossensados` | `datossensados` | `numOp, actividad [, mac]` |
| `cierres_service::_construir_query_suma_mt_anterior` | `resumenmarcajes` | clave + `MT` + frontera |
| `cierres_service::_obtener_ot_fijada` | `marcajeactivo` | 5 columnas |
| `cierres_service::_construir_query_agregado_final`, `cierres_service::_construir_query_suma_pliegos_incorrectos` | `resumenmarcajes` | clave + `estado <> 'F'` [+ frontera] |
| `cierres_service::obtener_ultimo_resumen_recurso_usuario` | `resumenmarcajes` | `recurso, username` |
| `mqtt_persistencia_simulada_service::_buscar_cantpliegos_anterior` | `mensajes_mqtt` | `mac` |
| `ordenes_service::obtener_recursos_existentes_improductivo` | `macdirectorio` | todas |
| `mqtt_service::_obtener_macs_desde_bd` (`MqttMonitorService`) | `macdirectorio` | todas |
| `auth_service::validar_usuario_elevado` | `superusuarios` | `username, password` |

## 5. Volúmenes (2026-12-14)

| Tabla | Filas (estimadas) | Datos | Índices | Crecimiento | Fuente |
|---|---|---|---|---|---|
| `mensajes_mqtt` | ~42,2 M | 6,0 GB | **15,5 GB** | Ids al mes (`AUTO_INCREMENT`, cota superior de las filas): ~7,1 M (sep), 6,8 M (oct), 6,1 M (nov); 2,6 M del 1 al 14 de diciembre. Filas reales en noviembre: 3 826 485, el 62,7 % de su delta de ids (Q-40); la diferencia puede ser un segundo escritor que repite mensajes (≈ 50 %) o descartes y huecos de la propia web [?] | Q-07, Q-18b, Q-40 |
| `detecciontiempoimproductivo` (escritor externo, AM-16) | ~26,7 M | 1,3 GB | — | AUTO_INCREMENT 28,6 M | Q-07 |
| `datossensados` | ~11,0 M | 1,8 GB | 0,7 GB | Residuo por mes: 1,5-2,9 M (may-ago), 1,2 M (sep), 0,3 M (oct), 0,9 M (nov), 0,4 M (dic, parcial); 5 840 con fecha cero. AUTO_INCREMENT 58 M | Q-07, Q-16b |
| `resumenmarcajes` | 10 397 | 1,6 MB | 0,5 MB | ~550 filas al mes desde 2025-05 [I] | Q-07, Q-15 |
| `historico_mensajes_mqtt` | 1 274 | 0,5 GB | — | Una fila por MAC y día; proceso Python diario (Q-37) | Q-07, Q-29, Q-37 |
| `marcajeactivo` | 5 | — | — | AUTO_INCREMENT 7 291 | Q-01, Q-17 |
