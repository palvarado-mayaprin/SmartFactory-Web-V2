# 02 — Flujo completo del marcaje (auditoría de marcajes)

Base `863e894` · etiquetas [C]/[I]/[?] como en `01-arquitectura-actual.md` · req. §3.1-§3.3. Las rutas sin carpeta de las fichas se resuelven así: `app.js` = `static/js/app.js`; los servicios, en `services/`.

**Marcaje** = operario (`staf_code`) + OP (`numOp`) + recurso (centro de costo) + actividad + topic `{mac}-OP`. **Improductivo** = OP centinela `12345` (`services/cierres_service.py:30`, `services/resolucion_ot_service.py:17`, `static/js/app.js:344`). No hay identificador propio del marcaje: la clave es la combinación de columnas [C].

Índice de fichas: F-01 identificación · F-02 usuario elevado · F-03 OP y recursos · F-04 actividades · F-05 OT y tarea · F-06 apertura productiva · F-07 apertura improductiva · F-08 durante: DATOS MQTT · F-09 durante: memoria, WS y sincronización · F-10 cierre (común) · F-11 diferencias FINAL/MD/MT · F-12 pausa improductiva · F-13 retorno tras improductivo · F-14 relevo MT · F-15 tiraje tras ARR · F-16 cierres desde tarjetas · F-17 endpoints heredados · §18 matrices de fallo.

---

## 3.1 Inicio del marcaje

### F-01 · Identificación del operario [C]

| Elemento | Detalle |
|---|---|
| Objetivo | Saber quién es el operario y si ya tiene un marcaje abierto |
| Disparador | *Identificar con huella* (`templates/index.html:101`) o *Identificar manual* (`templates/index.html:108`); *Preparar cierre* de una tarjeta (`app.js:1731-1742`) |
| Código | `app.js::identificarConHuellaLocal` (82-107) → `huella_local/main.py::identificar_huella` (517-568; un lector a la vez, `huella_local/main.py:527`) → `app.js::identificarUsuario` (217-323) → `api/usuarios_api.py:9-23` → `usuarios_service::identificar_usuario_prueba` (30-52) y `usuarios_service::consultar_marcaje_activo` (55-85) |
| Entrada | `codigo_usuario` (texto ≥ 1, `models/schemas.py:6-7`). Con huella lo rellena el servicio local; en manual lo escribe el usuario |
| Validaciones | `staf.staf_discontinued = '0' AND staf_code = %s` (parametrizado, `services/usuarios_service.py:34-43`). Sin fila **o error de Optimus** → 404 "Usuario no encontrado o descontinuado" (`api/usuarios_api.py:13-14`; R-03) |
| Lee | Optimus `staf` (`staf_code`, `staf_name`, `staf_resource`). Marcaje activo: **primero memoria** (`services/usuarios_service.py:66-71`) y luego `marcajeactivo WHERE username = código LIMIT 1` (73-85) |
| Escribe | Nada |
| Resultado | `usuario = {code, username = staf_name, resource}`, `marcaje_activo` y `siguiente_paso` (`api/usuarios_api.py:18-23`) |
| Siguiente | Con marcaje activo → panel de cierre (`app.js:251-265`). Con `relevoMtPendiente` en la pestaña → F-14 (`app.js:270-283`). Si no → ingreso de OP (`app.js:285-294`) |

- El servidor no autentica: el código llega del navegador (R-05). La huella solo produce el código.
- `username` en `marcajeactivo`/`resumenmarcajes` = **`staf_code`**; en la respuesta de identificación, `usuario.username` = **`staf_name`** (`docs/ai/02-base-de-datos.md` §3, vigente).

### F-02 · Usuario elevado (SU/ADMIN) [C]

| Elemento | Detalle |
|---|---|
| Objetivo | Mostrar opciones avanzadas (panel MQTT, *Cierre SU/ADMIN*) |
| Código | `app.js::abrirLoginUsuarioElevado` (2018-2096) → `api/auth_api.py:15-32` → `auth_service::validar_usuario_elevado` (16-58) |
| Lee | `smartfactory.superusuarios`: `SELECT *` con usuario y contraseña en el texto SQL (`services/auth_service.py:30-36`); rol por posición `fila[8]` (`services/auth_service.py:46-47`) |
| Escribe | Nada. No emite token ni sesión |
| Resultado | Solo visibilidad CSS (`app.js::aplicarVisibilidadPorRol`, 2098-2113). El servidor no comprueba roles en ningún endpoint (R-05) |

