# 01 — Arquitectura actual (auditoría de marcajes)

- **Base**: commit `863e894` (v20.27.0). Todas las referencias `archivo:línea` son de ese commit.
- **Etiquetas**: **[C]** comprobado en el código · **[I]** inferido · **[?]** no verificable con el repositorio (se indica qué evidencia falta).
- **Alcance**: req. §2 (fase 1). Solo describe el comportamiento actual; no evalúa ni recomienda (eso es la fase B).
- Credenciales, hosts e IP de `db/conexion.py`, `services/mqtt_service.py` y `huella_local/main.py` **no se reproducen**: se describe la estructura, no los valores.

## 1. Componentes y responsabilidades

| Componente | Dónde | Responsabilidad en el marcaje | Nivel |
|---|---|---|---|
| Navegador (pantalla de planta) | `templates/index.html`, `static/js/app.js`, `static/js/cierre_validacion.js`, `static/js/resolucion_ot.js` | Identificación, elección de OP/recurso/actividad/OT, confirmaciones, cierre FINAL/MD/MT, relevo MT (solo en una variable JS), flujos posteriores (pausa, retorno, ARR) | C |
| Servicio local de huella | `huella_local/main.py` (FastAPI, puerto 9001) | Lanza o reutiliza `EnrollmentSample CS.exe` y le pide la huella por un socket TCP local; devuelve `codigo_usuario` (`huella_local/main.py:517-568`) | C |
| `EnrollmentSample CS.exe` | Fuera del repo | Lee la huella y devuelve el código del operario | ? (binario no incluido) |
| Backend FastAPI | `main.py` | Monta 5 routers, 2 WebSockets y arranca/detiene MQTT en `startup`/`shutdown` (`main.py:37-66`) | C |
| Routers `api/*` | `api/marcajes_api.py`, `api/usuarios_api.py`, `api/ordenes_api.py`, `api/mqtt_api.py`, `api/auth_api.py` | Validan la entrada (Pydantic, `models/schemas.py`), llaman al servicio, actualizan la memoria y hacen *broadcast* | C |
| Servicios de marcaje | `services/marcajes_service.py`, `services/persistencia_marcajes_service.py`, `services/cierres_service.py`, `services/resolucion_ot_service.py`, `services/ordenes_service.py`, `services/usuarios_service.py`, `services/auth_service.py` | Validaciones, SQL (texto), publicación MQTT de inicio/paro, cálculo de `cantidadreal` y fila `F` | C |
| Estado en memoria | `services/marcajes_estado_service.py:8` (`_MARCAJES_ACTIVOS_SIMULADOS`), `services/mqtt_estado_service.py:5-17` | Lista de marcajes activos **por proceso**; buffer de 80 mensajes MQTT; contadores visuales | C |
| Tiempo real | `realtime/websocket_manager.py`, `realtime/mqtt_websocket_manager.py` | Listas de conexiones WS y `broadcast` | C |
| Cliente MQTT | `services/mqtt_service.py` (paho, hilo propio con `loop_start`, `services/mqtt_service.py:128-129`) | Suscripción a topics por MAC, recepción de DATOS, publicación de inicio/paro | C |
| Persistencia MQTT | `services/mqtt_persistencia_simulada_service.py` | `INSERT IGNORE` en `mensajes_mqtt` y `datossensados` por cada mensaje `-DATOS` (escribe de verdad pese al nombre) | C |
| Broker MQTT | Externo | Intermedia backend ⇄ ESP | ? (configuración y persistencia del broker no están en el repo) |
| ESP de cada máquina | Externo (firmware) | Cuenta pliegos y publica `{mac}-DATOS`; recibe inicio/paro en `{mac}-OP` | ? (firmware no incluido, P-01) |
| MySQL SmartFactory | Esquema `smartfactory` | Lectura y escritura: `marcajeactivo`, `resumenmarcajes`, `datossensados`, `mensajes_mqtt`, `macdirectorio`, `superusuarios` | C (tablas) / ? (DDL de 5 tablas) |
| MySQL Optimus (ERP) | BD de Optimus, solo lectura | Operarios, OP, OT, tareas, actividades, centros de costo | C |
| SQL Server `entregasDiarias` | `db/conexion.py:112-136` | Clase definida e importada (`services/ordenes_service.py:3`), consulta comentada (`services/ordenes_service.py:33-40`): **sin uso** | C |
| App PyQt (`../src`) | Fuera de este repo | Versión anterior; solo se usa para comparar reglas | ? (si sigue en uso, P-02) |

