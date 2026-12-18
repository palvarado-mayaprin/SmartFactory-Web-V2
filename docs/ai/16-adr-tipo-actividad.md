# 16 — ADR: `resumenmarcajes.tipoActividad` y catálogo genérico (fase 1)

> **Estado: APROBADO (2026-12-15) por Pablo; iteración 1 en v20.28.0 (desplegada); iteración 2 en v20.29.0.**
> - Es la aprobación que exige `CLAUDE.md` para tocar el cierre: añade una lectura antes del MQTT y una columna en los 3 INSERT de `resumenmarcajes`.
> - Propuesto el 2026-12-09. Iteración 1 implementada el 2026-12-15 (`services/catalogo_service.py`, `tests/test_tipo_actividad.py`); revisada y desplegada el 2026-12-15/16 (migración, código y `UPDATE` histórico; R-39 cerrado). Iteración 2 implementada el 2026-12-16 (C-7…C-12 de Cowork; `api/catalogo_api.py`, `tests/test_motivos_improductivos.py`), revisada el 2026-12-16 (APTA CON MENORES; R3-1…R3-7 corregidos en `2c0df2a`) y publicada el 2026-12-18 (`86991c6`); despliegue pendiente.
> - D-1…D-9 son decisiones de Pablo (2026-12-07/09). C-1…C-6 son propuestas de Cowork que Pablo puede cambiar al revisar.
> - Las **D-x de este documento son locales**: D-1…D-9 de `16`. Las del ADR de `cantidadreal` se citan como «`15` D-11».
> - Migraciones **ejecutadas** el 2026-12-15/16 (Pablo, §6): `migraciones/2026-12-09_catalogo_tipo_actividad.sql` (antes del código) y `migraciones/2026-12-09_tipo_actividad_historico.sql` (después del código).
>
> Base: v20.27.0 + `0ccfe24`. Líneas = código de esa base. Análisis previo y resultados SQL de la fase 0: `.trabajo-ia/tipo-actividad/` (fuera de Git).

## 1. Contexto

- **Requisito**: guardar en `smartfactory.resumenmarcajes.tipoActividad` **1 = productiva** y **2 = improductiva**.
- **Columna** [C, fase 0]: `tipoActividad int DEFAULT NULL` ya existe (la creó Pablo). MySQL 8.4.3, tabla `utf8mb3`. Las 10 116 filas tienen `NULL` (consulta 0_8). Nadie la escribe.

### 1.1 Criterio actual: la OP centinela `12345` [C]

Un marcaje es improductivo si y solo si `numOp = 12345`. La actividad (el motivo) no interviene.

| Dónde | Qué hace |
|---|---|
| `services/cierres_service.py:30` `OP_IMPRODUCTIVO` | Frontera de la `F` improductiva (71, `15` D-11), solo FINAL (562, `15` D-14), `pliegosIncorrectos = NULL` (584) |
| `services/resolucion_ot_service.py:17` `OP_IMPRODUCTIVO` (**duplicada**) | `SIN_TAREA` sin consultar Optimus (217). La importa `services/persistencia_marcajes_service.py:8` |
| `static/js/app.js` — literal `"12345"` | 344 y 803 (`esImproductivo`), 572-574 y 1202-1204 (apertura: `num_op` y `cantidad`), 609, 1127 |
| Motivos `COMIDA`, `MANTO`, `FALLA`, `CAMBIO` | Fijos en `templates/index.html:169-172`, duplicados en `app.js:514-517` y `app.js:535-538`. **El servidor no los valida** |
| `services/persistencia_marcajes_service.py::iniciar_marcaje_improductivo_bd` | Resuelve con `OP_IMPRODUCTIVO` (411), pero **guarda el `num_op` que manda el navegador** (`models/schemas.py::PrepararMarcajeImproductivoRequest`) |
| Pausa improductiva | MD de la actividad **productiva** con `variable01 = 1` (`15` D-14) |

### 1.2 Datos (fase 0, 2026-12-07/09) [C]

