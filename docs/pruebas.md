# Pruebas del sistema PHANTOM, por tipo

Resultado al 05/12/2026: **223 pruebas automáticas en verde** sobre PostgreSQL 17 (corrida completa en 208 s), más el recorrido manual en el navegador con los 4 roles y la prueba de desempeño de la sección 7.

```bash
.venv\Scripts\python manage.py test                  # todas
.venv\Scripts\python manage.py test core.tests.test_valores_limite   # solo un tipo
.venv\Scripts\python docs\prueba_desempeno.py        # desempeño (con el sistema local encendido)
```

Secciones: 0 plan de pruebas; 1 a 3 pruebas por tipo, reglas de negocio y recorrido manual; 4 navegación; 5 contenido; 6 configuración y compatibilidad; 7 desempeño (carga y tensión); 8 registro de defectos. Las secciones 0 y 4 a 8 se agregaron el 05/12/2026 siguiendo `IS teoria 13` (flujo de pruebas de RUP y pruebas para aplicaciones web).

## 0. Plan de pruebas

| Punto | Qué se decidió |
|---|---|
| **Objetivo** | Comprobar que el sistema está bien construido (verificación: pruebas automáticas) y que hace lo que pide el informe (validación: recorrido manual con cada rol), antes de entregarlo. |
| **Alcance** | Los 25 casos de uso del sistema, con más detalle en los 7 especificados en 2.4 (CUS05, CUS12, CUS16, CUS19, CUS20, CUS21, CUS24): su flujo básico y **cada** flujo alterno. Las reglas RN01-RN17 y los requisitos no funcionales RNF01-RNF14. Fuera del alcance: lo que el sistema no hace (facturación SUNAT, pagos, devoluciones). |
| **Tipos de prueba** | Funcionales (caja negra), valores límite, negativas, reglas de negocio, seguridad, integridad de la base de datos, unitarias del núcleo, concurrencia, regresión (secciones 1 y 2); y las de aplicaciones web de `IS teoria 13`: navegación (4), contenido (5), interfaz y configuración/compatibilidad (6) y desempeño con carga y tensión (7). |
| **Responsables** | Los 3 integrantes. Joel Mariñas Rios conduce la construcción y escribe y corre las pruebas automáticas (ingeniero de componentes). Xiomara Amador Contreras y Jean Roque Saavedra ejecutan el recorrido manual con los 4 roles y registran lo que falla (validación, `PLAN_SISTEMA.md` E13): quien prueba no es quien construyó. Lo que falla vuelve a construcción y se prueba de nuevo (sección 8). |
| **Ambiente** | *Local:* Windows 11, Python 3.13, Django 5.2, PostgreSQL 17 (las automáticas crean y borran su propia base `test_phantom`). *Publicado:* https://phantom-pe.onrender.com (Render + Neon, ver `despliegue.md`). Datos: `cargar_datos_demo` (5 sedes, 14 usuarios de los 4 roles, 21 productos). Navegadores en la sección 6. |
| **Procedimiento** | 1) Cada cambio se prueba con `manage.py test` (regresión) y no se sube si algo falla. 2) Cada etapa terminada se recorre en el navegador con su rol. 3) Antes de la entrega: desempeño, compatibilidad y recorrido completo. |
| **Criterio de aceptación** | Todas las pruebas automáticas en verde; cada flujo básico y alterno de los 7 casos da el resultado esperado del 2.4; ningún error del servidor (500) ni texto interno en pantalla; cada pantalla responde en **3 s o menos** (RNF04) con la carga esperada (los 14 usuarios de la cadena a la vez); ningún defecto abierto en el registro (sección 8). |
| **Resultados** | Esta hoja (evaluación por tipo) y el registro de defectos. Los casos de prueba manuales de los 7 casos de uso van en `casos_de_prueba.md` (E13). |

## 1. Resumen por tipo de prueba

