# Auditoría del ciclo de vida de los marcajes (2026-12-14)

Radiografía técnica y funcional del marcaje en SmartFactory Web, desde la identificación del operario hasta la consolidación en `resumenmarcajes`, con los hallazgos y las propuestas. Responde al requerimiento de Pablo del 2026-12-14 (copia de trabajo en `.trabajo-ia/auditoria-marcajes/REQUERIMIENTO.md`, fuera de Git).

- **Base**: commit `863e894` (v20.27.0). Todas las referencias `archivo:línea` son de ese commit.
- **Evidencia SQL**: consultas de solo lectura que ejecutó Pablo el 2026-12-14, citadas como `Q-nn` (`.trabajo-ia/auditoria-marcajes/consultas_auditoria.sql` y `consultas_complementarias.sql`; resultados fuera de Git). Q-32…Q-36 están **pendientes** de ejecutar.
- **Ubicación**: `docs/ai/auditoria/` en vez de `docs/auditoria-marcajes/` (C-1, confirmada por Pablo el 2026-12-14).
- **Estado**: fases A (documentos 01-05) y B (06-07) terminadas; la fase C (revisión independiente de los hallazgos de `06` §5) queda pendiente. La carpeta se cierra con el commit de la fase B.

## Índice

| Doc | Contenido | Req. |
|---|---|---|
| [01-arquitectura-actual.md](01-arquitectura-actual.md) | Componentes, puntos de entrada, comunicación, BD y modo SQL, procesos automáticos y escritores externos, flags, dependencias, discrepancias con `docs/ai` | §2 |
| [02-flujo-completo-marcaje.md](02-flujo-completo-marcaje.md) | Fichas F-01…F-17 (inicio, durante, cierre FINAL/MD/MT, flujos posteriores), orden de efectos y matrices de fallo | §3.1-§3.3 |
| [03-mapeo-base-datos.md](03-mapeo-base-datos.md) | Inventario con DDL real, campos, relaciones lógicas, índices y planes, redundancias, huérfanos medidos, SQL de escritura, volúmenes | §4 |
| [04-consolidacion-informacion.md](04-consolidacion-informacion.md) | `cantidadreal`, fila `F`, duración, producción frente a improductividad, correcciones posteriores, consumidores | §3.4 |
| [05-diagramas.md](05-diagramas.md) | 5 diagramas Mermaid: arquitectura, secuencia, persistencia, ER, consolidación | §5 |
| [06-hallazgos-auditoria.md](06-hallazgos-auditoria.md) | 14 hallazgos AM-xx (1 alto, 5 medios, 8 bajos), 7 descartados, cobertura de las seis categorías, lista para la fase C | §6 |
| [07-propuestas-mejora.md](07-propuestas-mejora.md) | Propuestas PR-01…PR-09 (no aprobadas) y orden recomendado | §7 |

## Cómo navegar

1. Visión general: `01` §1-§3 y el diagrama 1 de `05`.
2. Un marcaje de principio a fin: diagrama 2 de `05`, luego las fichas de `02` en orden (F-01 → F-06 → F-08 → F-10 → F-11).
3. Dónde queda cada dato: `03` §1-§2 y §4.1.
4. Cómo se calculan las cantidades y los totales: `04` §4 (y `docs/ai/15-adr-cantidadreal.md`).
5. Qué pasa si algo falla: `02` §18 y la matriz de R-01 en `docs/ai/09-riesgos.md`.
6. Qué está mal y qué hacer: `06` §1 y `07` §6.

## Respuestas al criterio de finalización (req. §10)

1. **Inicio**: el operario se identifica (huella o código, Optimus `staf`) y elige OP, recurso y actividad; el servidor resuelve la OT, valida, hace `INSERT` en `marcajeactivo` y **después** publica el inicio al ESP (`02` F-01…F-07).
2. **Componentes**: navegador, backend FastAPI (un proceso con memoria y WebSockets), servicio local de huella, broker MQTT y ESP, MySQL `smartfactory` y Optimus; fuera de la web, una app PyQt que sigue escribiendo (`01`).
3. **Información y almacenamiento**: `marcajeactivo` (abierto), `datossensados` y `mensajes_mqtt` (lecturas), `resumenmarcajes` (cierres y `F`), logs; relaciones solo lógicas, sin FK (`03`).
4. **Durante**: solo se guardan lecturas del ESP; nada se calcula hasta el cierre (`02` F-08).
5. **Cierre**: publica el paro (FINAL/MD), inserta la fila del operario y, en FINAL, la `F`; borra lecturas y marcaje; sin transacción (`02` F-10, F-11).
6. **Cálculo**: `cantidadreal` = último contador − MT del ciclo; `F` = suma de las filas de operario de la clave; duración = ventana de lecturas del sensor (`04` §4).
7. **Después**: nada actualiza por código; hay correcciones manuales; sin triggers ni eventos; los consumidores de la `F` no están identificados (P-05) (`04` §5-§6).
8. **Riesgos principales**: escritor PyQt activo (AM-16), cierre no atómico (R-01, AM-18), residuo de lecturas (AM-09), crecimiento de `mensajes_mqtt` (AM-17), sin autenticación (R-05) (`06`).
9. **Mejoras**: medir con Q-32…Q-36, retirar PyQt, desplegar v20.27, diagnosticar los FINAL sin `F` y purgar con control (`07` §6).

## Convenciones

- **[C]** comprobado en el código de `863e894` o en un resultado SQL citado · **[I]** inferido · **[?]** no verificable: se indica la evidencia que falta y, si la da la BD, la consulta `Q-n`.
- Los riesgos y decisiones registrados se citan por su ID de `docs/ai/09-riesgos.md` (R-xx) y `docs/ai/10-decisiones-pendientes.md` (P-xx, D-xx, M-xx). Los hallazgos nuevos de nivel medio o superior que no tenían R-xx se registraron allí como R-41…R-43 (C-8).
- 01-05 describen el comportamiento actual; los hallazgos van en 06 y las recomendaciones, no aprobadas, en 07.
- Sin credenciales, hosts, IP, cuentas de BD ni datos de operarios.
