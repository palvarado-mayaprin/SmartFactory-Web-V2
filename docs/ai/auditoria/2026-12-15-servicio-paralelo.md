# Addendum 2026-12-15 — Servicio paralelo «SmartFactoryMQTT»

Addendum de la auditoría `2026-12-14-marcajes/` (cerrada en `04f17e6`; sus documentos no se editan). Identifica el escritor externo de AM-16 y actualiza el estado de AM-16, AM-09, AM-17, PR-01 y PR-03 (§10).

**Fuentes.** Copia del servicio que corre en producción (`C:\smf`), aportada por Pablo en `procesoParaleloSMF/smf/`, fuera de Git. Se cita como `smf/…:línea`. El código de la web es el de `863e894`, y la evidencia SQL son Q-02…Q-44 (`.trabajo-ia/auditoria-marcajes/`). No se citan valores de `smf/db/conexion.py` ni de los logs (solo el tamaño). Tampoco cuentas, equipos ni direcciones. **[C]** comprobado · **[I]** inferido · **[?]** no verificable.

## 1. Qué es, cómo arranca y cómo se vigila

| Pieza | Qué hace | Evidencia |
|---|---|---|
| Servicio de Windows `SmartFactoryMQTT` | Ejecuta `main.py` con Python 3.10 desde `C:\smf` | `smf/run_service.bat:2-3`; nombre en `smf/smartFactoryWatchdog.py:18` [C] |
| `main.py` | Crea el cliente MQTT. Si el cliente marca `error_fatal` o lleva más de 300 s sin recibir nada, lo vuelve a crear (revisa cada 30 s) | `smf/main.py:9-10`, `13-16`, `38-60` [C] |
| `smartFactoryWatchdog.py` | Lo lanza `run_servicio_redundancia.bat`. Cada 60 s mide los minutos entre los **dos últimos** `mensajes_mqtt` por `fechatiempo` y, si pasan de 1, reinicia el servicio con `sc stop`/`sc start` | `smf/run_servicio_redundancia.bat:2-3`; `smf/smartFactoryWatchdog.py:12-15`, `32-50`, `71-81`, `105-111` [C] |
| Código | `servicios/mqtt_conexion.py`, con fecha de archivo 2026-05-12 (la copia `mqtt_conexionV1.py` no la importa nadie: `smf/main.py:3`) | [C] |
| Conexión al broker | Usuario, contraseña y dirección escritos en el código (`smf/servicios/mqtt_conexion.py:39`, `43`); no se copian. Mismo problema que R-14 | [C] |

`datossensados` se creó el 2026-05-12 (Q-07), el mismo día que la fecha de `mqtt_conexion.py`, y el residuo `numOp = 100` empieza en 2026-05 (Q-41) [C]. Que la versión que corre hoy sea esta copia lo afirma Pablo [C, por la copia]. Cómo se redirige la salida a `logs/` lo hace el gestor del servicio, que no está en la copia [?].

## 2. Topics

| Dirección | Topic | Cuándo | Evidencia |
|---|---|---|---|
| Escucha | `conexion`, `MAC`; y por cada MAC de `macdirectorio`, `-CONFIG`, `-OP`, `-DATOS`, `-BANDERAS` y `-ALERT` | Al arrancar y al reconectar | `smf/servicios/mqtt_conexion.py:45-50`, `61-82`, `96-106` [C] |
| Escucha | `-CONFIG`, `-OP` y `-DATOS` de una MAC **no** registrada que se anuncia en `MAC` | Al anunciarse | `:204-222` [C] |
| Procesa | Solo `MAC` y `-DATOS`; el resto se imprime en el log y no hace nada más | `:164-188` [C] |
| Publica | `conexion` = `1` cada ~5 s (latido) | `:139-153` [C] |
| Publica | `{mac}-CONFIG` = `[recurso,descripción,lbe]` cuando se anuncia una MAC registrada | `:194-232` [C] |
| Publica | `{mac}-BANDERAS` = `[1,0,0]` si la OP pasó el 50 % de su duración programada, o `[0,1,0]` si pasó el 60 %. Lee la programación en EntregasDiarias. Se evalúa en cada `-DATOS` con OP real | `:301-302`, `550-606` [C] |

