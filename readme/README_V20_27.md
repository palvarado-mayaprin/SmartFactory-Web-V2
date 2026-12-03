# SmartFactory Web v20.27.0

## Fila `F` por OP + actividad + máquina, sin `F` anteriores; improductivos solo con FINAL

Esta versión parte de v20.26.0 y aplica la **iteración 2** del ADR `docs/ai/15-adr-cantidadreal.md` (D-5, D-6, D-11, D-14, D-15), aprobada por Pablo el 2026-12-03. Incluye además los menores de la revisión 4c-1 (N-1, N-2, N-3 y N-6).

### Motivo

Hasta v20.26 la fila `F` (resumen `SMARTFACTORY` de un FINAL) sumaba **todas** las filas de la OP + actividad, incluidas las `F` anteriores y las de otras máquinas. Cada FINAL repetido duplicaba el total (R-13). En los improductivos sumaba todo el histórico del motivo en la planta (CR-3).

### Regla nueva

- **Productivo** (D-5, D-6): `F` = Σ de las filas de operario (FINAL, MD, MT) de **OP + actividad + recurso**, sin filas `F`. La última `F` de la clave es el total acumulado, también si la actividad se reabre. Los consumidores toman la última `F` **por OP + actividad + máquina** (D-15).
- **Improductivo** (D-11): `F` = solo las filas de operario del **evento** actual en su máquina. Es decir, las posteriores a la última `F` o MD del motivo, o a la última fila de otra actividad en la máquina. Los reportes suman las `F` de improductivos (D-14).
- `MIN/MAX` de tiempos, `SUM(duracion)` y `pliegosIncorrectos` de la `F` usan el mismo filtro. `pliegosIncorrectos` añade `recurso`.
- **Improductivos solo con FINAL** (D-14):
  - En la pantalla, un marcaje improductivo solo ofrece FINAL y no muestra el botón *PAUSA POR ACTIVIDAD IMPRODUCTIVA*.
  - En el servidor, un MD o MT con OP `12345` responde 409 `TIPO_CIERRE_NO_PERMITIDO` («Los marcajes improductivos solo se pueden cerrar como trabajo finalizado.»), sin leer, publicar ni escribir nada.
  - Un improductivo que cruza el turno queda como dos eventos.

Ejemplo (misma máquina): MT 500 → MT 1 200 → MD 1 800 → MT 400 → FINAL 900. Las filas de operario son 500, 700, 600, 400 y 500, y la `F` = **2 700**.

### Qué cambia técnicamente

- `services/cierres_service.py`:
  - nuevo `_construir_query_agregado_final(num_op, actividad, recurso)`. Lo usan el texto simulado (`sql_completo`) y el agregado real, así que simulado y real ejecutan la misma consulta;
  - `_construir_query_suma_pliegos_incorrectos(num_op, actividad, recurso)` filtra `recurso`;
  - `simular_cierre_marcaje` rechaza MD/MT de improductivo antes de cualquier lectura (D-14).
- `static/js/app.js` (`mostrarPanelCierreMarcajeUsuario`) y `templates/index.html` (`id="botonPausaImproductiva"`): en un improductivo, solo se ofrece FINAL y se oculta la pausa.
- Versión visible `v20.27` (`templates/index.html`, N-6) y `main.py` 20.27.0.
- Sin cambios en la ΣMT (iteración 1), `datossensados`, MQTT, la apertura, el relevo, E1 ni la rama E2 del agregado. El orden de efectos no cambia.

### Cómo se validó

- `pytest` en `.venv-test`: de 163 a **168** pruebas, todas en verde.
  - Pruebas nuevas en `tests/test_cantidadreal_ciclo.py`, con la SQL real en `sqlite3`:
    - `F` = 2 700 en los 5 turnos;
    - reapertura sin la `F` anterior;
    - una `F` por máquina;
    - D-11 (eventos improductivos 10, 4 y 8);
    - D-14 (MD/MT rechazados sin SQL ni MQTT, y 409 en la API);
    - N-1 (con dos fronteras se usa la última);
    - N-2 (una `F` no es frontera).
  - Cambian de expectativa, según el ADR §8.1:
    - `test_agregado_final_no_excluye_filas_f` → `test_agregado_final_excluye_filas_f_y_filtra_recurso`;
    - `test_cantidadreal_y_agregado_no_cambian`;
    - `test_fila_f_suma_solo_filas_de_operario`;
    - `test_improductivo_guarda_null`, que ahora cierra con FINAL (D-14).
- La SQL de la `F` da lo mismo que `agregado_f` de `simular_regla.py` (autoprueba incluida) en los casos del ADR y en 167 536 historias aleatorias, sin diferencias.
- **No validado**:
  - la `F` en MySQL real (fase 4c-2);
  - la pantalla en un navegador (comprobación manual pendiente: un improductivo solo muestra FINAL y no muestra la pausa; uno productivo muestra los tres tipos y la pausa).

### Despliegue

- Backend y frontend **juntos**: `services/cierres_service.py`, `main.py`, `static/js/app.js` y `templates/index.html`. Hay que recargar las PCs de planta para que tomen el JS nuevo. Mientras tanto, un MD/MT de improductivo desde una página antigua recibe el 409 con el mensaje.
- Sin migraciones. Las `F` históricas no se reescriben (D-8): pueden tener doble conteo.
- Si hay varias instancias del backend (P-02), se actualizan todas a la vez.

### Riesgos abiertos

- Al reabrir una actividad, los negativos históricos de sus filas de operario entran en la `F` nueva (ADR §8.2).
- R-37 (doble `limpiar_sql`) y R-38 (filas manuales con `numOp`/`actividad` `NULL`): riesgos conocidos, sin cambios.
- Una `F` improductiva cuya `F` anterior no se insertó, sin otra actividad entre medias, sumaría también el evento anterior (ADR §8.5; improbable).

### Pendiente

- Revisión independiente (fase 4c-2) y validación de la `F` en MySQL.
