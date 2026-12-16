"""ADR docs/ai/16, iteración 2 (v20.29): motivos improductivos desde el catálogo y validación en el servidor.

C-7 endpoint de motivos; C-8 /iniciar-improductivo valida el motivo antes de cualquier efecto; C-9 la OP es
siempre OP_IMPRODUCTIVO; C-10 /iniciar-improductivo-bd es la apertura productiva (no pasa por C-8); C-11 una
sola constante.
"""
from pathlib import Path

import pytest

from tests.test_apertura_marcaje import IMPRODUCTIVO, MAC, PAYLOAD

CATALOGO = r"FROM smartfactory\.catalogo"
URL_MOTIVOS = "/api/catalogo/motivos-improductivos"
URL_IMPRODUCTIVO = "/api/marcajes/iniciar-improductivo"


@pytest.fixture
def maquina_libre(bd):
    bd.responder(r"FROM smartfactory.macdirectorio", [(MAC,)])
    return bd


# ---------------------------------------------------------------- C-7 endpoint
def test_motivos_activos_ordenados(bd, cliente):
    bd.responder(CATALOGO, [("COMIDA", "Tiempo de Comida"), ("MANTO", "Mantenimiento <Preventivo>")])
    r = cliente.get(URL_MOTIVOS)
    assert r.status_code == 200
    assert r.json() == {"ok": True, "motivos": [
        {"codigo": "COMIDA", "descripcion": "Tiempo de Comida"},
        {"codigo": "MANTO", "descripcion": "Mantenimiento <Preventivo>"}]}
    (consulta,) = bd.sql("smartfactory")
    assert "tipoCatalogo = 'ACTIVIDAD_IMPRODUCTIVA'" in consulta and "activo = 1" in consulta
    assert consulta.endswith("ORDER BY orden, codigo")


def test_catalogo_vacio_devuelve_lista_vacia(bd, cliente):
    r = cliente.get(URL_MOTIVOS)                   # el doble no devuelve filas
    assert r.status_code == 200 and r.json() == {"ok": True, "motivos": []}


def test_error_bd_responde_409_y_no_lista_vacia(bd, cliente):
    bd.responder(CATALOGO, None)
    r = cliente.get(URL_MOTIVOS)
    assert r.status_code == 409
    detalle = r.json()["detail"]
    assert detalle["ok"] is False and detalle["modo"] == "ERROR_BD_CATALOGO" and "motivos" not in detalle


# ---------------------------------------------------------------- C-8 validación del motivo
@pytest.mark.parametrize("respuesta, modo", [
    ([], "MOTIVO_NO_PERMITIDO"),                   # fuera del catálogo o inactivo (la consulta filtra activo = 1)
    (None, "ERROR_BD_CATALOGO"),
], ids=["fuera_o_inactivo", "error_bd"])
def test_iniciar_improductivo_rechaza_sin_efectos(maquina_libre, cliente, escritura_habilitada, mqtt,
                                                  respuesta, modo):
    maquina_libre.responder(CATALOGO, respuesta)
    r = cliente.post(URL_IMPRODUCTIVO, json={**IMPRODUCTIVO, "actividad": "SIESTA"})
    assert r.status_code == 409 and r.json()["detail"]["modo"] == modo
    if modo == "MOTIVO_NO_PERMITIDO":
        assert "'SIESTA'" in r.json()["detail"]["mensaje"]
    # Solo la consulta del catálogo: ni resolución, ni duplicados, ni INSERT, ni MQTT.
    assert [s for s in maquina_libre.sql() if "smartfactory.catalogo" not in s] == []
    assert maquina_libre.secuencia() == [] and mqtt.publicaciones == []


# ---------------------------------------------------------------- C-9 OP fijada
def test_iniciar_improductivo_ignora_num_op_del_navegador(maquina_libre, cliente, escritura_habilitada, mqtt):
    maquina_libre.responder(CATALOGO, [(1,)])
    r = cliente.post(URL_IMPRODUCTIVO, json={**IMPRODUCTIVO, "num_op": "51151"})
    assert r.status_code == 200, r.text
    (insert,) = [s for s in maquina_libre.escrituras() if s.startswith("INSERT INTO smartfactory.marcajeactivo")]
    assert "'12345'" in insert and "51151" not in insert
    assert mqtt.publicaciones[0][1].startswith("12345,PEG CAJ2,COMIDA,")
    assert r.json()["marcaje"]["numOp"] == "12345"


# ---------------------------------------------------------------- C-10 endpoint heredado
def test_iniciar_improductivo_bd_es_la_apertura_productiva_sin_catalogo(bd, cliente, mqtt):
    """/iniciar-improductivo-bd llama a iniciar_marcaje_real_bd (apertura productiva), no a la del
    improductivo: no consulta el catálogo. Sin uso en la UI; candidato a retirar (R-11)."""
    cliente.post("/api/marcajes/iniciar-improductivo-bd", json=PAYLOAD)
    assert not any("smartfactory.catalogo" in s for s in bd.sql())


# ---------------------------------------------------------------- C-11 una sola constante
def test_una_sola_op_improductivo():
    from services import cierres_service, persistencia_marcajes_service, resolucion_ot_service

    assert cierres_service.OP_IMPRODUCTIVO is resolucion_ot_service.OP_IMPRODUCTIVO
    assert persistencia_marcajes_service.OP_IMPRODUCTIVO is resolucion_ot_service.OP_IMPRODUCTIVO
    servicios = Path(__file__).resolve().parent.parent / "services"
    definiciones = sum(p.read_text(encoding="utf-8").count("OP_IMPRODUCTIVO = ") for p in servicios.glob("*.py"))
    assert definiciones == 1
