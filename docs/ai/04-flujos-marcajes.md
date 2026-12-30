# 04 — Flujos de marcaje (actual, esperado, problemas, pendientes)

Conceptos:
- **Marcaje**: usuario + OP + recurso + actividad + topic (`{mac}-OP`).
- **Productivo**: OP real de Optimus.
- **Improductivo**: OP centinela **`12345`** (README_V20_23; único criterio [C], `app.js:596`). Excepción: `resumenmarcajes.tipoActividad` (v20.28) se clasifica por la **actividad** según `catalogo`, no por la OP (`16-adr-tipo-actividad.md`).
- La cantidad (`cantidadreal`) se explica en `05-cantidadreal.md`. La identificación en `07-identificacion-biometria.md`.

---

## 0. Orden de efectos por ruta (fuente de verdad)

> **Corrección de la Fase 1**: el resumen de la Fase 1 decía que la apertura publicaba MQTT antes del INSERT. **Es falso.** El orden real es el de esta tabla [C].

| Ruta (función) | Usada por | 1 | 2 | 3 | 4 | Si falla MQTT |
|---|---|---|---|---|---|---|
| Apertura productiva `persistencia_marcajes_service::iniciar_marcaje_real_bd` (212-398) | `iniciar-real-bd`, `iniciar-improductivo-bd`, relevo MT, retorno tras improductivo | (v20.29, R-44) `num_op = 12345` → 409 `OP_RESERVADA_IMPRODUCTIVO` sin efectos (229-234; también en el relevo). (2026-11-24) **Resolución de OT** en Optimus, solo lectura (242-263; el relevo la hereda sin consultar Optimus). Un rechazo termina aquí, sin consultas a SmartFactory. Después, validaciones V1-V7 | **INSERT `marcajeactivo`** (315) | **Publicar inicio** `{mac}-OP` (340-362) | Log `APERTURA_REAL_OK` | El marcaje **queda abierto**; respuesta `ok:true` con un mensaje de aviso |
| Apertura improductiva `::iniciar_marcaje_improductivo_bd` (402-566) | `iniciar-improductivo` | (v20.29, `16` C-8, C-9) OP fijada a 12345 (419) y motivo del catálogo (426): fuera o inactivo → 409 `MOTIVO_NO_PERMITIDO`, error de BD → 409 `ERROR_BD_CATALOGO`, sin efectos. Después, `SIN_TAREA` sin consultar Optimus (439); V1-V7 | INSERT (489) | Publicar inicio (514-536) | Log | Igual |
| Cierre FINAL / MD `cierres_service::ejecutar_cierre_marcaje_real` (802-1041) | `ejecutar-cierre-real` | Cálculo y validaciones (v20.27: un improductivo con MD o MT → 409 `TIPO_CIERRE_NO_PERMITIDO` **antes de cualquier lectura**, `15` D-14), incluida (2026-11-24) la lectura de la OT fijada en `marcajeactivo` (`_obtener_ot_fijada`; si falla → 409 `ERROR_BD_OT` sin efectos) y, justo después (v20.28, `16` C-2), la del catálogo de actividades (`catalogo_service::es_actividad_improductiva`, 635; si falla → 409 `ERROR_BD_CATALOGO` sin efectos, R-39); si `cantidadreal` < 0, diagnóstico y **escritura en `logs/cantidadreal_negativos.log`** (649-685, antes de flags, existencia y publicación: `05-cantidadreal.md` §1.3 y §5); SELECT de existencia (865-883) | **Publicar paro** (901-919) | INSERT resumen (924; v20.28: + `tipoActividad`); **si falla → aborta (409) sin DELETE** (v20.24) [+ agregado `F` y suma de pliegos incorrectos (947-988; v20.28: + `tipoActividad`) si FINAL] | DELETE `datossensados` (991) → DELETE `marcajeactivo` (995) | Si `publicar` devuelve `ok:false` → **aborta sin tocar la BD**. ⚠️ Puede devolver `ok:true` con el broker caído (R-04) |
| Cierre MT (misma función) | `ejecutar-cierre-real` | Igual | — (no publica) | INSERT resumen `MT` (si falla → aborta sin DELETE, v20.24) | DELETEs | No aplica |
| Cierre heredado `persistencia_marcajes_service::cerrar_marcaje_real_bd` (541-623) | `cerrar-real-bd` (sin botón) | SELECT | DELETE `marcajeactivo` | — | — | Sin MQTT, sin resumen, sin borrar `datossensados` |

### Comportamiento según los flags [C]

