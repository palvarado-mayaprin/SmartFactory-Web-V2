# 11 — Pruebas automatizadas

## 1. Estado (2026-12-16) [C]

- Infraestructura **mínima operativa**: pytest en un entorno aislado, **213 pruebas** (212 de comportamiento + 1 de consistencia de la documentación; 98 de ellas son de la resolución de OT, `14-resolucion-ot.md` iteraciones 1, 2 y 4, y 17 de `test_cantidadreal_ciclo.py`: ΣMT del ciclo, v20.26; fila `F` y `15` D-14, v20.27; frontera del evento improductivo, N-1 de la 4c-2; 9 de `test_tipo_actividad.py`, v20.28; 10 de `test_motivos_improductivos.py`, v20.29; 4 de `test_hora_apertura.py`, v20.30; 13 de `test_lista_recursos.py`, v20.32). Ejecución ≈3 s. Además, 30 pruebas de Node: 7 del selector visual de máquina (v20.31 y v20.31.1), 8 de la selección de máquina (v20.30.1), 3 de la validación pura del formulario de cierre, 6 de la elección de OT (iteración 5, v20.25.1), 3 del tiempo abierto y 3 del panel de cierre (v20.30).
- Antes de la Fase 5 no existía ninguna prueba. La validación era manual, en planta y con datos reales.
- Frontend: la lógica pura de `static/js/` y `mostrarPanelCierreMarcajeUsuario` (Node). El resto, sin pruebas automatizadas (ver §6).

## 2. Cómo ejecutar

```bash
# Una sola vez (ya hecho en esta máquina; .venv-test/ está ignorado por git)
venv\Scripts\python.exe -m venv .venv-test
.venv-test\Scripts\python.exe -m pip install -r requirements-dev.txt

# Siempre
.venv-test\Scripts\python.exe -m pytest              # todo
.venv-test\Scripts\python.exe -m pytest tests/test_cierre_marcaje.py -k final
.venv-test\Scripts\python.exe -m pytest -m "not caracterizacion"
```

**Nunca** ejecutes las pruebas con `venv\` (el de producción): ese entorno sí tiene drivers de MySQL y MQTT.

## 3. Garantías de aislamiento (`tests/conftest.py`)

| Barrera | Mecanismo | Verificada por |
|---|---|---|
| Sin drivers reales | `.venv-test` no instala `mysql-connector-python`, `pyodbc` ni `paho-mqtt` (`requirements-dev.txt`) | `tests/test_aislamiento.py::test_drivers_reales_no_disponibles` |
| Flags a 0 | `SMARTFACTORY_ENABLE_REAL_*="0"` antes de importar `config` | `test_flags_de_escritura_desactivados` |
| BD sustituida | `sys.modules["db.conexion"]` = doble que registra el SQL y responde por reglas | `test_db_conexion_es_el_doble` |
| Red bloqueada | `socket.connect` / `create_connection` lanzan error salvo loopback (asyncio en Windows usa socketpair local) | `test_red_externa_bloqueada` |
| MQTT sustituido | Fixture autouse `mqtt`: `publicar`, `iniciar` y `detener` falsos; las publicaciones se registran en el mismo orden que el SQL | Pruebas de orden de efectos |
| Logs reales intactos | Los `LOG_*` de los servicios se redirigen a `tmp_path` | `test_logs_reales_no_se_usan` |
| Árbol de código intacto | `sys.dont_write_bytecode = True`; `-p no:cacheprovider` | — |
| Ciclo de vida de FastAPI | Fixture `cliente` = `TestClient(app)` **sin** `with` → no ejecuta `startup` (que conectaría MQTT) | — |

Si `test_aislamiento.py` falla, **ninguna otra prueba es fiable**: corrige eso primero.

## 4. Herramientas del conftest

| Fixture | Uso |
|---|---|
| `bd` (autouse) | `bd.responder(regex, respuesta, origen=None)`. `respuesta` = filas, `None` (error de BD), una excepción o un callable. Orígenes: `smartfactory`, `optimus`, `optimus1`, `entregas`. Gana la primera regla que coincide. Sin regla: SELECT → `[]`; escritura en smartfactory → `"Operación exitosa"` |
| | Inspección: `bd.sql(origen)`, `bd.escrituras()`, `bd.secuencia()` (escrituras y MQTT en orden), `bd.eventos` |
| `mqtt` (autouse) | `mqtt.resultado = {...}` simula un fallo de publicación; `mqtt.publicaciones` |
| `escritura_habilitada` | Activa `ENABLE_REAL_*` **solo en los módulos** de persistencia y cierres (con los dobles activos) |
| `cliente` | `TestClient` de la app sin eventos de ciclo de vida |

### 4.1 Ejecutar la SQL real en `sqlite3` (v20.26)

Cuando importa la **semántica** de una consulta y no solo su texto, una regla del doble puede responder con un *callable* que ejecute el SQL en `sqlite3` en memoria. Es biblioteca estándar y no necesita cambiar `conftest.py`:

```python
con = sqlite3.connect(":memory:")
con.execute("ATTACH DATABASE ':memory:' AS smartfactory")   # para que valga "smartfactory.tabla"
con.execute("CREATE TABLE smartfactory.resumenmarcajes (idrelacion INTEGER PRIMARY KEY AUTOINCREMENT, ...)")
bd.responder(r"smartfactory\.resumenmarcajes",
             lambda sql, _p: "Operación exitosa" if sql.lower().startswith("insert") else con.execute(sql).fetchall())
