# Pruebas del sistema PHANTOM, por tipo

Resultado al 15/11/2026: **223 pruebas automáticas en verde** sobre PostgreSQL 17, más el recorrido manual en el navegador con los 4 roles.

```bash
.venv\Scripts\python manage.py test                  # todas
.venv\Scripts\python manage.py test core.tests.test_valores_limite   # solo un tipo
```

## 1. Resumen por tipo de prueba

| Tipo de prueba | Qué se comprueba | Dónde está | N.° |
|---|---|---|---|
| **Funcionales / caja negra** | Cada caso de uso con su flujo básico y cada flujo alterno, mirando solo entradas y lo que muestra la pantalla (sin mirar el código). Los nombres siguen la tabla 2.4: `test_cus12_fa42_…` = CUS12, flujo alterno 4.2. | `test_cus*.py`, `test_productos.py`, `test_mantenimientos.py` | 99 |
| **Búsquedas y filtros** (funcional) | Buscan por parte del texto, sin importar mayúsculas, tildes ni espacios; código completo en venta, ajuste y transferencia; filtros combinados; «sin resultados». | `core/tests/test_busquedas.py` | 13 |
| **Valores límite** (Boundary Value Analysis) | El valor justo en el borde se acepta y el que lo pasa por uno se rechaza: cantidad 0/1/9999/10000, vender todo el stock y uno más, alerta con stock = mínimo y mínimo + 1, DNI de 7/8/9 dígitos, RUC de 10/11/12, carné de 8/9/12/13, precio 0.00/0.01, precio = costo y un céntimo menos, monto máximo S/ 99,999.99, fechas iguales y cruzadas, 30 de febrero. | `core/tests/test_valores_limite.py` | 15 |
| **Negativas** (Negative Testing) | Lo que no se debe aceptar: contraseña con espacio o en minúsculas, usuario con espacio, campos vacíos, letras/decimales/negativos en cantidades, costo «nan», direcciones inventadas (404), parámetros manipulados, GET en acciones que cambian datos (405), formulario sin token (403). Nunca debe salir error 500 ni guardarse nada. | `core/tests/test_pruebas_negativas.py` y los `fa…` de cada CUS | 17 |
| **Reglas de negocio** | Cada regla RN01–RN17 tiene al menos una prueba (tabla de la sección 2). | repartidas | — |
| **Seguridad y acceso** (RNF01–RNF03) | Contraseña cifrada, sesión obligatoria, cierre a los 30 min, cada rol solo entra a sus pantallas, nadie ve datos de otra sede, inyección SQL en el login, código HTML en nombres (XSS), token CSRF. | `core/tests/test_acceso.py` y `test_pruebas_negativas.py` | 20 + 9 |
| **Integridad de la base de datos** (unitarias de modelo) | Restricciones UNIQUE y CHECK: código duplicado, stock negativo, DNI de 8 dígitos, movimientos que no se modifican, numeración correlativa. Se prueban directo contra PostgreSQL, saltándose las pantallas. | `test_modelos.py` (4 apps) | 30 |
| **Unitarias del núcleo** | La única función que cambia el stock (`actualizar_stock`): suma, resta, crea el movimiento, nunca negativo, todo o nada. | `inventario/tests/test_nucleo.py` | 12 |
| **Concurrencia** (RNF08) | Dos ventas del último producto al mismo tiempo: solo una pasa. Al confirmar se vuelve a verificar el stock. | `test_rnf08_…`, `test_cus12_concurrencia_…`, `test_cus21_al_registrar_…` | 3 |
| **Regresión** | Toda la batería se corre después de cada cambio; un cambio no se sube si alguna falla. | todas | 223 |
| **Datos de prueba** | El comando de datos demo se puede correr varias veces sin duplicar y renombra los usuarios antiguos sin perder su historial. | `core/tests/test_datos_demo.py` | 5 |
| **Exploratorias y de aceptación** (manuales) | Recorrido en el navegador con los 4 roles pensando qué debería pasar en cada pantalla (sección 3). | — | — |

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
