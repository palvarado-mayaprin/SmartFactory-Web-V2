# 04 — Consolidación de la información (auditoría de marcajes)

Base `863e894` · etiquetas [C]/[I]/[?] · req. §3.4. Reglas vigentes: `docs/ai/15-adr-cantidadreal.md` (D-4…D-15). Este documento describe lo que hace el código; no evalúa si es correcto.

## 1. Tablas principales y auxiliares [C]

| Papel | Tabla | Qué guarda | Vida |
|---|---|---|---|
| **Principal (resultado)** | `resumenmarcajes` | Una fila por cierre (operario) y una `F` por FINAL | Permanente; el código solo inserta |
| Estado operativo | `marcajeactivo` | Marcajes abiertos | Se borra al cerrar |
| Auxiliar temporal | `datossensados` | Lecturas del ciclo en curso | Se borra al cerrar la clave + MAC (también en MT) |
| Histórico / auditoría | `mensajes_mqtt` | Todos los mensajes DATOS (incluido `numOp = 100`) | Permanente; **no interviene** en `cantidadreal` |
| Maestras | `macdirectorio`, `superusuarios`; Optimus | Configuración y referencia | Externas al ciclo |
| Fuera de la BD | `logs/*.log` | Aperturas, negativos, persistencia MQTT | Ficheros locales sin rotación |

## 2. Qué se replica entre tablas [C]

| Origen | Destino | Datos | Cuándo |
|---|---|---|---|
| Optimus (`job200`, `wo`, `wo_task200`) | `marcajeactivo` | `descrip`, `cantidad`, `wo_number`, `tk_id`, `tituloOt` | Apertura |
| `macdirectorio` | `marcajeactivo` | `topic` (`mac` + `-OP`) | Apertura |
| ESP (payload) | `mensajes_mqtt` **y** `datossensados` | El mismo mensaje en ambas (salvo `numOp = 100`) | Cada DATOS |
| `datossensados` | `resumenmarcajes` (operario) | Último `cantpliegos` → base de `cantidadreal`; `MIN/MAX(fechatiempo)` → tiempos; diferencia → `duracion` | Cierre |
| `marcajeactivo` | `resumenmarcajes` (operario) | `wo_number`, `tk_id` (vía `_obtener_ot_fijada`) | Cierre |
| Objeto del navegador | `resumenmarcajes` (operario) | `numOp`, `recurso`, `actividad`, `username`, `cantidadcot` (`services/cierres_service.py:558-575`) | Cierre |
| `resumenmarcajes` (operario) | `resumenmarcajes` (`F`) | Sumas, mínimos y máximos | FINAL |

## 3. Procesos que generan registros consolidados [C]

Solo el **cierre** (`cierres_service::ejecutar_cierre_marcaje_real`): la fila de operario en todo cierre y la fila `F` en FINAL. No hay procesos por lotes, temporizadores ni triggers en el repositorio (`01-arquitectura-actual.md` §5). En MySQL tampoco: sin triggers, rutinas, vistas ni eventos (Q-10…Q-13, Q-11b) [C]. Fuera de la web, el código de la interfaz PyQt puede escribir filas de operario y `F` con su propia lógica (`03` §1.3, §2.2); Q-35 no encuentra resúmenes con su formato desde 2026-09-07 (0 de 3 410) ni lecturas abiertas sin `idmensaje` [C].

## 4. Cálculos

### 4.1 `cantidadreal` de la fila del operario (regla v20.26, D-4, D-6, D-7, D-10) [C]

```
cantreal   = último datossensados.cantpliegos WHERE numOp, actividad [, mac]
             ORDER BY fechatiempo DESC LIMIT 1            (0 si no hay filas)
ΣMT        = SUM(resumenmarcajes.cantidadreal)
             WHERE numOp, actividad, recurso, estado = 'MT'
               AND idrelacion > frontera                  (0 si NULL)
frontera   = MAX(idrelacion) de filas de operario (estado NULL o <> 'F') del MISMO recurso que sean
             · MD o FINAL de la misma clave, o
             · de OTRA numOp o actividad
cantidadreal = cantreal − ΣMT                              (sin mínimo; entero si es exacto)
```

Referencias: `services/cierres_service.py:198-247` (lectura), `382-410` (ΣMT), `605-614` (resta).

- Los MD y los FINAL **no** se restan; marcan el inicio de un ciclo. Las `F` no son frontera.
- El MT que se está cerrando aún no está insertado, así que no se resta a sí mismo.
- La lectura no filtra por fecha ni por `idmensaje`; "último" es el de mayor `fechatiempo` del **reloj del ESP**.
- Error de MySQL en cualquiera de las dos lecturas → 0 y el cierre continúa (E1; D-12 no implementado).
- Un resultado < 0 se guarda tal cual y se diagnostica en `logs/cantidadreal_negativos.log` (`services/cierres_service.py:632-670`).

