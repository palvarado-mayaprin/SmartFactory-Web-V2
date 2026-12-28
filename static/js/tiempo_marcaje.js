/*
 * Tiempo transcurrido desde la apertura de un marcaje (v20.30).
 * Lógica pura, sin efectos al cargar: se usa desde app.js y se prueba con
 * `node --test "tests/js/*.test.js"`.
 */

/**
 * Texto para el operario: «6 min», «2 h 15 min», «1 d 3 h».
 * @param {string|null|undefined} fechaInicio "AAAA-MM-DD HH:MM:SS", hora local de la planta
 * @param {Date} [ahora]
 * @returns {string} «Sin hora» si no se conoce la apertura (abierto antes de v20.30)
 */
function textoTiempoAbierto(fechaInicio, ahora = new Date()) {
    const inicio = fechaInicio ? new Date(String(fechaInicio).replace(" ", "T")) : null;
    if (!inicio || Number.isNaN(inicio.getTime())) {
        return "Sin hora";
    }

    // El reloj de la PC puede ir algo atrasado respecto al servidor: nunca se muestra negativo.
    const minutos = Math.max(0, Math.floor((ahora - inicio) / 60000));
    const horas = Math.floor(minutos / 60);

    if (minutos < 1) return "Menos de 1 min";
    if (horas < 1) return `${minutos} min`;
    if (horas < 24) return `${horas} h ${minutos % 60} min`;
    return `${Math.floor(horas / 24)} d ${horas % 24} h`;
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = { textoTiempoAbierto };
}
