# docs/ai — Base de conocimiento técnico de SmartFactory Web v2

Documentación para desarrolladores y para sesiones de Claude Code. Entrada principal: `CLAUDE.md` (raíz).

Índice revisado contra `ae65871` el 2026-12-18. La base de cada documento es la que declara en su cabecera, si la tiene.
Si el código cambió después, **las referencias `archivo:línea` pueden haberse desplazado**: confirma siempre con Grep antes de actuar.

## Etiquetas de certeza (obligatorias)

| Etiqueta | Significado |
|---|---|
| **[C]** | Confirmado leyendo el código ejecutable o con evidencia directa (logs, git) |
| **[I]** | Inferido a partir de evidencia; plausible pero no demostrado |
| **[?]** | No verificable desde el repo (firmware, `.exe`, esquema completo de BD, despliegue, decisiones de negocio) |

Además, cada documento separa estos cinco planos. **No los mezcles**:

- **Actual**: lo que el sistema hace hoy.
- **Esperado**: la regla de negocio conocida o declarada. Solo es regla aprobada si un humano lo confirmó.
- **Problemas**: defectos identificados (IDs `R-xx` en `09-riesgos.md`).
- **Recomendaciones**: propuestas **no aprobadas**.
- **Pendiente**: decisiones o preguntas abiertas (IDs `P-xx` en `10-decisiones-pendientes.md`).

## Índice

| Doc | Contenido | Úsalo cuando… |
|---|---|---|
| [01-arquitectura.md](01-arquitectura.md) | Componentes, estructura del repo, mapa de dependencias, estado en memoria, frontend | Necesitas ubicarte o saber qué módulo toca qué |
| [02-base-de-datos.md](02-base-de-datos.md) | Orígenes de datos, tablas, esquema observado, quién lee y escribe, semántica de `db/conexion.py` | Vas a tocar SQL o persistencia |
| [03-endpoints-websockets.md](03-endpoints-websockets.md) | Catálogo de endpoints HTTP/WS (backend y huella), uso desde la UI, efectos | Vas a añadir o cambiar un endpoint |
| [04-flujos-marcajes.md](04-flujos-marcajes.md) | Apertura productiva e improductiva, cierres FINAL/MD/MT, relevo, pausa, ARR, retorno, sincronización | Vas a tocar cualquier flujo de marcaje |
| [05-cantidadreal.md](05-cantidadreal.md) | Fórmula de cantidades y tiempos, escenarios de error N1-N20 | Vas a tocar cálculos o cierres |
| [06-mqtt-sensores.md](06-mqtt-sensores.md) | Broker, topics, formatos de payload, persistencia DATOS, publicación | Vas a tocar MQTT o la integración con ESP |
| [07-identificacion-biometria.md](07-identificacion-biometria.md) | Servicio de huella local, identificación, roles elevados | Vas a tocar login, huella o permisos |
| [08-configuracion-despliegue.md](08-configuracion-despliegue.md) | Flags, `.env`, `.bat`, versiones, logs, despliegue y su plantilla | Vas a arrancar, configurar o desplegar |
| [09-riesgos.md](09-riesgos.md) | Registro de riesgos R-01… con evidencia y estado | Antes de cualquier cambio |
| [10-decisiones-pendientes.md](10-decisiones-pendientes.md) | Preguntas P-xx para humanos, recomendaciones no aprobadas, discrepancias doc↔código | Antes de "corregir" algo que podría ser intencional |
| [11-pruebas.md](11-pruebas.md) | Infraestructura pytest aislada, fixtures, pruebas existentes, estrategia por tipo de cambio | Vas a validar un cambio |
| [12-procedimiento-desarrollo.md](12-procedimiento-desarrollo.md) | **Procedimiento de 10 pasos**, niveles de riesgo y revisión independiente, matriz de autonomía, estrategia frontend/backend, Git y sesiones, gobierno de la documentación, ciclo de trabajo | Siempre |
| [13-entorno-desarrollo-bd.md](13-entorno-desarrollo-bd.md) | Propuesta (no implementada) de aislamiento de MySQL por entorno | Vas a necesitar SQL real o escrituras en desarrollo |
| [14-resolucion-ot.md](14-resolucion-ot.md) | Diseño, implementado en **v20.25.0**, de la resolución de OT y tarea al abrir, adaptado de PRODIGOS V2 | Vas a tocar OP, OT, actividades o la tarea que se guarda en el resumen |
| [15-adr-cantidadreal.md](15-adr-cantidadreal.md) | ADR **aprobado**: corrección de `cantidadreal` (iteración 1, **v20.26.0**, validada en MySQL) y de la fila `F` con improductivos solo FINAL (iteración 2, **v20.27.0**) según las reglas D-4…D-15, opciones, simulación histórica, impacto y plan | Vas a tocar la resta de MT, el agregado `F` o los cierres |
| [16-adr-tipo-actividad.md](16-adr-tipo-actividad.md) | ADR **aprobado** (2026-12-15): `resumenmarcajes.tipoActividad` (1 productiva / 2 improductiva) según una tabla `catalogo` genérica; decisiones D-1…D-9, migraciones y plan en 2 iteraciones (**v20.28.0**, desplegada; **v20.29.0**, implementada) | Vas a tocar `tipoActividad`, el catálogo o los motivos improductivos |
| [17-validacion-local-e2e.md](17-validacion-local-e2e.md) | Procedimiento de validación de extremo a extremo en local con Playwright: autorizaciones, identificación sin huella, orden, SELECT de verificación y riesgos (**escribe en producción**) | Vas a comprobar un cambio en la pantalla real |
| [auditoria/](auditoria/) | Instantáneas históricas de las fases 1 y 2 (no se editan) y el informe de cantidades negativas (2026-12-03) | Para rastrear el origen de un hallazgo |
| [auditoria/2026-12-15-servicio-paralelo.md](auditoria/2026-12-15-servicio-paralelo.md) | Addendum de la auditoría de marcajes: el servicio de Windows `SmartFactoryMQTT` (`C:\smf`, fuera del repo) que escribe `mensajes_mqtt`, `datossensados` y `detecciontiempoimproductivo` y publica a los ESP; comparación con la web, watchdog, dashboard y estado actualizado de AM-16/AM-09/AM-17/PR-01/PR-03 | Vas a tocar la persistencia MQTT, `datossensados` o a retirar el servicio |
| [auditoria/2026-12-14-marcajes/](auditoria/2026-12-14-marcajes/README.md) | Auditoría del ciclo de vida del marcaje sobre `863e894`, con evidencia SQL: arquitectura, flujo, BD, consolidación, diagramas, hallazgos AM-xx y propuestas PR-xx (no aprobadas) | Necesitas la radiografía completa del marcaje o el origen de R-41…R-43 |

## Fuentes de evidencia

- Código del repo (fuente primaria).
- `git log` y `git diff` (solo lectura).
- Logs locales en `logs/` (ignorados por git; contienen datos operativos reales).
- READMEs históricos en `readme/README_V*.md`: describen la **intención** de cada versión, no el comportamiento actual.
- App PyQt heredada en `../src`: solo para comparar reglas originales.
