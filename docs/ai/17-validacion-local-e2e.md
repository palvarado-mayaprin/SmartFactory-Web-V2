# 17 — Validación local de extremo a extremo (Playwright)

Revisado contra `5d201ac` (v20.29.0) el 2026-12-24.

Procedimiento para comprobar un cambio en la pantalla real, con el backend local y la **BD y los ESP de producción**. Se recorrió completo una vez, con v20.29, el 2026-12-24 [C]. Es de nivel **crítico** (`12-procedimiento-desarrollo.md` §0.1) y no sustituye a pytest (`11-pruebas.md`).

## 1. Riesgos

- **Escribe en producción**: cada marcaje de prueba deja filas en `resumenmarcajes` y borra las de su clave en `datossensados`. No hay entorno aislado (`13-entorno-desarrollo-bd.md`).
- **Publica a un ESP real**: la máquina recibe el inicio y el paro.
- **Restos en `datossensados`**: si la clave (OP + actividad + MAC) tiene filas antiguas, el cierre toma su fecha como inicio y guarda una duración inflada (`05-cantidadreal.md`, N7). Ocurrió en esta validación.
- El cierre no es transaccional (R-01): si falla a medias, no lo repitas sin mirar la BD.

## 2. Requisitos

Pablo autoriza **en cada validación**; una autorización anterior no vale:

- escritura en BD, publicación MQTT y SELECT;
- usuario elevado temporal, código de operario, máquina y OP de prueba, que nadie esté usando;
- si las filas de prueba se dejan.

Las credenciales no se escriben en archivos, capturas ni documentación. Pablo elimina el usuario temporal al terminar.

Entorno:

1. **Backend local**, arrancado por Pablo (P-41), solo en `127.0.0.1` y con la persistencia MQTT apagada. Sin ese flag, el backend local duplicaría en `datossensados` las lecturas de todas las máquinas:
   ```powershell
   $env:SMARTFACTORY_ENABLE_REAL_MQTT_DB_WRITES="0"
   .\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```
2. **MCP de Playwright** con `http://127.0.0.1:8000` y `https://cdn.jsdelivr.net` en `--allowed-origins`. Sin el segundo no carga SweetAlert2 y la pantalla no funciona.

Comprobaciones antes de escribir nada:

| Qué | Esperado |
|---|---|
| `GET /api/health` | La versión que se valida |
| `GET /api/marcajes/modo-persistencia` | BD y publicación MQTT habilitadas |
| Final de `logs/mqtt_persistencia.log` | Líneas `SIMULACION`, no `OK datossensados` |
| `typeof Swal` en la página | `function` |
| `typeof` de una función nueva de la versión | `function`; si no, el `app.js` es antiguo |
| `GET /api/mqtt/estado` | `conectado: true` |

## 3. Identificarse sin huella

1. «Opciones avanzadas» → usuario elevado de prueba → «Ingresar» (la tecla Enter no envía el formulario).
2. Con rol ADMIN aparece «Código de usuario» → código de operario → «Identificar manual».

- El operario tiene que existir en Optimus (`staf`) y estar activo. El usuario elevado no sirve como operario.
- El servicio de huella (`:9001`) no hace falta; su aviso de error es normal.
- «Cancelar» y el final de la pausa y del retorno **recargan la página** y cierran el modo elevado: hay que volver a entrar.

## 4. Orden de la prueba

1. Anota `MAX(idrelacion)` y comprueba que no hay marcajes activos del operario ni de la máquina, ni restos en `datossensados` para cada clave que vas a usar (§5). Si hay restos, guárdalos como evidencia y cuenta con una duración inflada, o elige otra clave.
2. Prueba **un marcaje cada vez**. Antes de cada confirmación, lee el diálogo: operario, máquina, OP y actividad deben ser los autorizados.
3. Comprueba la BD después de cada apertura y de cada cierre.
4. Prueba los rechazos del servidor con `fetch` desde la página y los mismos campos que envía la pantalla. Hazlo con un marcaje de prueba abierto: si un rechazo de apertura fallara, la validación de duplicados impediría abrir otro.
5. Termina con la máquina sin marcajes activos y lista las filas creadas.

