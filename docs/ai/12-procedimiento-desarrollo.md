# 12 — Procedimiento de desarrollo, autonomía y mantenimiento

Revisado contra `e36b01a` el 2026-12-18.

## 0. Prioridad actual (desde 2026-11-13)

**Desarrollo de funcionalidades frontend y backend**:
- pantallas, formularios y UX;
- endpoints FastAPI y servicios Python;
- consultas MySQL;
- integración frontend/backend;
- validación y gestión de errores;
- pruebas específicas de lo desarrollado.

**Postergado**: simulador MQTT, emulación de ESP e infraestructura de pruebas con sensores (`06-mqtt-sensores.md` §0).
Evita refactorizaciones generales que el requisito no necesite.

### 0.1 Niveles de riesgo

El nivel depende del riesgo, no del tamaño. Se **suma** a la matriz de §2 y **nunca concede permisos**: una tarea pequeña que toca algo de «Requiere autorización» sigue necesitándola.

| Nivel | Qué incluye |
|---|---|
| **Pequeño** | Textos, estilos, documentación puntual, pruebas nuevas sin cambio de código |
| **Mediano** | Funcionalidad delimitada en pantalla, API o servicio, **sin** tocar escrituras en BD, MQTT, cálculos de cantidades o tiempos, identificación ni configuración |
| **Crítico** | Apertura y cierres de marcajes, `cantidadreal` y fila `F`, MQTT y sensores, SQL de escritura, esquema y migraciones, `db/`, `config.py`, identificación y huella, despliegue y cualquier cosa que escriba en producción |

Si durante el trabajo aparece un riesgo mayor, se sube de nivel, se detiene lo afectado y se informa.

**Revisión independiente**: obligatoria en el nivel crítico y, en cualquier nivel, si hay fallos, riesgos o discrepancias relevantes.
- La hace una sesión nueva, en solo lectura, con el diff `<base>..HEAD`, los criterios de aceptación iniciales y el ADR, si lo hay.
- El revisor se forma su opinión **antes** de leer el `RESULTADO_*` de la implementación.
- El veredicto se mide contra los criterios fijados al inicio. Un defecto nuevo se registra como hallazgo; si afecta a datos de producción, cantidades o MQTT, **bloquea** aunque no estuviera en los criterios.

## 1. Procedimiento obligatorio (10 pasos)

1. **Interpretar el requerimiento.**
   - Reformúlalo en una o dos frases: qué ve o hace el usuario y qué cambia en los datos.
   - Si hay ambigüedad que cambie la solución, pregunta. Si no, elige el valor por defecto obvio y decláralo.
   - Declara el nivel de riesgo (§0.1). En mediano y crítico, también el alcance, los criterios de aceptación y qué **no** cambia. En pequeño basta una línea.
2. **Consultar la documentación**: `CLAUDE.md`, el documento del área, `09-riesgos.md` y `10-decisiones-pendientes.md`. Comprueba si el requisito toca una P-xx abierta.
   - Antes de preguntar, consulta `10-decisiones-pendientes.md` §4 y el ADR del área: no vuelvas a pedir lo que ya está decidido.
   - **Límite**: las autorizaciones para escribir en producción, ejecutar migraciones, arrancar servicios, hacer commit o hacer push **nunca se reutilizan**. Valen solo para la tarea en que se dieron.
3. **Localizar código y dependencias.**
   - Grep de funciones, endpoints e IDs del DOM.
   - Traza UI (`app.js`/`index.html`) → endpoint (`api/`) → servicio → SQL/MQTT → memoria/WebSocket.
   - Lista los llamadores de lo que vayas a tocar.
   - Verifica que las referencias `archivo:línea` de la documentación siguen siendo válidas.
