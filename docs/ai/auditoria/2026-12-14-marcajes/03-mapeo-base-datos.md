# 03 — Mapeo de base de datos (auditoría de marcajes, fase A)

Base `863e894` · etiquetas [C]/[I]/[?] · req. §4. Sin conexión a ninguna BD (C-4): el esquema se reconstruye con el SQL del código, `migraciones/`, `docs/ai/02-base-de-datos.md` y los resultados ya obtenidos por Pablo en `.trabajo-ia/` (carpeta local, no versionada). Lo que no se ve ahí es **[?]** y tiene su consulta `Q-n` en `.trabajo-ia/auditoria-marcajes/consultas_auditoria.sql`.

Fuentes de esquema:
- `resumenmarcajes`: `SHOW CREATE TABLE` (`.trabajo-ia/tipo-actividad/resultados_sql/0_1.csv`, fase 0 de `tipoActividad`, 2026-12-07) [C]. Motor InnoDB, `utf8mb3`. MySQL 8.4.3 (`0_0.csv`) [C].
- `datossensados`: `SHOW COLUMNS` del 2026-10-12 recogido en `docs/ai/02-base-de-datos.md` §2 [C en esa fecha].
- `marcajeactivo`: columnas que usa el código + `migraciones/2026-11-24_marcajeactivo_resolucion_ot.sql` (aplicada según el usuario, P-18) [C uso / ? DDL].
- `mensajes_mqtt`, `macdirectorio`, `superusuarios`: solo las columnas que usa el código [? DDL].

## 1. Inventario

### 1.1 SmartFactory (`smartfactory`, lectura y escritura)

| Tabla | Propósito | Tipo | Identificador | Relaciones | Escrituras | Lecturas | Ciclo de vida |
|---|---|---|---|---|---|---|---|
| `marcajeactivo` | Marcajes abiertos ahora | Operativa (estado) | PK [?] (Q-01). Clave lógica: `username` (un marcaje por operario), `recurso`/`topic` (uno por máquina); el cierre identifica la fila por `numOp+recurso+actividad+username+topic` y borra por `numOp+actividad+username` | Lógicas: `topic = macdirectorio.mac + '-OP'`; `numOp+actividad+mac` ↔ `datossensados`; se copia a `resumenmarcajes` | INSERT apertura (`services/persistencia_marcajes_service.py:305`, `461`); DELETE cierre (`services/cierres_service.py:979`); DELETE heredado (`services/persistencia_marcajes_service.py:605`) | V1, V3, V6, V7, identificación, sincronización, OT fijada, existencia (§4) | INSERT al abrir → **nunca UPDATE** → DELETE al cerrar [C] |
| `resumenmarcajes` | Resultado contable de cada cierre y agregado `F` | Histórica / consolidación | `idrelacion int AUTO_INCREMENT` PK + `UNIQUE` sobre la misma columna [C DDL] | Sin FK [C DDL]. Lógicas: `numOp`→`job200.j_number`, `wo_number`→`wo`, `tk_id`→`wo_task200`, `username`→`staf.staf_code` (salvo `'SMARTFACTORY'`), `recurso`→`act.act_cc`; la `F` agrega las filas de operario de su clave | INSERT operario (`services/cierres_service.py:908`), INSERT `F` (`971`). Fuera del código: correcciones manuales (P-11, D-8) y migración de `tipoActividad` (pendiente) | ΣMT, agregado `F`, suma de pliegos, último resumen (retorno), diagnóstico; consumidores externos [?] (P-05) | Solo se añade desde el código; nunca se borra ni actualiza por código [C] |
| `datossensados` | Lecturas del sensor del ciclo en curso | Temporal operativa | `idrelacion int PK AI` (02 §2) | Lógica: `numOp+actividad+mac` ↔ marcaje; `mac` ↔ `macdirectorio` | INSERT IGNORE por mensaje (`services/mqtt_persistencia_simulada_service.py:333`); DELETE en todo cierre (`services/cierres_service.py:975`) | Cierre: cantidad y tiempos (`services/cierres_service.py:198-247`); diagnóstico (`435-442`) | Del primer DATOS al cierre de la clave + MAC [C]; puede conservar filas si el DELETE falla o llegan DATOS sin cierre posterior [I] |
| `mensajes_mqtt` | Histórico de mensajes DATOS (incluido `numOp=100`) | Histórica / auditoría | [?] (Q-03) | `mac` ↔ `macdirectorio` | INSERT IGNORE por mensaje (`services/mqtt_persistencia_simulada_service.py:324`) | Último `cantpliegos` por MAC para el conglomerado (`120-126`) | Crece sin borrado en el código [C]; retención externa [?] (Q-07, Q-18) |
| `macdirectorio` | Recurso ↔ MAC del sensor | Maestra / configuración | [?] (Q-04) | `recurso` y `recursoalternativo` ↔ centro de costo; `mac` → topics | **Ninguna** en el código [C]; mantenimiento manual [?] | V2 (`services/marcajes_service.py:28-34`); recursos improductivos (`services/ordenes_service.py:64-68`); suscripciones (`services/mqtt_service.py:81`) | Leída en cada apertura y al arrancar MQTT |
| `superusuarios` | Usuarios elevados | Maestra / seguridad | [?] (Q-05) | — | Ninguna | `auth_service::validar_usuario_elevado` | — |
| `catalogo` | Motivos improductivos (`ACTIVIDAD_IMPRODUCTIVA`) | Maestra (prevista) | `idcatalogo` PK, `UNIQUE (tipoCatalogo, codigo)` | `codigo` ↔ `actividad` de la OP `12345` | Migración `migraciones/2026-12-09_catalogo_tipo_actividad.sql` | Prevista en v20.28/v20.29 (`docs/ai/16-adr-tipo-actividad.md`) | **No creada** según `docs/ai/02-base-de-datos.md` §2 [?] (Q-14) |