**Modelo implícito** [I: depende de que el ESP no reinicie el contador con el inicio del relevo, P-01]. Turno A abre, el contador llega a 500, A cierra MT → fila MT = 500. B abre por relevo, el contador llega a 800, B cierra FINAL → fila = 800 − 500 = 300; `F` = 500 + 300 = 800.

### 4.2 Fila `F` (regla v20.27, D-5, D-6, D-11, D-14, D-15) [C]

```
SELECT SUM(cantidadreal), MIN(tiempoinicio), MAX(tiempofinal), SUM(duracion)
FROM resumenmarcajes
WHERE actividad, numOp, recurso AND (estado IS NULL OR estado <> 'F')
  [solo OP 12345] AND idrelacion > frontera del evento
     (MAX idrelacion del recurso: 'F' o MD de la clave, o fila de operario de otra clave)
pliegosIncorrectos = SUM(pliegosIncorrectos) de las filas de operario de la clave
```

Referencias: `services/cierres_service.py:49-86`, `931-972`.

- Se ejecuta **después** del INSERT del operario: lo incluye.
- **Productivo**: suma todas las filas de operario (FINAL, MD, MT) de la clave **de todos los ciclos**; reabrir la misma OP + actividad + máquina meses después sigue sumando (D-5). La última `F` de la clave es el total (D-9, D-15).
- **Improductivo**: solo el evento actual (D-11); con D-14 es la fila del FINAL.
- `cantidadcot`, `totalUsuario`, `wo_number`, `tk_id` son los del cierre actual, no agregados (`docs/ai/10-decisiones-pendientes.md` §3.4).
- Si el SELECT del agregado falla → la `F` toma los valores del operario (E2). El INSERT de la `F` no se comprueba.
- No se diagnostica una `F` negativa.

### 4.3 Duración y tiempo efectivo [C]

| Concepto | Cálculo | Referencia |
|---|---|---|
| `tiempoinicio` / `tiempofinal` (operario) | `MIN` / `MAX(fechatiempo)` de `datossensados` de la clave + MAC; sin filas → hora del servidor en ambos | `services/cierres_service.py:218-245` |
| `duracion` (operario) | `TIMESTAMPDIFF(MINUTE, MIN, MAX)`: minutos **completos** entre la primera y la última lectura | `services/cierres_service.py:220` |
| `duracion` (`F`) | `SUM(duracion)` de las filas sumadas (no `MAX − MIN`) | `services/cierres_service.py:81` |
| Hora de apertura | **No se persiste**; la memoria la reinicia en cada sincronización | `services/persistencia_marcajes_service.py:58` |
| "Tiempo efectivo" | **No existe** un cálculo distinto de `duracion` en el código | — |

Consecuencias del mecanismo [C]: sin lecturas DATOS la duración es 0 aunque el marcaje haya estado abierto horas; tras un MT se borran las lecturas, así que el siguiente marcaje mide desde la primera lectura posterior; las paradas sin lecturas dentro del ciclo cuentan como tiempo; las lecturas residuales de la misma clave + MAC adelantan el `MIN` del cierre **siguiente** de esa clave, que después las borra (`06` AM-09: solo el 12 % del residuo, sin `numOp = 100`, Q-32; magnitud [I], Q-34). Las `numOp = 100`, que llegan todos los meses de 2026-05 a 2026-12 (Q-41), no entran en ningún cierre.

### 4.4 Producción e improductividad [C]

| Aspecto | Productivo | Improductivo |
|---|---|---|
| Identificación | OP real de Optimus | OP `12345` + motivo (`COMIDA`, `MANTO`, `FALLA`, `CAMBIO`) como `actividad` |
| Máquina | La ocupa | **También la ocupa** y publica inicio al ESP (P-07) |
| Cierres | FINAL, MD, MT | Solo FINAL (D-14) |
| `cantidadreal` | Lo contado − ΣMT del ciclo | Lo que contó la máquina durante el evento, sin aviso (D-7) |
| `F` | Total acumulado de la clave | Solo el evento (D-11); los reportes las suman (D-14) |
| `pliegosIncorrectos` | Declarado | `NULL` |
| OT en el resumen | La fijada al abrir | `0`/`0` (`SIN_TAREA`) |
| `tipoActividad` | `NULL` hoy (prevista 1) | `NULL` hoy (prevista 2) |

