# SmartFactory Web v20.29.1

## Versión en las URL de los estáticos

Esta versión parte de v20.29.0. No cambia reglas de marcaje, escrituras en BD ni MQTT.

### Por qué

Tras desplegar v20.29.0, el servidor siguió sirviendo el `app.js` de v20.28 con el `index.html` nuevo: el selector de motivos improductivos quedó vacío, sin ningún aviso.

### Qué cambia

- `templates/index.html`: `estilos.css`, `cierre_validacion.js`, `resolucion_ot.js` y `app.js` se piden con `?v=<versión>`. Con cada versión nueva, el navegador los descarga en lugar de usar su copia en caché.
- `main.py`: `FastAPI(version=…)` es el único sitio donde se escribe la versión. De ahí salen las URL, la cabecera de la pantalla (ahora completa: `v20.29.1`) y `/api/health`.

### Qué no resuelve

La versión en la URL **no detecta una copia incompleta en el servidor**: si `app.js` no se copia, se sirve el antiguo aunque la URL lleve la versión nueva. Para eso está la comprobación del paso 5 de `docs/ai/08-configuracion-despliegue.md` §5.1.

### Cómo se validó

- `pytest` en `.venv-test`: de 191 a **192**, todas en verde. Nueva: `tests/test_api_contrato.py::test_inicio_versiona_css_y_js_locales`.
- Pruebas de Node (`tests/js`): 9 en verde.
- **No validado**: la pantalla en un navegador real.

### Despliegue

- `main.py` y `templates/index.html`, con reinicio del backend. **Copia también `static/` completo**: es lo que faltó en v20.29.0.
- Sin migraciones.
- Comprobación en la consola del navegador de planta: `typeof cargarMotivosImproductivos` devuelve `function` (v20.29.1 no añade funciones; esta es de v20.29.0).