| Flags | Apertura | Cierre |
|---|---|---|
| `ENABLE_REAL_DB_WRITES=0` | `PROTEGIDO`: sin INSERT **ni** publicación | `PROTEGIDO_BD`: nada |
| `ENABLE_REAL_DB_WRITES=1`, `ENABLE_REAL_MQTT_PUBLISH=0` | INSERT sin publicar | MT se ejecuta; FINAL/MD → `PROTEGIDO_MQTT`, nada |

---

## 1. Identificación (resumen; detalle en `07-identificacion-biometria.md`)

1. La UI pide la huella al servicio `:9001`.
2. Llama a `POST /api/usuario/identificar-prueba`.
3. Decide el siguiente paso (`app.js::identificarUsuario` 131-237):
   - **Marcaje activo** → panel de cierre (no puede abrir otro).
   - **`relevoMtPendiente` en esta pestaña** → relevo automático (§6).
   - **Ninguno de los dos** → ingreso de OP.

El marcaje activo se busca **primero en memoria y después en BD** (`usuarios_service::consultar_marcaje_activo` 55-85) [C].

---

## 2. Apertura de marcaje productivo

### Actual [C]

**UI** (`app.js`):
1. `buscarOp` → `consultarOp`. (v20.30.1) **Turno de selección**: `iniciarSeleccionMaquina` y cada cambio de máquina incrementan `turnoSeleccion`; una respuesta con un turno anterior se descarta (R-45). `iniciarSeleccionMaquina` también oculta la tarjeta y retira sus actividades; se llama además en el tiraje tras un arreglo, al iniciar un marcaje, al abrir un cierre y al identificar a otro operario, a quien se le liberan los botones. El botón se desactiva y muestra «Buscando OP...» durante la consulta, y los errores se avisan con SweetAlert (antes, solo en el log de ADMIN).
2. Selección de recurso (`cargarActividadesPorRecurso`). (v20.30.1) Al cambiar de máquina se retiran las actividades de la anterior hasta que llegan las nuevas. Sin máquina sugerida, el menú empieza en «Seleccione la máquina».
   - (v20.31) **Selector visual** (`static/js/selector_maquina.js`): `#recursoSelect` sigue siendo la fuente del código elegido, pero está oculto; `pintarSelectorMaquina` dibuja la lista con el nombre en grande, el código en pequeño, buscador, orden por nombre y la sugerida primero, y al elegir cambia el select y dispara su `change`. A la API va solo el `value` (código); el nombre solo se ve en pantalla y en la confirmación.
3. Opcionalmente, `abrirSelectorActividadNoCotizada` (1356-1452). Solo añade la actividad a la lista local.
4. `seleccionarActividad` (1454-1557): (2026-11-24, iteración 5 de `14-resolucion-ot.md`) `elegirOtParaInicio` consulta `POST /api/op/ots`; si `requiereEleccion`, el operario elige la parte de la orden en un select con **solo la descripción** de cada OT, como el de actividades no cotizadas («Continuar» exige elegir; «Volver» cancela sin efectos). El número de OT solo aparece si no hay título o si el título se repite (v20.25.1). Confirmación Swal (con «Parte: descripción» si hubo elección) → `POST /api/marcajes/iniciar-real-bd` con `num_op, descripcion, cantidad, recurso, actividad, actividad_nombre, codigo_usuario` y `numero_ot` **solo** si hubo elección. Ante 409 `SELECCION_OT_REQUERIDA`/`OT_NO_CANDIDATA`: nueva elección con el aviso «Las partes de la orden cambiaron; vuelva a elegir» y **un** reintento. El diálogo de éxito muestra «Parte» con `AUTOMATICA`/`ELEGIDA`.

**Búsqueda de la OP** (`ordenes_service::buscar_orden_produccion`; desde el 2026-11-24, `14-resolucion-ot.md` iteración 2):
- La OP debe ser solo dígitos, existir en `job200` y ser elegible (`resolucion_ot_service::leer_op`); sin rango (P-20).
- Devuelve `orden = {num_op, descripcion, cantidad}`; `num_op` es `job200.j_number`. Ya no existe `orden.num_ot` (v20.25).
- `j_quantity` pasa a ser la cantidad cotizada.
- Recursos: `obtener_recursos_de_orden` (17-58), **sin filtro por OP ni OT** (R-10, fuera de alcance de v20.25).
  - (v20.32) **Lista en memoria** (`ordenes_service::ListaRecursos`): la consulta recorre todas las tareas de Optimus (`wo_task200.tk_code` no tiene índice) y da lo mismo para cualquier OP, así que ya no se hace en cada búsqueda. Se carga en segundo plano al arrancar y vale 10 minutos. Al caducar, la siguiente búsqueda recibe la lista anterior sin esperar y lanza la renovación, una a la vez. Si la renovación falla, se conserva la anterior; un error o una lista vacía no se guardan. Sin lista todavía, la búsqueda espera a la carga en curso, como mucho 60 s desde que empezó; después responde 400 («Optimus está tardando demasiado…»). Una carga que pasa de 60 s se da por perdida y la siguiente búsqueda lanza otra; si la perdida termina, su lista también se guarda.
  - La OP y su estado, el operario y las actividades se siguen leyendo de Optimus en **cada** búsqueda: con Optimus caído no se puede buscar una OP ni abrir un marcaje (sin caché de contingencia, `14-resolucion-ot.md` §0).