```

- Ejemplo completo: clase `Planta` en `tests/test_cantidadreal_ciclo.py`. Registra antes las reglas más específicas: gana la primera que coincide (`SHOW COLUMNS`, `datossensados`, `marcajeactivo`).
- Solo sirve para SQL que también es válido en SQLite. `TIMESTAMPDIFF`, `INSERT IGNORE` y otras funciones de MySQL necesitan respuestas fijas.
- **Diferencias de dialecto**: en producción, `resumenmarcajes.actividad`, `estado` y `recurso` usan `utf8mb3_general_ci` **PAD SPACE**: no distinguen mayúsculas ni espacios finales, y no hay variantes de escritura [C: fase 4c-1, 2026-12-03]. `numOp` es `int`. SQLite sí distingue mayúsculas y espacios. Usa valores exactos. Un verde aquí no sustituye la verificación en MySQL (§7).

## 5. Pruebas existentes

| Archivo | Cubre |
|---|---|
| `test_aislamiento.py` | Las barreras de §3 |
| `test_api_contrato.py` | Contrato HTTP que consume `app.js`: health, `GET /` con la versión en el CSS y JS locales y la cabecera (v20.29.1), 422 de validación, 404 de usuario, 400 de OP, forma de `detail` en 409 |
| `test_apertura_marcaje.py` | Flags desactivados; **orden INSERT → MQTT**; payload exacto de inicio; publicación fallida (R-04); máquina ocupada; sin MAC; error de BD en validación (R-03); `recursoalternativo` (P-09); improductivo 12345 (R-18) |
| `test_cierre_marcaje.py` | Flags desactivados; **orden publicar → INSERT → INSERT F → DELETE → DELETE**; payload de paro; MT sin publicación y con relevo; pausa solo con MD; `variable01`; aborto si falla la publicación; INSERT de operario fallido → aborta sin DELETE (R-01 parcial, v20.24); la consulta de MT filtra recurso y frontera, y el negativo se guarda y se registra (v20.26, `test_cantidadreal_resta_mt_del_ciclo_por_recurso_y_puede_ser_negativa`; antes "sin filtrar recurso", R-02); agregado `F` sin filas `F` y con recurso (v20.27, `test_agregado_final_excluye_filas_f_y_filtra_recurso`; antes "no excluye filas F", R-13); retirada de memoria vía API |
| `test_cantidadreal_ciclo.py` | Iteración 1 de `15-adr-cantidadreal.md` (v20.26): ejecuta la **SQL real** de `resumenmarcajes` en `sqlite3` (patrón de §4.1) encadenando cierres con `ejecutar_cierre_marcaje_real`. Cubre el ejemplo de 5 turnos (500, 700, 600, 400, 500); un improductivo con un MT antiguo en otra máquina (0, sin log); la reapertura tras FINAL; dos máquinas intercaladas; la pausa improductiva como frontera; un MT negativo del ciclo que se resta y un negativo que se guarda y se registra (R-S4); una corrección manual dentro del ciclo (`15` D-13); y `15` D-10, caso n=172 (325, no −541). **Iteración 2 (v20.27)**: `F` = 2 700 en los 5 turnos; reapertura sin la `F` anterior (800, 1 300); una `F` por máquina; `15` D-11, `F` de improductivo solo con su evento (10, 4, 8); `15` D-14, MD/MT de improductivo → 409 `TIPO_CIERRE_NO_PERMITIDO` sin SQL ni MQTT; N-1 de 4c-1 (dos fronteras: se usa la última) y N-2 (una `F` no es frontera). **N-1 de 4c-2**: ramas de robustez de la frontera del evento improductivo. Un evento sin `F` anterior se corta por otra actividad; una `F` de otra clave no es frontera; el mismo motivo en otra máquina no corta; un MD histórico del motivo sí es frontera |
| `test_pliegos_incorrectos.py` | v20.24: buenos e incorrectos por separado en FINAL/MD/MT; cero; valores inválidos en el servicio y en la API (422) sin efectos; contrato anterior sin el campo → `NULL`; suma de la fila `F` sin filas `F` y con `recurso` (v20.27) y `NULL` si falla; improductivo (FINAL, `15` D-14) → `NULL`; regresión: `cantidadreal` no cambia con o sin el dato y el texto del agregado es el de v20.27 |
| `test_tipo_actividad.py` | Iteración 1 de `16-adr-tipo-actividad.md` (v20.28): `tipoActividad` = 1 en FINAL/MD/MT productivos (operario y `F`), 2 en el improductivo FINAL (operario y `F`), 1 en la pausa improductiva (`16` D-4) y con el motivo inactivo o sin filas; error de BD en el catálogo → `ERROR_BD_CATALOGO` sin MQTT, INSERT ni DELETE y 409 en la API; texto de la consulta (`tipoCatalogo`, `activo = 1`, `codigo` con `limpiar_sql`). En `test_cantidadreal_ciclo.py` solo se añadió la columna `tipoActividad` al esquema `sqlite3`, sin cambiar aserciones |
| `test_motivos_improductivos.py` | Iteración 2 de `16-adr-tipo-actividad.md` (v20.29): `GET /api/catalogo/motivos-improductivos` (activos y orden en la consulta; catálogo vacío → lista vacía; error de BD → 409 `ERROR_BD_CATALOGO` sin lista); `/iniciar-improductivo` con motivo fuera del catálogo o inactivo → 409 `MOTIVO_NO_PERMITIDO` y con error de BD → 409 `ERROR_BD_CATALOGO`, sin otra SQL, INSERT ni MQTT; `num_op` distinto → INSERT y MQTT con 12345; R-44: `/iniciar-real-bd`, `/iniciar-improductivo-bd` y `/iniciar-relevo-mt-real` con la OP 12345 → 409 `OP_RESERVADA_IMPRODUCTIVO` sin SQL ni MQTT; una sola `OP_IMPRODUCTIVO`. En `test_apertura_marcaje.py` y `test_ot_fijada.py` solo se añadió el doble del catálogo al fixture `maquina_libre`, sin cambiar aserciones |
| `test_resolucion_ot.py` | Funciones puras de `services/resolucion_ot_service.py` (`14-resolucion-ot.md`, iteración 1), sin dobles de BD: elegibilidad de la OP (orden de comprobación, valores nulos o desconocidos, `C` elegible); `resolver` con 0, 1 o varias OT, `ELEGIDA` con `str`/`int`, `OT_NO_CANDIDATA`, tarea repetida (`tk_seq` nulo, desempate por `tk_id`), OT o tarea no abiertas, orden de la OP 51847, títulos y entrada defectuosa (`ValueError`) |
| `test_resolucion_ot_optimus.py` | Iteración 2 de `14-resolucion-ot.md`, con el doble `bd` (`optimus1`): `resolver_desde_optimus` (OP no numérica e improductivo `12345` sin consultas; OP inexistente, duplicada o no elegible sin leer `wo` ni tareas; `None` en cada consulta → `OPTIMUS_NO_DISPONIBLE`; límites de 101 OT y 501 tareas; OP sin OT sin leer tareas; `ELEGIDA` con SQL parametrizado y un `%s` por OT); actividades por `wo_job` y vigentes; contrato de `POST /api/op/ots` (200/409/503/422) y de `POST /api/op/buscar` (400 inexistente o cancelada; no busca `OP+"01"`). En `test_api_contrato.py`, el antiguo caso de rango pasa a `test_buscar_op_no_numerica_400` + `test_buscar_op_sin_rango_p20` (P-20) |
| `test_ot_fijada.py` | Iteración 4 de `14-resolucion-ot.md`: apertura con rechazo de resolución (409, sin efectos ni consultas a SmartFactory), `OPTIMUS_NO_DISPONIBLE` (503), `ELEGIDA` (OT, tarea y título escapado en el INSERT; orden INSERT → MQTT) y `SIN_TAREA`; improductivo `SIN_TAREA` sin consultar Optimus; relevo que hereda `ELEGIDA`, `SIN_TAREA` (0/0) y estado nulo sin consultar Optimus, y rechazo de datos incoherentes; cierre que copia la OT fijada a la fila del operario y a la `F` sin `wo_task200`, `SIN_TAREA` → 0/0, respaldo `_obtener_wo_tk` con estado nulo, `ERROR_BD_OT` sin efectos y `relevo_pendiente` con los 4 campos. En `test_apertura_marcaje.py` y `test_cierre_marcaje.py` solo se añadieron dobles (OP elegible en Optimus; fila de OT antigua), sin cambiar aserciones |
| `test_hora_apertura.py` | v20.30: la sincronización conserva la hora de apertura; marcaje anterior a la migración → sin hora; la consulta calcula el tiempo en MySQL; "Sincronizar BD" marcado como solo ADMIN |
| `test_lista_recursos.py` | v20.32: varias OP y las búsquedas simultáneas hacen una sola consulta de la lista de máquinas; la OP, el operario y las actividades se consultan siempre; al caducar se responde sin esperar y se renueva; si la renovación falla se conserva la lista; un error inicial no se guarda; precarga al arrancar; una carga colgada, un hilo que no se crea o un `print` que falla no atascan las siguientes búsquedas |
| `tests/js/tiempo_marcaje.test.js` (Node) | v20.30: `textoTiempoAbierto` en minutos, horas y días; sin hora o texto inválido; reloj de la PC atrasado |
| `tests/js/panel_cierre.test.js` (Node) | v20.30: el panel de cierre no arrastra el tipo, el total ni los incorrectos del cierre anterior; un improductivo solo admite FINAL; al mostrarse, el panel se lleva a la vista. Extrae la función de `app.js` y la ejecuta con un DOM mínimo |
| `tests/js/seleccion_maquina.test.js` (Node) | v20.30.1 (R-45): dos pulsaciones de *Buscar OP* hacen una sola consulta; una búsqueda atrasada no cambia la máquina elegida; al cambiar rápido de máquina solo quedan las actividades de la última; sin máquina sugerida no aparece ninguna elegida; el tiraje tras un arreglo no muestra las actividades anteriores; una búsqueda pendiente no reaparece tras iniciar un marcaje ni al abrir un cierre SU / ADMIN, y no bloquea al siguiente operario. Mismo método: extrae el bloque de `app.js` y lo ejecuta con un DOM mínimo |
| `tests/js/selector_maquina.test.js` (Node) | v20.31: orden por nombre con la sugerida primero, máquinas con el mismo nombre, búsqueda sin tildes, máquina del operario y nombre mostrado en la confirmación; con Enter se elige al soltar la tecla, una sola vez (v20.31.1). El resto del dibujo se comprobó a mano en Chromium, sin prueba en el repositorio |
| `tests/js/resolucion_ot.test.js` (Node) | Iteración 5 de `14-resolucion-ot.md` (select desde v20.25.1): `construirOpcionesOt` conserva el orden recibido con números de OT desordenados (`Map`); la etiqueta es solo el título; sin título, «OT n»; títulos repetidos → «título (OT n)»; escapa `<`, `>`, `&` y comillas; `TypeError` si no recibe una lista. El diálogo y los reintentos no se automatizan (comprobación manual) |
| `tests/js/cierre_validacion.test.js` (Node) | Validación pura del campo *Pliegos incorrectos* y `escaparHtml`. Se ejecuta con `node --test "tests/js/*.test.js"` (no lo recoge pytest) |
| `test_docs_referencias.py` | CLAUDE.md y `docs/ai`: rutas, líneas, funciones, enlaces e IDs R/P/M válidos |

### Marcadores (`pytest.ini`)

- `caracterizacion`: fija el comportamiento **actual, incluidos los defectos documentados**.
  - **No cambies su expectativa** para "arreglar" una prueba.
  - Solo cambia cuando una decisión aprobada (P-xx/M-xx) modifica el comportamiento, y en el mismo cambio que lo implementa.
- `bd_desarrollo`: reservado para pruebas contra la BD de desarrollo (`13-entorno-desarrollo-bd.md`). Hoy no hay ninguna.

## 6. Estrategia por tipo de cambio

Elige por riesgo. No dupliques lo que ya está cubierto.

| Cambio | Pruebas mínimas |
|---|---|
| Endpoint nuevo | Contrato: éxito, validación (422), errores de negocio (400/404/409) con la forma de `detail` que espera la UI |
| Servicio nuevo con SQL | Doble de BD: SQL emitido (parámetros, no concatenación), respuesta ante `[]`, `None` y excepción |
| Escritura nueva | Orden de efectos (`bd.secuencia()`), comportamiento con los flags desactivados, comportamiento ante un fallo intermedio |
| Cambio en apertura o cierre | Las pruebas existentes deben seguir en verde. Si cambia el comportamiento, actualiza el caso de caracterización con la referencia de la decisión |
| Solo frontend | Sin automatización por defecto: lista de comprobación manual en el resumen. Si se añade **lógica pura** (validaciones de formulario, formateo), ponla en un módulo JS sin efectos al cargar y pruébala con `node --test` (Node 24 disponible, sin dependencias npm) |
| MQTT o sensores | **Fuera de alcance** por ahora (`06-mqtt-sensores.md` §0). Solo dobles de `publicar`; nada de brokers ni simuladores |

## 7. Límites conocidos

- El doble de BD no ejecuta SQL: verifica **qué** se envía, no que sea válido en MySQL. La validez real requiere la BD de desarrollo (M-15). El patrón `sqlite3` (§4.1) prueba la semántica de consultas portables, pero no la collation ni el rendimiento de MySQL (la ΣMT de v20.26 se validó en MySQL en la fase 4c-1; la `F` de v20.27, aún no).
- `app.js` es un script con efectos al cargar (fetch y WebSocket); probarlo entero exigiría jsdom y dobles de red. No se justifica hoy. La pantalla completa se valida con Playwright contra el backend local, que escribe en producción y exige autorización: [17-validacion-local-e2e.md](17-validacion-local-e2e.md).
- El verificador de documentación comprueba rangos, no semántica. La revisión humana sigue siendo necesaria (`12-procedimiento-desarrollo.md` §5).
