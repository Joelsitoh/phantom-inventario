-- Consultas de ejemplo de la base de datos PHANTOM (informe 3.6; lo que pide la rúbrica de ML_S10,
-- págs. 30-31: tres INSERT de prueba, una consulta y la prueba de la regla crítica).
--
-- Dónde ejecutarlo: en una base de PRUEBA creada con esquema.sql, no en la base real del sistema
-- (la real ya tiene sedes y productos con estos códigos). Desde la carpeta sistema/:
--   "C:\Program Files\PostgreSQL\17\bin\createdb.exe" -U postgres phantom_prueba
--   "C:\Program Files\PostgreSQL\17\bin\psql.exe" -U postgres -d phantom_prueba -f docs\esquema.sql
--   "C:\Program Files\PostgreSQL\17\bin\psql.exe" -U postgres -d phantom_prueba -f docs\consultas_ejemplo.sql
-- Las partes 1 a 3 se ejecutan de corrido (psql sigue después de cada error esperado de la parte 3;
-- en pgAdmin, seleccionar y ejecutar un bloque a la vez). La parte 4 se hace con dos ventanas.
-- La consulta de la parte 2 también se puede correr en la base real: solo lee.
-- En el sistema nadie escribe estas sentencias: las hace Django desde los servicios. Aquí se
-- escriben a mano solo para mostrar que la base, por sí sola, cumple las reglas.


-- =====================================================================================
-- 1. INSERT de prueba
-- =====================================================================================

-- INSERT 1: dos sedes (cada sede es una tienda con su almacén).
INSERT INTO core_sede (codigo, nombre, direccion, ciudad, activo) VALUES
    ('TRU', 'Phantom Trujillo', 'Av. España 1250', 'Trujillo', true),
    ('CIX', 'Phantom Chiclayo', 'Av. Balta 830', 'Chiclayo', true);

-- INSERT 2: una categoría.
INSERT INTO catalogo_categoria (nombre, descripcion, activo)
VALUES ('Videojuegos', 'Juegos físicos para consolas y PC.', true);

-- INSERT 3: un producto de esa categoría.
INSERT INTO catalogo_producto (codigo, nombre, descripcion, plataforma, marca, precio_venta, costo,
                               stock_minimo, activo, categoria_id)
VALUES ('7750000000017', 'God of War Ragnarök', '', 'PLAYSTATION', 'Sony', 199.90, 140.00, 4, true,
        (SELECT id FROM catalogo_categoria WHERE nombre = 'Videojuegos'));

-- Datos de apoyo para las partes 2 a 4.
-- a) El producto nace con stock 0 en cada sede activa (lo mismo que hace registrar_producto()).
INSERT INTO inventario_productosede (producto_id, sede_id, stock)
SELECT p.id, s.id, 0
FROM catalogo_producto p CROSS JOIN core_sede s
WHERE p.codigo = '7750000000017' AND s.activo;

-- b) Un almacenero y dos vendedores de Trujillo (contraseña «!» = no puede iniciar sesión).
INSERT INTO core_usuario (password, is_superuser, username, first_name, last_name, email, is_staff,
                          is_active, date_joined, dni, rol, sede_id)
SELECT '!', false, u.username, u.nombres, u.apellidos, '', false, true, now(), u.dni, u.rol,
       (SELECT id FROM core_sede WHERE codigo = 'TRU')
FROM (VALUES ('lvega', 'Luis', 'Vega Torres', '70000012', 'ALMACENERO'),
             ('vrios', 'Valeria', 'Ríos Castro', '70000011', 'VENDEDOR'),
             ('pvendedor', 'Pedro', 'Prueba Uno', '70000099', 'VENDEDOR'))
     AS u(username, nombres, apellidos, dni, rol);

-- c) Stock inicial: en Trujillo queda UNA sola unidad (para la parte 4) y en Chiclayo 8.
--    Como en el sistema, cada cambio de stock va con su movimiento (ajuste «inventario inicial»).
UPDATE inventario_productosede ps SET stock = x.cantidad
FROM (VALUES ('TRU', 1), ('CIX', 8)) AS x(sede, cantidad), core_sede s
WHERE s.codigo = x.sede AND ps.sede_id = s.id
  AND ps.producto_id = (SELECT id FROM catalogo_producto WHERE codigo = '7750000000017');

INSERT INTO inventario_movimientoinventario (fecha_hora, tipo, cantidad, stock_resultante, motivo,
                                             documento_referencia, producto_id, sede_id, usuario_id)
SELECT now(), 'AJUSTE_POSITIVO', ps.stock, ps.stock, 'INVENTARIO_INICIAL', 'AJUSTE',
       ps.producto_id, ps.sede_id, (SELECT id FROM core_usuario WHERE username = 'lvega')
