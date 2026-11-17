"""Servicios de reportes (capa de control): CUS24 Generar reporte de inventario (c_GenerarReporte)
y CUS25 Exportar reporte. La app no tiene tablas propias: lee el stock por sede y el catálogo.
"""

from decimal import Decimal
from io import BytesIO

from django.db.models import F
from django.template.loader import render_to_string
from django.utils import timezone

from core.errores import DatosNoValidos
from core.models import Sede
from inventario.models import ProductoSede

TIPOS = {
    "STOCK": "Stock actual",
    "MINIMO": "Productos en stock mínimo",
    "VALORIZADO": "Inventario valorizado",
}
FORMATOS = {"PDF", "EXCEL"}


def obtener_sedes():
    """c_GenerarReporte, paso 2: sedes activas para elegir (más la opción «Todas»)."""
    return Sede.objects.filter(activo=True).order_by("nombre")


def generar_reporte(tipo, sede=None):
    """c_GenerarReporte (CUS24 pasos 3-4). `sede` = None significa «Todas» (una fila por producto y sede).

    Devuelve un diccionario con columnas, filas y totales. Si no hay filas, `vacio` es True
    (flujo alterno 4.1 «No existe información»).
    """
    if tipo not in TIPOS:
        raise DatosNoValidos("Seleccione el tipo de reporte.", campo="tipo")
    filas_bd = (ProductoSede.objects.filter(producto__activo=True, sede__activo=True)
                .select_related("producto", "producto__categoria", "sede")
                .order_by("sede__nombre", "producto__nombre"))
    if sede is not None:
        filas_bd = filas_bd.filter(sede=sede)
    if tipo == "MINIMO":
        filas_bd = filas_bd.filter(stock__lte=F("producto__stock_minimo"))

    columnas = [("Código", "codigo", "codigo"), ("Producto", "producto", ""), ("Categoría", "categoria", ""),
                ("Sede", "sede", ""), ("Stock", "stock", "num")]
    if tipo == "MINIMO":
        columnas += [("Mínimo", "minimo", "num"), ("Faltante", "faltante", "num")]
    if tipo == "VALORIZADO":
        columnas += [("Costo unit.", "costo", "dinero"), ("Valor", "valor", "dinero")]

    filas, unidades, faltante_total, valor_total = [], 0, 0, Decimal("0.00")
    for f in filas_bd:
        p = f.producto
        fila = {"codigo": p.codigo, "producto": p.nombre, "categoria": p.categoria.nombre, "sede": f.sede.nombre,
                "stock": f.stock}
        if tipo == "MINIMO":
            fila["minimo"] = p.stock_minimo
            fila["faltante"] = p.stock_minimo - f.stock
            faltante_total += fila["faltante"]
        if tipo == "VALORIZADO":
            fila["costo"] = p.costo
            fila["valor"] = p.costo * f.stock
            valor_total += fila["valor"]
        unidades += f.stock
        filas.append(fila)

    totales = {"stock": unidades}
    if tipo == "MINIMO":
        totales["faltante"] = faltante_total
    if tipo == "VALORIZADO":
        totales["valor"] = valor_total
    return {
        "tipo": tipo, "titulo": TIPOS[tipo], "sede": sede.nombre if sede else "Todas las sedes",
        "sede_id": sede.pk if sede else "", "fecha": timezone.localtime(), "columnas": columnas, "filas": filas,
        "totales": totales, "productos": len(filas), "vacio": not filas,
    }


def exportar_reporte(reporte, formato):
    """CUS25 Exportar reporte. Devuelve (contenido, tipo de archivo, nombre de archivo)."""
    if formato not in FORMATOS:
        raise DatosNoValidos("Formato de exportación no válido.")
    if reporte["vacio"]:
        raise DatosNoValidos("No existe información para exportar.")
    nombre = f"reporte_{reporte['tipo'].lower()}_{reporte['fecha']:%Y%m%d_%H%M}"
    if formato == "PDF":
        return _pdf(reporte), "application/pdf", f"{nombre}.pdf"
    return _excel(reporte), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"{nombre}.xlsx"