## 2. Puntos de entrada del marcaje

### 2.1 UI → API → servicio [C]

| Acción en pantalla | Función JS (`static/js/app.js`) | Endpoint | Servicio |
|---|---|---|---|
| Leer huella | `identificarConHuellaLocal` (82-107) | `POST :9001/api/huella/identificar` | `huella_local/main.py::identificar_huella` |
| Identificar (huella o manual) | `identificarUsuario` (217-323) | `POST /api/usuario/identificar-prueba` | `usuarios_service::identificar_usuario_prueba`, `usuarios_service::consultar_marcaje_activo` |
| Buscar OP | `buscarOp` (1255-1297) | `POST /api/op/buscar` | `ordenes_service::buscar_orden_produccion` |
| Cambiar recurso | `cargarActividadesPorRecurso` (1329-1347) | `POST /api/actividades/recurso` | `ordenes_service::obtener_actividades_por_recurso` |
| Añadir actividad no cotizada | `abrirSelectorActividadNoCotizada` (1369-1465) | `POST /api/actividades/no-cotizadas` | `ordenes_service::obtener_actividades_no_cotizadas_por_recurso` |
| Elegir actividad (abre el marcaje) | `seleccionarActividad` (1467-1570) → `elegirOtParaInicio` (150-183) → `iniciarMarcajeRealConOt` (191-210) | `POST /api/op/ots`, `POST /api/marcajes/iniciar-real-bd` | `resolucion_ot_service::resolver_desde_optimus`, `persistencia_marcajes_service::iniciar_marcaje_real_bd` |
| Marcar tiempo improductivo | `SeleccionarRecurso` (1105-1135) → `onchange` de `#recursoSelectImproductivo` (`templates/index.html:180`) → `marcajeTiempoImproductivo` (1163-1250) | `POST /api/op/buscarRecursosExistentes`, `POST /api/marcajes/iniciar-improductivo` | `ordenes_service::buscar_recursos_improductivo`, `persistencia_marcajes_service::iniciar_marcaje_improductivo_bd` |
| Ejecutar cierre | `ejecutarCierreRealMarcajeActivoDelUsuario` (776-788) → `procesarCierreRealMarcajeActivoDelUsuario` (790-960) | `POST /api/marcajes/ejecutar-cierre-real` | `cierres_service::ejecutar_cierre_marcaje_real` |
| Pausa por actividad improductiva | `ejecutarPausaPorActividadImproductiva` (491-510) → `seleccionarEIniciarTiempoImproductivoDespuesPausa` (512-606) | `ejecutar-cierre-real` (MD) + `iniciar-improductivo` | ídem |
| Retorno tras improductivo | `consultarContextoRetornoDespuesImproductivo` (608-653) → `reabrirActividadDespuesImproductivo` (655-771) | `ultimo-resumen-recurso-usuario`, `op/buscar`, `actividades/*`, `iniciar-real-bd` | `cierres_service::obtener_ultimo_resumen_recurso_usuario` y apertura |
| Relevo MT | `iniciarRelevoMtAutomatico` (1035-1085), llamado desde `identificarUsuario` (270-283) | `POST /api/marcajes/iniciar-relevo-mt-real` | `persistencia_marcajes_service::iniciar_relevo_mt_real_bd` |
| Tiraje tras ARR | `prepararTirajeMismaOrdenDespuesArreglo` (382-489) | `op/buscar`, `actividades/recurso` (la apertura sigue el flujo normal) | — |
| Cierre desde tarjeta (SU/ADMIN) | `prepararCierreDesdeMarcajeTexto` (1749-1752) → `prepararCierreDesdeMarcaje` (1754-1774) | (luego `ejecutar-cierre-real`) | — |
| Carga de página | `cargarMarcajesActivosIniciales` (1690-1709), llamada en 1816 | `POST /api/marcajes/sincronizar-desde-bd` | `persistencia_marcajes_service::listar_marcajes_activos_bd` + `marcajes_estado_service::reemplazar_estado_marcajes` |

