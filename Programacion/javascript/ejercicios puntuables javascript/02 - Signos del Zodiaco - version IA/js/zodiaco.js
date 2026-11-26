"use strict";

// Orden de los signos en la rueda (empieza en Aries, arriba, y sigue en el sentido de las agujas del reloj)
const ORDEN = ["aries", "tauro", "geminis", "cancer", "leo", "virgo",
               "libra", "escorpio", "sagitario", "capricornio", "acuario", "piscis"];

const ELEMENTOS = {
    fuego:  { nombre: "Fuego",  icono: "🜂", color: "var(--fuego)",  texto: "Pasión, energía y valentía. Actúan primero y piensan después." },
    tierra: { nombre: "Tierra", icono: "🜃", color: "var(--tierra)", texto: "Constancia, sentido práctico y los pies en el suelo." },
    aire:   { nombre: "Aire",   icono: "🜁", color: "var(--aire)",   texto: "Ideas, comunicación y curiosidad. Viven en la mente." },
    agua:   { nombre: "Agua",   icono: "🜄", color: "var(--agua)",   texto: "Emoción, intuición y empatía. Sienten antes de pensar." }
};

const MESES = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
               "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

let signoActual = null;
let giroRueda = 0;


// =====================================================================
//  TRAMO 0-5 · Un switch comprueba el signo y devuelve todos sus datos
// =====================================================================
function obtenerSigno(clave) {
    let signo = null;

    switch (clave) {
        case "aries":
            signo = {
                nombre: "Aries", glifo: "♈", fechas: "21 de marzo – 19 de abril",
                elemento: "fuego", modalidad: "Cardinal", planeta: "Marte",
                descripcion: "El primer signo del zodiaco y, como tal, siempre quiere ir delante. Aries es puro impulso: valiente, directo y competitivo, se lanza a por lo que quiere sin pensárselo dos veces. Se enfada rápido, pero se le pasa todavía más rápido.",
                rasgos: ["Valiente", "Impulsivo", "Líder", "Competitivo"],
                fortalezas: ["Iniciativa", "Entusiasmo contagioso", "Sinceridad"],
                debilidades: ["Impaciencia", "Mal perder", "Testarudez"],
                curiosidad: "Hace 2.000 años el Sol estaba en Aries al empezar la primavera, por eso es el primer signo. Hoy, por la precesión de la Tierra, ese punto ya está en Piscis."
            };
            break;
        case "tauro":
            signo = {
                nombre: "Tauro", glifo: "♉", fechas: "20 de abril – 20 de mayo",
                elemento: "tierra", modalidad: "Fijo", planeta: "Venus",
                descripcion: "Tranquilo, fiel y con una paciencia casi infinita. Tauro disfruta de los placeres sencillos: una buena comida, la música, la naturaleza. Construye las cosas despacio, pero para que duren. Eso sí, cuando dice que no, es que no.",
                rasgos: ["Paciente", "Leal", "Sensual", "Constante"],
                fortalezas: ["Fiabilidad", "Perseverancia", "Buen gusto"],
                debilidades: ["Cabezonería", "Resistencia al cambio", "Posesividad"],
                curiosidad: "En la constelación de Tauro están las Pléyades, un cúmulo de estrellas que se ve a simple vista, y Aldebarán, una gigante roja que forma el ojo del toro."
            };
            break;
        case "geminis":
            signo = {
                nombre: "Géminis", glifo: "♊", fechas: "21 de mayo – 20 de junio",
                elemento: "aire", modalidad: "Mutable", planeta: "Mercurio",
                descripcion: "Curioso hasta el infinito y con una conversación que no se acaba nunca. Géminis aprende rápido, se adapta a todo y siempre tiene una idea nueva. Su doble cara no es falsedad: es que dentro de él caben muchas personas a la vez.",
                rasgos: ["Curioso", "Ingenioso", "Sociable", "Versátil"],
                fortalezas: ["Comunicación", "Adaptabilidad", "Sentido del humor"],
                debilidades: ["Inconstancia", "Nerviosismo", "Indecisión"],
                curiosidad: "Sus dos estrellas más brillantes se llaman Cástor y Pólux, como los gemelos de la mitología griega. Pólux es una gigante naranja con, al menos, un planeta a su alrededor."
            };
            break;
        case "cancer":
            signo = {
                nombre: "Cáncer", glifo: "♋", fechas: "21 de junio – 22 de julio",
                elemento: "agua", modalidad: "Cardinal", planeta: "Luna",
                descripcion: "Bajo su caparazón duro se esconde el signo más tierno del zodiaco. Cáncer protege a los suyos como nadie, recuerda cada detalle y convierte cualquier sitio en un hogar. Su estado de ánimo cambia como las fases de la Luna que lo gobierna.",
                rasgos: ["Protector", "Sensible", "Intuitivo", "Familiar"],
                fortalezas: ["Empatía", "Lealtad", "Memoria emocional"],
                debilidades: ["Susceptibilidad", "Rencor", "Cambios de humor"],
                curiosidad: "Es la constelación zodiacal más débil, pero esconde el cúmulo del Pesebre (M44), un enjambre de cientos de estrellas que Galileo observó con su telescopio."
            };
            break;
        case "leo":
            signo = {
                nombre: "Leo", glifo: "♌", fechas: "23 de julio – 22 de agosto",
                elemento: "fuego", modalidad: "Fijo", planeta: "Sol",
                descripcion: "Nació para brillar, y lo sabe. Leo es generoso, cálido y teatral: le encanta ser el centro de atención y cuidar de su manada. Tiene un corazón enorme y un orgullo a la misma altura.",
                rasgos: ["Carismático", "Generoso", "Orgulloso", "Creativo"],
                fortalezas: ["Confianza", "Lealtad", "Alegría de vivir"],
                debilidades: ["Vanidad", "Dramatismo", "Necesidad de aplausos"],
                curiosidad: "Cada noviembre, la lluvia de estrellas de las Leónidas parece salir de la cabeza del león. Su estrella principal, Régulo, significa «pequeño rey»."
            };
            break;
        case "virgo":
            signo = {
                nombre: "Virgo", glifo: "♍", fechas: "23 de agosto – 22 de septiembre",
                elemento: "tierra", modalidad: "Mutable", planeta: "Mercurio",
                descripcion: "Analítico, ordenado y siempre dispuesto a echar una mano. Virgo ve los detalles que nadie más ve y no descansa hasta que todo está perfecto. Bajo su aspecto serio hay una persona entregada y muy divertida en confianza.",
                rasgos: ["Detallista", "Trabajador", "Analítico", "Servicial"],
                fortalezas: ["Organización", "Fiabilidad", "Inteligencia práctica"],
                debilidades: ["Perfeccionismo", "Exceso de crítica", "Preocupación"],
                curiosidad: "Virgo es la constelación zodiacal más grande y la segunda de todo el cielo. Su estrella más brillante, Espiga, representa la espiga de trigo que lleva la doncella."
            };
            break;
        case "libra":
            signo = {
                nombre: "Libra", glifo: "♎", fechas: "23 de septiembre – 22 de octubre",
                elemento: "aire", modalidad: "Cardinal", planeta: "Venus",
                descripcion: "Diplomático por naturaleza, Libra busca la armonía en todo lo que le rodea. Ama la belleza, la justicia y la buena compañía. Es capaz de ver todos los puntos de vista… lo que hace que elegir postre le lleve diez minutos.",
                rasgos: ["Justo", "Encantador", "Diplomático", "Elegante"],
                fortalezas: ["Equilibrio", "Empatía social", "Sentido estético"],
                debilidades: ["Indecisión", "Evitar conflictos", "Dependencia de los demás"],
                curiosidad: "Es el único signo del zodiaco que no representa a un ser vivo, sino un objeto. En la antigüedad sus estrellas eran las pinzas del Escorpión."
            };
            break;
        case "escorpio":
            signo = {
                nombre: "Escorpio", glifo: "♏", fechas: "23 de octubre – 21 de noviembre",
                elemento: "agua", modalidad: "Fijo", planeta: "Plutón y Marte",
                descripcion: "Intenso, magnético y misterioso. Escorpio no hace nada a medias: cuando quiere, quiere con todo, y cuando confía, lo hace para siempre. Detecta una mentira a kilómetros y no la olvida fácilmente.",
                rasgos: ["Apasionado", "Leal", "Reservado", "Decidido"],
                fortalezas: ["Determinación", "Intuición", "Valentía emocional"],
                debilidades: ["Celos", "Desconfianza", "Rencor"],
                curiosidad: "Su corazón es Antares, una supergigante roja 700 veces más grande que el Sol. Su nombre significa «rival de Marte», por su color rojizo."
            };
            break;
        case "sagitario":
            signo = {
                nombre: "Sagitario", glifo: "♐", fechas: "22 de noviembre – 21 de diciembre",
                elemento: "fuego", modalidad: "Mutable", planeta: "Júpiter",
                descripcion: "El eterno viajero del zodiaco. Sagitario es optimista, aventurero y siempre está buscando el siguiente horizonte. Ama la libertad, la filosofía y las risas, y dice lo que piensa sin filtro… a veces demasiado.",
                rasgos: ["Aventurero", "Optimista", "Sincero", "Libre"],
                fortalezas: ["Entusiasmo", "Mente abierta", "Generosidad"],
                debilidades: ["Falta de tacto", "Impaciencia", "Miedo al compromiso"],
                curiosidad: "Si miras hacia Sagitario, estás mirando hacia el centro de nuestra galaxia, donde se esconde Sagitario A*, un agujero negro cuatro millones de veces más pesado que el Sol."
            };
            break;
        case "capricornio":
            signo = {
                nombre: "Capricornio", glifo: "♑", fechas: "22 de diciembre – 19 de enero",
                elemento: "tierra", modalidad: "Cardinal", planeta: "Saturno",
                descripcion: "Ambicioso, disciplinado y con un plan para todo. Capricornio sube la montaña paso a paso, sin prisa pero sin pausa, hasta llegar a la cima. Parece serio, pero tiene un humor seco que pocos conocen.",
                rasgos: ["Responsable", "Ambicioso", "Disciplinado", "Paciente"],
                fortalezas: ["Constancia", "Madurez", "Capacidad de trabajo"],
                debilidades: ["Rigidez", "Pesimismo", "Adicción al trabajo"],
                curiosidad: "El trópico de Capricornio se llama así porque, hace unos 2.000 años, el Sol estaba en esta constelación durante el solsticio de diciembre."
            };
            break;
        case "acuario":
            signo = {
                nombre: "Acuario", glifo: "♒", fechas: "20 de enero – 18 de febrero",
                elemento: "aire", modalidad: "Fijo", planeta: "Urano y Saturno",
                descripcion: "El inventor y el rebelde del zodiaco. Acuario piensa diferente, sueña con un mundo mejor y no soporta que le digan lo que tiene que hacer. Es amigo de todos, pero necesita su espacio como el aire que respira.",
                rasgos: ["Original", "Independiente", "Humanitario", "Visionario"],
                fortalezas: ["Creatividad", "Tolerancia", "Inteligencia"],
                debilidades: ["Distancia emocional", "Terquedad", "Imprevisibilidad"],
                curiosidad: "La lluvia de estrellas Eta Acuáridas, cada mayo, está formada por restos que dejó el famoso cometa Halley en sus pasos cerca del Sol."
            };
            break;
        case "piscis":
            signo = {
                nombre: "Piscis", glifo: "♓", fechas: "19 de febrero – 20 de marzo",
                elemento: "agua", modalidad: "Mutable", planeta: "Neptuno y Júpiter",
                descripcion: "Soñador, artista y con una sensibilidad que parece de otro mundo. Piscis siente lo que sienten los demás y tiene una imaginación sin límites. A veces se pierde en sus sueños, pero desde allí ve cosas que nadie más ve.",
                rasgos: ["Soñador", "Empático", "Creativo", "Compasivo"],
                fortalezas: ["Intuición", "Imaginación", "Bondad"],
                debilidades: ["Evasión", "Ingenuidad", "Indecisión"],
                curiosidad: "Según el mito, Afrodita y su hijo Eros se convirtieron en peces y se ataron con una cuerda para no perderse mientras huían del monstruo Tifón."
            };
            break;
        default:
            signo = null;
    }

    if (signo != null) {
        signo.clave = clave;
        signo.imagen = "imagenes/" + clave + ".svg";
    }
    return signo;
}

