"""ADR docs/ai/15 (§3, §6.1, §8.1). Iteración 1: resta de MT acotada al ciclo de OP + actividad + recurso.
Iteración 2 (v20.27): fila 'F' por OP + actividad + recurso sin 'F' anteriores (D-5, D-6), 'F' de improductivo
limitada a su evento (D-11) e improductivos solo con FINAL (D-14).

Las consultas y los INSERT de smartfactory.resumenmarcajes se ejecutan en sqlite3 en memoria mediante una
respuesta callable del doble de BD (tests/conftest.py), así que se prueba la SQL real encadenando cierres con
ejecutar_cierre_marcaje_real. Diferencia de dialecto: en producción, actividad/estado/recurso usan
utf8mb3_general_ci PAD SPACE (no distingue mayúsculas ni espacios finales; validado en MySQL, fase 4c-1) [C];
SQLite sí los distingue. Aquí se usan valores exactos.
"""
import sqlite3

import pytest

from services.cierres_service import ejecutar_cierre_marcaje_real

MAC = "AABBCCDDEEFF"
OP, ACT, REC = "51151", "H TIR FG", "PEG CAJ2"

ESQUEMA = """CREATE TABLE smartfactory.resumenmarcajes (
    idrelacion INTEGER PRIMARY KEY AUTOINCREMENT, numOp TEXT, recurso TEXT, actividad TEXT, cantidadcot TEXT,
    cantidadreal INTEGER, username TEXT, tiempoinicio TEXT, tiempofinal TEXT, estado TEXT, totalUsuario TEXT,
    wo_number TEXT, tk_id TEXT, tipoActividad INTEGER, duracion INTEGER, pliegosIncorrectos INTEGER,
    variable01 INTEGER)"""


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

    def filas_f(self, num_op=OP, recurso=REC, actividad=ACT):
        """cantidadreal de las filas 'F' de la clave, por orden de inserción."""
        return [v for (v,) in self.con.execute(
            "SELECT cantidadreal FROM smartfactory.resumenmarcajes WHERE numOp = ? AND recurso = ?"
            " AND actividad = ? AND estado = 'F' ORDER BY idrelacion", (num_op, recurso, actividad))]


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
    assert planta.filas_f() == [2700]  # D-5: Σ filas de operario (iteración 2)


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
    assert planta.filas_f() == [800, 1300]  # D-5: la F nueva es el total acumulado, sin la F anterior


def test_dos_maquinas_intercaladas(planta):
    """D-6: la misma OP + actividad en dos máquinas; cada una resta solo sus MT y tiene su propia F."""
    planta.cerrar("MT", 100, recurso="PEG CAJ2")
    planta.cerrar("MT", 50, recurso="PEG CAJ3")
    assert planta.cerrar("FINAL", 250, recurso="PEG CAJ2") == 150
    assert planta.cerrar("FINAL", 80, recurso="PEG CAJ3") == 30
    assert planta.filas_f(recurso="PEG CAJ2") == [250]
    assert planta.filas_f(recurso="PEG CAJ3") == [80]


def test_dos_fronteras_resta_solo_tras_la_ultima(planta):
    """N-1 (4c-1): con dos MD en el ciclo, la frontera es el último (MAX), no el primero."""
    for tipo, lectura in [("MT", 100), ("MD", 300), ("MT", 50), ("MD", 120), ("MT", 40)]:
        planta.cerrar(tipo, lectura)
    assert planta.cerrar("FINAL", 90) == 50  # 90 − 40; con el primer MD como frontera daría 0


def test_fila_f_no_es_frontera(planta):
    """N-2 (4c-1): una 'F' de la misma clave o de otra en la máquina no corta el ciclo de MT."""
    planta.cerrar("MT", 500)
    planta.fila(OP, REC, ACT, 999, "F")
    planta.fila("51000", REC, "D-TIR-L", 999, "F")
    assert planta.cerrar("FINAL", 900) == 400