Todas las llamadas POST pasan por `postJson` (`static/js/app.js:109-133`): ante un HTTP no 2xx lanza `Error` con `detail.mensaje` (o `detail` texto), `status` y `detail` [C].

### 2.2 Backend: endpoints con efecto sobre marcajes [C]

| Endpoint | Handler | Efectos |
|---|---|---|
| `POST /api/marcajes/iniciar-real-bd` | `api/marcajes_api.py:77-101` | BD (INSERT) + MQTT (inicio) + memoria + WS. 503 si `OPTIMUS_NO_DISPONIBLE`, 409 en otro rechazo |
| `POST /api/marcajes/iniciar-improductivo` | `api/marcajes_api.py:103-125` | Ídem, siempre 409 ante rechazo |
| `POST /api/marcajes/iniciar-improductivo-bd` | `api/marcajes_api.py:127-149` | Llama a la apertura **productiva** (`iniciar_marcaje_real_bd`); sin uso en la UI |
| `POST /api/marcajes/iniciar-relevo-mt-real` | `api/marcajes_api.py:154-183` | Ídem apertura; cuerpo `dict` sin esquema Pydantic |
| `POST /api/marcajes/ejecutar-cierre-real` | `api/marcajes_api.py:280-308` | MQTT (paro, salvo MT) + BD (INSERT/DELETE) + memoria + WS |
| `POST /api/marcajes/cerrar-real-bd` | `api/marcajes_api.py:311-336` | DELETE de `marcajeactivo` sin resumen (heredado, sin botón; R-11) |
| `POST /api/marcajes/sincronizar-desde-bd` | `api/marcajes_api.py:194-209` | Reemplaza toda la memoria + WS |
| `POST /api/marcajes/activar-simulacion`, `cerrar-simulacion` | `api/marcajes_api.py:220-261` | Solo memoria + WS (heredados) |
| `POST /api/marcajes/simular-cierre` | `api/marcajes_api.py:264-277` | Solo lecturas (y log de negativos si el cálculo da < 0) |
| `POST /api/mqtt/iniciar`, `detener` | `api/mqtt_api.py:8-18` | Conecta o desconecta MQTT; sin MQTT no hay persistencia DATOS ni cierres FINAL/MD |

Los endpoints `async` de apertura y cierre llaman a servicios **síncronos** (BD, Optimus, MQTT) dentro de la corrutina (`api/marcajes_api.py:79`, `105`, `163`, `282`) [C]. Efecto sobre el *event loop*: [I] mientras dura la llamada no se atienden otras corrutinas del mismo proceso (WS incluidos). Consecuencia [C por construcción]: **dentro de un mismo proceso** las aperturas, los relevos y los cierres se ejecutan de uno en uno (no hay `await` entre la validación y la escritura); las carreras de R-06 y el cierre doble solo son posibles entre procesos distintos: otra instancia del backend o la app PyQt (§5).

## 3. Mecanismos de comunicación