FROM inventario_productosede ps
WHERE ps.stock > 0;


-- =====================================================================================
-- 2. Consulta: stock de un producto en cada sede (lo que muestra «Consultar stock»)
-- =====================================================================================
SELECT p.codigo,
       p.nombre                       AS producto,
       s.nombre                       AS sede,
       ps.stock,
       p.stock_minimo,
       CASE WHEN ps.stock <= p.stock_minimo THEN 'En stock mínimo' ELSE 'Normal' END AS estado
FROM inventario_productosede ps
JOIN catalogo_producto p ON p.id = ps.producto_id
JOIN core_sede s        ON s.id = ps.sede_id
WHERE p.codigo = '7750000000017' AND s.activo
ORDER BY s.nombre;

-- Resultado obtenido en la base de prueba (05/12/2026):
--     codigo     |      producto      |       sede       | stock | stock_minimo |     estado
-- ---------------+--------------------+------------------+-------+--------------+-----------------
--  7750000000017 | God of War Ragnarök | Phantom Chiclayo |     8 |            4 | Normal
--  7750000000017 | God of War Ragnarök | Phantom Trujillo |     1 |            4 | En stock mínimo


-- =====================================================================================
-- 3. Reglas de integridad: la base rechaza lo que no cumple, aunque alguien se salte el sistema
--    (cada sentencia DEBE fallar; el mensaje esperado va debajo)
-- =====================================================================================

-- RN01: código de producto repetido.
INSERT INTO catalogo_producto (codigo, nombre, descripcion, plataforma, marca, precio_venta, costo,
                               stock_minimo, activo, categoria_id)
VALUES ('7750000000017', 'Otro producto', '', 'PC', 'X', 10, 5, 0, true,
        (SELECT id FROM catalogo_categoria WHERE nombre = 'Videojuegos'));
-- ERROR: llave duplicada viola restricción de unicidad «catalogo_producto_codigo_key»

-- RN03: el stock nunca queda negativo.
UPDATE inventario_productosede SET stock = -1
WHERE sede_id = (SELECT id FROM core_sede WHERE codigo = 'TRU');
-- ERROR: ... viola la restricción «check» «productosede_stock_no_negativo»

-- RN12: un ajuste sin motivo.
INSERT INTO inventario_movimientoinventario (fecha_hora, tipo, cantidad, stock_resultante, motivo,
                                             documento_referencia, producto_id, sede_id, usuario_id)
SELECT now(), 'AJUSTE_NEGATIVO', 1, 0, NULL, 'AJUSTE', producto_id, sede_id,
       (SELECT id FROM core_usuario WHERE username = 'lvega')
FROM inventario_productosede WHERE sede_id = (SELECT id FROM core_sede WHERE codigo = 'TRU');
-- ERROR: ... viola la restricción «check» «movimiento_motivo_solo_en_ajustes»

-- RN13: una transferencia a la misma sede de origen.
INSERT INTO inventario_transferencia (numero, fecha_envio, estado, sede_origen_id, sede_destino_id,
                                      usuario_envio_id)
SELECT 'TR-999999', now(), 'ENVIADA', s.id, s.id, (SELECT id FROM core_usuario WHERE username = 'lvega')
FROM core_sede s WHERE s.codigo = 'TRU';
-- ERROR: ... viola la restricción «check» «transferencia_sedes_distintas»

-- Precio de venta 0.
INSERT INTO catalogo_producto (codigo, nombre, descripcion, plataforma, marca, precio_venta, costo,
                               stock_minimo, activo, categoria_id)
VALUES ('7750000099999', 'Producto gratis', '', 'PC', 'X', 0, 0, 0, true,
        (SELECT id FROM catalogo_categoria WHERE nombre = 'Videojuegos'));
-- ERROR: ... viola la restricción «check» «producto_precio_venta_mayor_0»

-- DNI de 7 dígitos.
INSERT INTO core_usuario (password, is_superuser, username, first_name, last_name, email, is_staff,
                          is_active, date_joined, dni, rol, sede_id)
VALUES ('!', false, 'dnicorto', 'Dni', 'Corto', '', false, true, now(), '1234567', 'ADMINISTRADOR', NULL);
-- ERROR: ... viola la restricción «check» «usuario_dni_8_digitos»

-- Vendedor sin sede.
INSERT INTO core_usuario (password, is_superuser, username, first_name, last_name, email, is_staff,
                          is_active, date_joined, dni, rol, sede_id)