Relación entre ambos en los datos [C]:
- **Pausa**: fila MD del productivo con `variable01 = 1` seguida de un marcaje improductivo en el mismo recurso y usuario (F-12 de `02-flujo-completo-marcaje.md`).
- **Retorno**: al cerrar el improductivo se busca el último resumen de `recurso + username`; si es esa MD, se ofrece reabrir (F-13). No hay FK ni identificador común.
- **Ciclos**: una fila de operario de otra clave en el mismo recurso (por ejemplo, el improductivo) corta el ciclo de la ΣMT del productivo (D-10).

## 5. Procesos que corrigen o actualizan información después del cierre

| Proceso | Qué cambia | Nivel |
|---|---|---|
| Código de la aplicación | **Nada**: no hay `UPDATE` ni `DELETE` sobre `resumenmarcajes` | C |
| Correcciones manuales de Pablo | Filas de `resumenmarcajes` (sobre todo negativos), sin registro de quién ni cuándo (P-11, D-8, D-13) | C (declarado) |
| Migración `migraciones/2026-12-09_tipo_actividad_historico.sql` | `UPDATE resumenmarcajes SET tipoActividad` en filas con `NULL` (idempotente), **aún no ejecutada** | C (script) / ? (ejecución) |
| Migración `migraciones/2026-12-09_catalogo_tipo_actividad.sql` | Crea `catalogo` e inserta 4 motivos; **pendiente** | C (script) |
| Cierres posteriores de la misma clave | No modifican filas antiguas, pero **las leen**: la ΣMT y la `F` dependen del histórico, incluidas las correcciones manuales (R-35) | C |
| Filas `F` antiguas | No se recalculan; la nueva `F` sustituye a la anterior como "total" (D-5, D-9) | C |
| App PyQt (interfaz de marcajes) | Inserta filas nuevas (operario sin `duracion` ni `totalUsuario`; `F` aparte); no actualiza filas existentes en el código revisado | C (código) / ? (uso actual): Q-35 no encuentra filas con su formato desde 2026-09-07 |
| Procesos externos (ERP, informes) | No modifican: `enviado`, `usuarioFinalizacion`, `produccionUnidad` siempre `NULL` (Q-25); sin triggers ni eventos (Q-10, Q-11b). Si leen, [?] (P-05) | C (no escriben esas columnas) / ? (lectura) |

## 6. Consumidores de la información

| Consumidor | Qué usa | Nivel |
|---|---|---|
| El propio cierre | Filas MT (ΣMT), filas de operario (`F`), `marcajeactivo` (OT) | C |
| Flujo de retorno | Último resumen por recurso + usuario (`variable01`, `wo_number`) | C |
| Diagnóstico | `datossensados` y MT en el log de negativos | C |
| Pantalla | Solo memoria (marcajes activos y contadores visuales) | C |
| Reportes e indicadores | **No hay ninguno en el repositorio** | C |
| Consumidores de la `F` | Toman la última `F` por OP + actividad + máquina (D-9, D-15); qué proceso es, [?] | ? (P-05) |
| Columna `enviado` | Nadie la escribe: 0 filas con valor (Q-25). Ningún proceso marca las filas como exportadas | C |
| Integridad del total | 66 filas FINAL sin `F` posterior (Q-19; 36 desde 2026-09): para esas claves, la última `F` no incluye el último cierre. Los 36 son improductivos con `F` anterior (Q-33): la `F` acumulada de v20.25 (`c177758:services/cierres_service.py:869-875`) supera el límite `int` y el INSERT falla sin comprobarse (`:914`; Q-06, Q-24, Q-39): la `F` de cada motivo se duplica hasta rozar el límite y después falta hasta el 2026-12-09/10 (Q-42), así que los 36 son una cota inferior. v20.27 lo elimina hacia delante (D-11); las `F` históricas quedan bajo D-8. El reinicio de diciembre y los 30 anteriores a la web: causa [?] | C (dato y causa de la etapa web, Q-42) / ? (reinicio de diciembre; los 30) |

## 7. ¿Se puede modificar la información histórica tras el cierre?

- **Desde el código: no** se modifican ni borran filas de `resumenmarcajes` [C]. Sí se borran, al cerrar, las lecturas crudas de `datossensados` (queda la copia en `mensajes_mqtt`) [C].
- **Sí, fuera del código**: correcciones manuales (P-11) y el UPDATE de `tipoActividad` previsto [C].
- **Indirectamente**: el "valor consolidado" de una clave (la última `F`) cambia cada vez que se reabre y se cierra con FINAL (D-5) [C]; una corrección manual de un MT cambia los cierres posteriores de su ciclo (D-13, R-35) [C].
- **Procesos externos**: ningún proceso de MySQL modifica datos (Q-10…Q-13, Q-11b) y nadie escribe las columnas de exportación (Q-25) [C]. La app PyQt solo inserta [C en su código]; quién lee `resumenmarcajes` sigue [?] (P-05).