ANCHOS_PDF = {"codigo": 14, "producto": 30, "categoria": 16, "sede": 15, "stock": 7, "minimo": 7,
              "faltante": 8, "costo": 11, "valor": 12}   # proporción de cada columna en la hoja


def _pdf(reporte):
    from xhtml2pdf import pisa

    total = sum(ANCHOS_PDF[clave] for _t, clave, _c in reporte["columnas"])
    # El ancho va como texto con punto decimal: la plantilla en español lo escribiría con coma («17,1»).
    columnas = [(titulo, clave, clase, f"{ANCHOS_PDF[clave] * 100 / total:.1f}")
                for titulo, clave, clase in reporte["columnas"]]
    salida = BytesIO()
    resultado = pisa.CreatePDF(render_to_string("reportes/reporte_pdf.html", {"r": reporte, "columnas": columnas}),
                               dest=salida, encoding="utf-8")
    if resultado.err:
        raise DatosNoValidos("No se pudo generar el PDF.")
    return salida.getvalue()


def _excel(reporte):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    libro = Workbook()
    hoja = libro.active
    hoja.title = reporte["titulo"][:31]
    morado = PatternFill("solid", fgColor="24124A")
    hoja["A1"] = f"PHANTOM: {reporte['titulo']}"
    hoja["A1"].font = Font(bold=True, size=14)
    hoja["A2"] = f"Sede: {reporte['sede']}"
    hoja["A3"] = f"Generado: {reporte['fecha']:%d/%m/%Y %H:%M}"
    fila_titulos = 5
    primera = fila_titulos + 1
    ultima = fila_titulos + len(reporte["filas"])
    letra = {clave: get_column_letter(i) for i, (_t, clave, _c) in enumerate(reporte["columnas"], start=1)}
    # Columnas que Excel calcula solo (si se corrige un stock o un costo, se recalcula todo).
    formulas = {
        "valor": lambda n: f"={letra['stock']}{n}*{letra['costo']}{n}",
        "faltante": lambda n: f"={letra['minimo']}{n}-{letra['stock']}{n}",
    }
    for indice, (titulo, _clave, _clase) in enumerate(reporte["columnas"], start=1):
        celda = hoja.cell(row=fila_titulos, column=indice, value=titulo)
        celda.font, celda.fill = Font(bold=True, color="FFFFFF"), morado
        celda.alignment = Alignment(horizontal="center")
    for n, fila in enumerate(reporte["filas"], start=primera):
        for indice, (_titulo, clave, clase) in enumerate(reporte["columnas"], start=1):
            valor = fila[clave]
            if clave in formulas:
                valor = formulas[clave](n)
            elif clase == "dinero":
                valor = float(valor)
            elif clave == "codigo" and str(valor).isdigit() and len(str(valor)) <= 15:
                valor = int(valor)          # como número: Excel no marca «número guardado como texto»
            celda = hoja.cell(row=n, column=indice, value=valor)
            if clase == "dinero":
                celda.number_format = '"S/" #,##0.00'
            elif clave == "codigo":
                celda.number_format = "0"
                celda.alignment = Alignment(horizontal="left")
    fila_total = ultima + 1
    hoja.cell(row=fila_total, column=1, value="Total").font = Font(bold=True)
    for indice, (_titulo, clave, clase) in enumerate(reporte["columnas"], start=1):
        if clave in reporte["totales"]:
            celda = hoja.cell(row=fila_total, column=indice,
                              value=f"=SUM({letra[clave]}{primera}:{letra[clave]}{ultima})")
            celda.font = Font(bold=True)
            if clase == "dinero":
                celda.number_format = '"S/" #,##0.00'
    hoja.freeze_panes = f"A{primera}"                                    # los títulos quedan fijos al bajar
    hoja.auto_filter.ref = f"A{fila_titulos}:{letra[reporte['columnas'][-1][1]]}{ultima}"   # filtro por columna
    for indice, ancho in enumerate([16, 42, 22, 20, 10, 12, 14], start=1):
        hoja.column_dimensions[get_column_letter(indice)].width = ancho
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
