const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

// app.js actúa sobre la página al cargarse: aquí solo se ejecuta el bloque de selección de máquina, con un DOM mínimo.
const codigo = fs.readFileSync(path.join(__dirname, "../../static/js/app.js"), "utf8").replace(/\r\n/g, "\n");
const bloque = codigo.slice(codigo.indexOf("let turnoSeleccion = 0;"), codigo.indexOf("function renderSimulacionMarcaje"));
const funcion = (nombre) => codigo.match(new RegExp(`^(?:async )?function ${nombre}\\([\\s\\S]*?^}$`, "m"))[0];
const otras = ["identificarUsuario", "prepararTirajeMismaOrdenDespuesArreglo", "prepararCierreDesdeMarcaje"].map(funcion).join("\n");

function crearElemento() {
    const elemento = {
        value: "", textContent: "", disabled: false, hijos: [], _html: "", oculto: true, focus() {},
        classList: {
            add(clase) { if (clase === "hidden") elemento.oculto = true; },
            remove(clase) { if (clase === "hidden") elemento.oculto = false; },
        },
        appendChild(hijo) {
            this.hijos.push(hijo);
            if (hijo.selected) this.value = hijo.value;
        },
    };
    Object.defineProperty(elemento, "innerHTML", {
        get() { return this._html; },
        set(html) { this._html = html; this.hijos = []; },
    });
    return elemento;
}

/** Pantalla con un operario identificado. Cada petición queda en `peticiones` hasta que la prueba la responde. */
function pantalla() {
    const elementos = {};
    const peticiones = [];
    const document = { getElementById: (id) => (elementos[id] ??= crearElemento()), createElement: crearElemento };
    const contexto = vm.createContext({
        document, log() {}, activarPaso() {}, Swal: { fire: async () => ({ isConfirmed: true }) },
        console: { error() {} }, escaparHtml: String, renderMarcajesActivos() {}, mostrarPanelCierreMarcajeUsuario() {},
        pintarSelectorMaquina() {}, etiquetaMaquinaHtml: (_select, codigo) => codigo, // su dibujo se prueba en el navegador
        elegirOtParaInicio: async () => ({ numeroOt: null }),
        iniciarMarcajeRealConOt: (cuerpo) => new Promise((responder) => peticiones.push({ url: "iniciar", cuerpo, responder })),
        postJson: (url, cuerpo) => new Promise((responder, fallar) => peticiones.push({ url, cuerpo, responder, fallar })),
    });
    vm.runInContext(`let usuarioActual = { code: "M0004" }, ordenActual = null, recursoActual = null, actividadesActuales = [],
        ultimaSimulacionMarcaje = null, marcajeActivoUsuario = null, relevoMtPendiente = null;\n${bloque}\n${otras}`, contexto);
    const $ = document.getElementById;
    $("numOp").value = "70104";
    const elegir = (maquina) => {
        $("recursoSelect").value = maquina;
        return vm.runInContext("cargarActividadesPorRecurso()", contexto);
    };
    const actividades = () => $("actividades").hijos.map((boton) => boton.innerHTML.match(/<small>(.*?)</)[1]);
    return { $, peticiones, elegir, actividades, ejecutar: (js) => vm.runInContext(js, contexto) };
}

const RECURSOS = ["ACABADO 1", "PRENSA 2"].map((c) => ({ codigo: c, nombre: c }));
const respuestaOp = (recurso_usuario) => ({
    orden: { num_op: "70104", descripcion: "CAJA", cantidad: 1 }, recursos: RECURSOS, recurso_usuario, actividades_sugeridas: [],
});

test("pulsar dos veces Buscar OP hace una sola consulta y el botón se recupera", async () => {
    const p = pantalla();
    const primera = p.ejecutar("buscarOp()");
    await p.ejecutar("buscarOp()");
    assert.equal(p.peticiones.length, 1);
    assert.equal(p.$("btnBuscarOp").disabled, true);
    p.peticiones[0].responder(respuestaOp("PRENSA 2"));
    await primera;
    assert.equal(p.$("btnBuscarOp").disabled, false);
    assert.equal(p.$("recursoSelect").value, "PRENSA 2");
});

test("una búsqueda atrasada no cambia la máquina elegida", async () => {
    const p = pantalla();
    const atrasada = p.ejecutar("consultarOp()");
    const vigente = p.ejecutar("consultarOp()");
    p.peticiones[1].responder(respuestaOp("PRENSA 2"));
    await vigente;
    const eleccion = p.elegir("ACABADO 1");
    p.peticiones[2].responder({ actividades: [{ codigo: "D-ACA", nombre: "Acabado" }] });
    await eleccion;
    p.peticiones[0].responder(respuestaOp("PRENSA 2"));
    await atrasada;
    assert.equal(p.$("recursoSelect").value, "ACABADO 1");
    assert.equal(p.ejecutar("recursoActual"), "ACABADO 1");
    assert.deepEqual(p.actividades(), ["D-ACA"]);
});