| Canal | Extremos | Contenido | Referencia | Nivel |
|---|---|---|---|---|
| HTTP JSON | Navegador → backend (8000) | Rutas §2 | `static/js/app.js:109-133` | C |
| HTTP JSON | Navegador → servicio de huella (9001) | `health`, `identificar` | `static/js/app.js:63`, `86` | C |
| TCP local | Servicio de huella → `EnrollmentSample CS.exe` | Comando de lectura; respuesta con el código | `huella_local/main.py:20-38`, `332-375` | C (protocolo del .exe: ?) |
| WebSocket `/ws/marcajes` | Backend → navegadores de **ese proceso** | `MARCAGES_ACTIVOS_ACTUALIZADOS` (`marcajes`, opcional `marcaje`, `marcaje_cerrado`, `resultado_cierre`, `resultado_relevo`, `asociacion`) | `main.py:83-106`; emisores en `api/marcajes_api.py` y `services/mqtt_service.py:247-254` | C |
| WebSocket `/ws/mqtt` | Backend → navegadores | `MQTT_ESTADO`, `MQTT_MENSAJE_RECIBIDO` | `main.py:109-131`; `services/mqtt_service.py:169-254` | C |
| MQTT `{mac}-DATOS` | ESP → backend | 8 campos: `numOp,cantpliegos,actividad,actividadreal,velocidadreal,fecha,tiempo,unidadesSensadasPeriodo` | `services/mqtt_persistencia_simulada_service.py:75-108` | C (formato que espera el código) / ? (firmware) |
| MQTT `{mac}-OP` | Backend → ESP (el backend también está suscrito y lo recibe; solo lo muestra) | Inicio: `numOp,recurso,actividad,cantidad,100,<fechas fijas>,0,1`. Paro: `[numOp,recurso,actividad,cantidad,0,fIni,hIni,fFin,hFin,0,0]` | `services/marcajes_service.py:134-151`; `services/cierres_service.py:509-512` | C (significado de los campos: ?, P-01) |
| MQTT `conexion`, `MAC`, `{mac}-CONFIG`, `-BANDERAS`, `-ALERT` | ESP → backend [I] | Solo se muestran; no se persisten | `services/mqtt_service.py:87-100`; `services/mqtt_persistencia_simulada_service.py:261-272` | C |

Publicación: `client.publish(topic, payload)` sin QoS ni `retain` explícitos (QoS 0 por defecto de paho [I]); no comprueba `rc` ni la conexión, solo `client` y `ejecutando` (`services/mqtt_service.py:257-294`) [C] — R-04.

## 4. Conexiones de BD y persistencia

| Clase (`db/conexion.py`) | Destino | Parámetros | Ante error | Usada por |
|---|---|---|---|---|
| `dtbSmartFactory` (9-50) | MySQL `smartfactory` | **No** (SQL como texto) | `mysql.connector.Error` → `print` y `None` (41-44); otras excepciones se propagan | Todo lo de SmartFactory |
| `dtbOptimus` (53-73) | MySQL Optimus | No | **Lanza** (sin `try`) | Solo `cierres_service::_obtener_wo_tk` (respaldo de OT) |
| `dtbOptimus1` (76-109) | MySQL Optimus | Sí (`%s`) | `None` (101-103) | Operarios, OP, OT, tareas, recursos, actividades |
| `dtbEntregasDiarias` (112-136) | SQL Server | No | `None` | Sin uso |

Semántica de `dtbSmartFactory.consultaSmartFactory` [C]:
- Una **conexión nueva por sentencia** (`db/conexion.py:29`); sin pool; **sin transacciones entre sentencias**.
- Si el texto empieza por `insert`/`update`/`delete` → `commit` y devuelve `"Operación exitosa"` aunque afecte 0 filas (`db/conexion.py:34-37`). `INSERT IGNORE` también entra en esta rama.
- En otro caso → `fetchall()` (lista, vacía si no hay filas).
- Los llamadores suelen usar `if not resultado`, que no distingue error de "sin filas" (R-03).