| Tipo de prueba | Qué se comprueba | Dónde está | N.° |
|---|---|---|---|
| **Funcionales / caja negra** | Cada caso de uso con su flujo básico y cada flujo alterno, mirando solo entradas y lo que muestra la pantalla (sin mirar el código). Los nombres siguen la tabla 2.4: `test_cus12_fa42_…` = CUS12, flujo alterno 4.2. | `test_cus*.py`, `test_productos.py`, `test_mantenimientos.py` | 99 |
| **Búsquedas y filtros** (funcional) | Buscan por parte del texto, sin importar mayúsculas, tildes ni espacios; código completo en venta, ajuste y transferencia; filtros combinados; «sin resultados». | `core/tests/test_busquedas.py` | 13 |
| **Valores límite** (Boundary Value Analysis) | El valor justo en el borde se acepta y el que lo pasa por uno se rechaza: cantidad 0/1/9999/10000, vender todo el stock y uno más, alerta con stock = mínimo y mínimo + 1, DNI de 7/8/9 dígitos, RUC de 10/11/12, carné de 8/9/12/13, precio 0.00/0.01, precio = costo y un céntimo menos, monto máximo S/ 99,999.99, fechas iguales y cruzadas, 30 de febrero. | `core/tests/test_valores_limite.py` | 15 |
| **Negativas** (Negative Testing) | Lo que no se debe aceptar: contraseña con espacio o en minúsculas, usuario con espacio, campos vacíos, letras/decimales/negativos en cantidades, costo «nan», direcciones inventadas (404), parámetros manipulados, GET en acciones que cambian datos (405), formulario sin token (403). Nunca debe salir error 500 ni guardarse nada. | `core/tests/test_pruebas_negativas.py` y los `fa…` de cada CUS | 17 |
| **Reglas de negocio** | Cada regla RN01-RN17 tiene al menos una prueba (tabla de la sección 2). | repartidas | - |
| **Seguridad y acceso** (RNF01-RNF03) | Contraseña cifrada, sesión obligatoria, cierre a los 30 min, cada rol solo entra a sus pantallas, nadie ve datos de otra sede, inyección SQL en el login, código HTML en nombres (XSS), token CSRF. | `core/tests/test_acceso.py` y `test_pruebas_negativas.py` | 20 + 9 |
| **Integridad de la base de datos** (unitarias de modelo) | Restricciones UNIQUE y CHECK: código duplicado, stock negativo, DNI de 8 dígitos, movimientos que no se modifican, numeración correlativa. Se prueban directo contra PostgreSQL, saltándose las pantallas. | `test_modelos.py` (4 apps) | 30 |
| **Unitarias del núcleo** | La única función que cambia el stock (`actualizar_stock`): suma, resta, crea el movimiento, nunca negativo, todo o nada. | `inventario/tests/test_nucleo.py` | 12 |
| **Concurrencia** (RNF08) | Dos ventas del último producto al mismo tiempo: solo una pasa. Al confirmar se vuelve a verificar el stock. | `test_rnf08_…`, `test_cus12_concurrencia_…`, `test_cus21_al_registrar_…` | 3 |
| **Regresión** | Toda la batería se corre después de cada cambio; un cambio no se sube si alguna falla. | todas | 223 |
| **Datos de prueba** | El comando de datos demo se puede correr varias veces sin duplicar y renombra los usuarios antiguos sin perder su historial. | `core/tests/test_datos_demo.py` | 5 |
| **Exploratorias y de aceptación** (manuales) | Recorrido en el navegador con los 4 roles pensando qué debería pasar en cada pantalla (sección 3). | - | - |

## 2. Reglas de negocio y su prueba