### 1.2 Optimus (solo lectura) [C]

| Tabla | Uso en el marcaje | Lectores |
|---|---|---|
| `staf` | Operario (`staf_code`, `staf_name`, `staf_resource`, `staf_discontinued`) | `services/usuarios_service.py:34-43` |
| `job200` | Existencia y elegibilidad de la OP; descripción y cantidad | `resolucion_ot_service::leer_op` |
| `wo`, `wo_task200` | OT y tarea de la actividad; actividades cotizadas/no cotizadas; respaldo de OT en el cierre | `resolucion_ot_service::resolver_desde_optimus`, `ordenes_service::obtener_actividades_por_recurso`, `cierres_service::_obtener_wo_tk` |
| `wo200` | Lista de recursos (sin filtrar por OP) | `services/ordenes_service.py:21-28` |
| `act`, `cc` | Actividades vigentes del centro de costo; nombre del recurso | `services/ordenes_service.py:21-28`, 165-178, 196-209 |

`wo` y `wo200` aparecen como tablas distintas en el código; si son la misma tabla o una vista: [?] (P-17, Q-20).

## 2. Campos relevantes y significado en el proceso

### 2.1 `marcajeactivo` [C uso]

| Campo | Origen al abrir | Uso |
|---|---|---|
| `numOp` | `job200.j_number` (texto en el código; tipo en BD [?]) | Clave lógica; filtro de `datossensados` y del DELETE |
| `descrip`, `cantidad` | `j_title1`, `j_quantity` (en `12345`: texto fijo y `12345`) | Solo visual; `cantidad` **no** se lee al cerrar: el cierre usa la del objeto del navegador (`services/cierres_service.py:571`) |
| `recurso` | Centro de costo elegido | V3, V7, OT fijada, existencia |
| `actividad` | `tk_code` de Optimus o motivo improductivo | Clave lógica |
| `username` | `staf_code` | V1, V6; DELETE del cierre |
| `topic` | `{mac}-OP` de `macdirectorio` | V3, V7, existencia; la MAC del cierre sale de aquí o del objeto del navegador |
| `produccionUnidad` | Siempre `'UNIDAD'` (`services/marcajes_service.py:122-131`) | No se copia al resumen |
| `wo_number`, `tk_id`, `estadoResolucion`, `tituloOt` | Resolución de OT (desde 2026-11-24) | Copiados al resumen por `_obtener_ot_fijada`; **no** los lee la sincronización (`services/persistencia_marcajes_service.py:83-87`) |
| Hora de apertura | **No existe** en el INSERT | La memoria usa la hora del servidor al construir el objeto |

