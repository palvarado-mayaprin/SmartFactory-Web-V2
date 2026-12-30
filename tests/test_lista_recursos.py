"""Lista de máquinas en memoria de «Buscar OP» (v20.32, services/ordenes_service.py::ListaRecursos)."""
import threading
from concurrent.futures import Future, ThreadPoolExecutor

import pytest

import services.ordenes_service as ordenes

LISTA = r"SELECT DISTINCT act.act_cc"
ESPERA_S = 5


@pytest.fixture
def optimus(bd):
    bd.responder(r"FROM staf", [("M1", "OPERARIO UNO", "PRENSA 1")], origen="optimus1")
    bd.responder(r"FROM job200", lambda _sql, params: [(int(params[0]), "N", "N", "0", "CAJA", 1000)], origen="optimus1")
    return bd


def _buscar(cliente, op="51151"):
    r = cliente.post("/api/op/buscar", json={"num_op": op, "codigo_usuario": "M1"})
    assert r.status_code == 200
    return r.json()


def _consultas(bd):
    return sum("SELECT DISTINCT act.act_cc" in s for s in bd.sql("optimus1"))


def _esperar_carga():
    carga = ordenes.lista_recursos._carga
    if carga is not None:
        carga.exception(timeout=ESPERA_S)


def _caducar():
    ordenes.lista_recursos._vence = 0.0


def test_varias_op_consultan_la_lista_una_sola_vez(cliente, optimus):
    optimus.responder(LISTA, [("PRENSA 1", "Prensa 1"), ("ACABADO 1", "Acabado 1")])
    primera, segunda = _buscar(cliente, "51151"), _buscar(cliente, "51152")
    assert primera["recursos"] == segunda["recursos"] == [
        {"codigo": "ACABADO 1", "nombre": "Acabado 1"}, {"codigo": "PRENSA 1", "nombre": "Prensa 1"}]
    assert segunda["orden"]["num_op"] == "51152"
    assert segunda["recurso_usuario"] == "PRENSA 1"
    assert _consultas(optimus) == 1


def test_op_usuario_y_actividades_se_consultan_siempre(cliente, optimus):
    """Solo se guarda la lista de máquinas: el estado de la OP nunca sale de memoria."""
    optimus.responder(LISTA, [("PRENSA 1", "Prensa 1")])
    _buscar(cliente)
    optimus.eventos.clear()
    _buscar(cliente)
    consultas = optimus.sql("optimus1")
    assert len(consultas) == 3
    assert ["FROM job200" in consultas[0], "FROM staf" in consultas[1], "act.act_name" in consultas[2]] == [True] * 3


def test_caducada_responde_sin_esperar_y_se_renueva(cliente, optimus):
    permiso = threading.Event()
    filas = [("PRENSA 1", "Prensa 1")]

    def responder(_sql, _params):
        if _consultas(optimus) > 1:
            assert permiso.wait(ESPERA_S)
            return [*filas, ("PRENSA 2", "Prensa 2")]
        return filas

    optimus.responder(LISTA, responder)
    _buscar(cliente)
    _caducar()
    # Optimus sigue ocupado con la renovación y aun así las dos búsquedas responden.
    assert len(_buscar(cliente)["recursos"]) == len(_buscar(cliente)["recursos"]) == 1
    assert _consultas(optimus) == 2

    permiso.set()
    _esperar_carga()
    assert len(_buscar(cliente)["recursos"]) == 2
    assert _consultas(optimus) == 2


@pytest.mark.parametrize("fallo", [None, [], RuntimeError("sin red")])
def test_si_la_renovacion_falla_se_conserva_la_lista(cliente, optimus, fallo):
    respuestas = [[("PRENSA 1", "Prensa 1")], fallo]

    def responder(_sql, _params):
        r = respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    optimus.responder(LISTA, responder)
    _buscar(cliente)
    _caducar()
    _buscar(cliente)
    _esperar_carga()
    assert respuestas == []
    assert ordenes.lista_recursos._lista == [{"codigo": "PRENSA 1", "nombre": "Prensa 1"}]


def test_un_error_inicial_no_se_guarda(cliente, optimus):
    respuestas = [None, [("PRENSA 1", "Prensa 1")]]
    optimus.responder(LISTA, lambda _sql, _params: respuestas.pop(0))
    assert _buscar(cliente)["recursos"] == []  # igual que antes de v20.32 (R-03)
    assert len(_buscar(cliente)["recursos"]) == 1


