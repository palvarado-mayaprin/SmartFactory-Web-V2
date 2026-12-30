// Ejecutar con: node --test "tests/js/*.test.js"
const test = require("node:test");
const assert = require("node:assert/strict");
globalThis.escaparHtml = require("../../static/js/cierre_validacion.js").escaparHtml; // en la página es global
const { pintarSelectorMaquina, etiquetaMaquinaHtml, maquinaDelOperario, ordenarMaquinas, filtrarMaquinas } = require("../../static/js/selector_maquina.js");

const MAQUINAS = [
    { codigo: "CAL LASER", nombre: "Caladora Láser Taller TRQ" },
    { codigo: "DOB 10", nombre: "Dobladora 10" },
    { codigo: "DOB 2", nombre: "Dobladora 2" },
    { codigo: "ACM", nombre: "Acabados Manuales" },
];
const codigos = (maquinas) => maquinas.map((maquina) => maquina.codigo);

test("ordena por nombre, con los números en su orden natural", () => {
    assert.deepEqual(codigos(ordenarMaquinas(MAQUINAS, "")), ["ACM", "CAL LASER", "DOB 2", "DOB 10"]);
});

test("la sugerida va primero y es la única marcada", () => {
    const orden = ordenarMaquinas(MAQUINAS, "DOB 10");
    assert.deepEqual(codigos(orden), ["DOB 10", "ACM", "CAL LASER", "DOB 2"]);
    assert.deepEqual(orden.map((maquina) => maquina.sugerida), [true, false, false, false]);
});

test("señala las máquinas con el mismo nombre, sin perder ninguna", () => {
    const orden = ordenarMaquinas([...MAQUINAS, { codigo: "DOB 2B", nombre: "dobladora 2" }], "");
    assert.deepEqual(codigos(orden.filter((maquina) => maquina.repetido)), ["DOB 2", "DOB 2B"]);
    assert.equal(orden.length, 5);
});

test("busca por palabras sueltas, sin tildes ni mayúsculas, en el nombre o el código", () => {
    assert.deepEqual(codigos(filtrarMaquinas(MAQUINAS, "taller laser")), ["CAL LASER"]);
    assert.deepEqual(codigos(filtrarMaquinas(MAQUINAS, "ACM")), ["ACM"]);
    assert.deepEqual(codigos(filtrarMaquinas(MAQUINAS, "  ")), codigos(MAQUINAS));
    assert.deepEqual(filtrarMaquinas(MAQUINAS, "prensa"), []);
});

test("la máquina del operario es el código más largo contenido en su recurso", () => {
    assert.equal(maquinaDelOperario(["", "PEG CAJ3", "PEG CAJ3.2"], "PEG CAJ3.2"), "PEG CAJ3.2");
    assert.equal(maquinaDelOperario(["PEG CAJ3", "PEG CAJ3.2"], "PEG CAJ3"), "PEG CAJ3");
    assert.equal(maquinaDelOperario(["PEG CAJ3"], null), "");
});

test("el diálogo muestra el nombre de la máquina cuyo código se envía, escapado", () => {
    const select = { options: [{ value: "", textContent: "Seleccione la máquina" }, { value: "A", textContent: "Uno" }, { value: "B", textContent: "<b>Dos</b>" }] };
    assert.equal(etiquetaMaquinaHtml(select, "B"), '&lt;b&gt;Dos&lt;/b&gt; <small class="maquina-codigo">B</small>');
    assert.equal(etiquetaMaquinaHtml(select, "Z"), "Z");
    assert.equal(etiquetaMaquinaHtml(null, ""), "Sin recurso");
});

/** Lo mínimo del DOM que usa pintarSelectorMaquina. */
function crearElemento() {
    const oyentes = {};
    const clases = new Set();
    return {
        hijos: [], value: "", offsetLeft: 0,
        classList: {
            contains: (clase) => clases.has(clase),
            toggle: (clase, poner) => (poner ? clases.add(clase) : clases.delete(clase)),
        },
        setAttribute() {}, scrollIntoView() {}, focus() {},
        appendChild(hijo) { this.hijos.push(hijo); },
        append(...hijos) { this.hijos.push(...hijos); },
        replaceChildren(...hijos) { this.hijos = hijos; },
        querySelectorAll() { return this.hijos; },
        addEventListener: (tipo, accion) => { oyentes[tipo] = accion; },
        emitir: (tipo, datos) => oyentes[tipo]({ preventDefault() {}, ...datos }),
        click() { oyentes.click(); },
    };
}

test("con Enter se elige al soltar la tecla, una sola vez aunque se mantenga pulsada", () => {
    const raiz = crearElemento();
    globalThis.document = { getElementById: () => raiz, createElement: crearElemento };
    globalThis.window = { matchMedia: () => ({ matches: false }) };
    const elegidas = [];
    const select = {
        id: "s", value: "", options: MAQUINAS.map(({ codigo, nombre }) => ({ value: codigo, textContent: nombre })),
        dispatchEvent() { elegidas.push(this.value); this.value = ""; }, // como el tiempo improductivo
    };
    pintarSelectorMaquina(select, "");
    const [actual, panel] = raiz.hijos;
    const [buscador, lista] = panel.hijos;
    const enter = (target) => {
        panel.emitir("keydown", { key: "Enter", target, repeat: false });
        panel.emitir("keydown", { key: "Enter", target, repeat: true });
        const antes = elegidas.length;
        panel.emitir("keyup", { key: "Enter", target });
        return antes;
    };

    actual.click();
    enter(buscador);
    assert.deepEqual(elegidas, []); // con varias máquinas a la vista, no elige
    buscador.value = "laser";
    buscador.emitir("input");
    assert.equal(enter(buscador), 0);
    assert.deepEqual(elegidas, ["CAL LASER"]);

    actual.click();
    assert.equal(enter(lista.hijos[0]), 1);
    assert.deepEqual(elegidas, ["CAL LASER", "ACM"]);
});
