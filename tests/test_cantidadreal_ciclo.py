"""Iteración 1 del ADR docs/ai/15 (§3, §6.1, §8.1): resta de MT acotada al ciclo de OP + actividad + recurso.

Las consultas y los INSERT de smartfactory.resumenmarcajes se ejecutan en sqlite3 en memoria mediante una
respuesta callable del doble de BD (tests/conftest.py), así que se prueba la SQL real encadenando cierres con
ejecutar_cierre_marcaje_real. Diferencia de dialecto: MySQL compara cadenas sin distinguir mayúsculas ni
espacios finales [I]; aquí se usan valores exactos.
"""
import sqlite3

import pytest

from services.cierres_service import ejecutar_cierre_marcaje_real

MAC = "AABBCCDDEEFF"
OP, ACT, REC = "51151", "H TIR FG", "PEG CAJ2"

ESQUEMA = """CREATE TABLE smartfactory.resumenmarcajes (
    idrelacion INTEGER PRIMARY KEY AUTOINCREMENT, numOp TEXT, recurso TEXT, actividad TEXT, cantidadcot TEXT,
    cantidadreal INTEGER, username TEXT, tiempoinicio TEXT, tiempofinal TEXT, estado TEXT, totalUsuario TEXT,
    wo_number TEXT, tk_id TEXT, duracion INTEGER, pliegosIncorrectos INTEGER, variable01 INTEGER)"""


class Planta:
    """resumenmarcajes en sqlite3; el resto de consultas del cierre, con respuestas fijas."""

    def __init__(self, bd):
        self.con = sqlite3.connect(":memory:")
        self.con.execute("ATTACH DATABASE ':memory:' AS smartfactory")
        self.con.execute(ESQUEMA)
        self.lectura = 0  # última cantpliegos de datossensados del marcaje que se cierra
        bd.responder(r"^SHOW COLUMNS", [])
        bd.responder(r"^SELECT .*FROM smartfactory\.datossensados",
                     lambda _sql, _p: [(self.lectura, "2026-12-03 08:00:00", "2026-12-03 09:00:00", 60)])
        bd.responder(r"^SELECT wo_number, tk_id, estadoResolucion", [(0, 0, "SIN_TAREA", None)])
        bd.responder(r"^SELECT .*FROM smartfactory\.marcajeactivo", [("fila activa",)])
        bd.responder(r"smartfactory\.resumenmarcajes", self._ejecutar)

    def _ejecutar(self, sql, _params):
        cursor = self.con.execute(sql)
        if sql.lower().startswith("insert"):
            return "Operación exitosa"
        return cursor.fetchall()

    def fila(self, num_op, recurso, actividad, cantidadreal, estado):
        """Fila escrita fuera del flujo probado (histórico o corrección manual, D-8)."""
        self.con.execute(
            "INSERT INTO smartfactory.resumenmarcajes (numOp, recurso, actividad, cantidadreal, username, estado)"
            " VALUES (?, ?, ?, ?, 'OTRO', ?)", (num_op, recurso, actividad, cantidadreal, estado))

    def cerrar(self, tipo, lectura, num_op=OP, recurso=REC, actividad=ACT, pausa=False):
        self.lectura = lectura
        marcaje = {"numOp": num_op, "recurso": recurso, "actividad": actividad, "cantidad": 1000,
                   "username": "M1", "topic": f"{MAC}-OP", "mac": MAC}
        r = ejecutar_cierre_marcaje_real(marcaje, tipo, 0, pausa_improductiva=pausa)
        assert r["ok"] is True, r
        return r["valores"]["cantreal_calculada"]

    def operario(self, num_op=OP, recurso=REC, actividad=ACT):
        """cantidadreal de las filas de operario (sin 'F') de la clave, por orden de inserción."""
        return [v for (v,) in self.con.execute(
            "SELECT cantidadreal FROM smartfactory.resumenmarcajes WHERE numOp = ? AND recurso = ?"
            " AND actividad = ? AND (estado IS NULL OR estado <> 'F') ORDER BY idrelacion",
            (num_op, recurso, actividad))]


