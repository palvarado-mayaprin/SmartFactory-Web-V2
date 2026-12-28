const test = require("node:test");
const assert = require("node:assert");
const { textoTiempoAbierto } = require("../../static/js/tiempo_marcaje.js");

const AHORA = new Date("2026-01-15T10:20:00");

test("minutos, horas y días", () => {
    assert.equal(textoTiempoAbierto("2026-01-15 10:19:30", AHORA), "Menos de 1 min");
    assert.equal(textoTiempoAbierto("2026-01-15 10:14:00", AHORA), "6 min");
    assert.equal(textoTiempoAbierto("2026-01-15 09:20:00", AHORA), "1 h 0 min");
    assert.equal(textoTiempoAbierto("2026-01-15 08:05:00", AHORA), "2 h 15 min");
    assert.equal(textoTiempoAbierto("2026-01-14 07:20:00", AHORA), "1 d 3 h");
});

test("sin hora de apertura o con un texto inválido", () => {
    for (const valor of [null, undefined, "", "ayer"]) {
        assert.equal(textoTiempoAbierto(valor, AHORA), "Sin hora");
    }
});

test("reloj de la PC atrasado: nunca negativo", () => {
    assert.equal(textoTiempoAbierto("2026-01-15 10:25:00", AHORA), "Menos de 1 min");
});
