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

  /* Fondo del inicio de sesión con WebGL: «seda fantasma». Un shader dibuja pliegues de tela luminosa
     que fluyen muy despacio (ruido fractal deformado dos veces). El centro, donde está el logo, queda
     calmo; el cursor enciende una luz tenue que lo sigue con retraso. Si el navegador no tiene WebGL,
     queda el fondo de halos y anillos (CSS). Con movimiento reducido se dibuja un solo cuadro quieto. */
  (function () {
    var ambiente = document.querySelector("[data-ambiente]");
    var lienzo = ambiente && ambiente.querySelector("[data-lienzo]");
    if (!lienzo || !window.requestAnimationFrame) return;
    var gl = lienzo.getContext("webgl", { alpha: false, antialias: false, depth: false, stencil: false,
                                          premultipliedAlpha: false, powerPreference: "low-power" });
    if (!gl) return;
    var panel = ambiente.parentElement;
    var reducido = window.matchMedia("(prefers-reduced-motion: reduce)");
    var punteroFino = window.matchMedia("(pointer: fine)");

    var VERTICES = "attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}";
    var FRAGMENTO = [
      "#ifdef GL_FRAGMENT_PRECISION_HIGH",
      "precision highp float;",
      "#else",
      "precision mediump float;",
      "#endif",
      "uniform vec2 u_res; uniform float u_t; uniform vec2 u_mouse; uniform float u_luz;",
      "float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}",
      "float ruido(vec2 p){vec2 i=floor(p),f=fract(p);vec2 u=f*f*(3.-2.*f);",
      "  return mix(mix(hash(i),hash(i+vec2(1.,0.)),u.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.,1.)),u.x),u.y);}",
      "const mat2 R=mat2(.8,.6,-.6,.8);",
      "float fbm(vec2 p){float v=0.,a=.5;for(int i=0;i<5;i++){v+=a*ruido(p);p=R*p*2.03+vec2(1.7,9.2);a*=.5;}return v;}",
      "void main(){",
      "  vec2 uv=gl_FragCoord.xy/u_res; float asp=u_res.x/u_res.y; float t=u_t;",
      "  vec2 p=(uv-.5)*vec2(asp,1.)*.80;",
      "  p+=(u_mouse-.5)*vec2(asp,1.)*.03*u_luz;",
      // órbitas lentas y acotadas: el humo se mueve sin irse nunca a una zona vacía u oscura
      "  vec2 o1=vec2(sin(t*.050),cos(t*.037))*.22, o2=vec2(cos(t*.043),sin(t*.029))*.22;",
      "  vec2 q=vec2(fbm(p+o1),fbm(p+vec2(5.2,1.3)+o2));",
      "  vec2 r=vec2(fbm(p+2.8*q+vec2(1.7,9.2)+o2*.8),fbm(p+2.8*q+vec2(8.3,2.8)-o1*.8));",
      "  float f=fbm(p+2.6*r);",
      "  float fn=smoothstep(.14,.60,f), qn=smoothstep(.25,.75,length(q)-.3), rn=smoothstep(.30,.62,r.x);",
      "  vec3 hondo=vec3(.055,.024,.135), base=vec3(.141,.071,.290), morado=vec3(.25,.12,.56);",
      "  vec3 violeta=vec3(.45,.29,1.), lavanda=vec3(.84,.78,1.), menta=vec3(.18,.90,.71);",
      "  vec3 col=mix(mix(hondo,base,.55),morado,fn);",
      "  col=mix(col,violeta,fn*qn*.55);",
      "  col=mix(col,lavanda,fn*rn*.30);",
      // hilos de lustre donde la tela «dobla», con algún destello menta (el color de la boca del fantasma)
      "  float onda=abs(sin(fn*9.+r.y*4.-t*.12));",
      "  col+=lavanda*pow(1.-onda,12.)*smoothstep(.35,.9,fn)*.22;",
      "  col+=menta*pow(1.-onda,36.)*smoothstep(.55,.75,r.y)*fn*.12;",
      // luz principal arriba a la derecha (atraviesa la tela) y un rebote tenue abajo a la izquierda
      "  vec2 lk=(uv-vec2(.92,.96))*vec2(asp,1.); col+=violeta*.16*exp(-dot(lk,lk)*2.6)*(.6+.4*fn);",
      "  vec2 lb=(uv-vec2(.05,.08))*vec2(asp,1.); col+=morado*.22*exp(-dot(lb,lb)*4.);",
      // centro calmo para el logo, luz del cursor, viñeta y grano fino (evita bandas en el degradado)
      "  vec2 c=(uv-vec2(.5,.52))*vec2(asp,1.);",
      "  col=mix(mix(base,col,.45),col,smoothstep(.10,.50,length(c)));",
      "  float d=length((uv-u_mouse)*vec2(asp,1.));",
      "  col+=violeta*exp(-d*d*10.)*.12*u_luz;",
      "  vec2 v=(uv-.5)*vec2(1.,1.1); col*=1.-.38*dot(v,v)*1.6;",
      "  col+=(hash(gl_FragCoord.xy)-.5)*.02;",
      "  gl_FragColor=vec4(col,1.);",
      "}"
    ].join("\n");

    function compilar(tipo, fuente) {
      var s = gl.createShader(tipo);
      gl.shaderSource(s, fuente);
      gl.compileShader(s);
      return gl.getShaderParameter(s, gl.COMPILE_STATUS) ? s : null;
    }
    var vs = compilar(gl.VERTEX_SHADER, VERTICES), fs = compilar(gl.FRAGMENT_SHADER, FRAGMENTO);
    if (!vs || !fs) return;
    var prog = gl.createProgram();
    gl.attachShader(prog, vs); gl.attachShader(prog, fs); gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return;
    gl.useProgram(prog);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);   // un triángulo que cubre todo
    var posA = gl.getAttribLocation(prog, "a");
    gl.enableVertexAttribArray(posA);
    gl.vertexAttribPointer(posA, 2, gl.FLOAT, false, 0, 0);
    var uRes = gl.getUniformLocation(prog, "u_res"), uT = gl.getUniformLocation(prog, "u_t");
    var uMouse = gl.getUniformLocation(prog, "u_mouse"), uLuz = gl.getUniformLocation(prog, "u_luz");

    var ESCALA = 0.6;                      // se dibuja a menor resolución: el contenido es suave y rinde mucho más
    var nivel = 0, saltar = false, impar = false, sumaDt = 0, cuadros = 0;   // calidad adaptable
    function medir() {
      var w = Math.max(1, Math.round(panel.clientWidth * ESCALA));
      var h = Math.max(1, Math.round(panel.clientHeight * ESCALA));
      if (lienzo.width !== w || lienzo.height !== h) { lienzo.width = w; lienzo.height = h; gl.viewport(0, 0, w, h); }
      gl.uniform2f(uRes, w, h);
    }
    var reloj = 0, previo = null, cuadro = null, visible = true;
    var meta = { x: 0.5, y: 0.5, luz: 0 }, actual = { x: 0.5, y: 0.5, luz: 0 };

    function dibujar() {
      gl.uniform1f(uT, reloj);
      gl.uniform2f(uMouse, actual.x, actual.y);
      gl.uniform1f(uLuz, actual.luz);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    function paso(ahora) {
      var dt = previo === null ? 0 : Math.min((ahora - previo) / 1000, 0.1);
      previo = ahora;
      reloj += dt;
      var seguir = 1 - Math.exp(-dt * 2.0);
      actual.x += (meta.x - actual.x) * seguir;
      actual.y += (meta.y - actual.y) * seguir;
      actual.luz += (meta.luz - actual.luz) * (1 - Math.exp(-dt * 1.4));
      // Calidad adaptable: si en una computadora sencilla los cuadros tardan (menos de ~45 por segundo),
      // primero baja la resolución del humo y, si aún no alcanza, dibuja un cuadro sí y otro no.
      if (dt > 0 && nivel < 2) {
        sumaDt += dt; cuadros++;
        if (cuadros === 90) {
          if (sumaDt / cuadros > 0.022) {
            nivel++;
            if (nivel === 1) { ESCALA = 0.4; medir(); } else { saltar = true; }
          }
          sumaDt = 0; cuadros = 0;
        }
      }
      impar = !impar;
      if (!saltar || impar) dibujar();
      cuadro = window.requestAnimationFrame(paso);
    }
    function arrancar() {
      if (cuadro === null && visible && !document.hidden && !reducido.matches) { previo = null; cuadro = window.requestAnimationFrame(paso); }
    }
    function detener() { if (cuadro !== null) { window.cancelAnimationFrame(cuadro); cuadro = null; } }
    function quieto() { detener(); actual.luz = 0; medir(); dibujar(); }

    medir();
    dibujar();
    ambiente.classList.add("con-lienzo");

    if ("ResizeObserver" in window) new ResizeObserver(function () { medir(); if (cuadro === null) dibujar(); }).observe(panel);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (e) { visible = e[0].isIntersecting; if (visible) arrancar(); else detener(); }).observe(panel);
    }
    document.addEventListener("visibilitychange", function () { if (document.hidden) detener(); else arrancar(); });
    (reducido.addEventListener ? reducido.addEventListener.bind(reducido, "change") : reducido.addListener.bind(reducido))(function () {
      if (reducido.matches) quieto(); else arrancar();
    });
    lienzo.addEventListener("webglcontextlost", function (e) {    // si la tarjeta de video lo suelta, vuelve el fondo CSS
      e.preventDefault(); detener(); ambiente.classList.remove("con-lienzo");
    });
    panel.addEventListener("pointermove", function (e) {
      if (!punteroFino.matches || reducido.matches) return;
      var caja = panel.getBoundingClientRect();
      meta.x = (e.clientX - caja.left) / caja.width;
      meta.y = 1 - (e.clientY - caja.top) / caja.height;
      meta.luz = 1;
    });
    panel.addEventListener("pointerleave", function () { meta.luz = 0; meta.x = 0.5; meta.y = 0.5; });
    if (reducido.matches) quieto(); else arrancar();
  })();

  /* Fondo del inicio de sesión: los halos y anillos derivan en curvas suaves que nunca se repiten
     igual (suma de dos ondas lentas), así no hay saltos al reiniciar ni giros bruscos; cerca de los
     bordes la curva frena y gira sola. Con el mouse, cada capa se corre unos píxeles según su
     profundidad y vuelve sola al salir. Con movimiento reducido no corre: queda la composición quieta. */
  (function () {
    var ambiente = document.querySelector("[data-ambiente]");
    if (!ambiente || !window.requestAnimationFrame) return;
    var panel = ambiente.parentElement;
    var reducido = window.matchMedia("(prefers-reduced-motion: reduce)");
    var punteroFino = window.matchMedia("(pointer: fine)");
    var DOS_PI = Math.PI * 2, PARALAJE = 16;
    var capas = Array.prototype.map.call(ambiente.querySelectorAll("[data-deriva]"), function (el) {
      var d = el.dataset.deriva.split(" ").map(Number);
      var r = (el.dataset.respira || "0 1").split(" ").map(Number);
      return { el: el, ax: d[0], ay: d[1], px: d[2], py: d[3], fase: d[4], prof: d[5], resp: r[0], pr: r[1] };
    });
    var ancho = panel.clientWidth, alto = panel.clientHeight;
    var meta = { x: 0, y: 0 }, actual = { x: 0, y: 0 };
    var reloj = 0, previo = null, cuadro = null, visible = true;   // el reloj solo avanza mientras se ve

    function onda(s, periodo, fase) {   // dos ondas lentas desfasadas: recorrido orgánico, siempre continuo
      return (Math.sin(DOS_PI * s / periodo + fase) + 0.35 * Math.sin(DOS_PI * s / (periodo * 1.618) + fase * 1.7)) / 1.35;
    }
    function paso(ahora) {
      var dt = previo === null ? 0 : Math.min((ahora - previo) / 1000, 0.1);
      previo = ahora;
      reloj += dt;
      var s = reloj;
      var entrada = Math.min(s / 2.5, 1);
      entrada = entrada * entrada * (3 - 2 * entrada);        // arranca suave desde la composición quieta
      var seguir = 1 - Math.exp(-dt * 2.2);                   // el cursor se sigue con retraso y sin saltos
      actual.x += (meta.x - actual.x) * seguir;
      actual.y += (meta.y - actual.y) * seguir;
      capas.forEach(function (c) {
        var x = c.ax * ancho * onda(s, c.px, c.fase) * entrada + actual.x * c.prof * PARALAJE;
        var y = c.ay * alto * onda(s, c.py, c.fase + 1.1) * entrada + actual.y * c.prof * PARALAJE;
        var escala = 1 + c.resp * Math.sin(DOS_PI * s / c.pr + c.fase) * entrada;
        c.el.style.transform = "translate(-50%, -50%) translate3d(" + x.toFixed(2) + "px, " + y.toFixed(2) +
          "px, 0) scale(" + escala.toFixed(4) + ")";
      });
      cuadro = window.requestAnimationFrame(paso);
    }
    function arrancar() {
      if (ambiente.classList.contains("con-lienzo")) return;   // la seda (WebGL) ya da el movimiento
      if (cuadro === null && visible && !document.hidden && !reducido.matches) {
        previo = null;
        cuadro = window.requestAnimationFrame(paso);
      }
    }
    function detener() {
      if (cuadro !== null) { window.cancelAnimationFrame(cuadro); cuadro = null; }
    }
    function quieto() {
      detener();
      reloj = 0;
      capas.forEach(function (c) { c.el.style.transform = ""; });
    }

    if ("ResizeObserver" in window) {
      new ResizeObserver(function () { ancho = panel.clientWidth; alto = panel.clientHeight; }).observe(panel);
    }
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (e) { visible = e[0].isIntersecting; if (visible) arrancar(); else detener(); }).observe(panel);
    }
    document.addEventListener("visibilitychange", function () { if (document.hidden) detener(); else arrancar(); });
    (reducido.addEventListener ? reducido.addEventListener.bind(reducido, "change") : reducido.addListener.bind(reducido))(function () {
      if (reducido.matches) quieto(); else arrancar();
    });
    panel.addEventListener("pointermove", function (e) {
      if (!punteroFino.matches) return;
      var caja = panel.getBoundingClientRect();
      meta.x = Math.max(-0.5, Math.min(0.5, (e.clientX - caja.left) / caja.width - 0.5)) * 2;
      meta.y = Math.max(-0.5, Math.min(0.5, (e.clientY - caja.top) / caja.height - 0.5)) * 2;
    });
    panel.addEventListener("pointerleave", function () { meta.x = 0; meta.y = 0; });
    arrancar();
  })();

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