### 2.2 `resumenmarcajes` [C DDL]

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
| `totalUsuario` | int | Pliegos buenos declarados (`totalUsuarioCierre`, sin validar en el servidor, R-32) | **El del operario que cierra**, no una suma |
| `wo_number`, `tk_id` | int | OT fijada al abrir (0/0 en `SIN_TAREA`; respaldo Optimus si no hay estado) | Los del cierre actual |
| `pliegosIncorrectos` | int | Declarado (NULL en `12345` o clientes antiguos) | `SUM` de filas de operario de la clave |
| `variable01` | int | `1` solo en el MD de la pausa improductiva | No se escribe |
| `enviado`, `produccionUnidad`, `usuarioFinalizacion` | int / varchar / varchar | **No las escribe la web** | No |
| `tipoActividad` | int | No se escribe hasta v20.28 (prevista) | No |

### 2.3 `datossensados` y `mensajes_mqtt` [C uso]

| Campo | Origen | Uso |
|---|---|---|
| `idmensaje` | `"{mac} {fecha} {tiempo}"` (`services/mqtt_persistencia_simulada_service.py:300`) | Pensado para deduplicar; sin `UNIQUE` en `datossensados` (R-08); en `mensajes_mqtt` [?] (Q-03) |
| `numOp`, `actividad` | Payload del ESP | Filtro del cierre (deben coincidir con `marcajeactivo`) |
| `cantpliegos` | Contador del ESP | El **último** por `fechatiempo` es la base de `cantidadreal` |
| `fecha`, `tiempo`, `fechatiempo` | Reloj del ESP | Orden de lecturas, tiempos y duración del resumen |
| `mac` | Topic | Filtro del cierre (lectura condicionada, DELETE siempre con `mac`) |
| `actividadreal`, `velocidadreal`, `unidadesSensadasPeriodo` | Payload | No intervienen en el marcaje [C] |
| `unidadesCalculadasConglomerado` (solo `mensajes_mqtt`) | Diferencia con el mensaje anterior de la MAC | Alertas; no interviene en `cantidadreal` |
| `flagcorreo` (solo `datossensados`, 02 §2) | — | No la usa el código [C]; quién la usa [?] |

### 2.4 `macdirectorio` y `superusuarios` [C uso]

- `macdirectorio`: `mac`, `recurso`, `recursoalternativo` (existencia por BD [?], P-09), `descripcion`.
- `superusuarios`: `username`, `password` (comparada en texto en el SQL), rol en la **9.ª columna** (`fila[8]`). Nombres reales de las columnas [?] (Q-05).

## 3. Relaciones, claves, índices y dependencias

### 3.1 Relaciones sin clave foránea

Ninguna relación del proceso está protegida por FK: en `resumenmarcajes` no hay ninguna [C DDL]; en el resto, desconocido [?] (Q-09). Todas son **lógicas por valor** [C]:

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

`numOp` (int en `resumenmarcajes`/`datossensados`; el código lo compara como texto: conversión implícita de MySQL [C]) · `actividad` · `recurso` · `username` · `topic`/`mac` · `idrelacion` (orden de inserción) · `estado` (rol de la fila) · `variable01` · `wo_number`/`tk_id`.

### 3.3 Índices

| Tabla | Conocidos | Consultas del proceso que filtran por otras columnas |
|---|---|---|
| `resumenmarcajes` | PK `idrelacion`; `UNIQUE idrelacion_UNIQUE` (duplica la PK); `idx_resumenmarcajes_numop_tiempoinicio (numOp, tiempoinicio)` [C] | Frontera por `recurso` (`services/cierres_service.py:397-405`, `73-80`); retorno por `recurso + username ORDER BY tiempofinal` (`101-108`). EXPLAIN de la ΣMT en `docs/ai/05-cantidadreal.md` §1 (recorre ~9 762 filas) |
| `datossensados` | PK `idrelacion`; `numOp` con índice (MUL) [C 2026-10-12] | Cierre por `numOp + actividad + mac ORDER BY fechatiempo` |
| `marcajeactivo` | [?] | Por `username`, `recurso`, `topic` y las 5 columnas |
| `mensajes_mqtt` | [?] | **Una consulta por mensaje** `WHERE mac ORDER BY fechatiempo DESC LIMIT 1` |
| `macdirectorio` | [?] | `recurso OR recursoalternativo` |