| Regla | Prueba(s) que la demuestran |
|---|---|
| RN01 Producto registrado con código único antes de moverlo | `test_cus05_fa42_codigo_duplicado`, `test_e1_codigo_de_producto_duplicado_rechazado` |
| RN02 Stock por producto y por sede | `test_cus05_basico_registra_activo_con_stock_0_en_cada_sede_activa`, `test_cus03_sede_nueva_nace_con_stock_0_de_todos_los_productos` |
| RN03 Nunca vender, transferir ni retirar más del stock | `test_nucleo_stock_nunca_negativo`, `test_cus12_fa42_…`, `test_cus21_fa51_stock_insuficiente`, `test_cus20_fa62_ajuste_mayor_al_stock`, `test_limite_vender_justo_todo_el_stock_y_uno_mas` |
| RN04 Toda venta genera comprobante y salida | `test_cus12_basico_registra_descuenta_stock_y_genera_comprobante` |
| RN05 Todo movimiento con fecha, producto, cantidad, sede, responsable y documento | `test_nucleo_cada_cambio_crea_un_movimiento_con_el_stock_resultante`, `test_nucleo_datos_no_validos` |
| RN06 Los movimientos no se modifican ni se eliminan | `test_e1_movimiento_no_se_modifica_ni_se_elimina`, `test_cus23_es_solo_lectura`, `test_movimientos_nunca_se_borran_desde_la_web` |
| RN07 Stock ≤ mínimo = reposición | `test_limite_alerta_stock_igual_al_minimo_y_uno_mas`, `test_cus10_marca_stock_minimo`, `test_cus15_registra_pendiente_con_numero` |
| RN08 Solo Compras genera órdenes, con proveedor activo | `test_cus16_proveedor_inactivo_no_se_ofrece`, `test_rnf03_cada_rol_entra_solo_a_sus_pantallas` |
| RN09 Orden desde solicitudes o por decisión de Compras | `test_cus16_basico_con_solicitudes_y_producto_directo` |
| RN10 Recepción contra la orden, sin pasar lo pendiente | `test_cus19_fa61_cantidades_no_validas`, `test_e1_recibir_mas_de_lo_pedido_rechazado`, `test_cus19_fa71_recepcion_parcial_y_luego_completa` |
| RN11 Recepción genera nota y entrada | `test_cus19_basico_todo_llega_orden_recibida_y_sube_el_stock` |
| RN12 Ajuste siempre con motivo | `test_e1_ajuste_sin_motivo_rechazado`, `test_cus20_fa61_datos_no_validos` (ver nota 1) |
| RN13 Transferencia: sale al enviar, entra al confirmar | `test_cus21_basico_envia_y_descuenta_en_origen`, `test_cus22_destino_confirma_y_entra_el_stock` |
| RN14 Cada uno opera solo en su sede | `test_cus12_la_sede_es_siempre_la_del_vendedor`, `test_cus20_siempre_en_la_sede_del_almacenero`, `test_la_sede_enviada_por_el_formulario_se_ignora`, `test_cus13_vendedor_de_otra_sede_no_ve_el_comprobante` |
| RN15 Precio de venta no menor que el costo | `test_limite_precio_igual_al_costo_y_un_centimo_menos` |
| RN16 Un usuario por persona, formato fijo, no se cambia | `test_cus02_datos_repetidos_y_contrasenas`, `test_cus02_administrador_no_lleva_sede` |
| RN17 Stock + lo que viene en camino: si supera el mínimo no se pide de nuevo; si no, solo la diferencia | `test_cus14_lo_que_viene_alcanza_el_minimo_queda_cubierta`, `test_cus14_lo_que_viene_no_alcanza_sugiere_solo_la_diferencia`, `test_cus14_orden_anulada_ya_no_cuenta`, `test_cus15_no_pide_si_lo_que_viene_alcanza_el_minimo`, `test_cus15_si_lo_que_viene_no_alcanza_si_deja_pedir`, `test_cus15_recepcion_parcial_cuenta_solo_lo_que_falta_llegar` |

**Reglas que aparecieron al construir** y ya están en el informe: RN15, RN16 y RN17 (tabla de arriba), RNF13 (cantidades de 1 a 9999 y montos hasta S/ 99,999.99: `test_limite_cantidad_0_1_maxima_y_maxima_mas_1`, `test_limite_monto_maximo`) y RNF14 (búsquedas sin mayúsculas, tildes ni espacios: `core/tests/test_busquedas.py`).

**Nota 1 (RN12):** el informe dice que el ajuste «debe ser dispuesto por el administrador», pero en CUS20 lo registra el almacenero y el sistema no guarda quién lo dispuso. Hay que decidir en el informe: o se reescribe RN12 («lo registra el almacenero de la sede, con motivo obligatorio; el administrador lo revisa en Movimientos»), o se agrega un paso de autorización. Recomendado: reescribir.

## 3. Recorrido manual en el navegador (13 y 15/11/2026)