def test_busquedas_simultaneas_comparten_la_consulta(optimus):
    permiso = threading.Event()

    def responder(_sql, _params):
        assert permiso.wait(ESPERA_S)
        return [("PRENSA 1", "Prensa 1")]

    optimus.responder(LISTA, responder)
    ordenes.lista_recursos.precargar()
    with ThreadPoolExecutor(4) as hilos:
        pendientes = [hilos.submit(ordenes.lista_recursos.obtener) for _ in range(4)]
        permiso.set()
        assert all(len(p.result(ESPERA_S)) == 1 for p in pendientes)
    assert _consultas(optimus) == 1


def test_el_arranque_precarga_la_lista(optimus, monkeypatch):
    import main

    monkeypatch.setattr(main, "lista_recursos", ordenes.lista_recursos)
    optimus.responder(LISTA, [("PRENSA 1", "Prensa 1")])
    main.precargar_lista_de_maquinas()
    _esperar_carga()
    assert ordenes.lista_recursos._lista


def test_una_carga_colgada_no_bloquea_las_busquedas(cliente, optimus, monkeypatch):
    """H-1 de la revisión: conexión perdida a mitad de la primera carga."""
    monkeypatch.setattr(ordenes.ListaRecursos, "LIMITE_CARGA_S", 0.2)
    liberar = threading.Event()

    def responder(_sql, _params):
        if _consultas(optimus) == 1:
            liberar.wait(ESPERA_S)
            return [("VIEJA", "Vieja")]
        return [("PRENSA 1", "Prensa 1")]

    optimus.responder(LISTA, responder)
    r = cliente.post("/api/op/buscar", json={"num_op": "51151", "codigo_usuario": "M1"})
    assert r.status_code == 400
    assert "tardando demasiado" in r.json()["detail"]

    assert _buscar(cliente)["recursos"] == [{"codigo": "PRENSA 1", "nombre": "Prensa 1"}]
    assert _consultas(optimus) == 2
    liberar.set()


def test_una_renovacion_colgada_se_reintenta(cliente, optimus, monkeypatch):
    liberar = threading.Event()

    def responder(_sql, _params):
        if _consultas(optimus) == 2:
            liberar.wait(ESPERA_S)
        return [("PRENSA 1", "Prensa 1")]

    optimus.responder(LISTA, responder)
    _buscar(cliente)
    _caducar()
    _buscar(cliente)
    colgada = ordenes.lista_recursos._carga
    ordenes.lista_recursos._limite_carga = 0.0
    assert len(_buscar(cliente)["recursos"]) == 1
    _esperar_carga()
    assert _consultas(optimus) == 3

    # La carga perdida, si al final termina, no borra el registro de otra en curso.
    nueva = ordenes.lista_recursos._carga = Future()
    liberar.set()
    colgada.result(ESPERA_S)
    assert ordenes.lista_recursos._carga is nueva


def test_si_no_se_puede_crear_el_hilo_se_reintenta(cliente, optimus, monkeypatch):
    """H-2 a: tampoco debe impedir el arranque."""
    optimus.responder(LISTA, [("PRENSA 1", "Prensa 1")])

    class SinHilos:
        def __init__(self, **_k):
            pass

        def start(self):
            raise RuntimeError("can't start new thread")

    with monkeypatch.context() as m:
        m.setattr(ordenes, "Thread", SinHilos)
        ordenes.lista_recursos.precargar()
        with pytest.raises(RuntimeError):
            ordenes.lista_recursos.obtener()
    assert len(_buscar(cliente)["recursos"]) == 1

    _caducar()
    with monkeypatch.context() as m:
        m.setattr(ordenes, "Thread", SinHilos)
        assert len(ordenes.lista_recursos.obtener()) == 1  # con lista, se sigue trabajando


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_si_falla_el_print_la_carga_se_libera(cliente, optimus, monkeypatch):
    """H-2 b: p. ej., consola cerrada."""
    respuestas = [RuntimeError("sin red"), [("PRENSA 1", "Prensa 1")]]

    def responder(_sql, _params):
        r = respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    def print_roto(*_a, **_k):
        raise OSError("consola cerrada")

    optimus.responder(LISTA, responder)
    monkeypatch.setattr(ordenes, "print", print_roto, raising=False)
    with pytest.raises(RuntimeError, match="sin red"):
        ordenes.lista_recursos.obtener()
    assert len(_buscar(cliente)["recursos"]) == 1
