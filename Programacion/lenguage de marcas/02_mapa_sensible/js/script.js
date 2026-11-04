// Muestra la información de la zona seleccionada
function mostrarZona(id, nombre) {
    document.getElementById("titulo").innerHTML = nombre;
    document.getElementById("texto1").innerHTML = document.getElementById(id + "1").innerHTML;
    document.getElementById("texto2").innerHTML = document.getElementById(id + "2").innerHTML;
    document.getElementById("texto3").innerHTML = document.getElementById(id + "3").innerHTML;

    document.getElementById("indice").hidden = false;
    document.getElementById("informacion").hidden = false;

    document.getElementById("zona").value = nombre;
    document.getElementById("valoracion").innerHTML = "";
}

// Muestra la valoración con la zona en negrita y el texto en cursiva
function mostrarValoracion() {
    let zona = document.getElementById("zona").value;
    let texto = document.getElementById("texto").value;

    document.getElementById("valoracion").innerHTML = "<b>" + zona + "</b>: <i>" + texto + "</i>";
}