test("al cambiar rápido de máquina solo se muestran las actividades de la última", async () => {
    const p = pantalla();
    p.ejecutar(`ordenActual = { num_op: "70104" }`);
    const primera = p.elegir("PRENSA 2");
    const segunda = p.elegir("ACABADO 1");
    p.peticiones[1].responder({ actividades: [{ codigo: "D-ACA", nombre: "Acabado" }] });
    p.peticiones[0].responder({ actividades: [{ codigo: "D-TIR-2", nombre: "Tiraje" }] });
    await Promise.all([primera, segunda]);
    assert.deepEqual(p.actividades(), ["D-ACA"]);
});

test("sin máquina sugerida no aparece ninguna elegida", async () => {
    const p = pantalla();
    const busqueda = p.ejecutar("buscarOp()");
    p.peticiones[0].responder(respuestaOp(""));
    await busqueda;
    assert.equal(p.$("recursoSelect").value, "");
    assert.match(p.$("actividades").innerHTML, /Seleccione la máquina/);
});

const pausa = () => new Promise(setImmediate);

/** Pantalla con la OP 70104, PRENSA 2 y su actividad ya a la vista. */
async function pantallaConActividad() {
    const p = pantalla();
    const busqueda = p.ejecutar("buscarOp()");
    p.peticiones.shift().responder({ ...respuestaOp("PRENSA 2"), actividades_sugeridas: [{ codigo: "D-TIR-2", nombre: "Tiraje" }] });
    await busqueda;
    assert.deepEqual(p.actividades(), ["D-TIR-2"]);
    return p;
}

test("el tiraje tras un arreglo no muestra las actividades de la selección anterior", async () => {
    const p = await pantallaConActividad();
    const tiraje = p.ejecutar(`prepararTirajeMismaOrdenDespuesArreglo({ usuario: { code: "M0004" }, numOp: 70200, recurso: "ACABADO 1" })`);
    await pausa();
    assert.equal(p.peticiones[0].cuerpo.num_op, "70200");
    p.peticiones.shift().responder(respuestaOp("PRENSA 2"));
    await pausa();
    assert.equal(p.$("cardActividad").oculto, false);
    assert.equal(p.$("recursoSelect").value, "ACABADO 1");
    assert.deepEqual(p.actividades(), []);
    p.peticiones.shift().responder({ actividades: [{ codigo: "D-ACA", nombre: "Acabado" }] });
    await tiraje;
    assert.deepEqual(p.actividades(), ["D-ACA"]);
});

test("una búsqueda que responde tras iniciar el marcaje no reaparece", async () => {
    const p = await pantallaConActividad();
    const inicio = p.ejecutar(`seleccionarActividad({ codigo: "D-TIR-2", nombre: "Tiraje" })`);
    await pausa();
    const busqueda = p.ejecutar("buscarOp()");
    p.peticiones.find((x) => x.url === "iniciar").responder({});
    await inicio;
    p.peticiones.find((x) => x.url === "/api/op/buscar").responder(respuestaOp("PRENSA 2"));
    await busqueda;
    assert.equal(p.$("cardActividad").oculto, true);
    assert.equal(p.ejecutar("ordenActual"), null);
});

test("la búsqueda pendiente de un operario no bloquea ni libera la del siguiente", async () => {
    const p = pantalla();
    const primera = p.ejecutar("buscarOp()");
    p.$("codigoUsuario").value = "M0005";
    const identificacion = p.ejecutar("identificarUsuario()");
    p.peticiones[1].responder({ usuario: { code: "M0005" }, marcaje_activo: null });
    await identificacion;
    assert.equal(p.$("btnBuscarOp").disabled, false);
    const segunda = p.ejecutar("buscarOp()");
    assert.equal(p.peticiones[2].cuerpo.codigo_usuario, "M0005");
    p.peticiones[0].responder(respuestaOp("ACABADO 1"));
    await primera;
    assert.equal(p.$("btnBuscarOp").disabled, true);
    assert.equal(p.$("cardActividad").oculto, true);
    p.peticiones[2].responder(respuestaOp("PRENSA 2"));
    await segunda;
    assert.equal(p.$("btnBuscarOp").disabled, false);
    assert.equal(p.$("recursoSelect").value, "PRENSA 2");
});

test("un cierre SU / ADMIN descarta la búsqueda pendiente", async () => {
    const p = pantalla();
    const busqueda = p.ejecutar("buscarOp()");
    p.ejecutar(`prepararCierreDesdeMarcaje({ username: "M0001" })`);
    p.peticiones[0].responder(respuestaOp("PRENSA 2"));
    await busqueda;
    assert.equal(p.$("cardActividad").oculto, true);
});