Ante un resultado inesperado: guarda la evidencia, no reintentes a ciegas y no corrijas nada en caliente.

## 5. SELECT de verificación

Con `db/conexion.py` y `venv\`, desde un script de solo lectura que rechace todo lo que no empiece por `SELECT` o `SHOW`:

```sql
SELECT MAX(idrelacion) FROM smartfactory.resumenmarcajes;
SELECT * FROM smartfactory.marcajeactivo WHERE username = '<operario>' OR recurso = '<máquina>';
SELECT recurso, recursoalternativo, mac FROM smartfactory.macdirectorio WHERE recurso = '<máquina>';
SELECT COUNT(*), MIN(fechatiempo), MAX(fechatiempo) FROM smartfactory.datossensados
 WHERE numOp = '<op>' AND actividad = '<actividad>' AND mac = '<mac>';
SELECT * FROM smartfactory.resumenmarcajes WHERE idrelacion > <máximo inicial>;
```

**`datossensados` se filtra siempre por `numOp`, `actividad` y `mac`**, el orden de su índice. Tiene más de 11 millones de filas: un filtro solo por `mac` la recorre entera durante minutos, y cortar el cliente no detiene la consulta en el servidor.

## 6. Casos recorridos con v20.29

| Caso | Esperado |
|---|---|
| Improductivo desde el desplegable | Motivos del catálogo en orden; `marcajeactivo` con OP `12345`; MQTT de inicio publicado |
| Su cierre | Solo se ofrece FINAL, sin pausa ni pliegos; fila del operario y fila `F` con `tipoActividad = 2` |
| Motivo inexistente | 409 `MOTIVO_NO_PERMITIDO`, sin filas |
| OP `12345` como productiva | La búsqueda la encuentra; al abrirla, 409 `OP_RESERVADA_IMPRODUCTIVO` |
| MD de un improductivo | 409 `TIPO_CIERRE_NO_PERMITIDO`, sin efectos |
| Pausa por improductivo | Modal con los 4 motivos; MD con `variable01 = 1` y `tipoActividad = 1`; se abre el improductivo |
| Retorno | Tras el FINAL del improductivo, ofrece la OP, actividad y máquina del MD; al aceptar, reabre |
| FINAL del productivo | Fila del operario y fila `F` con `tipoActividad = 1`; `F` abarca desde el inicio del MD |

## 7. Qué se puede automatizar

- **Con el agente y el MCP**: §3 a §6 completos, incluidas capturas y SELECT.
- **No**: arrancar el backend (P-41), la huella, el conteo de pliegos reales y el comportamiento físico de la máquina.
- **Sin script en el repo**: Playwright no está en `requirements-dev.txt`, y probar un script exigiría otra ronda de escrituras en producción. Si se crea, irá en `tests/e2e/`, fuera de la recogida de pytest y con las credenciales en variables de entorno.

**Selectores estables** (para el agente o un script): `#btnOpcionesAvanzadas`, `#swalUsuarioElevado`, `#swalPasswordElevado`, `#codigoUsuario`, `#ImproductivoSelect`, `#numOp`, `#recursoSelectVisual` y `#recursoSelectImproductivoVisual` (v20.31: pulsar `.maquina-actual` y después una `.maquina-opcion`; los `select` están ocultos; en el improductivo, elegir abre la confirmación, R-19), `#btnAgregarActividadNoCotizada`, `#actividades button`, `#tipoCierreMarcaje`, `#totalUsuarioCierre`, `#botonPausaImproductiva`, `.improductive-pause-choice[data-actividad]` y `.swal2-confirm`.

## 8. Después

- Resultado y evidencias en `.trabajo-ia/<tema>/`, nunca en Git: contienen datos operativos.
- Pablo detiene el backend local (Ctrl+C) y elimina el usuario elevado de prueba.
- **Una validación local no valida el despliegue.** En v20.29 el local estaba bien y la copia del servidor no tenía el `app.js` nuevo. En planta, comprueba `typeof` de una función nueva de la versión.