- Actividades (v20.25): vigentes (`act_discont = '0'`) del centro de costo con tarea en **cualquier** OT de la OP (cotizadas) o sin tarea en ninguna (no cotizadas), por `num_op`.
- Recurso sugerido: el código **más largo** contenido en `staf_resource` (v20.30.1; antes, el primero: a un operario de `PEG CAJ3.2` se le sugería `PEG CAJ3`).

**Resolución de OT (2026-11-24, `14-resolucion-ot.md` iteración 4)** [C]: antes de V1, `iniciar_marcaje_real_bd` llama a `resolucion_ot_service::resolver_desde_optimus(num_op, actividad, numero_ot)` (solo lectura en `job200`, `wo` y `wo_task200`).
- Rechazo (`OP_*`, `SELECCION_OT_REQUERIDA`, `OT_NO_CANDIDATA`, `RESPUESTA_INVALIDA`) → 409 `modo=RESOLUCION_OT` con `codigo`, `mensaje` y, si las hay, `ots_candidatas`. `OPTIMUS_NO_DISPONIBLE` → **503**. Log `APERTURA_BLOQUEADA` con el código. No consulta `macdirectorio` ni `marcajeactivo`, no escribe ni publica.
- Correcto → `wo_number`, `tk_id`, `estadoResolucion` (`AUTOMATICA`/`ELEGIDA`/`SIN_TAREA`) y `tituloOt` se añaden al payload y van al INSERT. Con `SIN_TAREA`, OT y tarea `NULL`. La respuesta incluye `resolucion`.
- Sin actividad (en blanco) → `VALIDACION_BLOQUEADA` antes de consultar Optimus.

**Validaciones de la apertura**, en orden:

| ID | Regla | Función (línea) | Fuente | Ante error de BD |
|---|---|---|---|---|
| V1 | El usuario no tiene marcaje activo | `marcajes_service::preparar_inicio_marcaje` → `consultar_marcaje_activo` (224) | Memoria, luego BD | Pasa (R-03) |
| V2 | El recurso tiene MAC: `macdirectorio WHERE recurso=R OR recursoalternativo=R LIMIT 1` | `obtener_mac_por_recurso` (22-41) | BD | Bloquea ("sin MAC") |
| V3 | Máquina libre: `marcajeactivo WHERE recurso=R OR topic=T` | `consultar_marcaje_activo_por_recurso_o_topic` (46-85) | BD | Pasa |
| V4 | Máquina libre en memoria (mismo recurso o topic) | `consultar_marcaje_temporal_por_recurso_o_topic` (88-119) | Memoria | — |
| V5 | Campos críticos no vacíos | `persistencia_marcajes_service::validar_apertura_marcaje_real` (125-140) | — | — |
| V6 | El usuario no está en `marcajeactivo` (repite V1, solo BD) | idem (142-163) | BD | Pasa |
| V7 | Topic o recurso libre (repite V3) | idem (165-187) | BD | Pasa |

> V2 incluye `OR recursoalternativo` (`services/marcajes_service.py:32`; sin commit hasta 2026-11-15, versionado en un commit propio). Sin él, solo se busca por `recurso`.
> - Alcance [C]: todas las aperturas (productiva, improductiva, pausa, retorno tras improductivo y los endpoints `preparar`/`simular`) pasan por `obtener_mac_por_recurso`; el relevo MT también: arma el payload sin topic y llama a `iniciar_marcaje_real_bd`, que vuelve a consultar `macdirectorio` y recalcula MAC y topic (`services/persistencia_marcajes_service.py:725-735`; corregido el 2026-12-14, DS-01 de `auditoria/2026-12-14-marcajes/01-arquitectura-actual.md` §9). `obtener_recursos_existentes_improductivo` y la carga de MAC de `mqtt_service` no cambian.
> - [C] Si la columna no existe, la consulta devuelve `None` (error de MySQL) y **toda apertura** se bloquea con "No existe sensor/MAC". Su existencia es [?] (P-09).
> - [C] `LIMIT 1` sin `ORDER BY`: si un valor coincide con el `recurso` de una fila y el `recursoalternativo` de otra, la MAC elegida no es determinista.
> - **No lo modifiques ni lo reviertas sin autorización** (P-09).