Servidor MySQL [C] (Q-24, 2026-12-14): `sql_mode` con `STRICT_TRANS_TABLES`, `NO_ZERO_DATE` y `NO_ZERO_IN_DATE`; `autocommit = 1`; aislamiento `REPEATABLE-READ`; zona horaria la del sistema (hora central, UTC−6). Con modo estricto, un `INSERT` normal con `''` o texto no numérico en una columna `INT`, o con una fecha inválida, **falla**; un `INSERT IGNORE` (persistencia MQTT) lo convierte en aviso y guarda el valor truncado o una fecha cero.

Persistencia fuera de la BD [C] (`logs/`, ignorado por git):

| Archivo | Escritor | Contenido (tipo de evento) |
|---|---|---|
| `logs/marcajes_reales.log` | `persistencia_marcajes_service::_log_accion` (20-33) | `APERTURA_REAL_OK`, `APERTURA_BLOQUEADA`, `APERTURA_PROTEGIDA`, `APERTURA_ERROR_BD`, `CIERRE_*` del endpoint heredado. **Los cierres FINAL/MD/MT no escriben aquí** (R-21) |
| `logs/cantidadreal_negativos.log` | `cierres_service::_log_cantidadreal_negativa` (147-161) | Diagnóstico cuando `cantidadreal` < 0 |
| `logs/mqtt_persistencia.log` | `mqtt_persistencia_simulada_service::_log` (47-52) | Cada INSERT MQTT (sin rotación, R-24) |
| `logs/mqtt_conglomerado_alertas.log` | `mqtt_persistencia_simulada_service::_log_alerta_conglomerado` (32-44) | Conglomerado > 48 |

## 5. Procesos automáticos

| Proceso | Disparador | Qué hace | Referencia | Nivel |
|---|---|---|---|---|
| Arranque MQTT | `startup` de FastAPI | Lee MAC de `macdirectorio`, calcula suscripciones **una vez**, conecta y `loop_start`. Si falla, solo `print`; sin reintento | `main.py:37-54`; `services/mqtt_service.py:102-141` | C |
| Parada MQTT | `shutdown` | `loop_stop` + `disconnect` | `main.py:57-66` | C |
| Hilo de red de paho | `loop_start` | Ejecuta `_on_connect` (re-suscribe), `_on_disconnect`, `_on_message` | `services/mqtt_service.py:169-254` | C (reconexión automática: I, comportamiento de paho) |
| Procesamiento de cada mensaje | `_on_message` en el hilo de paho | 1) buffer en memoria, 2) persistencia DATOS en BD (síncrona, hasta 3 sentencias), 3) contadores visuales del primer marcaje en memoria con esa MAC, 4) WS | `services/mqtt_service.py:200-254` | C |
| Reconexión WS del navegador | `onclose` | Reintento cada 3 s | `static/js/app.js:1627`, `1874` | C |
| Sincronización memoria ← BD | Cada carga de página (y botón *Sincronizar BD*) | Reemplaza toda la memoria del proceso | `static/js/app.js:1813-1818`, `1720-1728`; `api/marcajes_api.py:194-209` | C |
| Tareas programadas en el backend | — | **No hay** temporizadores, hilos propios, `create_task` ni planificadores en el código | búsqueda en `*.py`, `*.js`: solo `main.py:37`, `57`, `static/js/app.js:1627`, `1874` | C |
| Eventos/triggers/rutinas/vistas de MySQL | — | Ninguno: sin triggers (Q-10), rutinas (Q-12) ni vistas (Q-13); `event_scheduler = ON` pero **sin eventos** en ningún esquema (Q-11, Q-11b) | — | C |
| Escritor externo activo de `detecciontiempoimproductivo` (AM-16) | Desconocido; el código PyQt conocido la escribe por cada mensaje `-DATOS` | Escribe `detecciontiempoimproductivo`, que la web no usa. **No** deja rastro en `datossensados` ni en `resumenmarcajes`: 0 filas sin `idmensaje` (Q-32) y 0 con formato PyQt (Q-35). El código PyQt conocido también publica `-CONFIG` a los ESP (`../src/servicios/mqtt_conexion.py:247`) | Escrita el 2026-12-14 (Q-07); últimas ~200 000 filas del 2026-12-11 al 2026-12-14, seis máquinas (Q-38); sin eventos ni triggers (Q-10, Q-11b). En esta máquina solo la escribe `deteccionTiempoImproductivo` de `../src/servicios/mqtt_conexion.py` | C (escritor activo) / I (es PyQt) / ? (equipo y versión: P-02) |
| Escritor externo de `historico_mensajes_mqtt` | Diario | Un resumen diario por MAC (`uq_mac_fecha`, columna `fuente`); escrita el 2026-12-14. Según `fuente`, un proceso Python por lotes y diario que corrió en este equipo hasta el 2026-07-04 y desde el 2026-07-05 en otro servidor (Q-37) | Q-07, Q-29, Q-37; ningún código de esta máquina la nombra | C (origen declarado en `fuente`) / ? (código y equipo actual) |
| Consumidores externos de `resumenmarcajes` | — | Toman la última `F` por OP + actividad + máquina (D-9, D-15). Nadie escribe `enviado`, `usuarioFinalizacion` ni `produccionUnidad`: siempre `NULL` (Q-25) | — | ? (P-05: proceso no identificado; no hay vistas, Q-13) |
| Procesos de Optimus | — | — | — | ? (fuera del repo) |