| Qué se probó | Resultado esperado | Resultado |
|---|---|---|
| Iniciar sesión con «ASalazar», con «  asalazar », con la contraseña + espacio, con el usuario antiguo «admin» | Entra, entra, no entra, no entra | Correcto |
| Modificar a la administradora poniéndole sede (incluso forzándolo) | Error «no lleva sede», no dice «modificado» | Correcto (corregido el 13/11) |
| Guardar un formulario sin cambiar nada | «No se hizo ningún cambio…» | Correcto |
| Venta: escribir el cliente y luego agregar o quitar productos | El cliente no se borra | Correcto (corregido el 13/11) |
| Orden de compra: cambiar cantidad o costo | Subtotal y total cambian al escribir; no se pierden al agregar o quitar | Correcto (corregido el 13/11) |
| Transferencia: elegir destino y luego agregar | El destino se mantiene | Correcto (corregido el 13/11) |
| Agregar 999 cuando hay 8 | «Stock insuficiente… hay 8» | Correcto |
| Ajuste de 3 000 000 000 unidades; costo «nan» en la orden | Mensaje junto al campo, sin error del servidor | Correcto (corregido el 15/11) |
| Buscar «neon», «audifonos», «rios» | Encuentra «Neón», «Audífonos», «Ríos» | Correcto (corregido el 15/11) |
| Tablas a 1280 y 1366 px (Movimientos, Consultar stock con 5 sedes, Reportes, Alertas, Usuarios) | Sin barra para los lados | Correcto |
| Todas las pantallas de los 4 roles | Sin error, sin «None», sin códigos internos | Correcto |
| Reportes en pantalla, PDF y Excel (3 tipos × todas las sedes / una) | Se generan | Correcto |

## 4. Pruebas de navegación

Qué pide la teoría: que cada enlace funcione y lleve a lo que dicen los requerimientos (aquí: el menú por rol de RF03 y la sección 5 de `PLAN_SISTEMA.md`).

| Qué se prueba | Cómo | Resultado |
|---|---|---|
| Cada opción del menú abre para los roles que la tienen y da «No tiene permiso» (403) a los demás | Prueba automática `test_rnf03_cada_rol_entra_solo_a_sus_pantallas`: las 16 opciones del menú × los 4 roles = 64 casos | En verde |
| El menú que se ve y los permisos de cada pantalla dicen lo mismo | `test_rnf03_el_menu_y_los_decoradores_dicen_lo_mismo`, `test_rnf03_toda_vista_del_sistema_tiene_rol_requerido` | En verde |
| Sin sesión, toda dirección lleva al inicio de sesión y, al entrar, vuelve a donde iba | `test_rnf02_sin_sesion_redirige_al_login`, `test_rnf02_sesion_vencida_vuelve_a_pedir_login` | En verde |
| Dirección inexistente → página 404 propia; dirección de otro rol → página 403 propia | `PaginasDeErrorTest` (`core/tests/test_acceso.py`) | En verde |
| Recorrido real (05/12/2026): se entró con un usuario de cada rol y se abrieron todas sus opciones del menú | Administrador 8 enlaces (Inicio, Consultar stock, Usuarios, Sedes, Categorías, Productos, Movimientos, Reportes), Compras 5, Vendedor 3, Almacenero 8: los mismos de la tabla de permisos | Todas abren, ninguna da error |
| Mapa completo de pantallas por rol | `docs/mapa_navegacion.md` (informe 3.4) | - |

## 5. Pruebas de contenido

Qué pide la teoría: revisar la sintaxis (ortografía), la semántica (que el texto diga lo correcto) y la estructura de lo que se muestra.

| Qué se revisó (05/12/2026) | Cómo | Resultado |
|---|---|---|
| Palabras sin tilde en textos visibles (sesión, código, número, categoría, mínimo, recepción, guía, contraseña, menú, etc.) | Búsqueda automática en las 31 plantillas y en los mensajes de vistas, servicios y formularios | 0 en textos visibles (los 36 avisos eran nombres de variables, clases de estilo o comentarios del código) |
| Guiones largos (raya, semirraya, signo menos) y el punto medio como separador, en pantallas | Búsqueda en plantillas | 0 en pantallas |
| Códigos internos (CUS, RN, RNF) o textos en inglés (Submit, Cancel, Save, Error…) en pantallas | Búsqueda en plantillas | 0 |
| «None», errores de Python o pantallas vacías | Las pantallas del menú de los 4 roles (22 aperturas) abiertas una por una | 0 |
| Que los mensajes digan exactamente lo que dice el informe (2.4) | Las pruebas de cada flujo alterno comparan el texto exacto del mensaje (por ejemplo «Stock insuficiente de «X»: hay N en <sede>.») | En verde |
| Formato de datos | Fechas «dd/mm/aaaa», dinero «S/ 2,499.90», cantidades alineadas a la derecha; títulos de pestaña «Pantalla \| PHANTOM» | Correcto |