La web se suscribe a los mismos topics (`services/mqtt_service.py:87-100`), pero solo publica los de inicio y paro del marcaje (`publicar`, `:257-279`). **No** publica `conexion`, `-CONFIG` ni `-BANDERAS` [C: en `services/` el único `CONFIG` es esa suscripción].

## 3. Tablas que lee y escribe

| Tabla | Operación | Campos | Evidencia |
|---|---|---|---|
| `mensajes_mqtt` | `INSERT IGNORE` por cada `-DATOS` | `idmensaje` = `"{mac} {fecha} {tiempo}"`, `numOp` (`N/A` → `100`), `cantpliegos`, `actividad`, `actividadreal`, `velocidadreal`, `fecha`, `tiempo`, `fechatiempo`, `mac`, `unidadesSensadasPeriodo`, `unidadesCalculadasConglomerado` | `:242-243`, `264-265`, `325-357` [C] |
| `mensajes_mqtt` | SELECT | Último `cantpliegos` de la MAC, para el conglomerado | `:275-296` [C] |
| `datossensados` | `INSERT IGNORE` por cada `-DATOS`, **también con `numOp = 100`** | Los de arriba sin el conglomerado, **con `idmensaje`** | `:362-392` [C] |
| `datossensados` | SELECT | Última fila de la MAC (detección) y las 60 últimas de la OP. Estas 60 no se usan: la comparación con el LBE está comentada | `:304-317`, `400-407` [C] |
| `detecciontiempoimproductivo` | INSERT cuando el `-DATOS` repite `numOp`, `cantpliegos` y `fecha` de la última fila de la MAC | `recurso`, `username` (de `marcajeactivo` por OP; vacío con `numOp = 100`), `escenario` (0 con `numOp = 100`, 1 con OP real), `fecha`, `tiempo` (segundos desde la lectura anterior) | `:394-460` [C] |
| `marcajeactivo`, `macdirectorio`, `recursoinfo` | Solo SELECT | `username`; `recurso`; `descrip`, `lbe` | `:48-50`, `195-202`, `421-426`, `440-445` [C] |
| Optimus `act`; EntregasDiarias `relacionalProgramacion` | Solo SELECT | `act_cc`; `prgInicio`, `prgFinal` | `:560-575` [C] |
| `resumenmarcajes` | **Ninguna** | — | No aparece en `smf/servicios/mqtt_conexion.py` [C]. No abre ni cierra marcajes |

No escribe `historico_mensajes_mqtt`: ningún archivo de la copia la nombra, salvo el dashboard (§9), que solo la lee [C]. Su escritor sigue siendo el proceso Python diario de Q-37 [?: código].

## 4. Comparación con la web v20.27, efecto por efecto

| Efecto | Web (`863e894`) | Servicio | Resultado |
|---|---|---|---|
| `mensajes_mqtt` | `INSERT IGNORE`, misma PK (`services/mqtt_persistencia_simulada_service.py:300`, `324`) | `INSERT IGNORE`, misma PK (`:325-357`) | Una fila por mensaje: gana el primero y el segundo se descarta en silencio [C]. El descarte consume `AUTO_INCREMENT` [I fuerte, comportamiento de InnoDB], lo que explica ids > filas (Q-40: 62,7 %). El conglomerado que queda es el del escritor que llegó primero [I] |
| `datossensados`, OP real | `INSERT IGNORE` (`:333`) | `INSERT IGNORE` (`:362-392`) | Sin `UNIQUE` en `idmensaje` (Q-02), **se duplica** [C]. Q-43: 18 712 filas para 15 974 mensajes en los marcajes abiertos (**1,17 filas por mensaje**); Q-44: igual el 2026-12-15 |
| `datossensados`, `numOp = 100` | La omite (`N/A` → `100` en `:89-90`, omisión en `:310-313`) | La inserta (`:242-243`, `362-392`) | **Único escritor de las `numOp = 100`** [C código]; encaja con Q-41 (todos los meses desde 2026-05) y con Q-32 (0 filas sin `idmensaje`) |
| `detecciontiempoimproductivo` | No | Sí | Única fuente conocida (Q-38) [C] |
| `-CONFIG`, `-BANDERAS`, `conexion` | No publica | Publica | Funciones que solo da el servicio (§9) [C] |
| Marcajes y cierres | Sí | No | Sin carrera de cierres ni aperturas por este servicio [C] |