### F-03 · OP y recurso [C]

| Elemento | Detalle |
|---|---|
| Disparador | *Buscar OP* (`templates/index.html:164`) → `app.js::buscarOp` (1255-1297) |
| Código | `api/ordenes_api.py:10-20` → `ordenes_service::buscar_orden_produccion` (89-132) |
| Entrada | `num_op`, `codigo_usuario` |
| Validaciones | `resolucion_ot_service::leer_op` (172-204): solo dígitos; `job200 WHERE j_number = %s LIMIT 2` (0 filas → `OP_INEXISTENTE`; 2 → `RESPUESTA_INVALIDA`); elegibilidad `evaluar_elegibilidad_op` (42-72): `j_status` ∈ {N, C}, `j_state = N`, `j_locked = 0`. Vuelve a identificar al usuario (`services/ordenes_service.py:98`) |
| Lee | Optimus `job200`, `staf`; recursos: `wo200 ⋈ wo_task200 ⋈ act ⋈ cc` **sin filtrar por la OP** (`services/ordenes_service.py:21-28`; R-10, P-08) |
| Escribe | Nada |
| Resultado | `orden = {num_op = j_number, descripcion = j_title1, cantidad = j_quantity}`, lista de recursos, recurso sugerido = primer código **contenido** en `staf_resource` (`services/ordenes_service.py:110-114`; R-17) y sus actividades |
| Siguiente | El operario puede cambiar de recurso: `app.js::cargarActividadesPorRecurso` (1329-1347) → F-04 |

- **MAC del recurso**: no se consulta aquí; se obtiene en la apertura (V2, F-06) con `macdirectorio WHERE recurso = R OR recursoalternativo = R LIMIT 1` (`services/marcajes_service.py:28-34`; P-09, no se modifica).

### F-04 · Actividad [C]

| Elemento | Detalle |
|---|---|
| Código | Cotizadas: `ordenes_service::obtener_actividades_por_recurso` (159-185). No cotizadas: `ordenes_service::obtener_actividades_no_cotizadas_por_recurso` (188-220) |
| Lee | Optimus `act` (`act_cc = recurso`, `act_discont = '0'`) con `EXISTS` / `NOT EXISTS` de una tarea `wo_task200` en **cualquier** OT (`wo.wo_job = OP`) |
| Escribe | Nada. Una no cotizada solo se añade a la lista local (`app.js:1440-1446`) |
| Siguiente | Clic en una actividad → `app.js::seleccionarActividad` (1467-1570) → F-05 y F-06 |

### F-05 · Resolución de OT y tarea [C]

| Elemento | Detalle |
|---|---|
| Objetivo | Fijar al abrir la OT (`wo_number`) y la tarea (`tk_id`) de la actividad |
| Disparador | Antes de confirmar: `app.js::elegirOtParaInicio` (150-183) → `POST /api/op/ots` (`api/ordenes_api.py:22-33`). En la apertura se **vuelve a resolver** en el servidor (`services/persistencia_marcajes_service.py:233`) |
| Código | `resolucion_ot_service::resolver_desde_optimus` (207-250) → `resolucion_ot_service::resolver` (89-151) |
| Lee | `job200`; `wo WHERE wo_job = %s` (≤ 100); `wo_task200 WHERE tk_wonum IN (…) AND tk_code = actividad` (≤ 500) |
| Reglas | OT abiertas `wo_status = 'N'`; tareas `tk_status = 'N'`; una tarea por OT (menor `tk_seq`, luego `tk_id`). 0 OT → `SIN_TAREA` (OT y tarea `NULL`); 1 → `AUTOMATICA`; > 1 sin elección → 409 `SELECCION_OT_REQUERIDA`; elegida no candidata → 409 `OT_NO_CANDIDATA`; error de Optimus → 503 `OPTIMUS_NO_DISPONIBLE`. OP `12345` → `SIN_TAREA` sin consultar Optimus (`services/resolucion_ot_service.py:217-218`) |
| Escribe | Nada (el resultado va al INSERT de F-06) |
| UI | Si hay que elegir: select con la descripción; ante 409 de OT, nueva elección y **un** reintento (`app.js:191-210`) |