// Pasa el texto a minúsculas, quita espacios, tildes y algunos nombres alternativos
function normalizar(texto) {
    let limpio = texto.trim().toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

    switch (limpio) {
        case "escorpion":
            limpio = "escorpio";
            break;
        case "acuarius":
            limpio = "acuario";
            break;
        case "geminiano":
        case "gemini":
            limpio = "geminis";
            break;
    }
    return limpio;
}


// =====================================================================
//  TRAMO 0-3 · Un segundo switch con los dos signos más compatibles
// =====================================================================
function obtenerCompatibles(clave) {
    let compatibles = [];

    switch (clave) {
        case "aries":       compatibles = [["leo", 94], ["sagitario", 90]]; break;
        case "tauro":       compatibles = [["virgo", 93], ["capricornio", 91]]; break;
        case "geminis":     compatibles = [["libra", 92], ["acuario", 89]]; break;
        case "cancer":      compatibles = [["escorpio", 95], ["piscis", 92]]; break;
        case "leo":         compatibles = [["aries", 94], ["sagitario", 93]]; break;
        case "virgo":       compatibles = [["tauro", 93], ["capricornio", 90]]; break;
        case "libra":       compatibles = [["geminis", 92], ["acuario", 91]]; break;
        case "escorpio":    compatibles = [["cancer", 95], ["piscis", 90]]; break;
        case "sagitario":   compatibles = [["leo", 93], ["aries", 90]]; break;
        case "capricornio": compatibles = [["tauro", 91], ["virgo", 90]]; break;
        case "acuario":     compatibles = [["libra", 91], ["geminis", 89]]; break;
        case "piscis":      compatibles = [["cancer", 92], ["escorpio", 90]]; break;
    }
    return compatibles;
}

