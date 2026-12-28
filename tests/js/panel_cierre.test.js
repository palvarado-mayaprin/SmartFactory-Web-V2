const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

// app.js actúa sobre la página al cargarse: aquí solo se ejecuta la función del panel, con un DOM mínimo.
const codigo = fs.readFileSync(path.join(__dirname, "../../static/js/app.js"), "utf8").replace(/\r\n/g, "\n");
const funcion = codigo.match(/^function mostrarPanelCierreMarcajeUsuario\([\s\S]*?^}$/m)[0];

function abrirPanel(marcaje, { tipo, total }) {
    const elementos = {};
    const pasos = [];
    const document = {
        getElementById: (id) => (elementos[id] ??= {
            value: "",
            classList: { add() {}, remove: (clase) => pasos.push(`${id} -${clase}`), toggle() {} },
            scrollIntoView: () => pasos.push(`${id} a la vista`),
            options: ["FINAL", "MD", "MT"].map((value) => ({ value, hidden: false, disabled: false })),
        }),
    };
    document.getElementById("tipoCierreMarcaje").value = tipo;
    document.getElementById("totalUsuarioCierre").value = total;
    document.getElementById("pliegosIncorrectosCierre").value = "3";
    vm.runInNewContext(`${funcion}\nmostrarPanelCierreMarcajeUsuario(marcaje);`, { document, marcaje, log() {} });
    return { ...elementos, pasos };
}

test("el panel no arrastra el tipo, el total ni los incorrectos del cierre anterior", () => {
    const panel = abrirPanel({ username: "M0001", numOp: "70101" }, { tipo: "MT", total: "10" });
    assert.equal(panel.tipoCierreMarcaje.value, "FINAL");
    assert.equal(panel.totalUsuarioCierre.value, "");
    assert.equal(panel.pliegosIncorrectosCierre.value, "0");
    assert.ok(panel.tipoCierreMarcaje.options.every((opcion) => !opcion.disabled));
});

test("un improductivo sigue admitiendo solo FINAL", () => {
    const panel = abrirPanel({ username: "M0001", numOp: "12345" }, { tipo: "MD", total: "10" });
    assert.equal(panel.tipoCierreMarcaje.value, "FINAL");
    assert.deepEqual(panel.tipoCierreMarcaje.options.map((opcion) => opcion.disabled), [false, true, true]);
});

test("el panel se muestra y después se lleva a la vista", () => {
    const { pasos } = abrirPanel({ username: "M0001", numOp: "70101" }, { tipo: "FINAL", total: "" });
    assert.deepEqual(pasos, ["cardCerrarMarcajeUsuario -hidden", "cardCerrarMarcajeUsuario a la vista"]);
});