### F-06 · Apertura productiva — `POST /api/marcajes/iniciar-real-bd` [C]

**Orden exacto de efectos** (`services/persistencia_marcajes_service.py::iniciar_marcaje_real_bd`, 211-388; `api/marcajes_api.py:77-101`):

| # | Paso | Referencia | Si falla / rechaza |
|---|---|---|---|
| 1 | Pydantic `PrepararMarcajeRequest` (num_op, numero_ot ≥ 1 opcional, descripcion, cantidad, recurso, actividad, actividad_nombre, codigo_usuario) | `models/schemas.py:34-43` | 422 |
| 2 | Actividad en blanco | 225-231 | 409 `VALIDACION_BLOQUEADA` |
| 3 | Resolución de OT en Optimus (F-05) | 233-254 | Log `APERTURA_BLOQUEADA`; 409 `RESOLUCION_OT` o 503. Nada escrito |
| 4 | V1: el usuario no tiene marcaje (memoria, luego BD) | `services/marcajes_service.py:224` | Bloquea; **error de BD → pasa** (R-03) |
| 5 | V2: MAC del recurso en `macdirectorio` (`recurso` **o** `recursoalternativo`, `LIMIT 1` sin `ORDER BY`) | `services/marcajes_service.py:232`, 22-41 | Sin fila **o error** → "No existe sensor/MAC" (409) |
| 6 | Topic = `{mac}-OP` | `services/marcajes_service.py:239` | — |
| 7 | V3: `marcajeactivo WHERE recurso = R OR topic = T` | `services/marcajes_service.py:241`, 46-85 | Bloquea; error → pasa |
| 8 | V4: mismo recurso o topic en memoria | `services/marcajes_service.py:250`, 88-119 | Bloquea (`RECURSO_O_TOPIC_MEMORIA`) |
| 9 | `produccionUnidad = 'UNIDAD'` fijo; texto del inicio MQTT; texto del INSERT | `services/marcajes_service.py:259-261`, 122-131, 134-151, 169-210 | `ValueError` en OT/estado → HTTP 500 sin efectos [C mecanismo] |
| 10 | V5-V7: campos críticos; usuario en `marcajeactivo`; `topic` o `recurso` en `marcajeactivo` | `validar_apertura_marcaje_real` (110-192) | Log `APERTURA_BLOQUEADA`; 409. Error de BD → pasa |
| 11 | Flag `ENABLE_REAL_DB_WRITES` | 285-303 | 409 `PROTEGIDO` |
| 12 | **INSERT `marcajeactivo`** | 305 | `None` → log `APERTURA_ERROR_BD`, 409, nada escrito |
| 13 | Objeto de memoria (`fecha_inicio` = hora del servidor) | 321; 50-79 | — |
| 14 | **Publicación del inicio** en `{mac}-OP` (si el flag lo permite) | 330-352 | El marcaje **queda abierto**; `ok:true` con "MQTT de inicio NO fue publicado" |
| 15 | Log `APERTURA_REAL_OK` | 354-367 | Nunca rompe el flujo (20-33) |
| 16 | API: memoria (`agregar_o_actualizar_marcaje_estado`) + WS `MARCAGES_ACTIVOS_ACTUALIZADOS` | `api/marcajes_api.py:87-96` | — |

**Registro inicial** (`services/marcajes_service.py:195-210`): `marcajeactivo (numOp, descrip, cantidad, recurso, actividad, username, topic, produccionUnidad, wo_number, tk_id, estadoResolucion, tituloOt)`. **No se guarda la hora de inicio** [C]: la tabla no tiene ninguna columna de fecha (DDL, Q-01).

Condiciones que permiten abrir: OP elegible, OT resuelta, usuario sin marcaje, recurso con MAC, máquina libre en BD y en memoria del proceso, campos completos y flag activo [C]. Entre las validaciones y el INSERT no hay bloqueo ni transacción (R-06); `marcajeactivo` no tiene ninguna clave `UNIQUE` aparte de la PK `idRelacion` (Q-01, Q-08) [C]. Dentro de un proceso las aperturas se ejecutan de una en una (`01` §2.2); hoy no hay duplicados (Q-17).