**Efectos**:
- INSERT en `marcajeactivo (numOp, descrip, cantidad, recurso, actividad, username, topic, produccionUnidad='UNIDAD', wo_number, tk_id, estadoResolucion, tituloOt)` (las 4 últimas desde el 2026-11-24; `NULL` si la ruta no las trae). No se guarda la hora de inicio.
- Publicación del inicio (formato en `06-mqtt-sensores.md` §3).
- Memoria: `agregar_o_actualizar_marcaje_estado`, con `fecha_inicio` = hora del servidor.
- WS `MARCAGES_ACTIVOS_ACTUALIZADOS`.

**Efecto sobre otros**:
- La máquina queda bloqueada para cualquier operario mientras exista la fila.
- El ESP empieza a enviar DATOS [I/? según el firmware].

### Esperado (reglas conocidas)

- Un operario solo puede tener un marcaje abierto; una máquina solo uno a la vez (docstring de `validar_apertura_marcaje_real`, 110-118) [C, regla declarada en el código].
- Los recursos ofrecidos deberían ser los de la OT, como en PyQt (`../src/widgets/acciones_botones.py:2284-2289`) [I: es la regla original; no consta que se cambiara a propósito].

### Problemas

- R-03: las validaciones pasan ante un error de BD.
- R-06: carrera entre la validación y el INSERT.
- R-04: la publicación devuelve éxito aunque falle.
- R-10: recursos sin filtrar.
- R-16: fechas fijas en el payload.
- R-17: subcadena en el recurso sugerido (mitigado en v20.30.1).

### Pendiente

- P-03: ¿hay UNIQUE en `marcajeactivo`?
- P-08: ¿el recurso sin filtrar es intencional?
- P-09: estado del cambio `recursoalternativo`.

---

## 3. Apertura de marcaje improductivo

### Actual [C]

**Entrada directa**:
1. El operario elige un motivo en `#ImproductivoSelect` (`templates/index.html:168`). (v20.29, `16` D-7, C-12) El select está vacío en el HTML: `cargarSelectorImproductivo` lo rellena desde `GET /api/catalogo/motivos-improductivos` al cargar la página (`value` = código, texto = descripción, sin `innerHTML`). Hasta v20.28, 4 motivos fijos.
2. `SeleccionarRecurso` → `buscarRecursosImproductivo` (v20.29) **recarga los motivos** (conserva el elegido si sigue activo; si ya no lo está, el select queda en el primero **sin aviso** y la confirmación muestra el motivo que se abrirá; si la carga falla o no hay motivos, avisa y no sigue; una descripción vacía se muestra con el código) y carga **todos** los recursos de `macdirectorio`. (v20.30.1) Mismo turno de selección y botón desactivado que `buscarOp` (§2).
3. **El `onchange` del select de recursos** lanza `marcajeTiempoImproductivo` (`index.html:175`; `app.js:1222-1309`) → confirmación → `POST /api/marcajes/iniciar-improductivo`, con `num_op="12345"`, `cantidad="12345"`, `descripcion="Tiempo Improductivo"`.
   - (v20.30.1) El menú empieza en «Seleccione la máquina» y vuelve ahí tras cancelar o fallar, así que se puede elegir cualquiera, también la primera o la misma otra vez. Antes, la primera aparecía marcada y había que cambiar antes a otra.
   - (v20.31) Mismo selector visual que §2. La máquina del operario aparece primero como «Sugerida» (`maquinaDelOperario`, misma regla que el servidor), sin quedar elegida. (v20.31.1) Con el teclado se elige al soltar Enter, para que la tecla mantenida no acepte la confirmación (R-19).
   - (v20.30.1) Tras el éxito, y al identificar a otro operario, el menú de máquinas se oculta: el siguiente ya no lo hereda y el diálogo no muestra `OP null` (R-31, E6).

**Entrada tras pausa** (§5.2).

**Backend**: `iniciar_marcaje_improductivo_bd` → (v20.29) OP 12345 fijada y motivo validado en el catálogo, antes de cualquier efecto → `simular_inicio_marcaje_improductivo` → `preparar_inicio_marcaje_improductivo`. Aplica **las mismas V1-V7**, INSERT y **publica el inicio MQTT con OP 12345**. (2026-11-24) Se guarda con `estadoResolucion='SIN_TAREA'` y OT y tarea `NULL`, sin consultar Optimus.

**Efectos sobre otros**:
- **La máquina queda ocupada** durante el tiempo improductivo.
- El ESP envía DATOS `12345,…`, que se guardan en `datossensados` (evidencia en el log del 2026-10-12).

