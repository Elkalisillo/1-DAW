// Va a otra página de la aventura
function irA(pagina) {
    window.location.href = pagina;
}

// Mira qué radio está marcado y va a la página que tiene en su value
function elegirRadio() {
    let opciones = document.getElementsByName("opcion");

    document.getElementById("mensaje").innerHTML = "Primero tienes que elegir una opción.";

    for (let i = 0; i < opciones.length; i++) {
        if (opciones[i].checked) {
            irA(opciones[i].value);
        }
    }
}

// Lee la opción elegida en la lista
function elegirLista() {
    let pagina = document.getElementById("lista").value;

    if (pagina == "") {
        document.getElementById("mensaje").innerHTML = "Primero tienes que elegir una opción.";
    } else {
        irA(pagina);
    }
}

// Comprueba la respuesta de los acertijos. Hay tres intentos
let intentos = 0;

function comprobarRespuesta(correcta, paginaBien, paginaMal) {
    let respuesta = document.getElementById("respuesta").value.toLowerCase();

    if (respuesta == correcta) {
        irA(paginaBien);
    } else {
        intentos = intentos + 1;

        if (intentos == 3) {
            irA(paginaMal);
        } else {
            document.getElementById("mensaje").innerHTML = "Incorrecto. Intentos que te quedan: " + (3 - intentos);
        }
    }
}
