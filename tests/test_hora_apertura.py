"""Hora real de apertura y visibilidad de los marcajes activos (v20.30)."""
import re
from datetime import datetime, timedelta

URL = "/api/marcajes/sincronizar-desde-bd"
FILA = (51151, "DESC", 1000, "PEG CAJ2", "H TIR FG", "M1", "AABBCCDDEEFF-OP", "UNIDAD")


def _inicio(cliente):
    return cliente.post(URL).json()["marcajes"][0]["fecha_inicio"]


def test_sincronizar_conserva_la_hora_de_apertura(cliente, bd):
    """Antes de v20.30, cada sincronización ponía la hora actual."""
    bd.responder(r"FROM smartfactory.marcajeactivo", [(*FILA, 8100)])
    esperado = datetime.now() - timedelta(seconds=8100)
    for _ in range(2):
        obtenido = datetime.strptime(_inicio(cliente), "%Y-%m-%d %H:%M:%S")
        assert abs((obtenido - esperado).total_seconds()) < 5


def test_marcaje_anterior_a_la_migracion_queda_sin_hora(cliente, bd):
    bd.responder(r"FROM smartfactory.marcajeactivo", [(*FILA, None)])
    assert _inicio(cliente) is None


def test_la_consulta_calcula_el_tiempo_en_mysql(cliente, bd):
    cliente.post(URL)
    assert "TIMESTAMPDIFF(SECOND, fechaApertura, NOW())" in bd.sql("smartfactory")[0]


def test_sincronizar_bd_solo_para_admin(cliente):
    html = cliente.get("/").text
    assert re.search(r'<div class="[^"]*\badmin-only permission-hidden">\s*<button[^>]*sincronizarMarcajesDesdeBd', html)
