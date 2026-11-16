# Mapa de navegación por rol (para la sección 3.4 Interfaces)

Así se recorre el sistema según el rol. Todas las rutas empiezan en **Iniciar sesión** y, al entrar, en **Inicio** (`i_Principal`). El menú lateral muestra solo las opciones del rol (RF03) y cada pantalla vuelve a validar el rol (RNF03).

- **Estructura del contenido:** jerárquica (menú por grupos → pantalla → pantalla de detalle o de confirmación).
- **Estilo de interacción:** menús + formularios (Shneiderman). Cada pantalla de trabajo está dividida en **pasos numerados** (1 Producto → 2 Detalle → 3 Cliente/Envío).
- **Nombres:** la columna «Interfaz» usa los nombres del informe (`i_…`) donde existen; las demás son pantallas de apoyo.

## Pantallas comunes a los 4 roles

| Pantalla | Interfaz | Dirección | Qué se hace |
|---|---|---|---|
| Iniciar sesión | `i_IniciarSesion` (CUS01) | `/iniciar-sesion/` | Usuario, contraseña, **Ingresar**. |
| Inicio | `i_Principal` | `/` | Resumen del día según el rol: cifras que importan hoy (cada una lleva a su pantalla; en ámbar las que piden atención), la acción principal del rol y lo último que pasó. Los módulos están en el menú lateral, no se repiten aquí. |
| Consultar stock | `i_ConsultarStock` (CUS10) | `/inventario/stock/` | Buscar por código, nombre o categoría; stock de la sede propia y de las demás; stock mínimo en rojo. |
| Cerrar sesión | (CUS01) | botón del menú | Vuelve a Iniciar sesión. |

## Administrador

```
Inicio
├── Consultar stock
├── Administración
│   ├── Usuarios ─────────── Nuevo usuario · Modificar · Activar/Desactivar            (CUS02)
│   ├── Sedes ────────────── Nueva sede · Modificar · Activar/Desactivar               (CUS03)
│   ├── Categorías ───────── Nueva categoría · Modificar · Activar/Desactivar          (CUS04)
│   └── Productos  (i_ListadoProductos) ─┬─ Registrar producto (i_RegistrarProducto)  (CUS05) ★
│                                        ├─ Modificar producto                         (CUS07)
│                                        └─ Desactivar/Activar                         (CUS08)
└── Consultas
    ├── Movimientos de inventario (todas las sedes, filtro por sede)                   (CUS23)
    └── Reportes de inventario (i_Reportes) ── Generar ── Exportar PDF · Exportar Excel (CUS24 ★, CUS25)
```

## Vendedor (solo su sede)

```
Inicio
├── Consultar stock
└── Ventas
    └── Registrar venta (i_RegistrarVenta)                                             (CUS12 ★, CUS11)
        │   1 Producto: Agregar (lista para elegir si hay varias coincidencias)
        │   2 Detalle: Quitar · Total
        │   3 Cliente: Buscar cliente · nombre si es nuevo
        │   Confirmar venta · Cancelar venta
        └── Comprobante de venta (i_ComprobanteVenta) ── Imprimir · Descargar PDF · Nueva venta (CUS13)
```

## Almacenero (solo su sede)

```
Inicio
├── Consultar stock
├── Almacén
│   ├── Alertas de stock mínimo ── Solicitar reposición ──┐                            (CUS14)
│   ├── Solicitudes de reposición ◄─────────────────────────┘ producto → cantidad → Registrar (CUS15)
│   ├── Recepción de mercadería (i_RecepcionMercaderia)                                (CUS19 ★)
│   │       1 Órdenes pendientes: Seleccionar
│   │       2 Qué llegó: cantidades, guía, observaciones → Registrar recepción
│   ├── Ajuste de inventario (i_AjusteInventario)                                      (CUS20 ★)
│   │       1 Producto: Buscar   2 Datos: tipo, cantidad, motivo → Registrar ajuste
│   └── Transferencias (i_ListadoTransferencias)
│           ├── Nueva transferencia (i_RegistrarTransferencia)                         (CUS21 ★)
│           │       1 Producto: Agregar   2 Detalle: Quitar   3 Envío: Hacia → Registrar envío · Cancelar
│           └── Revisar y confirmar (por recibir) / Ver (historial)                    (CUS22)
└── Consultas
    └── Movimientos de inventario (solo su sede)                                       (CUS23)
```

## Encargado de Compras (todas las sedes)

```
Inicio
├── Consultar stock
├── Compras
│   ├── Proveedores ──────── Nuevo proveedor · Modificar · Activar/Desactivar          (CUS09)
│   └── Órdenes de compra (i_ListadoOrdenes) ── filtros                                (CUS17)
│           ├── Nueva orden (i_GenerarOrden)                                           (CUS16 ★)
│           │       1 Proveedor y sede → Ver solicitudes
│           │       2 Solicitudes pendientes → Agregar seleccionadas
│           │       3 Producto directo → Agregar
│           │       4 Detalle (cantidad y costo editables) → Actualizar totales · Generar orden · Cancelar
│           ├── Ver orden ── Imprimir · Descargar PDF
│           └── Anular → pantalla de confirmación                                      (CUS18)
└── Almacén
    └── Alertas de stock mínimo (todas las sedes, filtro por sede) ── Generar orden de compra (CUS14)
```

★ = uno de los 7 casos de uso seleccionados del informe.

## Pantallas de error (todos)
- **No tiene permiso** (403): al abrir la dirección de otro rol. Botón «Volver al inicio».
- **Página no encontrada** (404): dirección inexistente.

## Cómo encajan los roles (ciclo del inventario)
`Almacenero: Alerta → Solicitud` → `Compras: Orden de compra` → `Almacenero: Recepción (entra stock)` → `Vendedor: Venta (sale stock)` → `Almacenero: Transferencia entre sedes / Ajuste` → `Administrador: Reportes`.