### F-07 · Apertura improductiva — `POST /api/marcajes/iniciar-improductivo` [C]

| Elemento | Detalle |
|---|---|
| Disparador | Motivo en `#ImproductivoSelect` (`COMIDA`, `MANTO`, `FALLA`, `CAMBIO`; `templates/index.html:168-173`) → *Marcar Tiempo Improductivo* (`templates/index.html:176`, `app.js::SeleccionarRecurso` 1105-1135) → **`onchange`** del select de recursos (`templates/index.html:180`) → `app.js::marcajeTiempoImproductivo` (1163-1250). También desde la pausa (F-12) |
| Entrada | `num_op = "12345"`, `cantidad = "12345"`, `descripcion = "Tiempo Improductivo"`, recurso, motivo como `actividad` (`app.js:1201-1209`) |
| Recursos ofrecidos | Todos los de `macdirectorio` (`services/ordenes_service.py:60-85`) |
| Código | `persistencia_marcajes_service::iniciar_marcaje_improductivo_bd` (392-538) |
| Validaciones | Las mismas V1-V7 (vía `marcajes_service::preparar_inicio_marcaje_improductivo`, 284-349, y `validar_apertura_marcaje_real`). Resolución fija `SIN_TAREA` con `OP_IMPRODUCTIVO`, **sin mirar el `num_op` recibido** (411) |
| Escribe | INSERT `marcajeactivo` (461) con `estadoResolucion = 'SIN_TAREA'`, OT y tarea `NULL`; publica el inicio con OP `12345` (486-508) |
| Particularidades | (a) El INSERT usa el `num_op` del cuerpo (`services/marcajes_service.py:177`); Pydantic no lo restringe (`models/schemas.py:46-53`). La UI siempre envía `12345`. (b) El objeto de memoria no lleva `descrip` ni `cantidad` (`services/marcajes_service.py:424-431`; R-18). (c) El log `APERTURA_REAL_OK` no incluye la resolución (510-518) |
| Efecto | La máquina queda ocupada y el ESP recibe un inicio (P-07) |

---

## 3.2 Durante el marcaje

### F-08 · Recepción y persistencia de DATOS MQTT [C]

| Elemento | Detalle |
|---|---|
| Disparador | Mensaje en `{mac}-DATOS` de una MAC suscrita al arrancar (`services/mqtt_service.py:87-100`) |
| Código | `mqtt_service::_on_message` (hilo de paho, 200-254) → `mqtt_persistencia_simulada_service::procesar_persistencia_mqtt` (240-422) → `marcajes_estado_service::asociar_mensaje_mqtt_a_marcaje` (115-203) |
| Entrada | Payload de 8 campos (`services/mqtt_persistencia_simulada_service.py:75-108`). `numOp = "N/A"` → `"100"` (89-90). Menos de 8 campos → se descarta |
| Transformaciones | `fechatiempo = fecha + ' ' + tiempo` **del ESP** (92-94); `idmensaje = "{mac} {fecha} {tiempo}"` (300); `unidadesCalculadasConglomerado` = actual − último `cantpliegos` de la MAC en `mensajes_mqtt` (o actual si no hay anterior o si baja) (111-187) |
| Lee | `mensajes_mqtt` último por MAC `ORDER BY fechatiempo DESC LIMIT 1` (120-126) |
| Escribe | `INSERT IGNORE mensajes_mqtt` (idmensaje, numOp, cantpliegos, actividad, actividadreal, velocidadreal, fecha, tiempo, fechatiempo, mac, unidadesSensadasPeriodo, unidadesCalculadasConglomerado) (190-196, 324). `INSERT IGNORE datossensados` (mismos campos sin el conglomerado) (199-205, 333), **salvo `numOp = 100`** (312-313). En `mensajes_mqtt` la PK es `idmensaje` (Q-03): un segundo mensaje de la misma MAC en el mismo segundo **se descarta**; en `datossensados` no hay `UNIQUE` y se guardan ambos (Q-02) [C] |
| Relaciones | Ninguna explícita: `numOp`, `actividad` y `mac` **vienen del payload del ESP**, no de `marcajeactivo`. No se comprueba que haya un marcaje abierto. El vínculo con el marcaje solo se hace al cerrar, por `numOp + actividad + mac` (F-10) |
| Resultado | Filas crudas por mensaje; log en `logs/mqtt_persistencia.log`; alerta si el conglomerado > 48 (346-380) |
| Si falla | Error de BD → `ok:false` y línea `ERROR` en el log; **sin reintento** (208-237). Una excepción posterior en `_on_message` no está capturada (R-30) |