- 9 163 filas con OP ≠ 12345 (3 334 `F`) y 859 con 12345 (84 `F`).
- Motivos con la OP 12345: solo COMIDA 424, FALLA 259, MANTO 95 y CAMBIO 81.
- Optimus no tiene ninguna actividad con esos códigos (0_7: 0 filas).
- 298 pausas (`variable01 = 1`); 19 con la OP 12345 al 2026-12-07. La consulta 0_9 (2026-12-09) devuelve **20**: la fila 10542 (MANTO, MD) es del 2026-12-09 09:45.
  - v20.27 rechaza en el servidor un MD sobre la OP 12345 (`15` D-14). La fila 10542 sugiere que **producción no ejecuta v20.27** [I] (P-32).
- Existe una OP real 12345 antigua que no está en los sistemas actuales: no afecta (Pablo).

## 2. Decisiones

### 2.1 Decisiones de Pablo (2026-12-07/09)

| D | Decisión |
|---|---|
| **D-1** | Tabla `catalogo` **genérica**, pensada para otros catálogos. Improductivo = valor presente en el catálogo de actividades improductivas |
| **D-2** | Todo lo que no es improductivo es productivo (1). Sin `NULL` en filas nuevas |
| **D-3** | Criterio **solo por actividad**, sin mirar la OP. Permite añadir actividades de Optimus en el futuro |
| **D-4** | La fila MD de la pausa improductiva es de la actividad productiva → 1. Las pausas con la OP 12345 llevan un motivo del catálogo → 2 (consecuencia de D-3; confirmado) |
| **D-5** | El valor lo escribe el servidor. No es una columna generada: una columna generada no puede consultar otra tabla |
| **D-6** | Endurecimiento: `/iniciar-improductivo` rechaza los motivos que no estén en el catálogo y fija la OP 12345 en el servidor. Una sola constante `OP_IMPRODUCTIVO` en Python |
| **D-7** | La pantalla carga los motivos del catálogo (endpoint de solo lectura) |
| **D-8** | El histórico se clasifica con un `UPDATE` que ejecuta Pablo **después** del despliegue |
| **D-9** | TI mantiene el catálogo por SQL; sin pantalla de administración |

### 2.2 Propuestas de Cowork (Pablo puede cambiarlas)

| C | Propuesta |
|---|---|
| **C-1 · Tabla** | `idcatalogo` PK AI, `tipoCatalogo VARCHAR(50)`, `codigo VARCHAR(50)` (mismo largo que `resumenmarcajes.actividad`), `descripcion VARCHAR(100)`, `orden INT NULL`, `activo TINYINT(1) DEFAULT 1`, `fechaAlta`, `fechaModificacion`, `UNIQUE(tipoCatalogo, codigo)`. Tipo `ACTIVIDAD_IMPRODUCTIVA` con los 4 motivos y los textos actuales de la pantalla. Baja lógica (`activo = 0`), nunca `DELETE` |
| **C-2 · Cálculo** | En `simular_cierre_marcaje`, **antes** del MQTT: `SELECT 1 FROM smartfactory.catalogo WHERE tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA' AND activo = 1 AND codigo = '<actividad>' LIMIT 1`. La comparación se hace en SQL, como en el `UPDATE` histórico, para usar la misma intercalación. Una fila → 2; ninguna → 1; `None` (error de BD) → cierre rechazado sin publicar ni escribir, `modo` `ERROR_BD_CATALOGO` (mismo patrón que `ERROR_BD_OT`, `cierres_service.py:620-629`). Catálogo vacío = todo productivo |
| **C-3 · Escritura** | La fila del operario (INSERT normal y de pausa) y la fila `F` llevan el mismo valor |
| **C-4 · Sin cambios** | `15` D-11, `15` D-14, `pliegosIncorrectos = NULL`, `SIN_TAREA` y la frontera de la `F` siguen dependiendo de la OP 12345. Consecuencia aceptada: una actividad de Optimus añadida al catálogo valdrá 2, pero se cerrará como un productivo (MD y MT permitidos) |
| **C-5 · Orden de despliegue** | Migración (tabla + datos) **antes** del código de la iteración 1: si falta la tabla, **todos** los cierres se rechazan. `UPDATE` histórico **después** del código |
| **C-6 · Acceso a BD** | `dtbSmartFactory` no admite parámetros: la consulta sigue el patrón actual (`limpiar_sql`). Deuda registrada en R-15; no se cambia aquí |

