# Auditoría del ciclo de vida de los marcajes (2026-12-14)

Radiografía técnica y funcional del marcaje en SmartFactory Web, desde la identificación del operario hasta la consolidación en `resumenmarcajes`, con los hallazgos y las propuestas. Responde al requerimiento de Pablo del 2026-12-14 (copia de trabajo en `.trabajo-ia/auditoria-marcajes/REQUERIMIENTO.md`, fuera de Git).

- **Base**: commit `863e894` (v20.27.0). Todas las referencias `archivo:línea` son de ese commit, salvo las de v20.25, con prefijo `c177758:`, y las de `../src` y `../smartFactoryWeb`, del disco.
- **Evidencia SQL**: consultas de solo lectura que ejecutó Pablo el 2026-12-14, citadas como `Q-nn` (`.trabajo-ia/auditoria-marcajes/consultas_auditoria.sql` y `consultas_complementarias.sql`; resultados fuera de Git). Q-32…Q-42 ejecutadas.
- **Ubicación**: `docs/ai/auditoria/` en vez de `docs/auditoria-marcajes/` (C-1, confirmada por Pablo el 2026-12-14).
- **Estado final**: **APTA CON MENORES** (re-revisión C2), menores aplicados en B3; auditoría **cerrada**. Historia: fases A (01-05) y B (06-07); la revisión C dio NO APTA (N-1…N-8) y B2 aplicó sus correcciones; C2 dejó N-9 y la fecha de N-3, cerrados en B3 con Q-41 y Q-42.
- **Fuera de la auditoría (no bloquea)**: qué equipo y versión escriben `detecciontiempoimproductivo` (Q-38: activo en seis máquinas, más 37 filas sin recurso, del 11 al 14 de diciembre) y si publican `-CONFIG`; quién escribe hoy las lecturas `numOp = 100` (Q-41); por qué la `F` improductiva se reinicia el 2026-12-09 y qué versión ejecuta producción (P-32); los consumidores de `resumenmarcajes` (P-05). `historico_mensajes_mqtt` la escribe un proceso Python diario externo al repositorio (Q-37).

## Índice

| Doc | Contenido | Req. |
|---|---|---|
| [01-arquitectura-actual.md](01-arquitectura-actual.md) | Componentes, puntos de entrada, comunicación, BD y modo SQL, procesos automáticos y escritores externos, flags, dependencias, discrepancias con `docs/ai` | §2 |
| [02-flujo-completo-marcaje.md](02-flujo-completo-marcaje.md) | Fichas F-01…F-17 (inicio, durante, cierre FINAL/MD/MT, flujos posteriores), orden de efectos y matrices de fallo | §3.1-§3.3 |
| [03-mapeo-base-datos.md](03-mapeo-base-datos.md) | Inventario con DDL real, campos, relaciones lógicas, índices y planes, redundancias, huérfanos medidos, SQL de escritura, volúmenes | §4 |
| [04-consolidacion-informacion.md](04-consolidacion-informacion.md) | `cantidadreal`, fila `F`, duración, producción frente a improductividad, correcciones posteriores, consumidores | §3.4 |
| [05-diagramas.md](05-diagramas.md) | 5 diagramas Mermaid: arquitectura, secuencia, persistencia, ER, consolidación | §5 |
| [06-hallazgos-auditoria.md](06-hallazgos-auditoria.md) | 14 hallazgos AM-xx (ningún crítico ni alto, 6 medios, 8 bajos), 7 descartados, cobertura de las seis categorías, lista para la re-revisión | §6 |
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
2. **Componentes**: navegador, backend FastAPI (un proceso con memoria y WebSockets), servicio local de huella, broker MQTT y ESP, MySQL `smartfactory` y Optimus; fuera de la web, un escritor externo activo de `detecciontiempoimproductivo`, probablemente la app PyQt [I], sin rastro en las tablas del marcaje (`01`, AM-16).
3. **Información y almacenamiento**: `marcajeactivo` (abierto), `datossensados` y `mensajes_mqtt` (lecturas), `resumenmarcajes` (cierres y `F`), logs; relaciones solo lógicas, sin FK (`03`).
4. **Durante**: solo se guardan lecturas del ESP; nada se calcula hasta el cierre (`02` F-08).
5. **Cierre**: publica el paro (FINAL/MD), inserta la fila del operario y, en FINAL, la `F`; borra lecturas y marcaje; sin transacción (`02` F-10, F-11).
6. **Cálculo**: `cantidadreal` = último contador − MT del ciclo; `F` = suma de las filas de operario de la clave; duración = ventana de lecturas del sensor (`04` §4).
7. **Después**: nada actualiza por código; hay correcciones manuales; sin triggers ni eventos; los consumidores de la `F` no están identificados (P-05) (`04` §5-§6).
8. **Riesgos principales** (ninguno crítico ni alto): cierre no atómico con FINAL sin `F` por desbordamiento de la `F` improductiva de v20.25 (R-01, AM-18; [C] por Q-42, 36 como cota inferior), residuo de lecturas, 87,9 % `numOp = 100` sin efecto en los cierres pero que sigue llegando cada mes (AM-09, Q-41), crecimiento de `mensajes_mqtt` (AM-17), escritor externo no inventariado (AM-16), sin autenticación (R-05) (`06`).
9. **Mejoras**: confirmar la versión de producción (P-32), desplegar v20.27 (elimina el desbordamiento hacia delante), hacer visible el fallo del INSERT `F` (PR-02), purgar con control empezando por `numOp = 100` (PR-03) e inventariar el escritor externo (PR-01) (`07` §6).

## Convenciones

- **[C]** comprobado en el código de `863e894` o en un resultado SQL citado · **[I]** inferido · **[?]** no verificable: se indica la evidencia que falta y, si la da la BD, la consulta `Q-n`.
- Los riesgos y decisiones registrados se citan por su ID de `docs/ai/09-riesgos.md` (R-xx) y `docs/ai/10-decisiones-pendientes.md` (P-xx, D-xx, M-xx). Los hallazgos nuevos de nivel medio o superior que no tenían R-xx se registraron allí como R-41…R-43 (C-8).
- 01-05 describen el comportamiento actual; los hallazgos van en 06 y las recomendaciones, no aprobadas, en 07.
- Sin credenciales, hosts, IP, cuentas de BD ni datos de operarios.

Addendum 2026-12-15: servicio paralelo → [../2026-12-15-servicio-paralelo.md](../2026-12-15-servicio-paralelo.md)