**Inconsistencia** [C]: `simular_inicio_marcaje_improductivo` (`marcajes_service.py:422-431`) **no incluye `descrip` ni `cantidad`** en `valores`, así que el marcaje en memoria tiene `cantidad=None`. El INSERT en BD sí guarda 12345. Al cerrar, `cantidadcot` será 0 o 12345 según de dónde salga el objeto (R-18).

En Optimus no existen las actividades COMIDA/MANTO/… → `wo_number=0, tk_id=0` en el resumen [C]. Desde el 2026-11-24 sale de `SIN_TAREA` (P-19) y ya no se consulta `wo_task200`.

### Esperado

- Regla declarada: "un marcaje se considera improductivo únicamente cuando su OP es 12345" (README_V20_23) [C en el código].
- [?] Si debe ocupar la máquina y activar el ESP (P-07).

### Problemas

- R-12: las cantidades de los improductivos se contaminan entre sí (mitigado en v20.26 y v20.27).
- R-13: agregado `F` acumulativo (mitigado en v20.27: la `F` de un improductivo es su evento, `15` D-11).
- (v20.27, `15` D-14) Un improductivo solo se cierra con FINAL; si cruza el turno, quedan dos eventos.
- R-18: `cantidadcot` incoherente.
- R-19: el `onchange` lanza el inicio.

---

## 4. Cierre FINAL (finalización de la actividad)

### Actual [C]

**UI** `app.js::ejecutarCierreRealMarcajeActivoDelUsuario` (670-682) → `procesarCierreRealMarcajeActivoDelUsuario` (684-854):
0. (v20.24) `cierreEnCurso` impide un segundo envío mientras el primero no termina (doble clic).
1. Toma `tipoCierreMarcaje` (por defecto **FINAL**, `index.html:122`) y `totalUsuarioCierre` (vacío → 0).
   - (v20.30) `mostrarPanelCierreMarcajeUsuario` abre siempre en FINAL y con el total vacío, con huella, código manual o cierre SU/ADMIN. Antes conservaba el tipo y el total del cierre anterior si no se recargaba la página.
   - (v20.27, `15` D-14) En OP 12345, `mostrarPanelCierreMarcajeUsuario` oculta y deshabilita MD y MT, fija FINAL y oculta el botón *PAUSA POR ACTIVIDAD IMPRODUCTIVA* (`#botonPausaImproductiva`).
   - (v20.24) Toma `pliegosIncorrectosCierre` (empieza en 0 cada vez que se muestra el panel) y lo valida con `validarPliegosIncorrectos` (`static/js/cierre_validacion.js`): entero ≥ 0, sin decimales; vacío → 0. Si no es válido, avisa y no continúa. En OP 12345 el campo está oculto y se envía `null`.
2. Si el marcaje es 12345, consulta antes el contexto de retorno (§5.3).
3. Confirmación. (v20.24) Si no es improductivo, muestra **Pliegos buenos (total reportado)** y **Pliegos incorrectos**.
4. `POST /api/marcajes/ejecutar-cierre-real` con **el objeto marcaje completo que tiene el navegador** y `pliegos_incorrectos`.

**Backend** (orden en §0):
1. `simular_cierre_marcaje` (530-798) valida:
   - el tipo de cierre;
   - que `pausa_improductiva` solo vaya con MD;
   - (v20.27, `15` D-14) que un improductivo (OP 12345) sea FINAL: si no, `{ok: false, modo: "TIPO_CIERRE_NO_PERMITIDO"}` sin leer, publicar ni escribir (la API responde 409; `/simular-cierre` responde 400 con el mensaje, como sus otras validaciones);
   - los campos críticos `numOp, recurso, actividad, username, topic`;
   - (v20.24) `pliegos_incorrectos`: `None` o entero ≥ 0 (también lo valida Pydantic con 422). En OP 12345 se fuerza `NULL`.
2. Calcula la cantidad, los tiempos y `wo_number/tk_id`.
   - (2026-11-24) `wo_number/tk_id` salen de la OT **fijada al abrir** (`_obtener_ot_fijada`): `SELECT wo_number, tk_id, estadoResolucion, tituloOt FROM marcajeactivo` con las mismas condiciones que el SELECT de existencia. `AUTOMATICA`/`ELEGIDA` → los de la fila; `SIN_TAREA` → `0`/`0` (P-19); estado nulo, desconocido o sin fila → respaldo `_obtener_wo_tk` (comportamiento anterior). Error de BD (`None`) → 409 `ERROR_BD_OT` **antes** de publicar o escribir. `valores` añade `estadoResolucion` y `tituloOt`. La fila `F` usa los mismos `wo_number/tk_id`.
   - (v20.28, `16-adr-tipo-actividad.md` C-2) Justo después, `tipoActividad`: `SELECT 1 FROM smartfactory.catalogo WHERE tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA' AND activo = 1 AND codigo = '<actividad>' LIMIT 1` (`catalogo_service::es_actividad_improductiva`). Una fila → 2; ninguna → 1; error de BD (`None`) → 409 `ERROR_BD_CATALOGO` **antes** de publicar o escribir. `valores` añade `tipoActividad`.
   - `_obtener_wo_tk` (solo respaldo) usa `dtbOptimus`, que **lanza excepción**. La simulación se llama fuera del `try` (819) → HTTP 500 **antes** de escribir [C].
