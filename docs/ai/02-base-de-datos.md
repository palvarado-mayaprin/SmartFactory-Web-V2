# 02 — Base de datos y persistencia

> ⚠️ Las credenciales y hosts están en claro en `db/conexion.py` (y los valores por defecto de MQTT en `services/mqtt_service.py:64-65`). **No los copies en documentación, logs ni mensajes.** Ver `09-riesgos.md` R-14.

## 1. Orígenes de datos [C]

| Clase (`db/conexion.py`) | Destino | Uso | Parámetros SQL | Ante error |
|---|---|---|---|---|
| `dtbSmartFactory` (9-50) | MySQL `smartfactory` | Lectura **y escritura** | **No**: query como string | Ante `mysql.connector.Error`: `print` y devuelve **`None`**. Cualquier otra excepción **se propaga** (ver abajo) |
| `dtbOptimus` (53-73) | MySQL Optimus `mayaprin` (ERP) | Lectura (`_obtener_wo_tk`) | No | **Lanza excepción** (sin `try`) |
| `dtbOptimus1` (76-109) | Igual | Lectura (usuarios, OP, actividades) | **Sí** (`%s`) | Devuelve `None` |
| `dtbEntregasDiarias` (112-140) | SQL Server `entregasDiarias` | Sin uso activo (consulta comentada) | No | `None`. El `finally` fallaría si `connect` falla, porque `cursor` queda sin definir [C] |

### Semántica de `dtbSmartFactory.consultaSmartFactory` [C]

- Abre una **conexión nueva por consulta**. No hay pool. **No hay transacciones entre sentencias.**
- Si la query (tras `strip().lower()`) empieza por `insert`, `update` o `delete` → `commit` y devuelve la cadena `"Operación exitosa"`, **aunque haya afectado 0 filas**.
- Si no → `fetchall()`: una lista, **vacía** si no hay filas.
- Ante un error de MySQL → `None`.
  - Solo se captura **`mysql.connector.Error`** (`db/conexion.py:41-44`). Cualquier otra excepción (por ejemplo, un error de Python en el propio método) **se propaga** al llamador; el `finally` cierra cursor y conexión igualmente [C] (E5, Fase 4).
  - ⚠️ Casi todos los llamadores usan `if not resultado`, que **no distingue "sin filas" de "error"**. Ver R-03.
- Al escribir código nuevo contra esta clase, trata `None` como error, `[]` como "sin filas" y **no supongas** que nunca lanza.

### Construcción de SQL [C]

- Se usan f-strings escapando solo `'` → `''`:
  - `limpiar_sql` (`services/marcajes_service.py:8-19`)
  - `_limpiar_sql` (`services/auth_service.py:6-13`)
  - `_escape_sql` (`services/mqtt_persistencia_simulada_service.py:59-65`)