Lo que se guarda **en tiempo real**: solo `mensajes_mqtt` y `datossensados` [C]. `marcajeactivo` y `resumenmarcajes` **no cambian** mientras el marcaje está abierto [C]. Todo lo demás (cantidad, tiempos, duración, OT del resumen, fila `F`) se calcula **al cerrar** (F-10). No hay cálculos parciales persistidos [C].

### F-09 · Memoria, WebSocket y sincronización [C]

| Mecanismo | Comportamiento | Referencia |
|---|---|---|
| Contadores en vivo | El **primer** marcaje en memoria con esa MAC recibe `conteo_mqtt_actual`, `delta_ultimo_mensaje`, avisos si OP/actividad del mensaje difieren. Solo visual | `services/marcajes_estado_service.py:145`, 164-181 |
| WS | `MQTT_MENSAJE_RECIBIDO` a `/ws/mqtt`; si hubo asociación, `MARCAGES_ACTIVOS_ACTUALIZADOS` a `/ws/marcajes` | `services/mqtt_service.py:235-254` |
| Sincronización | Cada carga de página: `sincronizar-desde-bd` reemplaza toda la memoria con `marcajeactivo` (8 columnas, sin OT); un error de lectura la deja **vacía** (R-07). Se pierden los contadores en vivo y `fecha_inicio` se reinicia a la hora de la sincronización | `api/marcajes_api.py:194-209`; `services/persistencia_marcajes_service.py:82-107`, 58 |
| Relevo, pausa, ARR | Estado solo en el navegador (`relevoMtPendiente`, contextos locales) | `static/js/app.js:7`, 857-867 |

No existen en el código estados intermedios del marcaje (pausado, suspendido…): un marcaje está en `marcajeactivo` o no está [C]. La "pausa" es un cierre MD seguido de un improductivo (F-12).

---

## 3.3 Finalización del marcaje

### F-10 · Cierre: pasos comunes — `POST /api/marcajes/ejecutar-cierre-real` [C]

**UI** (`app.js::procesarCierreRealMarcajeActivoDelUsuario`, 790-960): bloqueo de doble envío `cierreEnCurso` (774-788); tipo (`#tipoCierreMarcaje`, FINAL por defecto, `templates/index.html:120-125`) y `totalUsuarioCierre` (vacío → 0) (796-799); `pliegosIncorrectos` validado (803-824; `null` en `12345`); si es `12345`, consulta del contexto de retorno **antes** de cerrar (832); confirmación (834-853); envía **el objeto marcaje que tiene el navegador** (872-878).

**Servidor**: `cierres_service::simular_cierre_marcaje` (529-782), llamado por `cierres_service::ejecutar_cierre_marcaje_real` (786-1025) **fuera** del `try` (803-812).