function motivoCompatibilidad(elemento) {
    let motivo = "";

    switch (elemento) {
        case "fuego":  motivo = "Comparten el fuego: se motivan, se retan y nunca se aburren juntos."; break;
        case "tierra": motivo = "Comparten la tierra: construyen proyectos sólidos y confían el uno en el otro."; break;
        case "aire":   motivo = "Comparten el aire: pueden pasarse horas hablando y siempre se entienden."; break;
        case "agua":   motivo = "Comparten el agua: se comprenden sin palabras y se cuidan mutuamente."; break;
    }
    return motivo;
}


// =====================================================================
//  TRAMO 0-2 · Calcular el signo con if / else if (sin objetos Date)
// =====================================================================
function numeroDeMes(texto) {
    let limpio = normalizar(texto);
    let mes = 0;

    if (/^\d{1,2}$/.test(limpio)) {
        mes = parseInt(limpio);
        if (mes < 1 || mes > 12) {
            mes = 0;
        }
        return mes;
    }

    switch (limpio) {
        case "enero": case "ene":                    mes = 1; break;
        case "febrero": case "feb":                  mes = 2; break;
        case "marzo": case "mar":                    mes = 3; break;
        case "abril": case "abr":                    mes = 4; break;
        case "mayo": case "may":                     mes = 5; break;
        case "junio": case "jun":                    mes = 6; break;
        case "julio": case "jul":                    mes = 7; break;
        case "agosto": case "ago":                   mes = 8; break;
        case "septiembre": case "setiembre": case "sep": case "sept": mes = 9; break;
        case "octubre": case "oct":                  mes = 10; break;
        case "noviembre": case "nov":                mes = 11; break;
        case "diciembre": case "dic":                mes = 12; break;
    }
    return mes;
}

