/* PHANTOM: comportamientos pequeños de la interfaz (sin frameworks). */
(function () {
  "use strict";

  /* Formularios con data-envio-con-carga: al enviar, el botón muestra «cargando»
     y no se puede pulsar dos veces (evita registros duplicados). */
  document.querySelectorAll("form[data-envio-con-carga]").forEach(function (formulario) {
    formulario.addEventListener("submit", function () {
      var boton = formulario.querySelector("button[type=submit]");
      if (!boton || boton.classList.contains("cargando")) return;
      boton.classList.add("cargando");
      boton.setAttribute("aria-busy", "true");
      var texto = boton.querySelector(".btn-texto");
      if (texto && boton.dataset.textoCarga) {
        boton.dataset.textoOriginal = texto.textContent;
        texto.textContent = boton.dataset.textoCarga;
      }
    });
  });

  /* Si el usuario vuelve con el botón «atrás», el botón no debe quedarse cargando. */
  window.addEventListener("pageshow", function (evento) {
    if (!evento.persisted) return;
    document.querySelectorAll(".btn.cargando").forEach(function (boton) {
      boton.classList.remove("cargando");
      boton.removeAttribute("aria-busy");
      var texto = boton.querySelector(".btn-texto");
      if (texto && boton.dataset.textoOriginal) texto.textContent = boton.dataset.textoOriginal;
    });
  });
})();