| # | Paso | Referencia | Si falla / rechaza |
|---|---|---|---|
| 1 | Tipo ∈ {FINAL, MD, MT} | 544-550 | 409 (sin `modo`) |
| 2 | `pausa_improductiva` solo con MD | 552-556 | 409 |
| 3 | D-14: OP `12345` solo FINAL, **antes de cualquier lectura** | 562-567 | 409 `TIPO_CIERRE_NO_PERMITIDO` |
| 4 | Valores del objeto recibido: `cantidad` (→ `cantidadcot`), `username`, `topic`, `mac` (= `marcaje.mac` o prefijo del topic), `totalUsuario` | 569-575 | — |
| 5 | `pliegosIncorrectos`: `None` o entero 0…2³¹−1; en `12345` se fuerza `NULL` | 577-586; `models/schemas.py:70-73` | 422 / 409 |
| 6 | Campos críticos `numOp, recurso, actividad, username, topic` | 588-603 | 409 |
| 7 | Lectura de `datossensados` (`numOp + actividad [+ mac]`): último `cantpliegos` por `fechatiempo`, `MIN/MAX(fechatiempo)`, `TIMESTAMPDIFF(MINUTE)` | 605; 198-247 | Error MySQL → 0, hora del servidor, duración 0; **continúa** (E1) |
| 8 | ΣMT del ciclo (`numOp + actividad + recurso`, `estado = 'MT'`, `idrelacion` > frontera) | 607; 382-410 | Error → 0; continúa (E1) |
| 9 | `cantidadreal = cantpliegos − ΣMT` (sin mínimo) | 609-614 | — |
| 10 | OT fijada: `marcajeactivo` por las 5 columnas. `AUTOMATICA`/`ELEGIDA` → la fila; `SIN_TAREA` → 0/0; sin estado o sin fila → respaldo `_obtener_wo_tk` (Optimus) | 620-629; 341-379; 306-338 | Error de BD → 409 `ERROR_BD_OT`. Error de Optimus en el respaldo → **HTTP 500** (R-28) |
| 11 | Si `cantidadreal` < 0: `logger.error` + diagnóstico en `logs/cantidadreal_negativos.log` | 632-670 | Nunca bloquea |
| 12 | Textos SQL y payload de paro `[numOp,recurso,actividad,cantidad,0,fIni,hIni,fFin,hFin,0,0]` | 672-718; 509-512 | — |
| 13 | Flags BD y MQTT | 819-839 | 409 `PROTEGIDO_BD` / `PROTEGIDO_MQTT` |
| 14 | SELECT de existencia exacto (5 columnas) | 849-867 | Sin fila o error → 409 `NO_ENCONTRADO`, nada escrito |
| 15 | **Publicación del paro** (FINAL y MD) | 885-903 | `ok:false` → 409 `MQTT_NO_PUBLICADO`, nada escrito. Puede dar `ok:true` con el broker caído (R-04) |
| 16 | **INSERT fila del operario** en `resumenmarcajes` | 908-926 | Distinto de `"Operación exitosa"` → 409 `INSERT_RESUMEN_FALLIDO`; sin DELETE; en FINAL/MD el paro ya salió (R-33) |
| 17 | Solo FINAL: agregado, suma de `pliegosIncorrectos` e **INSERT fila `F`** | 931-972 | Agregado `None` → la `F` usa los valores del operario (E2). INSERT `F` **sin comprobar** |
| 18 | **DELETE `datossensados`** `WHERE numOp, actividad, mac` | 692-695, 975 | Sin comprobar (huérfanos) |
| 19 | **DELETE `marcajeactivo`** `WHERE numOp, actividad, username` (sin recurso ni topic, R-20) | 697-700, 979 | Sin comprobar (el marcaje reaparece al sincronizar) |
| 20 | MT: `relevo_pendiente` con OP, OT/tarea, recurso, actividad, topic, mac | 983-1003 | — |
| 21 | Excepción entre 15 y 20 → 409 `ERROR_CIERRE_REAL` con `queries_ejecutados_antes_error` | 1018-1025 | Estado parcial |
| 22 | API: quita de memoria por `marcaje.id` del navegador + WS | `api/marcajes_api.py:293-303` | — |

**Campos escritos — fila del operario** (`services/cierres_service.py:677-690`): `numOp, recurso, actividad, cantidadcot (= marcaje.cantidad del navegador o 0), cantidadreal, username, tiempoinicio, tiempofinal, estado (NULL | 'MD' | 'MT'), totalUsuario, wo_number, tk_id, duracion, pliegosIncorrectos` y `variable01 = 1` solo en la pausa. No escribe `enviado`, `produccionUnidad`, `usuarioFinalizacion` ni `tipoActividad` (columnas del DDL, `.trabajo-ia/tipo-actividad/resultados_sql/0_1.csv`) [C].

**Fila `F`** (`services/cierres_service.py:964-971`): `cantidadreal = SUM`, `tiempoinicio = MIN`, `tiempofinal = MAX`, `duracion = SUM` de las filas de operario de la clave (en `12345`, solo del evento); `pliegosIncorrectos = SUM`; `cantidadcot`, `totalUsuario`, `wo_number`, `tk_id` del cierre actual; `username = 'SMARTFACTORY'`, `estado = 'F'`. Detalle en `04-consolidacion-informacion.md`.

