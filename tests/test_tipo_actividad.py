"""ADR docs/ai/16, iteración 1 (v20.28): resumenmarcajes.tipoActividad a partir de smartfactory.catalogo.

1 = productiva, 2 = improductiva (código activo de ACTIVIDAD_IMPRODUCTIVA). El valor se calcula una vez por
cierre, antes del MQTT, y se escribe en la fila del operario y en la 'F' (C-2, C-3).
"""
import re

import pytest

from services.catalogo_service import es_actividad_improductiva
from services.cierres_service import ejecutar_cierre_marcaje_real

from tests.test_cierre_marcaje import MAC, MARCAJE, preparar

CATALOGO = r"FROM smartfactory\.catalogo"
IMPRODUCTIVO = {**MARCAJE, "numOp": "12345", "actividad": "COMIDA", "cantidad": "12345"}


def _resumenes(bd):
    return [s for s in bd.escrituras() if s.startswith("INSERT INTO smartfactory.resumenmarcajes")]


def _tipo_actividad(insert):
    """Valor de tipoActividad en un INSERT de resumenmarcajes (los datos de prueba no llevan comas)."""
    columnas, valores = re.search(r"\(([^)]*)\)\s*VALUES\s*\((.*)\)", insert).groups()
    fila = dict(zip([c.strip() for c in columnas.split(",")], [v.strip() for v in valores.split(",")]))
    return fila["tipoActividad"]


@pytest.mark.parametrize("tipo", ["FINAL", "MD", "MT"])
def test_productivo_guarda_1(bd, escritura_habilitada, tipo):
    preparar(bd)                                   # el catálogo no devuelve filas
    r = ejecutar_cierre_marcaje_real(MARCAJE, tipo, 0)
    assert r["ok"] is True, r
    filas = _resumenes(bd)
    assert len(filas) == (2 if tipo == "FINAL" else 1)       # operario (+ 'F' si FINAL)
    assert [_tipo_actividad(f) for f in filas] == ["1"] * len(filas)
    assert r["valores"]["tipoActividad"] == 1


def test_improductivo_final_guarda_2_en_operario_y_f(bd, escritura_habilitada):
    bd.responder(CATALOGO, [(1,)])
    preparar(bd)
    r = ejecutar_cierre_marcaje_real(IMPRODUCTIVO, "FINAL", 0)
    assert r["ok"] is True, r
    operario, fila_f = _resumenes(bd)
    assert "'SMARTFACTORY'" in fila_f
    assert _tipo_actividad(operario) == _tipo_actividad(fila_f) == "2"


def test_pausa_improductiva_guarda_1(bd, escritura_habilitada):
    """D-4: la pausa es un MD de la actividad productiva."""
    preparar(bd)
    assert ejecutar_cierre_marcaje_real(MARCAJE, "MD", 5, pausa_improductiva=True)["ok"] is True
    (insert,) = _resumenes(bd)
    assert "variable01" in insert and _tipo_actividad(insert) == "1"


def test_motivo_inactivo_o_sin_filas_guarda_1(bd, escritura_habilitada):
    bd.responder(CATALOGO, [])                     # motivo dado de baja (activo = 0) o catálogo vacío
    preparar(bd)
    assert ejecutar_cierre_marcaje_real(IMPRODUCTIVO, "FINAL", 0)["ok"] is True
    assert [_tipo_actividad(f) for f in _resumenes(bd)] == ["1", "1"]


def test_error_bd_catalogo_sin_efectos(bd, mqtt, escritura_habilitada, cliente):
    bd.responder(CATALOGO, None)
    preparar(bd)
    r = ejecutar_cierre_marcaje_real(MARCAJE, "FINAL", 0)
    assert r["ok"] is False and r["modo"] == "ERROR_BD_CATALOGO"
    assert "No se publicó MQTT ni se modificó la BD" in r["mensaje"]
    assert bd.secuencia() == [] and mqtt.publicaciones == []     # sin MQTT, INSERT ni DELETE
    respuesta = cliente.post("/api/marcajes/ejecutar-cierre-real",
                             json={"marcaje": MARCAJE, "tipo_cierre": "FINAL", "total_usuario": 0})
    assert respuesta.status_code == 409 and respuesta.json()["detail"]["modo"] == "ERROR_BD_CATALOGO"
    assert bd.secuencia() == [] and mqtt.publicaciones == []


def test_consulta_filtra_tipo_activo_y_codigo_con_limpiar_sql(bd):
    assert es_actividad_improductiva("D'X ") is False
    (consulta,) = [s for s in bd.sql("smartfactory") if "smartfactory.catalogo" in s]
    assert "tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA'" in consulta
    assert "activo = 1" in consulta
    assert "codigo = 'D''X'" in consulta
    assert consulta.endswith("LIMIT 1")
    bd.responder(CATALOGO, [(1,)])
    assert es_actividad_improductiva("COMIDA") is True


def test_catalogo_se_lee_antes_del_mqtt_y_del_primer_insert(bd, mqtt, escritura_habilitada):
    """ADR 16 §4: la lectura del catálogo forma parte del paso 1, antes de cualquier efecto."""
    preparar(bd)
    assert ejecutar_cierre_marcaje_real(MARCAJE, "FINAL", 0)["ok"] is True
    eventos = [e[0] if e[0] == "MQTT" else e[2] for e in bd.eventos]
    catalogo = next(i for i, e in enumerate(eventos) if "FROM smartfactory.catalogo" in e)
    publicacion = eventos.index("MQTT")
    primer_insert = next(i for i, e in enumerate(eventos) if e.startswith("INSERT"))
    assert catalogo < publicacion < primer_insert