4. **Evaluar impacto y riesgos.** Clasifica con la matriz de §2. Identifica efectos sobre:
   - cantidades;
   - el orden de efectos (`04-flujos-marcajes.md` §0);
   - payloads MQTT;
   - `resumenmarcajes`;
   - otros procesos que escriben a la vez, como el servicio `SmartFactoryMQTT` (P-02, R-41).

   La evaluación termina con el nivel asignado (§0.1): confirma o sube el declarado en el paso 1.
5. **Diseñar una solución simple y compatible.**
   - Reutiliza los patrones existentes (§3).
   - Para lo nuevo, mejor añadir que modificar.
   - No cambies firmas, contratos JSON, IDs del DOM ni textos de error que la UI interpreta sin una razón explícita.
6. **Implementar solo lo necesario.** Sin limpiezas ajenas al requisito. No modifiques ni reviertas el `OR recursoalternativo` de `services/marcajes_service.py:32` (P-09).
7. **Ejecutar las pruebas pertinentes.**
   - `.venv-test\Scripts\python.exe -m pytest`, con pruebas nuevas según `11-pruebas.md` §6.
   - `py_compile` de los archivos tocados.
8. **Revisar el diff y las regresiones.**
   - Anota `git status` antes de verificar. Si aparecen cambios inesperados, no los descartes ni los incorpores: informa (§4).
   - Comprueba con `git -c safe.directory=… diff` que solo cambiaron los archivos previstos, que no aparecen credenciales y que no hay `print` de depuración.
   - Revisa los contratos de la UI.
9. **Actualizar la documentación** del área, más §0 de flujos si cambió el orden de efectos y el estado de R/P/M. `test_docs_referencias` debe pasar.
10. **Entregar un resumen técnico**:
    - qué cambió (archivos);
    - por qué;
    - cómo se validó (pruebas y resultado);
    - qué **no** se validó (p. ej. "sin prueba en planta", "sin BD real");
    - riesgos residuales;
    - pasos manuales que necesite el usuario.

## 2. Autonomía y autorizaciones

| Puedes hacerlo sin preguntar (dentro del requisito aprobado) | Requiere autorización explícita |
|---|---|
| Crear y modificar archivos en `api/`, `services/`, `models/`, `realtime/`, `static/`, `templates/`, `tests/`, `docs/ai/`, `CLAUDE.md` | **Escrituras en producción** (cualquier ejecución que conecte a MySQL, Optimus, SQL Server o MQTT reales) |
| Nuevos endpoints, servicios, pantallas y consultas SQL (parametrizadas) | **Cambios de esquema** productivos y **migraciones** |
| Ejecutar pytest en `.venv-test` y `py_compile` | **Cambios que afecten a MQTT o sensores**: payloads, `publicar`, `_on_message`, persistencia DATOS, suscripciones |
| Corregir errores que introdujo tu propia implementación | **Cálculo de cantidades o tiempos** (`cierres_service.py`), y cualquier corrección de los defectos R-xx que cambie resultados de negocio |
| Leer código, logs (sin copiarlos fuera) y documentación | **Operaciones destructivas** (borrar archivos versionados, `git reset`/`checkout` de cambios ajenos) |
| | **Credenciales y conexiones**: `db/conexion.py`, `config.py`, `.env*`, `.bat` |
| | **Arrancar** el backend o el servicio de huella; **instalar** paquetes |
| | **Despliegues** productivos |
| | **Archivos base e histórico**: `main.py`, el resto de `db/`, `huella_local/`, `.gitignore`, `requirements*.txt`, `pytest.ini`, `readme/`, `docs/ai/auditoria/` y `.claude/` |
| | **Commits y pushes**: cada commit se autoriza uno a uno, nunca por adelantado; autorizar un commit no autoriza el push (§4) |

**Apertura de marcajes**: no requiere autorización previa, por decisión de Pablo (2026-12-18). Sigue siendo de nivel crítico, con revisión independiente obligatoria (§0.1); su parte de MQTT sí la requiere.