Consultas: Q-08 (índices), Q-21…Q-23 (EXPLAIN).

### 3.4 Campos redundantes [C]

- `mensajes_mqtt` y `datossensados` guardan el mismo mensaje (salvo `numOp = 100`).
- `fecha` + `tiempo` + `fechatiempo` en ambas tablas.
- `marcajeactivo.topic` es derivable de `macdirectorio`; `descrip`, `cantidad`, `tituloOt` son copias de Optimus.
- `marcajeactivo.produccionUnidad` siempre `'UNIDAD'`.
- La fila `F` repite sumas de las filas de operario; la última `F` de la clave es el total (D-5, D-9, D-15).
- `UNIQUE` sobre `idrelacion`, que ya es PK.

### 3.5 Registros que pueden quedar huérfanos

| Registro | Cómo | Nivel |
|---|---|---|
| `datossensados` sin marcaje | DELETE del cierre fallido (sin comprobar); DATOS que llegan tras un MT sin relevo o tras un paro no recibido; DATOS cuyo `numOp`/`actividad` no coinciden con ningún marcaje | C mecanismo / ? cantidad (Q-16) |
| `marcajeactivo` sin dueño real | DELETE del cierre fallido; marcajes del endpoint heredado o de otra instancia | C mecanismo / ? (Q-17) |
| Fila FINAL de operario sin `F` | INSERT `F` sin comprobar | C mecanismo / ? (Q-19) |
| `mensajes_mqtt`/`marcajeactivo.topic` de una MAC dada de baja en `macdirectorio` | Sin FK ni limpieza | I |
| `resumenmarcajes` con `numOp`, OT o usuario que ya no existen en Optimus | Copias sin FK | I |

### 3.6 Dependencias no evidentes

1. `datossensados` se asocia al marcaje solo si el ESP envía la misma `numOp` y `actividad` que recibió en el inicio [I: depende del firmware, P-01].
2. ΣMT y `F` improductiva dependen del **orden de inserción** (`idrelacion`) y de filas de **otras** claves en el mismo recurso (frontera, D-10).
3. Tiempos y duración dependen del **reloj del ESP**; el retorno ordena por ese reloj.
4. La OT del resumen depende de que la fila de `marcajeactivo` coincida en 5 columnas, `topic` incluido; si no, se recalcula en Optimus.
5. Las suscripciones MQTT dependen de `macdirectorio` **en el arranque**.
6. Corregir a mano `resumenmarcajes` cambia los cierres posteriores (ΣMT, R-35) pero no las `F` ya escritas (R-36).
7. `username` = `staf_code` en las tablas, `staf_name` en la respuesta de identificación.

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

No hay ningún `UPDATE` en el código de la aplicación [C]. Fuera del código: `migraciones/2026-11-24_marcajeactivo_resolucion_ot.sql` (ALTER, aplicada según el usuario), `migraciones/2026-12-09_catalogo_tipo_actividad.sql` (CREATE + INSERT, pendiente), `migraciones/2026-12-09_tipo_actividad_historico.sql` (UPDATE de `tipoActividad`, pendiente).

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

## 5. Volúmenes conocidos

| Dato | Valor | Fuente | Nivel |
|---|---|---|---|
| Filas de `resumenmarcajes` | 10 116 (2026-12-09) | `.trabajo-ia/tipo-actividad/resultados_sql/0_8.csv`; `docs/ai/02-base-de-datos.md` §2 | C en esa fecha |
| Filas `F` | 3 334 productivas + 84 improductivas (2026-12-07 [I]) | `.trabajo-ia/tipo-actividad/resultados_sql/0_2.csv` | C |
| `AUTO_INCREMENT` de `resumenmarcajes` | 10 481 (DDL de la fase 0) frente a ~10 022 filas del recuento de la misma fase: hay identificadores sin fila | `0_1.csv`, `0_2.csv` | ? (huecos por borrados manuales o INSERT fallidos: Q-15) |
| Tamaño, crecimiento y retención de `datossensados`, `mensajes_mqtt`, `marcajeactivo` | — | — | ? (Q-06, Q-07, Q-18) |