@pytest.fixture
def planta(bd, escritura_habilitada):
    p = Planta(bd)
    yield p
    p.con.close()


def test_ejemplo_cinco_turnos(planta):
    """ADR §3.1: tras el MD el contador vuelve a 0 y el turno 4 da 400, no −800."""
    for tipo, lectura in [("MT", 500), ("MT", 1200), ("MD", 1800), ("MT", 400), ("FINAL", 900)]:
        planta.cerrar(tipo, lectura)
    assert planta.operario() == [500, 700, 600, 400, 500]


def test_improductivo_no_hereda_mt_de_otra_maquina(planta, tmp_path):
    """D-6/D-7 (CR-2): un MT de 12345·COMIDA en otra máquina no se resta; no hay log de negativos."""
    planta.fila("12345", "PEG CAJ3", "COMIDA", 1, "MT")
    assert planta.cerrar("FINAL", 0, num_op="12345", actividad="COMIDA") == 0
    assert not (tmp_path / "cantidadreal_negativos.log").exists()


def test_reapertura_tras_final_empieza_ciclo_nuevo(planta):
    """D-4/D-5: los MT anteriores al FINAL no se restan tras reabrir; la 'F' no es frontera ni se resta."""
    planta.cerrar("MT", 300)
    assert planta.cerrar("FINAL", 800) == 500
    assert planta.cerrar("MT", 200) == 200
    assert planta.cerrar("FINAL", 500) == 300
    assert planta.operario() == [300, 500, 200, 300]


def test_dos_maquinas_intercaladas(planta):
    """D-6: la misma OP + actividad en dos máquinas; cada una resta solo sus MT."""
    planta.cerrar("MT", 100, recurso="PEG CAJ2")
    planta.cerrar("MT", 50, recurso="PEG CAJ3")
    assert planta.cerrar("FINAL", 250, recurso="PEG CAJ2") == 150
    assert planta.cerrar("FINAL", 80, recurso="PEG CAJ3") == 30


def test_pausa_improductiva_es_frontera(planta):
    """El MD de pausa (variable01=1) detiene la máquina: tras el retorno no se restan los MT previos."""
    planta.cerrar("MT", 300)
    assert planta.cerrar("MD", 500, pausa=True) == 200
    assert planta.cerrar("FINAL", 150) == 150


def test_mt_negativo_del_ciclo_se_resta_y_el_negativo_se_guarda(planta, tmp_path):
    """R-S4: sin truncar. Un MT negativo del ciclo en curso entra en la resta; el resultado < 0 se registra."""
    planta.cerrar("MT", 500)
    planta.fila(OP, REC, ACT, -100, "MT")
    assert planta.cerrar("FINAL", 200) == -200  # 200 − (500 − 100)
    assert planta.operario()[-1] == -200
    assert (tmp_path / "cantidadreal_negativos.log").exists()


def test_correccion_manual_en_ciclo_en_curso_cambia_el_cierre_siguiente(planta):
    """D-13 (aceptado): corregir a mano un MT del ciclo abierto cambia el cierre siguiente."""
    planta.cerrar("MT", 500)
    planta.con.execute("UPDATE smartfactory.resumenmarcajes SET cantidadreal = 450 WHERE estado = 'MT'")
    assert planta.cerrar("FINAL", 900) == 450


def test_d10_otra_actividad_en_la_maquina_corta_el_ciclo(planta):
    """D-10, caso n=172: MT abandonado, otra actividad en la máquina, reapertura → 325, no −541."""
    k = {"num_op": "47250", "recurso": "PEG CAJ3.2", "actividad": "D-ARR-F"}
    assert planta.cerrar("MT", 866, **k) == 866
    planta.cerrar("FINAL", 50, num_op="51000", recurso="PEG CAJ3.2", actividad="D-TIR-L")
    assert planta.cerrar("FINAL", 325, **k) == 325