`.claude/settings.json` refleja esta matriz como permisos (`allow`/`ask`/`deny`). Ante la duda, pregunta.

## 3. Estrategia frontend/backend

### Backend (FastAPI)

- **Endpoint**: en el router del área (`api/*_api.py`) o en uno nuevo registrado en `main.py` (`include_router`; tocar `main.py` pide confirmación).
  - Entrada con un modelo Pydantic en `models/schemas.py`, nunca `dict` libre.
- **Servicio**: en `services/`. Devuelve `{"ok": bool, "mensaje": str, "modo"?: str, ...}`.
  - El endpoint traduce: un error operativo da **409** con `detail=resultado` (como `api/marcajes_api.py`); una validación de entrada da **400** o **422**.
  - La UI lee `detail.mensaje` (`app.js::postJson`).
- **Estado de marcajes**: si se modifica, actualiza la memoria (`marcajes_estado_service`) y emite `MARCAGES_ACTIVOS_ACTUALIZADOS` por `realtime.websocket_manager.manager`.
- **SQL en funcionalidades nuevas**:
  - Optimus (lectura): `dtbOptimus1(query, params)` con `%s`.
  - SmartFactory: `dtbSmartFactory` **no admite parámetros**. La primera funcionalidad que necesite SQL parametrizado contra SmartFactory requiere crear `db/consultas.py` (diseño en `13-entorno-desarrollo-bd.md` §3.3). Es código nuevo en `db/` y **pide autorización**.
  - Hasta entonces, no concatenes valores del usuario en SQL nuevo.
- **Errores**: no repitas `if not resultado` para distinguir "sin filas" de "error" en código nuevo (R-03).
- **Escrituras nuevas**: respeta `ENABLE_REAL_DB_WRITES` como los servicios existentes (modo `PROTEGIDO`) y deja log de auditoría.

### Frontend

- `static/js/app.js` es un script global sin módulos.
  - Para cambios pequeños, añade funciones siguiendo el estilo existente.
  - Para una pantalla nueva y grande, crea `static/js/<funcionalidad>.js` y cárgalo en `templates/index.html` **después** de `app.js`. Reutiliza `postJson`, `log`, `activarPaso`, `Swal` y los globales de estado.
- Expón en `window` las funciones que se llamen desde `onclick` (patrón `app.js:2065-2229`).
- Paneles con la clase `card`/`hidden`. Para la visibilidad por rol, usa `admin-only` / `su-admin-only` + `permission-hidden`.
  - **Esto solo oculta**: cualquier permiso real debe validarse en el backend.
- **En código nuevo, escapa los datos** antes de interpolarlos en `innerHTML` (o usa `textContent`) (R-27).
- Estilos en `static/css/estilos.css`, reutilizando las clases existentes.
- Lógica pura (validaciones, formatos): en un archivo sin efectos al cargar, para poder probarla con `node --test` (`11-pruebas.md` §6).
- **Versión**: si es una versión entregable, `readme/README_V{n}.md` + versión en `main.py` (2 sitios) y `templates/index.html` (pide confirmación).

## 4. Restricciones permanentes

- No arrancar servicios ni conectar a sistemas reales sin autorización (R-25).
- No editar el histórico: `logs/`, `cambios_*.diff`, `resumen_cambios.txt`. Lo existente en `readme/` y `docs/ai/auditoria/` solo se amplía con archivos nuevos.
- No copiar credenciales, hosts ni datos de logs fuera de la máquina.
- No cambiar la configuración global de git.

### Git y sesiones

