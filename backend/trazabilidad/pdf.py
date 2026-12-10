"""Generación dinámica del certificado PDF a partir de los antecedentes
registrados (no se usan PDF estáticos)."""
from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

from django.conf import settings
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

AZUL = colors.HexColor("#0b3a5b")
ZONA = ZoneInfo(settings.TIME_ZONE)


def _fecha(valor):
    if not valor:
        return "—"
    try:
        return datetime.fromisoformat(str(valor)).astimezone(ZONA).strftime("%d-%m-%Y %H:%M")
    except ValueError:
        return str(valor)


def _tabla(filas, anchos, encabezado=True):
    t = Table(filas, colWidths=anchos)
    estilo = [
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c4ce")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if encabezado:
        estilo += [("BACKGROUND", (0, 0), (-1, 0), AZUL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    else:
        estilo += [("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8eef3")), ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold")]
    t.setStyle(TableStyle(estilo))
    return t


def generar_pdf_certificado(c: dict, hash_contenido: str) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                            title=f"Certificado {c['certificado']['codigo']}", author=c["empresa"])
    st = getSampleStyleSheet()
    titulo = ParagraphStyle("t", parent=st["Title"], textColor=AZUL, fontSize=17, spaceAfter=4)
    sub = ParagraphStyle("s", parent=st["Heading3"], textColor=AZUL, spaceBefore=10, spaceAfter=4)
    normal = ParagraphStyle("n", parent=st["Normal"], fontSize=9, leading=12)
    ancho = A4[0] - 4 * cm

    cert, cli, op, ev = c["certificado"], c["cliente"], c["operacion"], c["evaluacion"]
    url = f"{settings.FRONTEND_URL}/verificar/{cert['codigo']}"

    codigo_qr = qr.QrCodeWidget(url)
    x0, y0, x1, y1 = codigo_qr.getBounds()
    dibujo = Drawing(3 * cm, 3 * cm, transform=[3 * cm / (x1 - x0), 0, 0, 3 * cm / (y1 - y0), 0, 0])
    dibujo.add(codigo_qr)

    cabecera = Table([[
        [Paragraph(c["empresa"], normal), Paragraph("CERTIFICADO DE CADENA DE FRÍO", titulo),
         Paragraph(f"<b>N° {cert['codigo']}</b> · Emitido el {_fecha(cert['emitido_en'])} por {cert['emitido_por']}", normal)],
        dibujo,
    ]], colWidths=[ancho - 3.2 * cm, 3.2 * cm])
    cabecera.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))

    elementos = [
        cabecera,
        Spacer(1, 6),
        Paragraph(
            f"Se certifica que la operación de transporte <b>{op['codigo']}</b> mantuvo la cadena de frío dentro del rango "
            f"normal de conservación (<b>{ev['rango_normal']}</b>) durante todo el período registrado.", normal),
        Paragraph("Cliente", sub),
        _tabla([["RUT", cli["rut"]], ["Razón social", cli["razon_social"]], ["Dirección", f"{cli['direccion']}, {cli['ciudad']}"]],
               [4 * cm, ancho - 4 * cm], encabezado=False),
        Paragraph("Operación de transporte", sub),
        _tabla([
            ["Camión", op["camion"]], ["Origen", op["origen"]], ["Destino", op["destino"]],
            ["Salida", _fecha(op["salida"])], ["Llegada", _fecha(op["llegada"])],
            ["Entrega", f"{_fecha(op['entrega'])} — recibido por {op['receptor'] or '—'} {op['receptor_rut'] or ''}"],
        ], [4 * cm, ancho - 4 * cm], encabezado=False),
        Paragraph("Productos y lotes", sub),
        _tabla([["Lote", "Producto", "Cantidad", "Peso (kg)", "Vencimiento"]] + [
            [l["codigo"], l["producto"], str(l["cantidad"]), str(l["peso_kg"]), l["vencimiento"]] for l in c["lotes"]
        ], [3.5 * cm, ancho - 11 * cm, 2.2 * cm, 2.5 * cm, 2.8 * cm]),
        Paragraph("Evaluación térmica", sub),
        _tabla([
            ["Resultado", ev["resultado"]], ["Detalle", ev["motivo"]],
            ["Lecturas analizadas", f"{ev['total_lecturas']} (frecuencia {ev['frecuencia_minutos']} min)"],
            ["Temperatura mínima / máxima", f"{ev['temperatura_minima']} °C / {ev['temperatura_maxima']} °C"],
        ], [5.6 * cm, ancho - 5.6 * cm], encabezado=False),
        Spacer(1, 14),
        Paragraph(
            f"Verificación: escanee el código QR o ingrese a <b>{url}</b>. "
            f"Huella SHA-256 de los antecedentes: <font face='Courier' size='7'>{hash_contenido}</font>", normal),
        Paragraph("Documento generado automáticamente por Frío-Austral Track a partir de los antecedentes registrados. "
                  "No constituye firma electrónica avanzada.", ParagraphStyle("p", parent=normal, textColor=colors.grey, fontSize=7)),
    ]
    doc.build(elementos)
    return buffer.getvalue()
