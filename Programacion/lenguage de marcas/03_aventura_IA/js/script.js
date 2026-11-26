// =====================================================
//  Órbita Silenciosa · funciones de la aventura
// =====================================================

// Va a otra página de la aventura
function irA(pagina) {
    window.location.href = pagina;
}

// Muestra un mensaje en el párrafo con id "mensaje"
function mostrarMensaje(texto, tipo) {
    let mensaje = document.getElementById("mensaje");
    mensaje.innerHTML = texto;
    mensaje.className = "mensaje " + (tipo || "");
    // Reinicia la animación para que se note cada mensaje
    mensaje.style.animation = "none";
    mensaje.offsetHeight;
    mensaje.style.animation = "";
}

// Pasa el texto a minúsculas, quita tildes, artículos y espacios
function normalizar(texto) {
    return texto
        .toLowerCase()
        .normalize("NFD")
        .replace(/[̀-ͯ]/g, "")
        .trim()
        .replace(/^(el|la|los|las|un|una)\s+/, "")
        .replace(/[¿?¡!.]/g, "")
        .trim();
}

// ---------- Botones de opción (radio) ----------
function elegirRadio() {
    let opciones = document.getElementsByName("opcion");

    for (let i = 0; i < opciones.length; i++) {
        if (opciones[i].checked) {
            irA(opciones[i].value);
            return;
        }
    }
    mostrarMensaje("Primero tienes que elegir una opción.", "aviso");
}

// ---------- Lista desplegable ----------
function elegirLista() {
    let pagina = document.getElementById("lista").value;

    if (pagina == "") {
        mostrarMensaje("Primero tienes que elegir una acción del menú.", "aviso");
    } else {
        irA(pagina);
    }
}

// ---------- Acertijos con caja de texto (3 intentos) ----------
let intentos = 0;

function comprobarRespuesta(correctas, paginaBien, paginaMal) {
    let respuesta = normalizar(document.getElementById("respuesta").value);

    if (respuesta == "") {
        mostrarMensaje("Escribe una respuesta antes de enviarla.", "aviso");
        return;
    }

    if (correctas.indexOf(respuesta) != -1) {
        mostrarMensaje("ACCESO CONCEDIDO", "ok");
        setTimeout(function () { irA(paginaBien); }, 900);
        return;
    }

    intentos = intentos + 1;
    if (intentos >= 3) {
        mostrarMensaje("ACCESO DENEGADO. Sin intentos.", "error");
        setTimeout(function () { irA(paginaMal); }, 1200);
    } else {
        mostrarMensaje("Respuesta incorrecta. Intentos que te quedan: " + (3 - intentos), "error");
        document.getElementById("respuesta").select();
    }
}

// ---------- Cuenta atrás ----------
function iniciarCuentaAtras(segundos, paginaFin) {
    let cuenta = document.getElementById("cuenta");
    let quedan = segundos;

    let reloj = setInterval(function () {
        quedan = quedan - 1;
        cuenta.innerHTML = quedan;
        if (quedan <= 3) {
            cuenta.parentNode.classList.add("urgente");
        }
        if (quedan <= 0) {
            clearInterval(reloj);
            irA(paginaFin);
        }
    }, 1000);
}

// ---------- Reactor (barra deslizante) ----------
function actualizarReactor(valor) {
    document.getElementById("valor").innerHTML = valor;
    let nivel = document.getElementById("nivel");
    nivel.style.width = valor + "%";

    if (valor > 90) {
        nivel.style.background = "linear-gradient(90deg, #ff8a3d, #ff1f4b)";
    } else if (valor >= 70 && valor <= 80) {
        nivel.style.background = "linear-gradient(90deg, #48e5ff, #7dffb2)";
    } else {
        nivel.style.background = "linear-gradient(90deg, #48e5ff, #ffb347)";
    }
}

let intentosReactor = 0;

