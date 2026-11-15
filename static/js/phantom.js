/* PHANTOM: comportamientos pequeños de la interfaz (sin frameworks). */
(function () {
  "use strict";

  /* Formularios con data-envio-con-carga: al enviar, el botón pulsado muestra «cargando»
     y no se puede pulsar dos veces (evita registros duplicados, ej. dos ventas iguales). */
  document.querySelectorAll("form[data-envio-con-carga]").forEach(function (formulario) {
    formulario.addEventListener("submit", function (evento) {
      var boton = evento.submitter || formulario.querySelector("button[type=submit]");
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

  /* Botones «Imprimir» (comprobante de venta y, luego, órdenes de compra). */
  document.querySelectorAll("[data-imprimir]").forEach(function (boton) {
    boton.addEventListener("click", function () { window.print(); });
  });

  /* Listas que filtran apenas se cambia la opción (con <noscript> de respaldo en la plantilla). */
  document.querySelectorAll("[data-enviar-al-cambiar]").forEach(function (campo) {
    campo.addEventListener("change", function () { if (campo.form) campo.form.submit(); });
  });

  /* Campos que se guardan apenas cambian (sede de destino de una transferencia, cantidad y costo
     de una orden de compra): así no se pierden si luego se agrega o quita otra cosa. */
  function guardarAlCambiar(campo, url) {
    campo.addEventListener("change", function () {
      if (!campo.form || campo.disabled) return;
      campo.form.action = url;
      campo.form.submit();
    });
  }
  document.querySelectorAll("[data-guardar-en]").forEach(function (envoltura) {
    envoltura.querySelectorAll("select, input").forEach(function (campo) { guardarAlCambiar(campo, envoltura.dataset.guardarEn); });
  });

  /* Formularios que llevan consigo lo editado en otro (detalle de la orden, datos del cliente en la venta). */
  document.querySelectorAll("form[data-lleva-cambios]").forEach(function (formulario) {
    formulario.addEventListener("submit", function () {
      var origen = document.getElementById(formulario.dataset.llevaCambios);
      if (!origen) return;
      origen.querySelectorAll("input[name^='cantidad_'], input[name^='costo_'], [data-se-lleva]").forEach(function (campo) {
        var copia = document.createElement("input");
        copia.type = "hidden"; copia.name = campo.name; copia.value = campo.value;
        formulario.appendChild(copia);
      });
    });
  });

  /* Usuarios: la sede solo se puede elegir para los roles que trabajan en una sede. */
  document.querySelectorAll("[data-sede-segun-rol]").forEach(function (sede) {
    var rol = document.getElementById(sede.dataset.campoRol);
    if (!rol) return;
    var roles = sede.dataset.sedeSegunRol.split(",");
    function aplicar() {
      var usaSede = roles.indexOf(rol.value) !== -1;
      if (!usaSede) sede.value = "";
      sede.disabled = !usaSede;
    }
    rol.addEventListener("change", aplicar);
    aplicar();
  });

  /* Orden de compra: el subtotal y el total cambian mientras se escribe la cantidad o el costo.
     Es solo una vista previa: el total que vale es el que calcula el servidor al generar la orden. */
  function soles(valor) {
    return "S/ " + valor.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  document.querySelectorAll("table[data-calculo-orden]").forEach(function (tabla) {
    var celdaTotal = tabla.querySelector("[data-total]");
    function recalcular() {
      var total = 0;
      tabla.querySelectorAll("tbody tr").forEach(function (fila) {
        var cantidad = fila.querySelector("input[name^='cantidad_']");
        var costo = fila.querySelector("input[name^='costo_']");
        var celda = fila.querySelector("[data-subtotal]");
        if (!cantidad || !costo || !celda) return;
        var subtotal = (parseInt(cantidad.value, 10) || 0) * (parseFloat(costo.value) || 0);
        subtotal = Math.round(subtotal * 100) / 100;
        celda.textContent = soles(subtotal);
        total += subtotal;
      });
      if (celdaTotal) celdaTotal.textContent = soles(Math.round(total * 100) / 100);
    }
    tabla.addEventListener("input", recalcular);
  });

  /* Ojo de la contraseña: muestra u oculta lo escrito. Sin JavaScript el botón no aparece. */
  document.querySelectorAll("[data-ver-clave]").forEach(function (boton) {
    var campo = boton.parentElement.querySelector("input");
    var icono = boton.querySelector("i");
    if (!campo) return;
    boton.hidden = false;
    function poner(visible) {
      campo.type = visible ? "text" : "password";
      boton.setAttribute("aria-pressed", visible ? "true" : "false");
      boton.setAttribute("aria-label", visible ? "Ocultar contraseña" : "Mostrar contraseña");
      icono.className = visible ? "bi bi-eye-slash" : "bi bi-eye";
    }
    boton.addEventListener("click", function () {
      poner(campo.type === "password");
      campo.focus();
    });
    /* Al enviar vuelve a ocultarse, para que no quede a la vista mientras carga. */
    if (campo.form) campo.form.addEventListener("submit", function () { poner(false); });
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
