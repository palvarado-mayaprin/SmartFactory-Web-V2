# Auditoría del ciclo de vida de los marcajes (2026-12-14) — BORRADOR

Radiografía técnica y funcional del marcaje en SmartFactory Web, desde la identificación del operario hasta la consolidación en `resumenmarcajes`. Responde al requerimiento de Pablo del 2026-12-14 (copia de trabajo en `.trabajo-ia/auditoria-marcajes/REQUERIMIENTO.md`, fuera de Git).

- **Base**: commit `863e894` (v20.27.0 + documentación de la fase 1 de `tipoActividad`). Todas las referencias `archivo:línea` son de ese commit.
- **Estado**: fase A terminada (req. §2-§5, documentos 01-05). Fase B pendiente (req. §6-§7).
- **Ubicación**: `docs/ai/auditoria/` en vez de `docs/auditoria-marcajes/` (decisión C-1 de Cowork, pendiente de confirmar por Pablo).

## Índice

| Doc | Contenido | Req. | Estado |
|---|---|---|---|
| [01-arquitectura-actual.md](01-arquitectura-actual.md) | Componentes, puntos de entrada, comunicación, BD, procesos automáticos, flags, dependencias, discrepancias con `docs/ai` | §2 | Borrador fase A |
| [02-flujo-completo-marcaje.md](02-flujo-completo-marcaje.md) | Fichas F-01…F-17 (inicio, durante, cierre FINAL/MD/MT, flujos posteriores), orden de efectos y matrices de fallo | §3.1-§3.3 | Borrador fase A |
| [03-mapeo-base-datos.md](03-mapeo-base-datos.md) | Inventario de tablas, campos, relaciones lógicas, índices, redundancias, huérfanos, SQL de escritura | §4 | Borrador fase A |
| [04-consolidacion-informacion.md](04-consolidacion-informacion.md) | `cantidadreal`, fila `F`, duración, producción frente a improductividad, correcciones posteriores, consumidores | §3.4 | Borrador fase A |
| [05-diagramas.md](05-diagramas.md) | 5 diagramas Mermaid: arquitectura, secuencia, persistencia, ER, consolidación | §5 | Borrador fase A |
| `06-hallazgos-auditoria.md` | Debilidades verificadas | §6 | **Pendiente fase B** |
| `07-propuestas-mejora.md` | Propuestas priorizadas | §7 | **Pendiente fase B** |

## Cómo navegar

1. Visión general: `01` §1-§3 y el diagrama 1 de `05`.
2. Un marcaje de principio a fin: diagrama 2 de `05`, luego las fichas de `02` en orden (F-01 → F-06 → F-08 → F-10 → F-11).
3. Dónde queda cada dato: `03` §1-§2 y §4.1.
4. Cómo se calculan las cantidades y los totales: `04` §4 (y `docs/ai/15-adr-cantidadreal.md` para las decisiones D-4…D-15).
5. Qué pasa si algo falla: `02` §18 y la matriz de R-01 en `docs/ai/09-riesgos.md`.

## Convenciones

- **[C]** comprobado en el código de `863e894` (o en un resultado SQL citado) · **[I]** inferido · **[?]** no verificable con el repositorio: cada [?] dice qué evidencia falta y, si la da la BD, remite a una consulta `Q-n` de `.trabajo-ia/auditoria-marcajes/consultas_auditoria.sql` (las ejecuta Pablo; sus resultados no se versionan).
- Los riesgos y decisiones ya registrados se citan por su ID de `docs/ai/09-riesgos.md` (R-xx) y `docs/ai/10-decisiones-pendientes.md` (P-xx, D-xx); esta carpeta no los duplica.
- Las discrepancias con `docs/ai` se registran en `01` §9 y **no** se corrigen en `docs/ai` durante la auditoría.
- Las fases A (este borrador) describen el comportamiento actual; no contienen recomendaciones.
- Sin credenciales, hosts, IP, usuarios de BD ni datos de operarios.

## Qué falta (fase B)

- Resultados de `consultas_auditoria.sql` (DDL de 5 tablas, índices, FK, triggers, eventos, volúmenes, huérfanos, EXPLAIN).
- Verificación y evaluación de la lista provisional `AM-xx` (en la carpeta de trabajo) y de la vigencia de R-xx.
- Documentos 06 y 07, README final y entrada en el índice de `docs/ai/README.md`.