3. Comprueba los flags.
4. SELECT de existencia **exacto** (numOp, recurso, actividad, username, topic). Un error de BD también se trata como "no existe" (bloquea, seguro).
5. Publica el paro.
6. INSERT de la fila del usuario con `estado NULL`, `variable01` omitida, (v20.24) `pliegosIncorrectos` y (v20.28) `tipoActividad`.
   - **(v20.24) Si el INSERT no devuelve `"Operación exitosa"`, el cierre se aborta**: respuesta 409 `INSERT_RESUMEN_FALLIDO`, sin agregado ni DELETE. El marcaje y `datossensados` quedan intactos para reintentar. En FINAL/MD el paro MQTT ya se publicó y el mensaje lo indica: el ESP queda parado con el marcaje activo y el reintento vuelve a publicar el paro (R-33, riesgo operativo abierto).
7. **Agregado**:
   ```sql
   SELECT SUM(cantidadreal), MIN(tiempoinicio), MAX(tiempofinal), SUM(duracion)
   FROM resumenmarcajes
   WHERE actividad = ? AND numOp = ? AND recurso = ?
     AND (estado IS NULL OR estado <> 'F')
     -- solo OP 12345 (15 D-11): AND idrelacion > frontera del evento
   ```
   (v20.27, `_construir_query_agregado_final`; `15-adr-cantidadreal.md` D-5, D-6, D-11, D-15) Solo filas de operario de la clave con recurso, sin `F` anteriores; en un improductivo, solo su evento. Hasta v20.26 sumaba todas las filas de numOp+actividad, `F` incluidas (R-13).
   (v20.24) Después, `SELECT SUM(pliegosIncorrectos) … WHERE actividad, numOp, recurso (v20.27) AND (estado IS NULL OR estado <> 'F')`: suma solo filas de operario, de todos los ciclos. Si falla o no hay valores → `NULL`. Semántica completa de la fila `F`: `10-decisiones-pendientes.md` §3.4.
   Seguido de `INSERT (…, username='SMARTFACTORY', estado='F', …, tipoActividad, pliegosIncorrectos)`; (v20.28) `tipoActividad` es el mismo valor de la fila del operario.
   - Si ese SELECT falla (`None`), la fila `F` **se inserta igualmente** con la cantidad y los tiempos del operario actual (`cierres_service.py:957-961`) [C] (E2). Ver `05-cantidadreal.md`.
   - Antes, en el paso 2, un error de MySQL en las lecturas de `datossensados` o de la suma de MT se convierte en 0 sin aviso y el cierre continúa (E1, `05-cantidadreal.md`).
8. DELETE `datossensados WHERE numOp, actividad, mac`.
9. DELETE `marcajeactivo WHERE numOp, actividad, username` (**sin recurso ni topic**).
10. Salvo el INSERT del operario (paso 6), **ningún resultado de INSERT/DELETE se comprueba.** La respuesta es `ok:true` (R-01).
11. API: quita el marcaje de la memoria por `id` + WS.

**Flujo posterior ARR** (v20.21, `app.js:365-476`, `841-849`):
- Si `tipoCierre==="FINAL"` y el código de actividad contiene "ARR" (sin distinguir mayúsculas), se ofrece abrir el *tiraje* de la misma OP y recurso.
- Se reconstruye la OP con `/api/op/buscar`, se valida que el recurso siga en la lista y el operario elige la actividad (flujo §2).
- No hereda MAC, topic, tiempos ni cantidades.

### Esperado

- "Cierre definitivo de actividad, inserta resumen usuario + resumen SMARTFACTORY estado F" (docstring 731-740) [C, declarado].
- (v20.27) El agregado excluye las filas `F` anteriores y filtra por recurso (`15-adr-cantidadreal.md` D-5, D-6) [C, decisión aprobada].

### Problemas

- R-01: cierre no atómico.
- R-02: resta de MT ajenos (mitigado en v20.26).
- R-04: paro con éxito falso.
- R-13: agregado `F` acumulativo (mitigado en v20.27; las `F` históricas no se reescriben).
- R-20: DELETE de `marcajeactivo` sin recurso.
- R-21: sin log de auditoría de cierres.

