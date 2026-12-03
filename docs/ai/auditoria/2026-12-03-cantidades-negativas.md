# Cantidades negativas en `resumenmarcajes.cantidadreal`: informe de las fases 2 y 3

> **Instantánea (2026-12-03). No se edita.** La documentación vigente está en `docs/ai/05-cantidadreal.md` §9 (causa raíz y requisitos), `09-riesgos.md` (R-02, R-12, R-13, R-35, R-36) y `10-decisiones-pendientes.md` (P-02, P-11, P-21…P-26, §3.6).
>
> Base de código: `070056e` (v20.25.1). Diagnóstico y documentación: **no se modificó código**. Sin nombres de usuario, sin credenciales y sin copiar el log: solo cifras agregadas, identificadores de fila (`idrelacion`), OP y actividades.

Etiquetas: **[C]** confirmado con datos o código · **[I]** inferido · **[?]** no verificable.

## 1. Fuentes y método

| Fuente | Qué aporta | Limitación |
|---|---|---|
| Copia local de `logs/cantidadreal_negativos.log` (234 entradas, 2026-09-09 → 2026-12-02) | Cada cálculo negativo: lecturas de `datossensados` y MT restados (fotos) | No prueba que se guardara la fila (`05` §5). No registra correcciones manuales ni filas `F` |
| `resultados_sql/a.csv` | Si se guardó cada entrada y su valor actual | Cruce por OP, actividad, recurso, tiempos y estado |
| `b.csv` | Filas con `cantidadreal < 0` hoy, por mes de `tiempofinal`, tipo y estado | Agregado |
| `d.csv` | Secuencia completa de resúmenes de 11 OP+actividad | Solo esas claves |
| `e.csv` | MT con `tiempofinal < tiempoinicio` y los MT improductivos señalados | — |
| `f.csv` | Mensajes de la MAC de n=21 | Una sola ventana |
| Consultas `c`/`c2` sobre `mensajes_mqtt` | MAC y reinicios por mensaje | **Canceladas** por el volumen de la tabla: N14 y la MAC por mensaje quedan [?] |

El usuario ejecutó las consultas SQL (MySQL 8.4.3, solo lectura). El asistente no se conectó a ninguna BD ni a MQTT.

**Reproducción** (carpeta de trabajo `.trabajo-ia/cantidades-negativas/`, fuera de Git, con `.venv-test\Scripts\python.exe -I`):
- Fase 2: `analizar_log.py` → `analisis_fase2.csv`, `agregados_fase2.txt`.
- Fase 3: `analizar_fase3.py` → `agregados_fase3.txt`. Las secciones 1 a 5 de ese archivo corresponden a los §2 a §6 de este informe. La primera ejecución extrae las fotos de MT a `mt_fotos_fase3.json`.

## 2. Fase 2: el log

- 234 entradas parseadas de 234; `original − ΣMT = calculada` en 234/234. Σ **−9 505 182**.
- Por tipo: FINAL 175 (−5 160 067), MD 41 (−2 274 150), MT 18 (−2 070 965). Improductivos 185 (−3 880 594); productivos 49 (−5 624 588).
- Por mes: sep 23, oct 108, nov 97, dic 6. Por versión: < v20.24: 170; v20.24: 30; v20.25: 34. N19 desaparece desde v20.24; el resto del patrón no cambia.
- Escenario dominante (reglas en `RESULTADO_fase2.md`):

| Dominante | Casos | Σ |
|---|---|---|
| N2 · MT improductivo de otra fecha o recurso | 183 | −3 880 592 |
| N3 · MT de un ciclo anterior sobre un contador reiniciado | 31 | −3 654 503 |
| N3/N4 · contador ya inferior a ΣMT al empezar el tramo | 12 | −1 425 235 |
| N19 · doble o triple cierre | 5 | −19 597 |
| N13 · sin lecturas tras un MT | 2 | −357 119 |
| N5(E1) · fallo de MySQL en la lectura | 1 | −168 136 |

## 3. ¿Se guardaron? ¿Se corrigieron? (`a.csv`) [C]