- **Rutas explícitas**: `git add <ruta>`, archivo por archivo. Nunca `git add .`, `git add -A` ni `git add --all`, ni `git commit -a` / `-am` / `--all`.
- **Cambios ajenos**: los cambios que no son de la tarea no se descartan (`checkout`, `restore`, `reset`, `stash`, `clean`, `rm`) ni se incluyen en el commit. Se informa de ellos.
- **Una sola sesión** de agente escribe en la carpeta a la vez. Al empezar, `git status`: si hay cambios no esperados, o entregas recientes en `.trabajo-ia/` que no son de esta sesión, el agente se detiene y pregunta.
- **Entregas**: no se sobrescribe un `RESULTADO_*` ni un `REVISION_*` que ya exista. Se crea otro con sufijo (`_2`) y se avisa.
- **Antes de un commit autorizado**: revisar el diff, comprobar que no hay datos sensibles y ejecutar las verificaciones del cambio. Si hay fallos, cambios inesperados o decisiones pendientes, no se hace el commit y se informa.
- **Push**: autorizar un commit no autoriza el push. Se autoriza aparte, con su propio prompt (práctica actual, fuera de Git: `.trabajo-ia/despliegue/PROMPT_push_v*.md`).
- **Forma literal**: los comandos de git, y cualquier otro con regla en `.claude/settings.json`, se escriben siempre tal cual, sin funciones, alias, variables ni scripts que los envuelvan. Los permisos no son una frontera de seguridad: la regla escrita es la que obliga.
- **Mensajes de commit**: la palabra «clean» precedida de un espacio bloquea el comando. Reformula el mensaje o usa `-F <archivo>`.

## 5. Gobierno de la documentación

### 5.1 Qué archivo manda

| Archivo | Papel |
|---|---|
| `12` (este) | Manda en el procedimiento y la autonomía |
| `CLAUDE.md` | Resumen corto, con las prohibiciones que deben cargarse siempre; el detalle va en `docs/ai/` |
| `.claude/settings.json` | Aplica la matriz de §2 |

Si discrepan, manda `12` y el otro se corrige en el mismo trabajo.

### 5.2 Un dato, un sitio

| Dato | Documento que manda |
|---|---|
| Estado de un riesgo | Su fila de `09` |
| Estado de una pregunta | Su fila de `10`; la respuesta humana, con fecha y responsable, en `10` §4 |
| Decisión | Su ADR (D-x) |
| Versión | `main.py` y `readme/README_V{n}.md` |
| Recuento de pruebas | `11` |
| Orden de efectos | `04` §0 |

- Los demás documentos **enlazan o citan el ID**, sin copiar el estado.
- Al cambiar un estado, busca el ID (`grep -rn "R-39" docs CLAUDE.md`) y corrige todas las menciones **en el mismo trabajo**.

### 5.3 Crear o ampliar

- Antes de crear, busca si el tema ya tiene documento. Por defecto, se amplía el del área.
- Archivo nuevo solo para un ADR, una auditoría fechada (`docs/ai/auditoria/`) o un procedimiento que se reutiliza por separado. Se enlaza desde `docs/ai/README.md`.

### 5.4 Qué documentar según el nivel (§0.1)

| Nivel | Qué se actualiza |
|---|---|
| Pequeño | Solo lo documentado que cambie |
| Mediano | El documento del área y los estados R/P afectados |
| Crítico | Además, el ADR o la decisión, `04` §0 si cambia el orden de efectos, `11` y los riesgos |

Una propuesta sin aprobar no se escribe como vigente (cinco planos de `docs/ai/README.md`).

### 5.5 Superado e histórico

Primera línea de lo que deja de estar vigente:
- Sección: `> **Superado el AAAA-MM-DD** por [fuente vigente](ruta#ancla). Se conserva como historia.`
- Documento: `> **Histórico.** Estado vigente: [documento](ruta).`

Se aplican solo al tocar un documento, sin reescribir el contenido histórico. `docs/ai/auditoria/` no se edita ni se marca: solo se añaden archivos fechados.

### 5.6 Cabecera

Todo documento nuevo, y uno existente cuando se revisa a fondo, lleva bajo el H1 `Revisado contra <commit> el AAAA-MM-DD` y, si es un ADR, su estado. La fecha solo se cambia si de verdad se revisó contra el código.