## 6. Flags que cambian el comportamiento (`config.py`) [C]

| Flag (variable de entorno) | Defecto | Si vale 0 |
|---|---|---|
| `SMARTFACTORY_ENABLE_REAL_DB_WRITES` (`config.py:50`) | `"1"` | Apertura → `PROTEGIDO` sin INSERT ni MQTT (`services/persistencia_marcajes_service.py:285-303`); cierre → `PROTEGIDO_BD` sin efectos (`services/cierres_service.py:819-828`) |
| `SMARTFACTORY_ENABLE_REAL_MQTT_DB_WRITES` (`config.py:51`) | `"1"` | No se escriben `mensajes_mqtt` ni `datossensados`; solo log `SIMULACION` (`services/mqtt_persistencia_simulada_service.py:323-344`) |
| `SMARTFACTORY_ENABLE_REAL_MQTT_PUBLISH` (`config.py:52`) | `"1"` | Apertura: INSERT sin publicar (`ok:true` con aviso). Cierre FINAL/MD → `PROTEGIDO_MQTT` sin efectos; MT se ejecuta (`services/cierres_service.py:830-839`) |

Se leen al importar (`config.py:50-52`); `.env` no sobrescribe variables ya definidas (`config.py:14-41`). Valores verdaderos: `config.py:44-46`.

## 7. Estado: tres fuentes [C]

| Estado | Ubicación | Vida |
|---|---|---|
| Marcaje abierto persistente | `smartfactory.marcajeactivo` | Hasta el DELETE del cierre |
| Marcaje "en vivo" | `_MARCAJES_ACTIVOS_SIMULADOS`, una lista por proceso, sin lock (`services/marcajes_estado_service.py:8`) | Hasta reiniciar uvicorn o la próxima sincronización |
| Estado de pantalla | Variables globales `static/js/app.js:1-12` (`usuarioActual`, `marcajeActivoUsuario`, `relevoMtPendiente`…) | Hasta recargar la pestaña |

Identificador en memoria: `REAL_BD|{username}|{numOp}|{recurso}|{actividad}` (`services/persistencia_marcajes_service.py:53`; `services/usuarios_service.py:14`). `fecha_inicio` en memoria = hora del servidor al construir el objeto (`services/persistencia_marcajes_service.py:58`), también al sincronizar.

## 8. Dependencias entre módulos [C]