**Por qué la duplicación es parcial** (1,17 y no 2): [?]. Lecturas posibles, ninguna medida:
- la escritura MQTT de la web en producción (`ENABLE_REAL_MQTT_DB_WRITES`, `config.py:51`; su valor allí no se conoce);
- reinicios del servicio por el watchdog;
- caídas de uno de los dos clientes.

## 5. Efecto sobre el cierre

- **`cantidadreal`** (último `cantpliegos` de la clave + MAC por `fechatiempo`, `services/cierres_service.py:204-215`) y la **duración** (`MIN`/`MAX(fechatiempo)`, `:218-220`): las copias del servicio tienen los mismos valores que las de la web, así que no cambian [C].
- **DELETE del cierre** (`services/cierres_service.py:692-695` → `975`): borra las copias de los dos escritores que ya están insertadas [C]. Antes de su INSERT, el servicio hace varias consultas a `smartfactory`, Optimus y EntregasDiarias (`:245`, `275-282`, `301-311`, `400-407`, `560-575`). Si una copia llega **después** del DELETE, queda como residuo de esa clave + MAC y entra en el cierre **siguiente** de la clave (`06` AM-09 b). Es el mismo mecanismo que N-5, pero entre procesos [I]. Frecuencia: [?].

## 6. Residuo `numOp = 100` y duplicados (R-08, P-02)

- **`numOp = 100`**: el 87,9 % del residuo (Q-32, 9,77 M filas) lo escribe el servicio [C código]. Como el cierre filtra por la OP del marcaje, ningún DELETE lo borra [C], y sigue creciendo: 0,4 M del 1 al 14 de diciembre (Q-41). Resuelve el escritor no identificado de la fase B3.
- **R-08**: las filas duplicadas de `datossensados` vienen de los dos escritores con `INSERT IGNORE` sin `UNIQUE` [I fuerte: código + Q-43]. No cambian la cantidad (§5).
- **P-02**: el segundo escritor es el servicio [C]. Si hay más de una instancia de la web sigue siendo [?].

## 7. Watchdog

- **No detecta un escritor parado.** Compara los dos mensajes **más recientes** entre sí (`smf/smartFactoryWatchdog.py:32-50`), no el último con la hora actual. Si dejan de llegar mensajes, la diferencia sigue siendo la de antes y no reinicia; solo reinicia cuando llega un mensaje nuevo tras un hueco de más de 1 minuto (`:105-111`) [C].
- **No distingue a los escritores.** Web y servicio escriben la misma tabla con la misma PK (§4): si el servicio cae y la web sigue, `mensajes_mqtt` sigue al día y no hay reinicio; si cae la web, tampoco [C].
- Al volver la actividad tras una parada (noche, fin de semana, máquinas sin `-DATOS`), reinicia el servicio aunque no estuviera fallando [I]. Cuántos reinicios hay: [?] (`logs_watchdog/`, no leído).
- `fechatiempo` es el reloj del ESP: un reloj desfasado cambia la diferencia [I].

## 8. Log sin rotación

`on_message` imprime cada mensaje (`smf/servicios/mqtt_conexion.py:170-171`) y `on_log` cada línea de paho (`:136-137`). `logs/output.log` pesa unos 4,3 GB (2026-12-15) [C, tamaño]. No hay rotación en el código [C]; en el gestor del servicio, [?]. Mismo problema que R-24 en la web.

## 9. Consumidor `dashboard/server.js` (P-05)