Fecha y hora de finalización: **no** es la hora del cierre, sino `MAX(fechatiempo)` de `datossensados` (reloj del ESP); solo si no hay filas se usa la hora del servidor (`services/cierres_service.py:228-245`) [C]. La duración es `TIMESTAMPDIFF(MINUTE, MIN, MAX)` de esas filas, no el tiempo entre apertura y cierre [C].

### F-11 · Diferencias entre modalidades [C]

| | FINAL | MD | MD por pausa improductiva | MT |
|---|---|---|---|---|
| Permitido en `12345` | Sí (único) | No (409) | No (botón oculto, `app.js:360`) | No (409) |
| `estado` fila operario | `NULL` (675) | `'MD'` | `'MD'` + `variable01 = 1` (677-682) | `'MT'` |
| Publica paro | Sí | Sí | Sí | **No** (673) |
| Fila `F` | Sí | No | No | No |
| Borra `datossensados` y `marcajeactivo` | Sí | Sí | Sí | Sí (aunque la máquina sigue contando) |
| Efecto posterior en otros cálculos | Frontera de la ΣMT (382-406) | Frontera de la ΣMT | Frontera de la ΣMT | **Se resta** en el siguiente cierre del ciclo |
| Flujo posterior en la UI | Si la actividad contiene "ARR": tiraje (F-15). Si era `12345` y el registro previo tenía `variable01 = 1`: retorno (F-13) | — | Abre el improductivo (F-12) | Relevo (F-14) |

---

## F-12 · Pausa por actividad improductiva [C]

1. *PAUSA POR ACTIVIDAD IMPRODUCTIVA* (`templates/index.html:137`) exige `totalUsuarioCierre` (`app.js:491-510`).
2. Cierre MD con `pausa_improductiva = true` (F-10, `variable01 = 1`).
3. Tras el éxito, el operario elige el motivo y se llama a `iniciar-improductivo` con el mismo usuario y recurso (`app.js:512-606`).
4. Si la apertura falla, el MD no se revierte; la página se recarga (`app.js:596-605`).

## F-13 · Retorno tras un improductivo [C]

1. Antes de cerrar un `12345`: `SELECT * FROM resumenmarcajes WHERE recurso AND username ORDER BY tiempofinal DESC LIMIT 1`, más `SHOW COLUMNS` para nombrar las columnas (`services/cierres_service.py:101-128`; `app.js:608-653`).
2. Solo si ese registro tiene `variable01 = 1` y el cierre termina bien, se ofrece reabrir OP + actividad + recurso por el flujo normal (`/op/buscar` → cotizadas → no cotizadas → `iniciar-real-bd`), con `numero_ot = wo_number` si es > 0 (`app.js:655-771`).
3. Un fallo no revierte el cierre. `tiempofinal` es hora del ESP (orden por reloj del ESP) [C mecanismo, I efecto].

## F-14 · Relevo MT [C]

| Paso | Detalle | Referencia |
|---|---|---|
| 1 | Cierre MT: sin paro; borra `datossensados` de la clave + MAC y `marcajeactivo` | F-10 |
| 2 | La UI guarda `relevo_pendiente` **solo** en `relevoMtPendiente` y muestra el panel | `app.js:911-914`, 994-1020 |
| 3 | El siguiente operario que se identifica **en esa pestaña** dispara el relevo sin confirmar | `app.js:270-283`, 1035-1085 |
| 4 | `iniciar_relevo_mt_real_bd`: valida OP/recurso/actividad, valida la **forma** de la OT heredada (sin Optimus) | `services/persistencia_marcajes_service.py:664-723`, 639-661 |
| 5 | Llama a `iniciar_marcaje_real_bd` con `resolucion`: mismas V1-V7, **nueva consulta de MAC/topic** (DS-01), INSERT y **nueva publicación del inicio** | 725-735 |
| Pérdida | Recargar, *Cancelar*, *Cancelar relevo* (`app.js:1027-1033`) u otra PC: la máquina sigue contando sin marcaje y figura libre (R-22) | — |
| ? | Si el ESP reinicia el contador con el nuevo inicio | P-01 |

## F-15 · Tiraje tras un FINAL de arreglo (ARR) [C]

Solo tras un FINAL correcto cuyo código de actividad contiene `ARR` (`app.js:378-380`, 947-955): pregunta, reconstruye la OP con `/op/buscar`, comprueba que el recurso siga en la lista y muestra las actividades; la apertura es la normal (F-06). No hereda MAC, topic, tiempos ni cantidades (`app.js:382-489`).

