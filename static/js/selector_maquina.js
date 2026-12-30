/*
 * Selector visual de máquina (v20.31): el nombre es lo principal y el código queda en segundo plano.
 * El <select> original sigue en la página, oculto: guarda el código elegido y su `onchange` lanza el
 * mismo flujo de siempre. Aquí solo se dibuja la lista y se le devuelve la elección.
 * Se carga antes de app.js. La lógica pura se prueba con `node --test "tests/js/*.test.js"`.
 */

function normalizarTextoMaquina(texto) {
    return String(texto ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
}

/** El código más largo contenido en el recurso del operario: misma regla que buscar_orden_produccion (R-17). */
function maquinaDelOperario(codigos, recursoUsuario) {
    const recurso = String(recursoUsuario ?? "");
    return codigos.filter((codigo) => codigo && recurso.includes(codigo))
        .reduce((mejor, codigo) => (codigo.length > mejor.length ? codigo : mejor), "");
}

/**
 * Por nombre («Dobladora 2» antes que «Dobladora 10») y con la sugerida primero.
 * `repetido`: otra máquina se llama igual, así que el código es lo único que las distingue.
 */
function ordenarMaquinas(maquinas, sugerida) {
    const veces = new Map();
    for (const { nombre } of maquinas) {
        const clave = normalizarTextoMaquina(nombre);
        veces.set(clave, (veces.get(clave) || 0) + 1);
    }
    return maquinas
        .map(({ codigo, nombre }) => ({
            codigo,
            nombre,
            sugerida: Boolean(sugerida) && codigo === sugerida,
            repetido: veces.get(normalizarTextoMaquina(nombre)) > 1,
        }))
        .sort((a, b) => b.sugerida - a.sugerida
            || a.nombre.localeCompare(b.nombre, "es", { numeric: true, sensitivity: "base" })
            || a.codigo.localeCompare(b.codigo, "es", { numeric: true }));
}

/** Coincide si aparecen todas las palabras, en cualquier orden, en el nombre o el código. Sin tildes ni mayúsculas. */
function filtrarMaquinas(maquinas, busqueda) {
    const palabras = normalizarTextoMaquina(busqueda).split(/\s+/).filter(Boolean);
    return maquinas.filter(({ codigo, nombre }) => {
        const texto = normalizarTextoMaquina(`${nombre} ${codigo}`);
        return palabras.every((palabra) => texto.includes(palabra));
    });
}

/** Máquina para los diálogos de confirmación. Se busca por el código que se envía: el nombre siempre es el suyo. */
function etiquetaMaquinaHtml(select, codigo) {
    const nombre = Array.from(select?.options || []).find((opcion) => opcion.value === codigo)?.textContent || codigo;
    const detalle = nombre === codigo ? "" : ` <small class="maquina-codigo">${escaparHtml(codigo)}</small>`;
    return `${escaparHtml(nombre || "Sin recurso")}${detalle}`;
}

function crearElementoMaquina(etiqueta, clase, texto = "") {
    const elemento = document.createElement(etiqueta);
    elemento.className = clase;
    elemento.textContent = texto;
    return elemento;
}

function ponerNombreYCodigo(boton, { codigo, nombre, repetido }) {
    boton.appendChild(crearElementoMaquina("span", "maquina-nombre", nombre));
    if (codigo && codigo !== nombre) {
        boton.appendChild(crearElementoMaquina("span", repetido ? "maquina-codigo maquina-codigo-necesario" : "maquina-codigo", codigo));
    }
}

/** Dibuja el selector de `select` en el contenedor `<id del select>Visual`. Se llama cada vez que cambian sus opciones. */
function pintarSelectorMaquina(select, sugerida) {
    const raiz = document.getElementById(`${select.id}Visual`);
    const maquinas = ordenarMaquinas(
        Array.from(select.options).filter((opcion) => opcion.value).map((opcion) => ({ codigo: opcion.value, nombre: opcion.textContent })),
        sugerida
    );

    const actual = crearElementoMaquina("button", "maquina-actual");
    actual.type = "button";
    const panel = crearElementoMaquina("div", "maquina-panel hidden");
    const buscador = crearElementoMaquina("input", "maquina-buscador");
    buscador.type = "text";
    buscador.autocomplete = "off";
    buscador.placeholder = "Escriba parte del nombre de la máquina";
    buscador.setAttribute("aria-label", "Buscar máquina");
    const lista = crearElementoMaquina("div", "maquina-lista");
    panel.append(buscador, lista);
    raiz.replaceChildren(actual, panel);

    let enterEn = null; // dónde se pulsó Enter

    function mostrarActual() {
        const elegida = maquinas.find((maquina) => maquina.codigo === select.value);
        actual.replaceChildren();
        actual.classList.toggle("maquina-sin-elegir", !elegida);
        ponerNombreYCodigo(actual, elegida || { codigo: "", nombre: "Seleccione la máquina" });
    }

    function abrir(abierto) {
        panel.classList.toggle("hidden", !abierto);
        actual.setAttribute("aria-expanded", String(abierto));
        if (!abierto) return;
        buscador.value = "";
        mostrarLista();
        // En pantalla táctil no se enfoca: el teclado taparía la lista.
        if (window.matchMedia("(pointer: fine)").matches) buscador.focus({ preventScroll: true });
        panel.scrollIntoView({ block: "nearest" });
    }

    function elegir(codigo) {
        const cambia = codigo !== select.value;
        abrir(false);
        actual.focus();
        if (cambia) {
            select.value = codigo;
            select.dispatchEvent(new Event("change"));
        }
        // Después del evento: el tiempo improductivo vacía el select en cuanto lee la máquina.
        mostrarActual();
    }

    function mostrarLista() {
        const visibles = filtrarMaquinas(maquinas, buscador.value);
        lista.replaceChildren(...visibles.map((maquina) => {
            const boton = crearElementoMaquina("button", "maquina-opcion");
            boton.type = "button";
            boton.setAttribute("aria-pressed", String(maquina.codigo === select.value));
            ponerNombreYCodigo(boton, maquina);
            if (maquina.sugerida) boton.appendChild(crearElementoMaquina("span", "maquina-sugerida", "Sugerida"));
            boton.addEventListener("click", () => elegir(maquina.codigo));
            return boton;
        }));
        if (!visibles.length) {
            lista.appendChild(crearElementoMaquina("p", "maquina-sin-resultados", "Ninguna máquina coincide. Pruebe con otra palabra."));
        }
        lista.scrollTop = 0;
    }

    actual.addEventListener("click", () => abrir(panel.classList.contains("hidden")));
    buscador.addEventListener("input", mostrarLista);
    panel.addEventListener("keydown", (evento) => {
        const botones = [...lista.querySelectorAll("button")];
        if (evento.key === "Escape") {
            abrir(false);
            actual.focus();
        } else if (evento.key === "Enter") {
            // Se elige al soltar: con la tecla mantenida, su repetición aceptaría también la confirmación.
            evento.preventDefault();
            if (!evento.repeat) enterEn = evento.target;
        } else if (evento.key === "ArrowDown" || evento.key === "ArrowUp") {
            evento.preventDefault();
            // Misma columna: la lista puede tener varias.
            const enfocada = document.activeElement;
            const columna = enfocada === buscador ? botones : botones.filter((boton) => boton.offsetLeft === enfocada.offsetLeft);
            const siguiente = columna.indexOf(enfocada) + (evento.key === "ArrowDown" ? 1 : -1);
            (siguiente < 0 ? buscador : columna[siguiente])?.focus();
        }
    });

    panel.addEventListener("keyup", (evento) => {
        if (evento.key !== "Enter" || evento.target !== enterEn) return;
        enterEn = null;
        const botones = lista.querySelectorAll("button");
        if (evento.target !== buscador) evento.target.click();
        else if (botones.length === 1) botones[0].click(); // con varias, Enter no elige por el operario
    });

    abrir(false);
    mostrarActual();
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = { pintarSelectorMaquina, etiquetaMaquinaHtml, maquinaDelOperario, ordenarMaquinas, filtrarMaquinas };
}