## 3. Regla resultante

```
tipoActividad = 2  si actividad ∈ catalogo(tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA', activo = 1)
              = 1  en otro caso (también con el catálogo vacío)
```

- Se calcula **una vez por cierre**, con la actividad del marcaje, y se escribe en la fila del operario y en la `F` (C-3).
- Ejemplos:
  - Productivo FINAL/MD/MT → 1. Pausa improductiva (MD de la actividad productiva) → 1 (D-4).
  - Improductivo FINAL y su `F` → 2. Pausa histórica sobre un improductivo (OP 12345 + motivo) → 2.
- El valor de una fila **no se recalcula** si después cambia el catálogo (alta o baja de un código).

## 4. Orden de efectos del cierre (cambio en `04` §0)

| Paso | Hoy (`cierres_service.py`) | Con la iteración 1 |
|---|---|---|
| 1. Cálculo y validaciones (`simular_cierre_marcaje`, 529) | D-14 (562) → `datossensados` y ΣMT (605-607) → OT fijada (620; si falla → `ERROR_BD_OT`) | **+ lectura del catálogo** junto a la OT fijada; si falla → 409 `ERROR_BD_CATALOGO`, **sin** MQTT ni escritura |
| 2. SELECT de existencia (`ejecutar_cierre_marcaje_real`, 849) | Igual | Igual |
| 3. Publicar paro (FINAL/MD, 888) | Igual | Igual |
| 4. INSERT del operario (908; texto en 678 y 686) | Igual | + `tipoActividad` |
| 5. Agregado e INSERT `F` (FINAL, 965; texto simulado 711) | Igual | + `tipoActividad` (desde `valores`, como `wo_number`) |
| 6. DELETE `datossensados` (975) → DELETE `marcajeactivo` (979) | Igual | Igual |

La apertura no cambia en la iteración 1. En la iteración 2, `/iniciar-improductivo` valida el motivo **antes** del INSERT en `marcajeactivo` (rechazo sin efectos).

## 5. Lo que **no** cambia

- La fórmula de `cantidadreal`, la fila `F` y sus fronteras (`15`), `totalUsuario`, `pliegosIncorrectos` y la OT/tarea.
- Los mensajes MQTT y su orden respecto a la BD. No se toca `mqtt_service` ni la persistencia de `datossensados`.
- Las reglas que usan la OP 12345 (C-4). La UI de la iteración 1.

## 6. Plan de iteraciones

| Iteración | Contenido | Versión |
|---|---|---|
| **1** | `services/catalogo_service.py` mínimo (consulta de C-2). `tipoActividad` en los 3 INSERT del cierre (`cierres_service.py:678`, `686`, `965`) y en el texto simulado (711). `ERROR_BD_CATALOGO`. Pruebas. Docs `02`, `04` §0 y §4-6, `11` | v20.28.0 |
| **2** | Endpoint de solo lectura de los motivos (activos, por `orden`). La pantalla los carga (`index.html`, `app.js`; texto escapado antes de `innerHTML`). `/iniciar-improductivo` rechaza los motivos fuera del catálogo y fija la OP 12345 en el servidor. Una sola `OP_IMPRODUCTIVO` en Python. Pruebas. Docs `03`, `04` §3 | v20.29.0 |

- Cada iteración: un commit y una **revisión independiente obligatoria** (escribe en datos de producción).
- **Despliegue** (C-5, D-8):
  1. Pablo ejecuta `2026-12-09_catalogo_tipo_actividad.sql` y comprueba el bloque DESPUÉS.
  2. Se despliega v20.28.0.
  3. Pablo ejecuta `2026-12-09_tipo_actividad_historico.sql`. El script es idempotente (`WHERE tipoActividad IS NULL`): también clasifica las filas cerradas entre la migración y el despliegue.
  4. v20.29.0 se despliega cuando esté revisada; no exige otra migración.
