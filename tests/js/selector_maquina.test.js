// Ejecutar con: node --test "tests/js/*.test.js"
const test = require("node:test");
const assert = require("node:assert/strict");
globalThis.escaparHtml = require("../../static/js/cierre_validacion.js").escaparHtml; // en la página es global
const { etiquetaMaquinaHtml, maquinaDelOperario, ordenarMaquinas, filtrarMaquinas } = require("../../static/js/selector_maquina.js");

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