def test_f_improductiva_solo_su_evento(planta):
    """D-11: cada F de un improductivo suma solo su evento, no el histórico del motivo en la máquina."""
    imp = {"num_op": "12345", "actividad": "COMIDA"}
    planta.cerrar("FINAL", 10, **imp)                                  # evento 1
    planta.cerrar("FINAL", 4, **imp)                                   # evento 2: frontera = F anterior
    planta.cerrar("FINAL", 7000, num_op="51000", actividad="D-TIR-L")  # otra actividad en la máquina
    planta.fila("12345", REC, "COMIDA", 5, "MT")                       # MT histórico (antes de D-14)
    assert planta.cerrar("FINAL", 8, **imp) == 3                       # evento 3: 8 − 5
    assert planta.filas_f(num_op="12345", actividad="COMIDA") == [10, 4, 8]  # 8 = 5 + 3


# N-1 (4c-2): ramas de robustez de la frontera del evento improductivo (_construir_query_agregado_final).
# Con D-14 solo importan con filas históricas o si falló el INSERT de la F anterior (R-01).
IMP = {"num_op": "12345", "actividad": "COMIDA"}


def test_f_improductiva_sin_f_anterior_la_corta_otra_actividad(planta):
    """Evento anterior sin su F (INSERT fallido): la fila de otra actividad en la máquina es la frontera."""
    planta.fila("12345", REC, "COMIDA", 10, None)                      # FINAL anterior, sin F
    planta.cerrar("FINAL", 7000, num_op="51000", actividad="D-TIR-L")  # otra actividad en la máquina
    assert planta.cerrar("FINAL", 8, **IMP) == 8
    assert planta.filas_f(**IMP) == [8]                                # no 18


def test_f_de_otra_actividad_no_es_frontera_del_evento(planta):
    """Una 'F' de otra clave en la máquina no corta el evento improductivo (solo sus filas de operario)."""
    planta.cerrar("FINAL", 10, **IMP)                                  # evento 1 (con su F)
    planta.fila("12345", REC, "COMIDA", 5, "MT")                       # MT histórico del evento 2
    planta.fila("51000", REC, "D-TIR-L", 999, "F")                     # F suelta de otra clave
    assert planta.cerrar("FINAL", 8, **IMP) == 3
    assert planta.filas_f(**IMP) == [10, 8]                            # 8 = 5 + 3, no 3


def test_f_improductiva_ignora_el_mismo_motivo_en_otra_maquina(planta):
    """La frontera del evento solo mira la máquina del cierre: el mismo motivo en otra máquina no corta."""
    planta.fila("12345", REC, "COMIDA", 5, "MT")                       # MT histórico en PEG CAJ2
    planta.cerrar("FINAL", 50, recurso="PEG CAJ3", **IMP)              # mismo motivo en otra máquina
    assert planta.cerrar("FINAL", 8, **IMP) == 3
    assert planta.filas_f(**IMP) == [8]                                # 5 + 3; la F de PEG CAJ3 no entra
    assert planta.filas_f(recurso="PEG CAJ3", **IMP) == [50]


def test_md_historico_de_improductivo_es_frontera_del_evento(planta):
    """Un MD histórico del motivo en la máquina (antes de D-14) cierra el evento anterior."""
    planta.fila("12345", REC, "COMIDA", 7, "MD")
    assert planta.cerrar("FINAL", 8, **IMP) == 8
    assert planta.filas_f(**IMP) == [8]                                # no 15


@pytest.mark.parametrize("tipo", ["MD", "MT"])
def test_improductivo_solo_final_sin_efectos(bd, escritura_habilitada, cliente, tipo):
    """D-14: MD o MT de un improductivo se rechaza antes de leer, publicar o escribir; la API responde 409."""
    marcaje = {"numOp": "12345", "recurso": REC, "actividad": "COMIDA", "cantidad": "12345",
               "username": "M1", "topic": f"{MAC}-OP", "mac": MAC}
    r = ejecutar_cierre_marcaje_real(marcaje, tipo, 0, pausa_improductiva=(tipo == "MD"))
    assert r == {"ok": False, "modo": "TIPO_CIERRE_NO_PERMITIDO",
                 "mensaje": "Los marcajes improductivos solo se pueden cerrar como trabajo finalizado."}
    respuesta = cliente.post("/api/marcajes/ejecutar-cierre-real",
                                     json={"marcaje": marcaje, "tipo_cierre": tipo, "total_usuario": 0})
    assert respuesta.status_code == 409 and respuesta.json()["detail"]["modo"] == "TIPO_CIERRE_NO_PERMITIDO"
    assert bd.eventos == []  # sin SQL ni MQTT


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