function diasDelMes(mes) {
    if (mes == 2) {
        return 29;
    } else if (mes == 4 || mes == 6 || mes == 9 || mes == 11) {
        return 30;
    } else {
        return 31;
    }
}

function signoPorFecha(dia, mes) {
    if ((mes == 3 && dia >= 21) || (mes == 4 && dia <= 19)) {
        return "aries";
    } else if ((mes == 4 && dia >= 20) || (mes == 5 && dia <= 20)) {
        return "tauro";
    } else if ((mes == 5 && dia >= 21) || (mes == 6 && dia <= 20)) {
        return "geminis";
    } else if ((mes == 6 && dia >= 21) || (mes == 7 && dia <= 22)) {
        return "cancer";
    } else if ((mes == 7 && dia >= 23) || (mes == 8 && dia <= 22)) {
        return "leo";
    } else if ((mes == 8 && dia >= 23) || (mes == 9 && dia <= 22)) {
        return "virgo";
    } else if ((mes == 9 && dia >= 23) || (mes == 10 && dia <= 22)) {
        return "libra";
    } else if ((mes == 10 && dia >= 23) || (mes == 11 && dia <= 21)) {
        return "escorpio";
    } else if ((mes == 11 && dia >= 22) || (mes == 12 && dia <= 21)) {
        return "sagitario";
    } else if ((mes == 12 && dia >= 22) || (mes == 1 && dia <= 19)) {
        return "capricornio";
    } else if ((mes == 1 && dia >= 20) || (mes == 2 && dia <= 18)) {
        return "acuario";
    } else {
        return "piscis";
    }
}