- **Despliegue de v20.28 hecho el 2026-12-15/16** (pasos 1-3; Pablo, 2026-12-16): resultados esperados y cierres de prueba correctos (productivo → 1, improductivo → 2).
- **Iteración 2 (v20.29.0), notas de implementación**: `/iniciar-improductivo-bd` resultó ser la apertura **productiva** (`iniciar_marcaje_real_bd`), no la del improductivo; por decisión de Pablo (2026-12-16) no se toca (R-44). Los literales `"12345"` de `app.js` siguen (D-6 es para Python).
- **Reversa**: volver al código anterior y después, si hace falta, `DROP TABLE` (comentado en la migración). Las filas ya clasificadas pueden quedarse: nadie más lee la columna.

## 7. Pruebas previstas

Con los dobles de `tests/conftest.py`, sin BD ni MQTT.

| Iteración | Caso | Esperado |
|---|---|---|
| 1 | Productivo FINAL / MD / MT | Operario y `F` (FINAL) con 1 |
| 1 | Improductivo FINAL | Operario y `F` con 2 |
| 1 | Pausa improductiva (MD, `variable01 = 1`) | 1 |
| 1 | Motivo inactivo (la consulta no devuelve filas) | 1 |
| 1 | Error de BD en la consulta del catálogo | 409 `ERROR_BD_CATALOGO`; sin MQTT, sin INSERT, sin DELETE |
| 1 | Texto de la consulta | Filtra `tipoCatalogo`, `activo = 1` y `codigo`; la actividad pasa por `limpiar_sql` |
| 2 | Endpoint de motivos | Solo activos, ordenados; error de BD → respuesta de error, no lista vacía |
| 2 | `/iniciar-improductivo` con motivo fuera del catálogo, inactivo o error de BD | 409 sin INSERT ni MQTT |
| 2 | `/iniciar-improductivo` con `num_op` distinto de 12345 | Se guarda 12345 |
| 2 | Una sola constante | `resolucion_ot_service` y `cierres_service` usan la misma `OP_IMPRODUCTIVO` |

Las pruebas `caracterizacion` existentes no cambian su expectativa: el cierre añade una columna, no cambia ninguna.

## 8. Riesgos

- **R-39** · Sin la tabla `catalogo` (migración no aplicada o aplicada en otra BD) se rechazan **todos** los cierres (`ERROR_BD_CATALOGO`). Mitigación: C-5 y el bloque DESPUÉS de la migración. Sin pérdida de datos: el marcaje sigue abierto.
- **R-40** · Escritores fuera del servidor (correcciones manuales, P-11) pueden insertar filas con `tipoActividad = NULL` (contradice D-2). Mitigación: volver a ejecutar el `UPDATE` histórico, que es idempotente.
- **Baja de un motivo con marcajes abiertos**: su cierre guardará 1 aunque sea un improductivo (P-33).
- **`ERROR_BD_CATALOGO` frente a `15` D-12**: Pablo prefiere no rechazar los cierres por errores de MySQL. C-2 sigue el patrón ya aceptado de `ERROR_BD_OT`; el proyecto de cierres pendientes (`10` §5.1) deberá cubrir los dos.
- **R-01 / R-04** sin cambios: el INSERT `F` sigue sin comprobarse y el cierre no es transaccional.
- **R-15** (C-6): una consulta concatenada más, con `limpiar_sql`.

## 9. Preguntas abiertas

- **P-32** · ¿Qué versión ejecuta producción? La fila 10542 (MD sobre la OP 12345, 2026-12-09) no es posible con v20.27. Si producción está en ≤ v20.26, desplegar v20.28 incluye también los cambios de v20.26 y v20.27 (`15`).
  - **Resuelta (2026-12-15, Pablo)**: v20.27 está desplegada en planta. v20.28 se despliega encima de v20.27 (`10` P-32).
- **P-33** · `activo = 0` hace dos cosas: deja de ofrecer el motivo en la pantalla (iteración 2) y deja de clasificarlo como improductivo al cerrar. ¿Se acepta que un marcaje abierto con un motivo dado de baja se guarde con 1? Alternativa: procedimiento de TI (no dar de baja un motivo con marcajes abiertos).
  - **Decidida (2026-12-10, Pablo)**: procedimiento de TI. Antes de una baja, TI comprueba que no haya marcajes abiertos con el motivo; la consulta está en el bloque MANTENIMIENTO de la migración del catálogo. Sin código.