---

## 5. Cierre MD (reporte parcial con la máquina detenida)

### 5.1 MD normal [C]

- Igual que FINAL, pero con `estado='MD'` y **sin** agregado `F`.
- (v20.27, `15` D-14) Solo para marcajes productivos: con OP 12345, 409 `TIPO_CIERRE_NO_PERMITIDO`.
- Publica el paro y libera la máquina.
- Los MD **no** se restan en los cálculos posteriores (solo se restan los MT; `05-cantidadreal.md`).

### 5.2 Pausa por actividad improductiva (v20.22) [C]

`app.js:538-659`, `cierres_service.py:553-557, 692-697`:

1. Botón *PAUSA POR ACTIVIDAD IMPRODUCTIVA* → exige `total_usuario`. (v20.27, `15` D-14) Solo se muestra si el marcaje es **productivo**: la pausa es un MD de la actividad productiva.
2. (v20.29, `16` C-12) Carga los motivos del catálogo **antes** del MD (`cargarMotivosImproductivos`). Si falla o no hay motivos, avisa y **no se cierra nada**.
3. Cierre **MD forzado** con `pausa_improductiva=true` → el INSERT lleva `variable01 = 1`.
4. Si el cierre va bien → el operario elige un motivo (v20.29: un botón por motivo cargado en el paso 2, con `textContent`; `actividad_nombre` = descripción del catálogo) → `POST /iniciar-improductivo` con el mismo usuario y recurso. Si el motivo se dio de baja entre medias, el servidor responde 409 `MOTIVO_NO_PERMITIDO` y el MD ya está hecho.
5. Si la apertura del improductivo falla, **el MD no se revierte**. Al terminar, la página se recarga.

### 5.3 Retorno tras improductivo (v20.23) [C]

`app.js:595-758`, `cierres_service::obtener_ultimo_resumen_recurso_usuario` (58-102):

1. **Antes** de cerrar un marcaje con OP 12345: `SELECT * FROM resumenmarcajes WHERE recurso AND username ORDER BY tiempofinal DESC LIMIT 1`.
2. Si ese registro tiene `variable01 = 1` y el cierre termina bien → se ofrece reabrir la OP y actividad anteriores con el flujo normal (`/api/op/buscar` → cotizadas → no cotizadas → `/iniciar-real-bd`).
   - (2026-11-24, iteración 5) Se envía `numero_ot = registro.wo_number` si es un entero > 0 (la OT del marcaje anterior). Si ya no es candidata (409 de OT) → nueva elección con aviso y un reintento; «Volver» → error «No se pudo reanudar la actividad…», sin crear nada.
3. Si algo falla, el cierre del improductivo no se revierte.

- [I] `tiempofinal` viene del reloj del ESP, o de la hora del servidor si no hubo datos. Un desfase de relojes podría elegir un registro inesperado.

---

## 6. Cierre MT (relevo sin detener la máquina)

### Actual [C]

- (v20.27, `15` D-14) Solo para marcajes productivos: con OP 12345, 409 `TIPO_CIERRE_NO_PERMITIDO`, así que ya no hay relevo de improductivos.
1. **No publica MQTT**: el ESP sigue contando.
2. INSERT `estado='MT'`.
3. **Borra `datossensados` de numOp+actividad+mac** y borra `marcajeactivo`.
4. Devuelve `relevo_pendiente` (`cierres_service.py:999-1019`). (2026-11-24) Lleva `wo_number`, `tk_id`, `estadoResolucion` y `tituloOt` de `valores` y ya no `num_ot`. La UI (`construirRelevoPendienteDesdeCierre`) copia esos 4 campos de `datos.valores`.
5. La UI lo guarda **solo** en la variable JS `relevoMtPendiente` (`app.js:898-901`) y muestra el panel.
6. El siguiente operario que se identifica **en esa misma pestaña** dispara `iniciarRelevoMtAutomatico({confirmar:false})` (`app.js:270-283`, `925-975`).
7. Se llama a `POST /iniciar-relevo-mt-real` → `iniciar_relevo_mt_real_bd` (664-748).
8. Esa función construye el payload y **reutiliza `iniciar_marcaje_real_bd`**: mismas validaciones, INSERT y **nueva publicación del inicio al ESP**.
   - (2026-11-24) **Hereda** la OT sin consultar Optimus (`_validar_resolucion_relevo`, que solo valida la forma): `AUTOMATICA`/`ELEGIDA` exigen `wo_number` y `tk_id` enteros positivos; `SIN_TAREA` exige vacíos (`0` cuenta como vacío, porque el cierre envía 0/0; decisión del usuario del 2026-11-24); estado ausente o nulo (marcaje antiguo) → todo `NULL`. Datos incoherentes o un estado desconocido → 409 `DATOS_RELEVO_INCOMPLETOS` sin efectos. Se pasan como `resolucion=` a `iniciar_marcaje_real_bd`.