function calcularSigno(evento) {
    evento.preventDefault();
    const aviso = document.getElementById("avisoFecha");
    const textoDia = document.getElementById("dia").value.trim();
    const textoMes = document.getElementById("mes").value;
    const mes = numeroDeMes(textoMes);

    if (!/^\d{1,2}$/.test(textoDia)) {
        aviso.textContent = "Escribe el día con números, por ejemplo 7 o 23.";
        return;
    }
    const dia = parseInt(textoDia);

    if (mes == 0) {
        aviso.textContent = "No reconozco ese mes. Escribe un número del 1 al 12 o su nombre (por ejemplo, «marzo»).";
        return;
    }
    if (dia < 1 || dia > diasDelMes(mes)) {
        aviso.textContent = "El mes de " + MESES[mes] + " no tiene día " + dia + ". Revisa la fecha.";
        return;
    }

    const clave = signoPorFecha(dia, mes);
    aviso.textContent = "";
    mostrarSigno(clave, "Si naciste el " + dia + " de " + MESES[mes] + ", tu signo es…");
}


// =====================================================================
//  Pintar resultados
// =====================================================================
function mostrarSigno(clave, entradilla) {
    const signo = obtenerSigno(clave);
    if (signo == null) {
        mostrarError(clave);
        return;
    }

    signoActual = signo;
    const el = ELEMENTOS[signo.elemento];
    document.getElementById("signo").value = signo.nombre;

    document.getElementById("resultado").innerHTML = `
        <article class="tarjeta ficha" style="--color: ${el.color}">
            <div class="ficha-imagen">
                <img src="${signo.imagen}" alt="Constelación de ${signo.nombre}" width="240" height="240">
                <span class="ficha-glifo" aria-hidden="true">${signo.glifo}&#xFE0E;</span>
            </div>
            <div>
                ${entradilla ? `<p class="nota">${entradilla}</p>` : ""}
                <h2>${signo.nombre}</h2>
                <p class="ficha-fechas">${signo.fechas}</p>
                <div class="insignias">
                    <span class="insignia elemento-insignia">${el.icono} ${el.nombre}</span>
                    <span class="insignia">Modalidad: ${signo.modalidad}</span>
                    <span class="insignia">Regente: ${signo.planeta}</span>
                </div>
                <p>${signo.descripcion}</p>
                <ul class="rasgos">${signo.rasgos.map(r => `<li>${r}</li>`).join("")}</ul>
                <div class="dos-columnas">
                    <div class="bien"><h3>Fortalezas</h3><ul>${signo.fortalezas.map(f => `<li>${f}</li>`).join("")}</ul></div>
                    <div class="mal"><h3>Debilidades</h3><ul>${signo.debilidades.map(d => `<li>${d}</li>`).join("")}</ul></div>
                </div>
                <p class="curiosidad"><b>✦ Curiosidad astronómica:</b> ${signo.curiosidad}</p>
            </div>
        </article>
    `;

    // El botón de compatibilidades solo aparece después de mostrar un signo
    document.getElementById("botonCompat").hidden = false;
    document.getElementById("compatibilidad").innerHTML = "";

    girarRuedaHacia(clave);
    llevarA("resultado");
}