| Dominante | Casos | No guardada | Aún negativa | Corregida a 0 | Corregida a > 0 | Corregida: mismo valor sin signo |
|---|---|---|---|---|---|---|
| N2 | 183 | 1 | 16 | 164 | 2 | 0 |
| N3 | 31 | 0 | 6 | 0 | 24 | 1 |
| N3/N4 | 12 | 0 | 1 | 0 | 8 | 3 |
| N19 | 5 | 5 | 0 | 0 | 0 | 0 |
| N13 | 2 | 2 | 0 | 0 | 0 | 0 |
| N5(E1) | 1 | 0 | 0 | 0 | 1 | 0 |
| **Total** | **234** | **8** | **23** | **164** | **35** | **4** |

- **226 guardadas**; las 8 no guardadas son los 5 dobles cierres N19, 2 N13 y 1 N2.
- **203 corregidas a mano.** La última es n=211 (2026-11-26 13:06) y las 23 posteriores (n=212-234, Σ **−1 408 065**) siguen negativas. Todo apunta a una revisión manual hecha hacia el 2026-11-26 [I].
- El usuario confirma que corrige la tabla a mano y que no hay otro escritor automático (P-02/P-11).
- La E1 (n=4) se corrigió a 229 932: es justo `última lectura − ΣMT` con la lectura buena del detalle.

## 4. N3 frente a N4 (`d.csv` + fotos de MT) [C]

Criterio: ¿hubo un MD o un FINAL de operario de la misma OP+actividad **después** de algún MT restado y **antes** del cierre negativo?

| Fase 2 | Resultado | Casos | Σ |
|---|---|---|---|
| N3/N4 | Todos los MT antes de un MD/FINAL → N3 | 9 | −1 222 781 |
| N3/N4 | Algún MT antes de un MD/FINAL → N3 (n=58, n=59; el MT del ciclo se corrigió a mano) | 2 | −201 913 |
| N3/N4 | n=172: único MT de 10 meses antes, sin parada registrada → ciclo abandonado [I] | 1 | −541 |
| N3 | MD/FINAL confirmado (13 de 31; los otros 18 no tienen secuencia en `d.csv`) | 13 | −1 929 530 |
| N13/N19 (n=109-111) | También restan MT anteriores a un MD/FINAL | 3 | −5 238 |

- **N4 (reinicio del firmware en el relevo): 0 casos confirmados** [I].
- Con solo los MT posteriores a la última parada, **27 de 28** entradas cubiertas dan ≥ 0 (la excepción es n=172).
- De las 20 entradas cubiertas y corregidas, **10** se aproximan a `original − ΣMT del ciclo` (diferencias de 102 a 3 202 pliegos). **3** son el mismo número sin el signo. **7** siguen otro criterio. Criterio: [?] (P-22).

## 5. Efecto de las correcciones manuales [C]

- **9 MT cambiaron de valor después de guardarse**, todos de negativo a ≥ 0: 7312, 7313, 7658, 7784, 7860, 8095, 9355, 9367 y 9393.
- De los 18 MT negativos del log, 15 están corregidos y 3 siguen negativos (9998, 10101, 10166). Estos últimos reducen ΣMT en los cierres siguientes.
- **8 negativos los provocó una corrección anterior**: con el valor original del MT habrían dado ≥ 0. Suman **Σ −1 423 870** (15,0 % de Σ):
  - n=58 (7312 corregido el mismo día): −125 519; sin la corrección, +160 350.
  - n=59 (7313): −76 394; sin la corrección, +165 870.
  - n=112 (7658, 7784, 7860): −597 427; sin la corrección, +11 714.
  - n=211, 221, 222, 231 y 234 (`12345·MANTO`): el MT 9355 se guardó como −124 915 y anulaba la fila 8103. Al corregirlo a 0 volvieron los −124 9xx.
- Las 3 filas MT improductivas que explican **el 100 % de los negativos improductivos** siguen en la tabla. Cada una entra en un número de entradas y una suma:

| MT | Motivo | Valor | Entradas | Σ |
|---|---|---|---|---|
| 4772 | COMIDA | 1 | 142 | −142 |
| 6466 | CAMBIO | 65 498 | 25 | −1 634 808 |
| 8103 | MANTO | 124 915 | 18 | −2 245 644 |