VALUES ('!', false, 'sinsede', 'Sin', 'Sede', '', false, true, now(), '12345678', 'VENDEDOR', NULL);
-- ERROR: ... viola la restricción «check» «usuario_sede_obligatoria_vendedor_almacenero»

-- Borrar una sede que tiene stock e historia.
DELETE FROM core_sede WHERE codigo = 'TRU';
-- ERROR: ... viola la llave foránea «..._fk_core_sede_id»


-- =====================================================================================
-- 4. Prueba de la regla crítica (RNF08, RN03): dos vendedores venden a la vez la ÚLTIMA unidad
--    Es nuestra «doble reserva» de ML_S10. Solo una venta debe pasar.
-- =====================================================================================
-- Se hace con DOS ventanas de consulta abiertas sobre phantom_prueba (pgAdmin: dos «Query Tool»;
-- o dos psql). Ejecutar los pasos en este orden. Es lo mismo que hace actualizar_stock() en
-- inventario/services.py: bloquea la fila del stock (SELECT ... FOR UPDATE), vuelve a mirar el
-- stock y recién entonces resta y registra el movimiento, todo dentro de una transacción.

-- Paso 1 [ventana A, vendedora vrios]:
--   BEGIN;
--   SELECT ps.stock FROM inventario_productosede ps
--   JOIN core_sede s ON s.id = ps.sede_id JOIN catalogo_producto p ON p.id = ps.producto_id
--   WHERE s.codigo = 'TRU' AND p.codigo = '7750000000017'
--   FOR UPDATE OF ps;                                    -- devuelve 1: hay stock, sigue la venta

-- Paso 2 [ventana B, vendedor pvendedor, al mismo tiempo]:
--   BEGIN;
--   (la misma consulta SELECT ... FOR UPDATE OF ps)      -- NO responde: espera a que A termine

-- Paso 3 [ventana A]: resta, registra el movimiento y confirma.
--   UPDATE inventario_productosede SET stock = stock - 1
--   WHERE sede_id = (SELECT id FROM core_sede WHERE codigo = 'TRU')
--     AND producto_id = (SELECT id FROM catalogo_producto WHERE codigo = '7750000000017');
--   INSERT INTO inventario_movimientoinventario (fecha_hora, tipo, cantidad, stock_resultante, motivo,
--          documento_referencia, producto_id, sede_id, usuario_id)
--   SELECT now(), 'SALIDA_VENTA', 1, ps.stock, NULL, 'CV-000001', ps.producto_id, ps.sede_id,
--          (SELECT id FROM core_usuario WHERE username = 'vrios')
--   FROM inventario_productosede ps
--   WHERE ps.sede_id = (SELECT id FROM core_sede WHERE codigo = 'TRU')
--     AND ps.producto_id = (SELECT id FROM catalogo_producto WHERE codigo = '7750000000017');
--   COMMIT;

-- Paso 4 [ventana B]: su SELECT por fin responde, pero con stock 0. El sistema aquí muestra
--   «Stock insuficiente de «God of War Ragnarök»: hay 0 ...» y deshace todo:
--   ROLLBACK;
--   Y aunque alguien intentara restar igual (UPDATE ... SET stock = stock - 1), la base lo rechaza:
--   ERROR: ... viola la restricción «check» «productosede_stock_no_negativo»

-- Paso 5 [cualquier ventana]: comprobar el resultado.
--   SELECT s.codigo, ps.stock,
--          (SELECT count(*) FROM inventario_movimientoinventario m
--           WHERE m.tipo = 'SALIDA_VENTA' AND m.sede_id = s.id) AS ventas_registradas
--   FROM inventario_productosede ps JOIN core_sede s ON s.id = ps.sede_id
--   WHERE s.codigo = 'TRU';
--   Esperado: stock 0 y ventas_registradas 1 (una sola venta pasó, nunca stock -1).

-- Resultado obtenido (05/12/2026, los pasos 1 a 5 ejecutados con dos conexiones a la vez):
--   la ventana B esperó hasta el COMMIT de A (unos 2 s), luego leyó stock 0 y se canceló;
--   su UPDATE de prueba fue rechazado por «productosede_stock_no_negativo»;
--   al final: stock 0 en Trujillo y 1 sola salida por venta.
--
-- La misma prueba está automatizada en el sistema, con dos hilos reales sobre PostgreSQL:
--   .venv\Scripts\python manage.py test inventario.tests.test_nucleo.ConcurrenciaTest.test_rnf08_dos_ventas_simultaneas_del_ultimo_producto
--   Resultado: «Ran 1 test ... OK» (el vendedor A registra la venta, el B es rechazado, stock 0
--   y un solo movimiento de salida). Se comprobó también al revés: sin el bloqueo de la fila,
--   las dos ventas pasaban.