## F-16 · Cierres desde las tarjetas del panel [C]

| Botón | Efecto | Referencia |
|---|---|---|
| *Cierre general* | Pide huella; se cierra el marcaje **de quien la pone** (F-01), no el de la tarjeta | `app.js:1672-1676`, 1731-1742 |
| *Cierre SU/ADMIN* (visible solo por CSS) | Carga el JSON de la tarjeta como `marcajeActivoUsuario` sin huella; el resumen se guarda con el `username` del dueño; **no queda quién cerró** (`usuarioFinalizacion` no se escribe; R-21) | `app.js:1678-1682`, 1749-1774 |

## F-17 · Endpoints heredados con efecto [C]

| Endpoint | Efecto |
|---|---|
| `cerrar-real-bd` | SELECT + `DELETE marcajeactivo … LIMIT 1` sin resumen, sin MQTT, sin borrar `datossensados` (`services/persistencia_marcajes_service.py:541-623`; R-11). Sin botón |
| `iniciar-improductivo-bd` | Apertura **productiva** (`api/marcajes_api.py:127-149`) |
| `activar-simulacion`, `cerrar-simulacion` | Solo memoria + WS (`api/marcajes_api.py:220-261`) |
| `preparar-inicio`, `simular-inicio`, `simular-cierre` | Solo lecturas (y log de negativos en `simular-cierre`) |

---

## 18. Matrices de fallo (qué queda escrito)

### 18.1 Apertura [C]

| Falla | Queda escrito | Respuesta |
|---|---|---|
| Optimus en la resolución | Nada | 503 |
| Error de BD en V1, V3, V6, V7 | La validación pasa; se sigue | — (R-03) |
| Error de BD en V2 | Nada | 409 "sin MAC" |
| INSERT `marcajeactivo` (`None`) | Nada | 409 |
| Excepción no MySQL en el INSERT | Nada [I: depende del punto] | 500 |
| Publicación del inicio | `marcajeactivo` sí; el ESP no recibió el inicio | `ok:true` con aviso |
| Dos aperturas simultáneas | En el mismo proceso, se serializan (`01` §2.2); entre procesos, posibles dos filas: sin lock ni `UNIQUE` (Q-01) | ok ambas (R-06) |

### 18.2 Durante [C]

| Falla | Efecto |
|---|---|
| Broker o MQTT caído | No se reciben DATOS; no se persisten; FINAL/MD bloqueados si `publicar` detecta el servicio parado |
| MySQL caído al arrancar MQTT | Se suscribe sin ningún `-DATOS` (`services/mqtt_service.py:72-85`, 116-125; R-09) |
| INSERT `datossensados` | Lectura perdida para el cierre; sin reintento. Con `INSERT IGNORE` y modo estricto (Q-24), un valor no convertible no falla: se guarda truncado o como fecha cero. Hay 5 840 filas con fecha cero (Q-16b); que vengan de este camino es [I] |
| Reinicio de uvicorn | Memoria vacía hasta la próxima carga de página; las filas de BD siguen |

### 18.3 Cierre [C] (detalle y recuperación en `docs/ai/09-riesgos.md`, matriz de R-01, vigente)

| Falla en el paso | Queda escrito | Respuesta |
|---|---|---|
| 1-6, 13, 14 | Nada | 409 |
| 7-8 (error MySQL) | Resumen con 0 o valor desplazado | ok |
| 10 (Optimus en el respaldo) | Nada | 500 |
| 15 (`ok:false`) | Nada | 409 |
| 15 (`ok:true` falso) | Cierre completo; el ESP sigue contando | ok |
| 16 | Nada en BD; paro ya publicado (FINAL/MD) | 409 |
| 17 (agregado) | `F` con valores del operario | ok |
| 17 (INSERT `F`) | Operario sin `F` | ok |
| 18 | Filas de `datossensados` que heredará el siguiente cierre de la clave + MAC | ok |
| 19 | Marcaje que reaparece; un reintento duplicaría el resumen | ok |
| Excepción Python 15-20 | Lo ejecutado hasta ese punto | 409 `ERROR_CIERRE_REAL` |