| Módulo | Depende de |
|---|---|
| `main.py` | los 5 routers, `realtime/*`, `marcajes_estado_service`, `mqtt_service`; añade `../src` al final de `sys.path` si existe (`main.py:10-13`) |
| `api/marcajes_api.py` | `marcajes_service`, `marcajes_estado_service`, `persistencia_marcajes_service`, `cierres_service`, `realtime.websocket_manager` |
| `persistencia_marcajes_service` | `config`, `db.conexion`, `marcajes_service`, `resolucion_ot_service`; importa `mqtt_service` dentro de la función (332, 488) |
| `cierres_service` | `config`, `db.conexion` (`dtbSmartFactory`, `dtbOptimus`), `marcajes_service.limpiar_sql`; importa `mqtt_service` dentro de la función (886) |
| `marcajes_service` | `db.conexion`, `usuarios_service`; importa `marcajes_estado_service` dentro de la función (97) |
| `usuarios_service` | `db.conexion` (`dtbOptimus1`, `dtbSmartFactory`), `marcajes_estado_service` |
| `ordenes_service` | `db.conexion`, `resolucion_ot_service`, `usuarios_service` |
| `resolucion_ot_service` | `db.conexion.dtbOptimus1` |
| `mqtt_service` | `realtime/*`, `mqtt_estado_service`, `marcajes_estado_service`, `mqtt_persistencia_simulada_service`, `db.conexion` |
| `mqtt_persistencia_simulada_service` | `config`, `db.conexion` |
| `auth_service` | `db.conexion` |

## 9. Discrepancias `docs/ai` ↔ código (C-2; `docs/ai` no se corrige)

| ID | Documento | Dice | Código en `863e894` | Nivel |
|---|---|---|---|---|
| DS-01 | `docs/ai/04-flujos-marcajes.md` §2 (nota de V2) | "el relevo MT reutiliza el topic del marcaje cerrado y no consulta `macdirectorio`" | `iniciar_relevo_mt_real_bd` arma el payload **sin topic** (`services/persistencia_marcajes_service.py:725-733`) y llama a `iniciar_marcaje_real_bd` → `simular_inicio_marcaje` → `preparar_inicio_marcaje`, que **sí** consulta `obtener_mac_por_recurso` y recalcula el topic (`services/marcajes_service.py:232-239`) | C |
| DS-02 | `docs/ai/04-flujos-marcajes.md` §0, §4, §6; `docs/ai/02-base-de-datos.md` §2-§3; `docs/ai/06-mqtt-sensores.md` §3; `docs/ai/09-riesgos.md` | Líneas de `cierres_service.py` de versiones anteriores (p. ej. función de cierre 724-968, INSERT 846, DELETE 918/922, `_construir_mqtt_fin` 413-430, `_obtener_wo_tk` 275-307) | Hoy: `ejecutar_cierre_marcaje_real` 786-1025, INSERT 908, DELETE 975/979, `_construir_mqtt_fin` 509-512, `_obtener_wo_tk` 306-338, `obtener_ultimo_resumen_recurso_usuario` 89-133, relevo pendiente 983-1003 | C (desfase de líneas, misma lógica) |
| DS-03 | `docs/ai/01-arquitectura.md` §6; `docs/ai/04-flujos-marcajes.md` §1-§7; `CLAUDE.md` (criterio improductivo `app.js:596`) | Líneas de `app.js` anteriores (carga inicial 1800-1805; `identificarUsuario` 131-237; cierre 670-854; relevo 898-901) | Hoy: carga inicial 1813-1818 y 1995-1996; `identificarUsuario` 217-323; cierre 776-960; relevo 911-913; criterio `"12345"` en `static/js/app.js:344`, `609`, `803` | C (desfase de líneas) |
| DS-04 | `docs/ai/05-cantidadreal.md` (cabecera) | Avisa de que sus líneas son de v20.25.1/v20.26 | Se confirma el desfase; la fórmula descrita en §1 coincide con `services/cierres_service.py:382-406`, `605-614` y `60-86` | C |

No se encontraron otras contradicciones de comportamiento entre `docs/ai` (01-06, 09, 10, 15) y el código en las áreas revisadas.
