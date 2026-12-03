# SmartFactory Web v20.26.0

## Resta de MT acotada al ciclo (OP + actividad + máquina) en `cantidadreal`

Esta versión parte de v20.25.1 y aplica la **iteración 1** del ADR `docs/ai/15-adr-cantidadreal.md`, aprobado por Pablo el 2026-12-03 (D-4, D-6, D-7, D-10). Solo cambia la consulta que suma los MT anteriores al cerrar un marcaje.

### Motivo

Hasta v20.25.1 cada cierre (FINAL, MD o MT) restaba **todos** los MT de la OP + actividad: de otras máquinas, de ciclos ya cerrados y de improductivos de cualquier fecha. Era la causa principal de las cantidades finales negativas (`docs/ai/05-cantidadreal.md` §9: CR-1, CR-2 y CR-4).

### Regla nueva

`cantidadreal = última cantpliegos − Σ cantidadreal de los MT del ciclo en curso`

- **Clave**: OP + actividad + **recurso** (máquina). En los improductivos, `12345` + motivo + recurso.
- **Ciclo en curso**: los MT de la clave insertados (por `idrelacion`) **después de la frontera**. La frontera es la última fila de operario que sea:
  - un **MD** o un **FINAL** de la misma clave: la máquina se detuvo y el contador volvió a empezar. La pausa improductiva es un MD y también cuenta;
  - o cualquier fila de **otra OP o actividad en la misma máquina**: una máquina no tiene dos actividades abiertas a la vez (D-10).
- Las filas `F` no son frontera ni se restan.
- **Sin truncar a 0**: un negativo se guarda y el diagnóstico de `logs/cantidadreal_negativos.log` sigue activo (R-S4).

Ejemplo (misma máquina): MT 500 → MT 1 200 → MD 1 800 → MT 400 → FINAL 900 guarda 500, 700, 600, **400** y 500. Antes, el cuarto turno daba −800.

### Qué cambia técnicamente

- `services/cierres_service.py`:
  - `_construir_query_suma_mt_anterior(num_op, actividad, recurso)` y `_obtener_suma_mt_anterior(num_op, actividad, recurso)` filtran por `recurso` y aplican la frontera con una subconsulta sobre la PK `idrelacion`.
  - El cierre pasa el `recurso` del marcaje (el mismo que ya se usa en el INSERT).
  - En el diagnóstico de negativos cambian `regla`, `query_suma` y `nota`. `detalle_completo` sigue listando todos los MT de la OP + actividad, como contexto.
- `main.py`: versión 20.26.0. `templates/index.html` sigue mostrando «v20.25» (sin cambios de frontend).

### Cómo se validó

- `pytest` en `.venv-test`: de 155 a 163 pruebas, todas en verde.
  - 8 pruebas nuevas en `tests/test_cantidadreal_ciclo.py` ejecutan la SQL real en `sqlite3` en memoria, encadenando cierres reales. Cubren:
    - el ejemplo de 5 turnos;
    - un improductivo con un MT antiguo en otra máquina (da 0, sin log);
    - la reapertura tras FINAL;
    - dos máquinas intercaladas;
    - la pausa improductiva como frontera;
    - un MT negativo del ciclo que se resta y un negativo que se guarda;
    - una corrección manual dentro del ciclo (D-13);
    - el caso D-10 n=172 (325, no −541).
  - La prueba de caracterización `test_cantidadreal_resta_mt_sin_filtrar_recurso_y_puede_ser_negativa` pasa a llamarse `test_cantidadreal_resta_mt_del_ciclo_por_recurso_y_puede_ser_negativa`, con la expectativa aprobada en el ADR §8.1.
- La SQL implementada da los mismos resultados que la simulación histórica (`simular_regla.py`, 233/234 entradas del log ≥ 0) en los casos de prueba del ADR.
- **No validado**: ejecución en MySQL real. Faltan la collation (MySQL no distingue mayúsculas ni espacios finales; SQLite sí) y el rendimiento de la subconsulta, que recorre las filas del recurso porque no consta un índice por `recurso`. Se revisará en la fase 4c con datos de producción, solo lectura.

### Qué no cambia

- La fila `F` (agregado del FINAL) y su `pliegosIncorrectos`: iteración 2, pendiente de P-31.
- La lectura de `datossensados`, MQTT (paro de FINAL/MD; MT no publica), la apertura, el relevo, `marcajeactivo`, la OT y la tarea, y el frontend.
- El orden de efectos del cierre (`docs/ai/04-flujos-marcajes.md` §0): sigue siendo un solo SELECT para la ΣMT.
- El error de MySQL tomado como 0 (E1, R-03): lo resolverá el proyecto de cierres pendientes (D-12, fase 5).
- Las filas históricas: no se reescribe nada (D-8). Solo cambia qué filas leen los cierres futuros.
- Base de datos: sin migraciones.

### Despliegue

- Solo backend: `services/cierres_service.py` y `main.py`. No hace falta recargar las PCs.
- Los marcajes abiertos al desplegar no necesitan transición: sus MT ya están guardados después de su frontera y se siguen restando.
- Si hay varias instancias del backend (P-02), se actualizan todas a la vez.

### Riesgos abiertos

- Un ciclo abandonado **sin** otra actividad posterior en la máquina sigue restando el MT antiguo. No hay casos en el log.
- La carrera de la apertura (R-06) podría dejar dos marcajes en la misma máquina; D-10 cortaría entonces un relevo y lo sobrevaloraría.
- Una corrección manual de un MT del ciclo en curso cambia el cierre siguiente sin rastro (aceptado, D-13).
- Una fila **insertada** a mano con fecha antigua cuenta como reciente (orden por `idrelacion`).

### Pendiente

- Revisión independiente (fase 4c-1).
- Iteración 2 (fila `F`), cuando se responda P-31.

### Nota posterior (2026-12-03, fase 4c-1 y v20.27.0)

- **Collation, corregido**: lo dicho en «Cómo se validó» sobre MySQL era una suposición. Dato validado en producción [C]: `actividad`, `estado` y `recurso` de `resumenmarcajes` usan `utf8mb3_general_ci` **PAD SPACE**: no distinguen mayúsculas ni espacios finales, y no hay variantes de escritura. `numOp` es `int`.
- La iteración 1 se revisó (fase 4c-1: APTA CON MENORES) y se validó en MySQL: los 6 casos y la consulta literal dan lo esperado. EXPLAIN: la subconsulta se ejecuta una vez y recorre ~9 762 filas (coste ~1 000).
- La fila `F` y la versión visible en pantalla se resolvieron en `README_V20_27.md`.