### 5.7 Referencias y evidencias

- Código: `archivo:línea` cuando sea estable; si no, `archivo::función`. `tests/test_docs_referencias.py` falla si alguna apunta a algo inexistente. Revisa a mano que siga señalando lo correcto.
- No subas [I] o [?] a [C] sin evidencia citada.
- Un documento versionado no depende de `.trabajo-ia/`: resume la cifra y la consulta que la respalda. La ruta es solo una referencia.
- **Nunca** se versionan CSV ni logs con datos operativos.
- Los D-x (y las propuestas C-x) son locales de su documento. Fuera de él se citan con su número: «`15` D-14». No se renumera nada.

### 5.8 Formato de un ADR nuevo

- **Secciones mínimas**: contexto, opciones, decisiones (D-x), regla resultante, orden de efectos, qué **no** cambia, plan por iteraciones, pruebas, riesgos y decisiones posteriores.
- **Estados**: Propuesto → Aprobado → Implementado (versión) → Desplegado (fecha) → Superado.
- `15` y `16` no se reestructuran.

## 6. Ciclo de trabajo

| Rol | Qué hace |
|---|---|
| Quien planifica (hoy, Cowork) | Redacta los prompts y revisa los resultados |
| Quien implementa | Ejecuta un prompt acotado |
| Quien revisa | En una sesión nueva y en solo lectura, emite el veredicto (§0.1) |
| Pablo | Decide y autoriza |

### 6.1 Carpeta de trabajo

- `.trabajo-ia/<tema>/`, una por tema. Está fuera de Git y nunca entra en un commit. Lo que deba conservarse pasa a `docs/ai/` (§5.7).
- Al retomar una sesión: `ESTADO.md`, `git status` y el diff.
- Las reglas comunes a todos los prompts están en `.trabajo-ia/REGLAS_COMUNES.md`; cada prompt remite a ellas y solo añade sus excepciones.

| Archivo | Lo escribe | Contenido mínimo |
|---|---|---|
| `ESTADO.md` | Todos los roles | Fases, decisiones y bitácora con fecha y commit |
| `PROMPT_<fase>.md` | Quien planifica | §6.2 |
| `RESULTADO_<fase>.md` | Quien implementa | Máx. ~30 líneas: cambios, verificación, desviaciones y mensaje de commit propuesto |
| `REVISION_<fase>.md` | Quien revisa | Veredicto en la primera línea, respuestas y hallazgos |
| `CHECKLIST_*.md` | Quien planifica | Pasos que ejecuta Pablo |

### 6.2 Estructura de un prompt

1. **Cabecera**: quién redacta, quién ejecuta, equipo y base (commit y documentos).
2. **Directiva**, con freno de ambigüedad: si algo no encaja, detenerse y preguntar.
3. **Objetivo**.
4. **Decisiones**: las de Pablo y las propuestas `C-x` de quien planifica, que Pablo puede cambiar.
5. **Trabajo**, **verificación** y **prohibido**.
6. **Entrega**: si hay cambios que confirmar, termina en «detente hasta que Pablo autorice el commit».

### 6.3 Revisión

- **Veredicto**: `APTA`, `APTA CON MENORES` o `NO APTA`.
- **Hallazgos**: con nombre (`<prefijo>-n`), gravedad **bloqueante** o **menor**, archivo:línea y propuesta.
- Las correcciones van en un prompt aparte. La re-revisión es **focalizada**: solo los hallazgos abiertos y las regresiones.
- Lo que solo se puede comprobar más tarde se marca «pendiente» y no bloquea.

### 6.4 Push y despliegue

- **Push**: prompt propio, con comprobaciones previas; si una falla, no hay push (práctica actual: `PROMPT_push_*`). La autorización, en §4.
- **Despliegue**: lo hace Pablo con un checklist por versión, según la plantilla de `08-configuracion-despliegue.md` §5.1.