**Cómo se pierde el relevo**: recargar la página o pulsar *Cancelar*, identificarse en otra PC, o pulsar *Cancelar relevo* (`app.js:1014-1020`). En todos los casos:
- La máquina sigue produciendo **sin marcaje**.
- La máquina aparece **libre** y otro operario podría abrir otra OP en ella.
- Los DATOS se siguen acumulando en `datossensados` bajo la misma numOp y actividad, y los heredará el siguiente marcaje que coincida [C mecanismo / I consecuencia].

### Esperado

- "Reporte parcial sin detener máquina… Solicitar identificación inmediata del siguiente operario. No se publica MQTT de paro" (`cierres_service.py:739`; README_V18) [C, declarado].

### Problemas

- R-02: resta de MT acumulada entre sesiones.
- R-22: relevo frágil y volátil.
- **[?] Efecto de volver a publicar el inicio sobre el contador del ESP** (P-01).

---

## 7. Cierres desde las tarjetas del sidebar [C]

- **"Cierre general"** (`app.js:1659-1663`, `1605-1616`): solo lanza la lectura de huella. Se cierra **el marcaje de quien pone la huella**, no el de la tarjeta.
- **"Cierre SU/ADMIN"** (`app.js:1665-1669`, `1623-1648`): carga el objeto de la tarjeta como `marcajeActivoUsuario` sin huella. El INSERT usa el `username` del dueño del marcaje.
  - **No queda registro de quién cerró**: `usuarioFinalizacion` no se usa.

---

## 8. Endpoints heredados con efecto real

`cerrar-real-bd` borra `marcajeactivo` **sin resumen** y sin borrar `datossensados` (R-11). `iniciar-improductivo-bd` abre un marcaje **productivo**. Ver `03-endpoints-websockets.md`.

---

## 9. Sincronización frontend ↔ backend ↔ BD [C]

| Evento | Efecto |
|---|---|
| Carga o recarga de **cualquier** pestaña | `POST sincronizar-desde-bd` → `reemplazar_estado_marcajes(listar_marcajes_activos_bd())`. **Reemplaza toda la memoria** del proceso y la envía a sus pestañas. Se pierden los contadores MQTT en vivo. Desde v20.30, la hora de apertura se conserva (`marcajeactivo.fechaApertura`); antes, cada sincronización la sustituía por la hora actual |
| …si falla la lectura | `listar_marcajes_activos_bd` devuelve `[]` → **memoria vacía** y "Sin marcajes activos" en pantalla. Los bloqueos por BD siguen funcionando (R-07). También ocurre si v20.30 se despliega sin la columna `fechaApertura` |
| Apertura o cierre en este proceso | Actualiza la memoria y envía el broadcast |
| Apertura o cierre en **otro** proceso (otra PC [I] o PyQt [?]) | Este proceso no se entera hasta que sincroniza: tarjetas obsoletas y falsos `RECURSO_O_TOPIC_MEMORIA` |
| `consultar_marcaje_activo` | **Prioriza la memoria**: un marcaje obsoleto hace que el operario "tenga" un marcaje inexistente; el cierre fallará con 409 `NO_ENCONTRADO` |
| DATOS MQTT | `asociar_mensaje_mqtt_a_marcaje` actualiza los contadores del **primer** marcaje en memoria con esa MAC (solo visual) |
| Reconexión WS | El cliente reintenta cada 3 s y recibe la memoria (sin sincronizar con BD) |

---

## 10. Concurrencia y operaciones parciales (resumen)

| Situación | Resultado | Nivel |
|---|---|---|
| Dos aperturas simultáneas en la misma máquina o del mismo usuario | Ambas pueden pasar V1-V7 → dos filas, salvo que haya UNIQUE | C / ? (P-03) |
| Dos cierres del mismo marcaje | Dos filas de resumen; el segundo puede calcular 0 | C (sin guarda) |
| INSERT del resumen falla | Producción perdida; `ok:true` | C |
| DELETE de `marcajeactivo` falla | El marcaje reaparece al sincronizar; el reintento genera un resumen 0/negativo duplicado | C |
| DELETE de `datossensados` falla | Filas huérfanas que contaminan la siguiente sesión | C |
| Paro "publicado" con el broker caído | BD cerrada, ESP sigue contando | C |
| Lista en memoria modificada desde el hilo de paho y el event loop sin lock | Lecturas inconsistentes y efectos visuales | I |

Matriz completa con causas y recuperación: `09-riesgos.md`.