function comprobarReactor(minimo, maximo, paginaBien, paginaMal) {
    let valor = Number(document.getElementById("refrigerante").value);

    if (valor >= minimo && valor <= maximo) {
        mostrarMensaje("Núcleo estable. Energía redirigida al hangar.", "ok");
        setTimeout(function () { irA(paginaBien); }, 1200);
    } else if (valor > 90) {
        irA(paginaMal);
    } else {
        intentosReactor = intentosReactor + 1;
        if (intentosReactor >= 3) {
            irA(paginaMal);
        } else if (valor < minimo) {
            mostrarMensaje("Refrigerante insuficiente: el núcleo sigue inestable. Intentos: " + (3 - intentosReactor), "error");
        } else {
            mostrarMensaje("Demasiado refrigerante: la temperatura sube. Intentos: " + (3 - intentosReactor), "error");
        }
    }
}

// ---------- Secuencia ordenada (2 intentos) ----------
let intentosSecuencia = 0;

function comprobarSecuencia(correcta, paginaBien, paginaMal) {
    let elegida = [
        document.getElementById("paso1").value,
        document.getElementById("paso2").value,
        document.getElementById("paso3").value
    ];

    if (elegida.indexOf("") != -1) {
        mostrarMensaje("Tienes que completar los tres pasos.", "aviso");
        return;
    }

    if (elegida.join() == correcta.join()) {
        mostrarMensaje("Secuencia correcta. Abriendo compuerta…", "ok");
        setTimeout(function () { irA(paginaBien); }, 1200);
    } else {
        intentosSecuencia = intentosSecuencia + 1;
        if (intentosSecuencia >= 2) {
            irA(paginaMal);
        } else {
            mostrarMensaje("¡ERROR DE SECUENCIA! Último intento.", "error");
        }
    }
}

// ---------- Mapa de imagen ----------
// Cambia la imagen al pasar el ratón y reescala las coordenadas si la imagen se encoge
function prepararMapa() {
    let mapa = document.getElementById("mapa");
    if (!mapa) return;

    let original = mapa.getAttribute("src");
    let areas = document.querySelectorAll("area");
    let zona = document.getElementById("zona");

    for (let i = 0; i < areas.length; i++) {
        let area = areas[i];
        area.dataset.coords = area.getAttribute("coords");

        area.addEventListener("mouseover", function () {
            mapa.src = area.dataset.hover;
            zona.innerHTML = area.alt;
        });
        area.addEventListener("mouseout", function () {
            mapa.src = original;
            zona.innerHTML = "ninguno";
        });
    }

    function escalar() {
        let factor = mapa.clientWidth / 800;
        for (let i = 0; i < areas.length; i++) {
            let numeros = areas[i].dataset.coords.split(",");
            let nuevas = numeros.map(function (n) { return Math.round(n * factor); });
            areas[i].setAttribute("coords", nuevas.join(","));
        }
    }

    escalar();
    window.addEventListener("resize", escalar);
    mapa.addEventListener("load", escalar);
}

// ---------- Registro de finales (se guardan en el navegador) ----------
function leerFinales() {
    try {
        return JSON.parse(localStorage.getItem("orbita-finales")) || [];
    } catch (e) {
        return [];
    }
}

function registrarFinal(numero) {
    let finales = leerFinales();
    if (finales.indexOf(numero) == -1) {
        finales.push(numero);
    }
    try {
        localStorage.setItem("orbita-finales", JSON.stringify(finales));
    } catch (e) {
        // Si el navegador no deja guardar, no pasa nada
    }
}

function pintarFinales() {
    let finales = leerFinales();
    let huecos = document.querySelectorAll(".hueco");

    for (let i = 0; i < huecos.length; i++) {
        let numero = Number(huecos[i].dataset.final);
        if (finales.indexOf(numero) != -1) {
            huecos[i].classList.add("descubierto");
            huecos[i].querySelector(".nombre").innerHTML = huecos[i].dataset.nombre;
        }
    }
    document.getElementById("contador").innerHTML = finales.length + " / " + huecos.length;
}

function borrarFinales() {
    try {
        localStorage.removeItem("orbita-finales");
    } catch (e) { }
    location.reload();
}

prepararMapa();