## 6. Pruebas de configuración y compatibilidad

| Equipo / navegador | Versión | Servidor | Qué se probó | Resultado |
|---|---|---|---|---|
| PC de Joel (Windows 11), Google Chrome | 158 (al 05/12) | Local y publicado | Todo el sistema con los 4 roles (13 y 15/11); pantalla de inicio de sesión a 1366×768 sin ventana (05/12) | Correcto |
| PC de Joel (Windows 11), Microsoft Edge | 158 | Local | Pantalla de inicio de sesión a 1366×768 sin ventana (05/12) | Se ve igual que en Chrome |
| Navegador integrado de la app (motor Chromium) con emulación de celular 375×812 | - | Local | Las pantallas del menú de los 4 roles (22 aperturas): ancho de la página = ancho de la pantalla (sin barra para los lados); las tablas anchas se desplazan dentro de su recuadro (05/12) | Correcto |
| Chrome, vista de celular de las herramientas del navegador | 158 | Local | 21 pantallas a 375 px (13/11, E11) | Correcto (se corrigió un desborde en Recepción, defecto D-08) |
| Mozilla Firefox | - | - | **Pendiente:** no está instalado en la PC de Joel. Lo prueba otro integrante en E13 | Pendiente |
| Celular real (Android o iPhone) | - | Publicado | **Pendiente:** abrir https://phantom-pe.onrender.com y hacer una venta (E13) | Pendiente |

**Configuración del servidor:** el mismo código corre en dos configuraciones y ambas se probaron: *local* (`runserver`, `DEBUG=True`, PostgreSQL 17 local) y *publicado* (Gunicorn con 2 procesos, `DEBUG=False`, HTTPS obligatorio, Neon). Comprobado en el publicado (05/12): `http://` redirige a `https://` (301), certificado TLS 1.3 válido, cookies `Secure`, encabezado HSTS; detalle en `despliegue.md`. El sistema no depende de JavaScript para operar y trae Bootstrap, íconos y fuentes dentro de `static/` (funciona sin internet en local).

Nota: la captura sin ventana de Chrome a 390 px salía cortada a la derecha; se comprobó que es un límite del modo sin ventana (no acepta ventanas de menos de 500 px) y no del sistema, porque con la emulación de celular a 375 px no hay desborde.

## 7. Pruebas de desempeño (carga y tensión) - RNF04: respuesta en 3 s o menos

**Componente de prueba:** `docs/prueba_desempeno.py`. Simula usuarios de los 4 roles que inician sesión a la vez y abren **todas** las opciones de su menú (las toma de `core/permisos.py`); el Administrador además genera el inventario valorizado de toda la cadena y lo exporta a PDF y Excel, que es lo más pesado del sistema. Mide cada respuesta completa. Se corrió el 05/12/2026.

### 7.1 Carga: los 14 usuarios de la cadena a la vez (servidor local)

Carga esperada = todo el personal de los datos demo trabajando al mismo tiempo: 3 administradores, 1 encargado de compras, 5 vendedores y 5 almaceneros. Cada uno recorre su menú 3 veces (293 peticiones en 11 s).

| Pantalla | Peticiones | Promedio (s) | Máximo (s) | Cumple RNF04 |
|---|---|---|---|---|
| Iniciar sesión | 14 | 1.362 | 1.980 | Sí |
| Inicio | 42 | 0.164 | 0.322 | Sí |
| Consultar stock | 42 | 0.163 | 0.359 | Sí |
| Usuarios, Sedes, Categorías, Productos | 36 | 0.086 a 0.130 | 0.256 | Sí |
| Movimientos de inventario | 24 | 0.145 | 0.758 | Sí |
| Reportes de inventario y reporte valorizado en pantalla | 18 | 0.137 a 0.176 | 0.443 | Sí |
| Reporte valorizado en **PDF** | 9 | 1.303 | 2.530 | Sí |
| Reporte valorizado en Excel | 9 | 0.486 | 1.056 | Sí |
| Proveedores, Órdenes de compra, Alertas | 24 | 0.126 a 0.175 | 0.225 | Sí |
| Registrar venta | 15 | 0.140 | 0.241 | Sí |
| Solicitudes, Recepción, Ajuste, Transferencias | 60 | 0.139 a 0.183 | 0.761 | Sí |
| **Todas** | **293** | **0.252** | **2.530** | **Sí** (0 errores) |