function mostrarError(texto) {
    signoActual = null;
    const sugerido = signoParecido(texto);
    const escrito = escaparHTML(texto || "");

    document.getElementById("resultado").innerHTML = `
        <article class="tarjeta ficha ficha-error">
            <div class="ficha-imagen">
                <img src="imagenes/error.svg" alt="Agujero negro: signo no encontrado" width="240" height="240">
            </div>
            <div>
                <h2>Signo perdido en el espacio</h2>
                <p>${escrito ? `«<b>${escrito}</b>» no es ningún signo del zodiaco.` : "No has escrito ningún signo."}
                   Puede que se lo haya tragado un agujero negro, o que haya una errata.</p>
                ${sugerido ? `<p>¿Quizás querías decir…</p>
                    <button type="button" class="sugerencia" data-signo="${sugerido}">${obtenerSigno(sugerido).nombre}?</button>` : ""}
                <p class="nota">Estos son los signos que existen:</p>
                <div class="lista-signos">
                    ${ORDEN.map(c => `<button type="button" class="sugerencia" data-signo="${c}">${obtenerSigno(c).glifo}&#xFE0E; ${obtenerSigno(c).nombre}</button>`).join("")}
                </div>
            </div>
        </article>
    `;

    document.getElementById("botonCompat").hidden = true;
    document.getElementById("compatibilidad").innerHTML = "";
    marcarSegmento(null);
    document.getElementById("ruedaGlifo").textContent = "?";
    document.getElementById("ruedaNombre").textContent = "Signo desconocido";
    llevarA("resultado");
}

function verCompatibilidades() {
    if (signoActual == null) {
        return;
    }
    const lista = obtenerCompatibles(signoActual.clave);

    const tarjetas = lista.map(([clave, porcentaje]) => {
        const s = obtenerSigno(clave);
        return `
            <button type="button" class="tarjeta mini" data-signo="${clave}" style="--color: ${ELEMENTOS[s.elemento].color}">
                <img src="${s.imagen}" alt="" width="96" height="96">
                <div>
                    <h3><span>${s.glifo}&#xFE0E;</span> ${s.nombre}</h3>
                    <p>${motivoCompatibilidad(s.elemento)}</p>
                    <div class="barra"><span data-ancho="${porcentaje}"></span></div>
                    <p><span class="porcentaje">${porcentaje}%</span> de afinidad · <span class="ver">Ver signo →</span></p>
                </div>
            </button>`;
    }).join("");

    document.getElementById("compatibilidad").innerHTML = `
        <h2 class="compat-titulo">${signoActual.glifo}&#xFE0E; ${signoActual.nombre} se lleva de maravilla con…</h2>
        <div class="compat-rejilla">${tarjetas}</div>
    `;

    // Las barras se rellenan un instante después para que se vea la animación
    requestAnimationFrame(() => {
        requestAnimationFrame(() => {
            document.querySelectorAll(".barra span").forEach(b => {
                b.style.width = b.dataset.ancho + "%";
            });
        });
    });
    llevarA("compatibilidad");
}


// =====================================================================
//  Rueda del zodiaco
// =====================================================================
function crearRueda() {
    const svg = document.getElementById("rueda");
    const centro = 160, rExterior = 156, rInterior = 98, rGlifo = 127;
    let html = `<circle class="rueda-borde" cx="160" cy="160" r="${rExterior}"/>`;

    ORDEN.forEach((clave, i) => {
        const s = obtenerSigno(clave);
        const a0 = (i * 30 - 15 - 90) * Math.PI / 180;
        const a1 = (i * 30 + 15 - 90) * Math.PI / 180;
        const am = (i * 30 - 90) * Math.PI / 180;
        const p = (r, a) => `${(centro + r * Math.cos(a)).toFixed(2)} ${(centro + r * Math.sin(a)).toFixed(2)}`;
        const camino = `M ${p(rInterior, a0)} L ${p(rExterior, a0)} A ${rExterior} ${rExterior} 0 0 1 ${p(rExterior, a1)}
                        L ${p(rInterior, a1)} A ${rInterior} ${rInterior} 0 0 0 ${p(rInterior, a0)} Z`;
        const [gx, gy] = p(rGlifo, am).split(" ");

        html += `
            <g class="segmento" data-signo="${clave}" data-elemento="${s.elemento}" tabindex="0" role="button"
               aria-label="${s.nombre}" style="--color: ${ELEMENTOS[s.elemento].color}">
                <title>${s.nombre} · ${s.fechas}</title>
                <path d="${camino}"/>
                <text x="${gx}" y="${gy}">${s.glifo}&#xFE0E;</text>
            </g>`;
    });

    html += `<circle class="rueda-borde fino" cx="160" cy="160" r="${rInterior - 6}"/>`;
    svg.innerHTML = html;

    svg.addEventListener("click", e => {
        const seg = e.target.closest(".segmento");
        if (seg) mostrarSigno(seg.dataset.signo);
    });
    svg.addEventListener("keydown", e => {
        const seg = e.target.closest(".segmento");
        if (seg && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            mostrarSigno(seg.dataset.signo);
        }
    });
}

function girarRuedaHacia(clave) {
    const indice = ORDEN.indexOf(clave);
    // Giro más corto posible desde la posición actual
    let objetivo = -indice * 30;
    let diferencia = ((objetivo - giroRueda) % 360 + 540) % 360 - 180;
    giroRueda += diferencia;

    document.getElementById("rueda").style.transform = `rotate(${giroRueda}deg)`;
    // Los glifos giran al revés para seguir viéndose derechos
    document.querySelectorAll(".segmento text").forEach(t => {
        t.style.transform = `rotate(${-giroRueda}deg)`;
    });

    const s = obtenerSigno(clave);
    marcarSegmento(clave);
    document.getElementById("ruedaGlifo").innerHTML = s.glifo + "&#xFE0E;";
    document.getElementById("ruedaGlifo").style.color = ELEMENTOS[s.elemento].color;
    document.getElementById("ruedaNombre").textContent = s.nombre;
}

function marcarSegmento(clave) {
    document.querySelectorAll(".segmento").forEach(seg => {
        seg.classList.toggle("activo", seg.dataset.signo === clave);
    });
}


// =====================================================================
//  Sección de elementos
// =====================================================================
function crearElementos() {
    const contenedor = document.getElementById("elementos");
    contenedor.innerHTML = Object.keys(ELEMENTOS).map(clave => {
        const el = ELEMENTOS[clave];
        const signos = ORDEN.filter(c => obtenerSigno(c).elemento === clave).map(c => obtenerSigno(c).nombre);
        return `
            <button type="button" class="tarjeta elemento" data-elemento="${clave}" aria-pressed="false" style="--color: ${el.color}">
                <span class="icono" aria-hidden="true">${el.icono}</span>
                <h3>${el.nombre}</h3>
                <p>${el.texto}</p>
                <span class="signos">${signos.join(" · ")}</span>
            </button>`;
    }).join("");

    contenedor.addEventListener("click", e => {
        const boton = e.target.closest(".elemento");
        if (!boton) return;
        const yaActivo = boton.classList.contains("activo");

        document.querySelectorAll(".elemento").forEach(b => {
            b.classList.remove("activo");
            b.setAttribute("aria-pressed", "false");
        });
        if (!yaActivo) {
            boton.classList.add("activo");
            boton.setAttribute("aria-pressed", "true");
        }
        document.querySelectorAll(".segmento").forEach(seg => {
            seg.classList.toggle("iluminado", !yaActivo && seg.dataset.elemento === boton.dataset.elemento);
        });
        if (!yaActivo) llevarA("rueda");
    });
}


// =====================================================================
//  Utilidades
// =====================================================================

// Busca el signo con el nombre más parecido (distancia de Levenshtein)
function signoParecido(texto) {
    const limpio = normalizar(texto);
    if (limpio.length < 2) return null;
    let mejor = null, mejorDistancia = 99;

    ORDEN.forEach(c => {
        const d = distancia(limpio, c);
        if (d < mejorDistancia) {
            mejorDistancia = d;
            mejor = c;
        }
    });
    return mejorDistancia <= 3 ? mejor : null;
}

function distancia(a, b) {
    const fila = Array.from({ length: b.length + 1 }, (_, j) => j);
    for (let i = 1; i <= a.length; i++) {
        let anterior = fila[0];
        fila[0] = i;
        for (let j = 1; j <= b.length; j++) {
            const temporal = fila[j];
            fila[j] = Math.min(fila[j] + 1, fila[j - 1] + 1, anterior + (a[i - 1] === b[j - 1] ? 0 : 1));
            anterior = temporal;
        }
    }
    return fila[b.length];
}

function escaparHTML(texto) {
    return texto.replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function llevarA(id) {
    const elemento = document.getElementById(id);
    const rect = elemento.getBoundingClientRect();
    if (rect.top < 0 || rect.top > window.innerHeight * 0.6) {
        const suave = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        elemento.scrollIntoView({ behavior: suave ? "smooth" : "auto", block: "start" });
    }
}


// =====================================================================
//  Cielo estrellado animado (canvas)
// =====================================================================
function crearCielo() {
    const canvas = document.getElementById("cielo");
    const ctx = canvas.getContext("2d");
    const quieto = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let estrellas = [];
    let fugaz = null;

    function ajustar() {
        const ratio = window.devicePixelRatio || 1;
        canvas.width = innerWidth * ratio;
        canvas.height = innerHeight * ratio;
        ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
        const cantidad = Math.round(innerWidth * innerHeight / 5000);
        estrellas = Array.from({ length: cantidad }, () => ({
            x: Math.random() * innerWidth,
            y: Math.random() * innerHeight,
            r: Math.random() * 1.2 + 0.2,
            fase: Math.random() * Math.PI * 2,
            velocidad: Math.random() * 0.02 + 0.005
        }));
        if (quieto) dibujar();
    }

    function dibujar() {
        ctx.clearRect(0, 0, innerWidth, innerHeight);
        estrellas.forEach(e => {
            if (!quieto) e.fase += e.velocidad;
            ctx.globalAlpha = 0.35 + Math.sin(e.fase) * 0.3 + 0.3;
            ctx.fillStyle = "#fffbea";
            ctx.beginPath();
            ctx.arc(e.x, e.y, e.r, 0, Math.PI * 2);
            ctx.fill();
        });

        // De vez en cuando cruza una estrella fugaz
        if (!quieto) {
            if (!fugaz && Math.random() < 0.004) {
                fugaz = { x: Math.random() * innerWidth, y: Math.random() * innerHeight * 0.4, vida: 1 };
            }
            if (fugaz) {
                const largo = 90;
                const degradado = ctx.createLinearGradient(fugaz.x, fugaz.y, fugaz.x + largo, fugaz.y - largo * 0.5);
                degradado.addColorStop(0, "rgba(255,251,234,0.9)");
                degradado.addColorStop(1, "rgba(255,251,234,0)");
                ctx.globalAlpha = fugaz.vida;
                ctx.strokeStyle = degradado;
                ctx.lineWidth = 1.5;
                ctx.beginPath();
                ctx.moveTo(fugaz.x, fugaz.y);
                ctx.lineTo(fugaz.x + largo, fugaz.y - largo * 0.5);
                ctx.stroke();
                fugaz.x -= 9;
                fugaz.y += 4.5;
                fugaz.vida -= 0.02;
                if (fugaz.vida <= 0) fugaz = null;
            }
            requestAnimationFrame(dibujar);
        }
        ctx.globalAlpha = 1;
    }

    window.addEventListener("resize", ajustar);
    ajustar();
    if (!quieto) dibujar();
}


// =====================================================================
//  Arranque
// =====================================================================
document.addEventListener("DOMContentLoaded", () => {
    crearRueda();
    crearElementos();
    crearCielo();

    document.getElementById("formNombre").addEventListener("submit", e => {
        e.preventDefault();
        const texto = document.getElementById("signo").value;
        const clave = normalizar(texto);
        if (obtenerSigno(clave) == null) {
            mostrarError(texto);
        } else {
            mostrarSigno(clave);
        }
    });
    document.getElementById("formFecha").addEventListener("submit", calcularSigno);
    document.getElementById("botonCompat").addEventListener("click", verCompatibilidades);

    // Botones creados dinámicamente (sugerencias y tarjetas de compatibilidad)
    document.addEventListener("click", e => {
        const boton = e.target.closest(".sugerencia, .mini");
        if (boton) mostrarSigno(boton.dataset.signo);
    });
});