- Filas con `tiempofinal < tiempoinicio`, que el código no puede escribir (551-552): 8103, 2136 y 2866. Son manuales [I] (P-23).
- **Fila `F`**:
  - F 7329 y 8115 se calcularon con el negativo del operario dentro, y no se recalcularon cuando se corrigió (R-36). F 10115 incluye el −148 960 de n=227, que sigue negativo.
  - F 8115 y F 7029 incluyen `F` anteriores (R-13).

## 6. Negativos de hoy (`b.csv`) [C]

- **61 filas**, Σ **−5 333 700** = 23 entradas del log aún negativas (−1 408 065; coinciden por mes, estado y tipo) + **38 anteriores al log** (−3 925 635).
- Las 38 anteriores al log, por `tiempofinal`:
  - 2025-10: 3, entre ellas la única `F` negativa, −279 069. El MD y el FINAL de ese mes tienen el mismo valor [?].
  - 2026-01: 1.
  - 2026-05 a 2026-08: 34.
  - Por tipo: 15 FINAL, 17 MD, 5 MT y 1 `F`. **Todas productivas**.
- Mecanismo probable [I]: CR-1, más correcciones manuales (2136 y 2866 son de 2026-05/06). Sin diagnóstico no se puede probar.

## 7. Causa raíz (resumen; enunciado completo en `05` §9.1)

| CR | Tipo | Mecanismo | Casos | % casos | Σ | % Σ | Nivel |
|---|---|---|---|---|---|---|---|
| CR-1 | Código | ΣMT sin acotar al ciclo, en productivos (`cierres_service.py:351-358`, 544-549) | 43 | 18,4 % | −5 079 738 | 53,4 % | C / I |
| CR-2 | Código | ΣMT por clave compartida en improductivos (misma consulta, OP 12345 + motivo) | 183 | 78,2 % | −3 880 592 | 40,8 % | C |
| CR-3 | Código | Agregado `F` sin filtro, sin control y sin recálculo (870-876, 907-914) | 1 fila `F` negativa (antes del log); `F` falseadas | — | — | — | C |
| CR-4 | Datos / operación | Pliegos contados durante improductivos (4772, 6466, 8103): concausa de CR-2 | 185 | 79,1 % | −3 880 594 | 40,8 % | C / I |
| CR-5 | Datos / operación | Correcciones manuales que realimentan ΣMT: concausa | 8 | 3,4 % | −1 423 870 | 15,0 % | C |
| Menor | Código, mitigado en v20.24 (solo UI) | Doble o triple cierre (N19) | 5 | 2,1 % | −19 597 | 0,2 % | C |
| Menor | Operación | Sin lecturas al cerrar (N13) | 2 | 0,9 % | −357 119 | 3,8 % | C / ? |
| Menor | Código | Error de MySQL tomado como 0 (E1) | 1 | 0,4 % | −168 136 | 1,8 % | C |

CR-1 + CR-2 + menores = 234 casos y −9 505 182. CR-4 y CR-5 se solapan con CR-1 y CR-2.

## 8. Requisitos y preguntas

- Requisitos para el ADR de la fase 4 (sin elegir opción): **R-S1…R-S8** en `05` §9.6. Cubren:
  - el ámbito de los MT restados;
  - los improductivos;
  - las correcciones manuales;
  - no ocultar errores;
  - la fila `F` y el ERP;
  - la compatibilidad histórica;
  - la verificación con datos históricos;
  - no reintroducir los menores.
- Preguntas para el usuario: **P-21** (pliegos en improductivos), **P-22** (criterio de corrección), **P-23** (filas 8103, 2136 y 2866), **P-24** (definición de ciclo), **P-25** (qué hacer con las 61 filas negativas) y **P-26** (`F` exportadas). Siguen abiertas P-01, P-04, P-05 y P-16.
- Queda [?]:
  - N14 (sin MAC por mensaje);
  - el firmware;
  - por qué n=21 no tenía lecturas;
  - el criterio de las correcciones;
  - las 38 filas anteriores al log;
  - la `F` 7847, que no cuadra con ningún juego de valores.