Iniciar sesión es lo más lento de la navegación a propósito: la contraseña se comprueba con PBKDF2 (RNF01), que está hecho para tardar y así frenar a quien quiera adivinarla.

### 7.2 Tensión: se sube la cantidad de usuarios simultáneos (servidor local)

| Usuarios a la vez | Peticiones | Errores | Promedio (s) | Máximo (s) | Respuestas > 3 s | Cumple RNF04 |
|---|---|---|---|---|---|---|
| 10 | 81 | 0 | 0.28 | 1.20 | 0 | Sí |
| 25 | 192 | 0 | 0.71 | 2.90 | 0 | Sí |
| 50 | 389 | 1 | 0.93 | 4.23 | 14 (todas al iniciar sesión) | No |
| 100 | 743 | 16 | 1.25 | 6.37 | 36 | No |

(Promedio y máximo de todas las peticiones; el script muestra aparte pantallas e inicio de sesión.) **Punto de quiebre: entre 25 y 50 usuarios a la vez**, casi el doble de la carga esperada. Con 50 lo que pasa de 3 s es el inicio de sesión (50 contraseñas comprobadas al mismo instante en un solo proceso); las pantallas siguen por debajo de 3 s. Los errores a 50 y 100 usuarios no llegaron a Django: el servidor de desarrollo (`runserver`) solo deja 10 conexiones en espera y rechaza las demás. La primera corrida de tensión encontró además un defecto real, el D-12 (sección 8), ya corregido.

### 7.3 Sitio publicado (Render gratuito + Neon), sin iniciar sesión

Para no usar contraseñas contra el sitio publicado, solo se piden la pantalla de inicio de sesión y una hoja de estilos (cada visitante pide las dos, 3 veces).

| Visitantes a la vez | Peticiones | Errores | Promedio (s) | Máximo (s) | Cumple RNF04 |
|---|---|---|---|---|---|
| 1 | 6 | 0 | 0.19 | 0.20 | Sí |
| 5 | 30 | 0 | 0.28 | 0.53 | Sí |
| 10 | 60 | 0 | 0.40 | 0.74 | Sí |
| 25 | 150 | 0 | 0.88 | 1.74 | Sí |
| 50 | 300 | 0 | 1.71 | 4.08 | No (48 respuestas > 3 s) |

El plan gratuito tiene 0.1 CPU; con más de 25 visitantes a la vez pasa de 3 s, por encima de la carga esperada. **Otra limitación del plan gratuito:** si nadie entra en 15 minutos el sitio se duerme y la primera visita tarda cerca de 1 minuto (no es un defecto del sistema; antes de exponer, abrirlo con anticipación). En esta corrida el sitio estaba despierto (primera visita: 0.31 s).

### 7.4 Evaluación

Con la carga esperada (14 usuarios a la vez) **todas las pantallas cumplen RNF04**, en local y, para lo que se pudo medir sin contraseña, en el publicado. El sistema aguanta hasta unos 25 usuarios simultáneos dentro de los 3 s. Lo más lento es el PDF del inventario valorizado de toda la cadena (hasta 2.5 s con carga; en la primera corrida una de 9 exportaciones tardó 3.29 s mientras los otros 13 usuarios trabajaban). Si la cadena creciera, lo primero sería pasar a un plan pagado de Render (más CPU y procesos), sin tocar el código.

## 8. Registro de defectos

Defectos encontrados al probar y ya corregidos. Cada uno quedó cubierto por una prueba para que no vuelva (regresión).