- Node + mysql2. Sobre `smartfactory` solo hace SELECT a `resumenmarcajes`, `mensajes_mqtt`, `historico_mensajes_mqtt`, `macdirectorio` y `usersfingerprints`; sobre Optimus, solo SELECT a `job200` (`smf/dashboard/server.js:40-50`, `119-1578`) [C].
- Sus escrituras son a archivos JSON locales (`:887`, `928`, `1124`), no a la BD [C].
- **Lee las filas de operario de `resumenmarcajes` y excluye las `F`** (`username NOT IN ('SMARTFACTORY', …)`, `:165`, `281`, `385`, `562`, `601`, `721`, `850`, `1253`) y suma `cantidadreal` (`:220`) [C]. No toma «la última `F`», como suponían D-9 y D-15 para los consumidores, así que el cambio de la `F` de v20.27 no le afecta [I].
- Su «total oficial del día» sale de `historico_mensajes_mqtt.totalUnidades` (`:1520-1545`) [C].
- Las credenciales de las dos bases están escritas en el código como valores por defecto (`:18-22`, `51-55`); no se copian.

## 10. Funciones que solo da el servicio (antes de retirarlo)

| Función | Evidencia | Si se retira sin sustituto |
|---|---|---|
| Latido `conexion` = `1` cada ~5 s | `:139-153` | Si los ESP lo esperan, podrían marcar «sin conexión» [?] (P-38) |
| `-CONFIG` al anunciarse una MAC | `:194-232` | El ESP no recibe recurso, descripción ni LBE [?] (P-38) |
| `-BANDERAS` de atraso (EntregasDiarias) | `:550-606` | Desaparecen los avisos de atraso en máquina [?] (P-36) |
| `detecciontiempoimproductivo` | `:394-460` | Sin datos para quien la use [?] (P-37) |
| Alertas de LBE por correo | `:316-317`, `544-545` | **Desactivadas**: no se pierde nada [C] |

## 11. Estado actualizado (sin editar `06` ni `07`)

| ID | Antes (`04f17e6`) | Ahora | Por qué |
|---|---|---|---|
| AM-16 | Escritor externo activo de `detecciontiempoimproductivo` · riesgo potencial · medio; PyQt [I] | **Servicio `SmartFactoryMQTT` que escribe `mensajes_mqtt`, `datossensados` y `detecciontiempoimproductivo` y publica a los ESP · comprobado · medio** | §1-§4. No es PyQt: su `datossensados` lleva `idmensaje` y Q-32/Q-35 tenían razón para el PyQt conocido. Medio porque no altera `cantidadreal` ni los cierres (§5) |
| AM-09 | Escritor de `numOp = 100` no identificado | **Comprobado · medio**: el 87,9 % lo escribe el servicio | §6, Q-41 |
| AM-17 | Ids > filas, lectura [?] | **Comprobado (segundo escritor) · medio**: los ids descartados vienen del doble `INSERT IGNORE` [I fuerte] | §4, Q-40 |
| R-08 | Origen sin identificar | Dos escritores sin `UNIQUE` [I fuerte] | §6, Q-43 |
| PR-01 | Inventariar el escritor externo | **Inventariado.** Proposición, **requiere aprobación** (MQTT y sensores): primero decidir las funciones del §10 (P-36…P-38); luego quitar del servicio solo los INSERT en `datossensados` y `mensajes_mqtt`, que la web ya hace; al final, sustituirlo o retirarlo. Corregir el watchdog (§7) y rotar el log (§8) | §4, §7-§10 |
| PR-03 | Purga de `numOp = 100` independiente de PR-01 | **Depende de PR-01**: sin cortar el INSERT del servicio, el residuo vuelve a crecer (0,3-2,8 M/mes, Q-41) | §6 |

## 12. Preguntas nuevas para Pablo (registradas en `docs/ai/10`)

- **P-36**: ¿se usan en planta las BANDERAS de atraso que publica el servicio? ¿Quién mantiene la programación de EntregasDiarias?
- **P-37**: ¿quién usa `detecciontiempoimproductivo`, y para qué?
- **P-38**: ¿dependen los ESP del latido `conexion` y del `-CONFIG` al anunciarse?
- **P-39**: ¿debe el servicio dejar de escribir `datossensados` y `mensajes_mqtt`, ahora que la web los escribe?
- **P-40**: ¿está activa la escritura MQTT en la BD (`ENABLE_REAL_MQTT_DB_WRITES`) en la web de producción, y cuántas veces reinicia el watchdog el servicio? Lo necesita la explicación de la duplicación parcial (Q-43).