- No se escapa `\`. Con la configuración por defecto de MySQL (barra invertida como escape), un valor que termine en `\` puede romper la consulta [I]. Las entradas son internas, pero `username`/`password` del login elevado las escribe el usuario. Ver R-15.

## 2. Tablas `smartfactory` (MySQL)

### Esquema observado [C, foto del 2026-10-12 tomada del `SHOW COLUMNS` de `logs/cantidadreal_negativos.log`]

- **`datossensados`**:
  - Columnas: `idrelacion int PK AI`, `numOp int (MUL)`, `cantpliegos int`, `actividad varchar(50)`, `actividadreal double`, `velocidadreal int`, `fecha date`, `tiempo time`, `fechatiempo datetime`, `flagcorreo bit(1)`, `mac varchar(12)`, `unidadesSensadasPeriodo int`, `idmensaje varchar(100)`.
  - **`idmensaje` no tiene índice UNIQUE.**
- **`resumenmarcajes`**:
  - Columnas: `idrelacion int PK AI`, `numOp int (MUL)`, `recurso varchar(50)`, `actividad varchar(50)`, `cantidadcot int`, `cantidadreal int`, `username varchar(50)`, `tiempoinicio datetime`, `tiempofinal datetime`, `duracion bigint`, `estado varchar(2)`, `enviado int`, `totalUsuario int`, `wo_number int`, `tk_id int`, `produccionUnidad varchar(100)`, `usuarioFinalizacion varchar(50)`, `variable01 int`.
  - **`pliegosIncorrectos int DEFAULT NULL`** (v20.24). La creó el usuario en `smartfactory.resumenmarcajes` el 2026-11-14 **[declarado por el usuario; no verificado con `SHOW COLUMNS`]**. Es INT con signo, así que **la BD no impide negativos**: los rechazan la API (422) y el servicio. Significado: pliegos incorrectos o rechazados que declara el operario. Es **independiente** de `totalUsuario` (pliegos buenos declarados) y de `cantidadreal` (sensor). `NULL` = no registrado (filas históricas, clientes antiguos y tiempos improductivos). En la fila `F`, su alcance está en `10-decisiones-pendientes.md` §3.4 (P-16).
  - **`tipoActividad int DEFAULT NULL`** [C, `SHOW CREATE TABLE` de la fase 0, 2026-12-07]. La creó Pablo. **1 = productiva, 2 = improductiva** (`16-adr-tipo-actividad.md`). Hasta v20.27 **nadie la escribía**: las 10 116 filas tenían `NULL` (2026-12-09). **Desde v20.28.0** la escribe el cierre, con el mismo valor, en la fila del operario y en la `F` (entero sin comillas; `cierres_service.py:694`, `702`, `727` y `982`), según el catálogo `ACTIVIDAD_IMPRODUCTIVA` (`catalogo_service::es_actividad_improductiva`); el histórico se clasificó con `migraciones/2026-12-09_tipo_actividad_historico.sql` (ejecutado por Pablo el 2026-12-15/16, `16` §6).
  - **Sin claves únicas de negocio.**
- **`catalogo`** (creada el 2026-12-15/16 con `migraciones/2026-12-09_catalogo_tipo_actividad.sql`, antes de desplegar v20.28.0, `16` §6, C-1, C-5; sin ella todos los cierres → 409 `ERROR_BD_CATALOGO`, R-39): catálogo genérico. `idcatalogo int PK AI`, `tipoCatalogo varchar(50)`, `codigo varchar(50)`, `descripcion varchar(100)`, `orden int NULL`, `activo tinyint(1) DEFAULT 1` (baja lógica, nunca `DELETE`), `fechaAlta`, `fechaModificacion`; `UNIQUE (tipoCatalogo, codigo)`. Único tipo previsto: `ACTIVIDAD_IMPRODUCTIVA` (COMIDA, MANTO, FALLA, CAMBIO). La mantiene TI por SQL (`16` D-9).
- **`marcajeactivo`, `mensajes_mqtt`, `macdirectorio`, `superusuarios`**: esquema **[?]**. Solo se conocen las columnas que usa el código. Se desconoce si `marcajeactivo` tiene UNIQUE (P-03).

> `numOp` es `int` en BD. El código lo trata como texto (`'12345'`). MySQL lo convierte implícitamente [C]. El valor MQTT `"N/A"` se transforma en `"100"` antes de insertar (`services/mqtt_persistencia_simulada_service.py:88-90`).

### Quién lee y escribe cada tabla [C]

| Tabla | Operación | Archivo::función (línea) | Disparador |
|---|---|---|---|
| `marcajeactivo` | INSERT | `persistencia_marcajes_service::iniciar_marcaje_real_bd` (306), `::iniciar_marcaje_improductivo_bd` (480) | Apertura productiva, improductiva o relevo. Desde el 2026-11-24 escribe también `wo_number`, `tk_id`, `estadoResolucion` y `tituloOt` (`marcajes_service::construir_insert_marcajeactivo`) |
| `marcajeactivo` | DELETE (`numOp+actividad+username`) | `cierres_service::ejecutar_cierre_marcaje_real` (922) | Cierre FINAL/MD/MT |
| `marcajeactivo` | DELETE (`username+numOp+recurso+actividad[+topic]` LIMIT 1) | `persistencia_marcajes_service::cerrar_marcaje_real_bd` (605) | Endpoint heredado `cerrar-real-bd`, **sin uso en la UI** |
| `marcajeactivo` | SELECT | `usuarios_service::consultar_marcaje_activo`, `marcajes_service::consultar_marcaje_activo_por_recurso_o_topic`, `persistencia_marcajes_service::validar_apertura_marcaje_real`, `::listar_marcajes_activos_bd`, `cierres_service::ejecutar_cierre_marcaje_real` (787), `cierres_service::_obtener_ot_fijada` (OT fijada, 2026-11-24) | Validaciones, sincronización y OT del cierre |
| `resumenmarcajes` | INSERT fila de usuario | `cierres_service::ejecutar_cierre_marcaje_real` (924). Texto armado en `simular_cierre_marcaje` (692-704); desde v20.28 con `tipoActividad` | Todo cierre |
| `resumenmarcajes` | INSERT fila `SMARTFACTORY`/`F` | `cierres_service::ejecutar_cierre_marcaje_real` (980-987); desde v20.28 con `tipoActividad` (de `valores`) | Solo FINAL |
| `resumenmarcajes` | SELECT SUM MT, agregado FINAL, último registro | `_obtener_suma_mt_anterior` (320), `ejecutar_cierre_marcaje_real` (816-822), `obtener_ultimo_resumen_recurso_usuario` (58-102) | Cálculo y flujos posteriores |
| `resumenmarcajes` | SELECT `SUM(pliegosIncorrectos)` de filas de operario (v20.24) | `_construir_query_suma_pliegos_incorrectos` (49-55), ejecutada en `ejecutar_cierre_marcaje_real` (836-843) | Solo FINAL, para la fila `F` |
| `catalogo` | SELECT `ACTIVIDAD_IMPRODUCTIVA` activo por `codigo` (v20.28.0, `16` C-2) | `catalogo_service::es_actividad_improductiva`, llamada en `simular_cierre_marcaje` (635), después de la OT fijada y antes del MQTT, y (v20.29.0, `16` C-8) en `persistencia_marcajes_service::iniciar_marcaje_improductivo_bd` (417), antes de cualquier efecto. Además (v20.29.0, C-7) `catalogo_service::listar_motivos_improductivos` (activos, `ORDER BY orden, codigo`) para `GET /api/catalogo/motivos-improductivos` | Todo cierre; apertura improductiva; pantalla (selector y pausa) |
| `datossensados` | INSERT IGNORE | `mqtt_persistencia_simulada_service::procesar_persistencia_mqtt` (333) | Cada mensaje `-DATOS` con `numOp≠100` |
| `datossensados` | DELETE (`numOp+actividad+mac`) | `cierres_service::ejecutar_cierre_marcaje_real` (918) | Todo cierre (también MT) |
| `datossensados` | SELECT (cantidad, tiempos) | `cierres_service::_obtener_datos_cierre_datossensados` (167-216) | Cierre |
| `mensajes_mqtt` | INSERT IGNORE | `procesar_persistencia_mqtt` (324) | Cada mensaje `-DATOS` |
| `mensajes_mqtt` | SELECT último `cantpliegos` por MAC | `_buscar_cantpliegos_anterior` (111-154) | Cada mensaje `-DATOS` |
| `macdirectorio` | SELECT | `marcajes_service::obtener_mac_por_recurso` (22-41), `ordenes_service::obtener_recursos_existentes_improductivo` (133-159), `mqtt_service::_obtener_macs_desde_bd` (72-85) | Apertura, improductivo, arranque MQTT |
| `superusuarios` | SELECT `*` | `auth_service::validar_usuario_elevado` (16-58). El rol se lee por **posición** `fila[8]` | Login elevado |

Columnas de `resumenmarcajes` que la web **no escribe** [C]: `enviado`, `produccionUnidad`, `usuarioFinalizacion` y, hasta v20.28.0, `tipoActividad` (`16`). Quién las usa: **[?]** (P-05).

### Funciones de cada tabla según la documentación histórica [I]

- `marcajeactivo`: marcajes abiertos en este momento. Una fila por operario activo.
  - **Columnas de la OT fijada al abrir** (migración aplicada en producción por el usuario, informada el 2026-11-24; `14-resolucion-ot.md` §2.4), todas nulables: `wo_number INT`, `tk_id INT`, `estadoResolucion VARCHAR(12)` (`AUTOMATICA`/`ELEGIDA`/`SIN_TAREA`) y `tituloOt VARCHAR(60)`.
  - Escriben: las aperturas productiva, improductiva (`SIN_TAREA`) y de relevo (heredadas). Las rutas sin resolución (`preparar-inicio`/`simular-inicio`, solo vista previa) dejan `NULL`.
  - Lee: `cierres_service::_obtener_ot_fijada`, que copia `wo_number`/`tk_id` a `resumenmarcajes` (fila del operario y fila `F`). `listar_marcajes_activos_bd` **no** las lee (la memoria no las conoce).
  - **`fechaApertura DATETIME NULL DEFAULT CURRENT_TIMESTAMP`** (v20.30, decisión de Pablo del 2026-12-28; migración `migraciones/2026-12-28_marcajeactivo_fecha_apertura.sql`, pendiente de ejecutar **antes** del despliegue). La pone MySQL: el INSERT de la apertura no la menciona. `NULL` = marcaje abierto antes de la migración. La lee solo `listar_marcajes_activos_bd`, como segundos transcurridos (`TIMESTAMPDIFF` con `NOW()`), para no depender de la zona horaria de MySQL. Se pierde al cerrar (DELETE): no se copia a `resumenmarcajes` y no decide P-34.
- `datossensados`: tabla **temporal operativa**. Se limpia al cerrar (README_V20 "Notas importantes").
- `mensajes_mqtt`: **histórico permanente** (README_V20).
- `resumenmarcajes`: resultado contable de cada marcaje. La fila `F` es el agregado de la actividad.

### Valores de `resumenmarcajes.estado` [C] (`cierres_service.py:610`, `857`)

| Valor | Significado |
|---|---|
| `NULL` | Fila del operario en un FINAL |
| `'MD'` | Reporte parcial con la máquina detenida (MD) |
| `'MT'` | Reporte parcial sin detener la máquina (MT) |
| `'F'` | Agregado `SMARTFACTORY` de un FINAL |

`variable01 = 1` marca un MD originado por la *pausa por actividad improductiva* (v20.22) [C].

## 3. Tablas Optimus (`mayaprin`, solo lectura) [C]

| Tabla | Uso | Archivo |
|---|---|---|
| `staf` | Operarios (`staf_code`, `staf_name`, `staf_resource`, `staf_discontinued`) | `services/usuarios_service.py:34-43` |
| `job200` | Existencia, elegibilidad (`j_status`, `j_state`, `j_locked`), descripción y cantidad de la OP (desde 2026-11-24) | `services/resolucion_ot_service.py::leer_op` |
| `wo`, `wo_task200` | OT de la OP (`wo_job`) y tareas de la actividad para resolver la OT (desde 2026-11-24) | `services/resolucion_ot_service.py::resolver_desde_optimus` |
| `wo200` | Solo la lista de recursos (sin filtrar por OP, R-10). Ya no se usa para buscar la OP. Desde v20.32 se consulta al arrancar y al caducar la lista en memoria (10 min), no en cada búsqueda | `services/ordenes_service.py:24-31` |
| `wo_task200`, `wo`, `act`, `cc` | Recursos y actividades vigentes de cualquier OT de la OP (`act_discont = '0'`) | `services/ordenes_service.py:24-31, 234-295` |
| `wo` | `wo_number`/`tk_id` para el resumen | `services/cierres_service.py:275-307` |

### ⚠️ `username` no significa lo mismo en todas partes [C] (E4, Fase 4)

| Dónde | Contenido de `username` | Evidencia |
|---|---|---|
| Respuesta de identificación (`usuario.username` en la UI) | **`staf_name`** (nombre del operario) | `services/usuarios_service.py:46-52` |
| `smartfactory.marcajeactivo.username` y `resumenmarcajes.username` (filas de usuario) | **`staf_code`** (el `codigo_usuario` que envía la UI) | `services/marcajes_service.py:386, 428`; `services/persistencia_marcajes_service.py:119` |
| `resumenmarcajes.username` en filas `F` | Literal `'SMARTFACTORY'` | `services/cierres_service.py:907-913` |
| `smartfactory.superusuarios.username` | Login del usuario elevado | `services/auth_service.py:16-58` |

En la UI, el código del operario está en `usuarioActual.code`. Para buscar, filtrar o comparar marcajes usa el **código** (`staf_code`), nunca `usuarioActual.username`.

## 4. Problemas, recomendaciones y pendientes

- **Problemas**: R-01 (cierre no atómico), R-03 (error tratado como "sin filas"), R-08 (sin UNIQUE en `idmensaje`), R-14 (credenciales), R-15 (SQL por concatenación). Detalle en `09-riesgos.md`.
- **Recomendaciones (no aprobadas)**:
  - Capa de repositorio con parámetros.
  - Transacción única para el cierre.
  - Distinguir error de vacío lanzando excepción.
  - Credenciales en variables de entorno.
  - Ver `10-decisiones-pendientes.md`.
- **Pendiente**:
  - Obtener el DDL real (`SHOW CREATE TABLE`) de las 6 tablas `smartfactory` en modo lectura (P-03).
  - Identificar a los consumidores de `resumenmarcajes` (P-05).