| N.° | Fecha | Defecto encontrado | Causa | Corrección | Prueba que lo cubre |
|---|---|---|---|---|---|
| D-01 | 13/11/2026 | Al ponerle sede a un usuario Administrador, el sistema decía «modificado correctamente» pero no la guardaba | El servicio quitaba la sede sin avisar | Se rechaza con «Administrador no lleva sede porque trabaja con todas…» y el campo se bloquea en pantalla | `test_cus02_administrador_no_lleva_sede` |
| D-02 | 13/11/2026 | Guardar un formulario sin cambiar nada decía «modificado correctamente» | No se comparaba con lo que ya estaba guardado | Ahora dice «No se hizo ningún cambio en …» (todos los mantenimientos) | `test_cus02_guardar_sin_cambios_no_dice_modificado` |
| D-03 | 13/11/2026 | El usuario «ADMIN» no podía entrar aunque «admin» sí | El nombre de usuario se comparaba distinguiendo mayúsculas | El usuario no distingue mayúsculas (la contraseña sí) | `test_cus01_usuario_sin_distinguir_mayusculas` |
| D-04 | 13/11/2026 | Venta: lo escrito del cliente se borraba al agregar o quitar un producto | El borrador de la venta no guardaba los datos del cliente | Se conservan en el borrador | `test_cus12_lo_escrito_del_cliente_no_se_pierde_al_agregar_o_quitar` |
| D-05 | 13/11/2026 | Orden de compra: las cantidades y costos editados se perdían al agregar o quitar | Igual que D-04 | Se conservan; subtotal y total se recalculan al escribir | `test_cus16_lo_editado_no_se_pierde_al_quitar_o_agregar` |
| D-06 | 13/11/2026 | Transferencia: la sede de destino elegida se perdía al agregar un producto | Igual que D-04 | Se conserva | `test_cus21_la_sede_de_destino_no_se_pierde_al_agregar` |
| D-07 | 13/11/2026 | El navegador pedía un ícono (favicon) que no existía y quedaba un error 404 en cada página | Faltaba el archivo y su dirección | Se agregó el logo como ícono | `test_favicon_sin_sesion_lleva_al_logo` |
| D-08 | 13/11/2026 | En celular, la pantalla de Recepción de mercadería se salía por la derecha | Un bloque de la pantalla era más ancho que la pantalla del celular | Se ajustó el estilo (E11); revisadas las 21 pantallas a 375 px | Revisión manual a 375 px (sección 6) |
| D-09 | 15/11/2026 | Una cantidad de 3 000 000 000 o un costo «nan» daban error del servidor (500) | No había límite superior y «nan» pasaba como número | Límites: cantidades de 1 a 9999 y montos hasta S/ 99,999.99, con mensaje junto al campo (RNF13) | `test_limite_numero_enorme_en_pantalla_no_rompe_nada`, `test_costo_que_no_es_numero_en_la_orden`, `test_limite_cantidad_0_1_maxima_y_maxima_mas_1`, `test_limite_monto_maximo` |
| D-10 | 15/11/2026 | Buscar «neon» no encontraba «Joy-Con Neón» (lo mismo con «audifonos», «rios») | La búsqueda distinguía tildes | Búsquedas sin tildes con la extensión `unaccent` de PostgreSQL (RNF14) | `test_busca_sin_importar_tildes` y el resto de `core/tests/test_busquedas.py` |
| D-11 | 15/11/2026 | Alertas: un producto que ya venía en una orden de compra seguía diciendo «Sin solicitar» | La alerta solo miraba las solicitudes pendientes, no las órdenes en curso | Se suma lo que viene en camino (RN17): «En orden de compra OC-…» y no deja pedir de nuevo | `test_cus14_lo_que_viene_alcanza_el_minimo_queda_cubierta`, `test_cus15_no_pide_si_lo_que_viene_alcanza_el_minimo` |
| D-12 | 05/12/2026 | Prueba de tensión local: con 50 usuarios a la vez, 15 pantallas dieron error del servidor (500) | En local cada petición abre un hilo nuevo y la conexión a PostgreSQL quedaba guardada 10 minutos (`conn_max_age=600`); se acumularon hasta llenar las 100 que acepta la base («demasiados clientes») | En local (`DEBUG=True`) la conexión se cierra al terminar cada petición; en el publicado se mantiene, porque Gunicorn usa 2 procesos fijos (`phantom/settings.py`) | `docs/prueba_desempeno.py`: después de corregir, 0 errores del servidor a 50 y 100 usuarios (sección 7.2) |

**Estado:** 12 defectos encontrados, 12 corregidos, 0 abiertos. Pendientes que no son defectos: probar en Firefox y en un celular real (sección 6).
