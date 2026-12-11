"""Generación dinámica del certificado PDF a partir de los antecedentes
registrados (no se usan PDF estáticos)."""
from datetime import datetime, timedelta
from io import BytesIO
from zoneinfo import ZoneInfo

from django.conf import settings
from reportlab.graphics.barcode import qr
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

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


def _instante(valor):
    return datetime.fromisoformat(str(valor)).astimezone(ZONA)


def _grafico(lecturas, ancho, campo, titulo, unidad, color, banda=None, referencias=(), minimo=None, maximo=None):
    """Gráfico de línea de una variable (temperatura o humedad) a lo largo del viaje.

    El eje X son los minutos desde la primera lectura y se rotula con la hora local.
    `banda` es un rango sombreado (desde, hasta, color, etiqueta) y `referencias` son
    líneas horizontales (valor, color, etiqueta) para los umbrales.
    """
    puntos = [(_instante(l["fecha_hora"]), float(l[campo])) for l in lecturas if l.get(campo) is not None]
    if len(puntos) < 2:
        return None
    t0 = puntos[0][0]
    datos = [((t - t0).total_seconds() / 60, v) for t, v in puntos]
    x_fin = datos[-1][0] or 1
    varios_dias = puntos[-1][0].date() != t0.date()

    alto = 5.2 * cm
    dibujo = Drawing(ancho, alto + 0.9 * cm)
    dibujo.add(String(0, alto + 0.45 * cm, titulo, fontName="Helvetica-Bold", fontSize=9, fillColor=AZUL))

    valores = [v for _, v in datos] + [v for v, _, _ in referencias]
    v_min = min(valores + ([minimo] if minimo is not None else []))
    v_max = max(valores + ([maximo] if maximo is not None else []))
    margen = max((v_max - v_min) * 0.06, 0.5)
    v_min, v_max = v_min - margen, v_max + margen

    lp = LinePlot()
    lp.x, lp.y = 1.3 * cm, 0.9 * cm
    lp.width, lp.height = ancho - 1.6 * cm, alto - 1.1 * cm
    escala = lambda v: lp.y + (v - v_min) / (v_max - v_min) * lp.height  # noqa: E731
    if banda:
        desde, hasta, c_banda, _ = banda
        dibujo.add(Rect(lp.x, escala(desde), lp.width, escala(hasta) - escala(desde),
                        fillColor=c_banda, fillOpacity=0.15, strokeColor=None))
    lp.data = [datos]
    lp.lines[0].strokeColor = color
    lp.lines[0].strokeWidth = 1.4
    lp.yValueAxis.valueMin, lp.yValueAxis.valueMax = v_min, v_max
    lp.yValueAxis.labels.fontName = lp.xValueAxis.labels.fontName = "Helvetica"
    lp.yValueAxis.labels.fontSize = lp.xValueAxis.labels.fontSize = 7
    lp.yValueAxis.labelTextFormat = lambda v: f"{v:.0f}{unidad}"
    lp.yValueAxis.visibleGrid = True
    lp.yValueAxis.gridStrokeColor = colors.HexColor("#e3e8ec")
    lp.yValueAxis.gridStrokeWidth = 0.4
    lp.xValueAxis.valueMin, lp.xValueAxis.valueMax = 0, x_fin
    lp.xValueAxis.maximumTicks = 8
    lp.xValueAxis.labelTextFormat = lambda m: (t0 + timedelta(minutes=m)).strftime("%d-%m %H:%M" if varios_dias else "%H:%M")
    dibujo.add(lp)
    for v, c, _ in referencias:  # umbrales, sobre la grilla
        dibujo.add(Line(lp.x, escala(v), lp.x + lp.width, escala(v), strokeColor=c, strokeWidth=1, strokeDashArray=[4, 2]))

    # Leyenda en una fila, alineada a la derecha del título.
    items = [(color, "lectura", False)] + ([(banda[2], banda[3], True)] if banda else []) + [(c, e, False) for _, c, e in referencias]
    x = ancho
    for c_item, texto, es_banda in reversed(items):
        ancho_texto = stringWidth(texto, "Helvetica", 7)
        x -= ancho_texto
        dibujo.add(String(x, alto + 0.45 * cm, texto, fontName="Helvetica", fontSize=7, fillColor=colors.HexColor("#4a5a68")))
        x -= 16
        if es_banda:
            dibujo.add(Rect(x, alto + 0.42 * cm, 12, 7, fillColor=c_item, fillOpacity=0.25, strokeColor=None))
        else:
            dibujo.add(Line(x, alto + 0.55 * cm, x + 12, alto + 0.55 * cm, strokeColor=c_item, strokeWidth=1.4))
        x -= 10
    return dibujo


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
        ] + ([["Humedad relativa mínima / máxima", f"{ev['humedad_minima']} % / {ev['humedad_maxima']} %"]]
             if ev.get("humedad_minima") is not None else []),
            [5.6 * cm, ancho - 5.6 * cm], encabezado=False),
    ]
    # Gráficos con todas las lecturas de temperatura y humedad registradas durante el transporte del pedido.
    lecturas = c.get("lecturas") or []
    graficos = [
        _grafico(lecturas, ancho, "temperatura", "Temperatura (°C)", "°", AZUL, minimo=-24, maximo=-12,
                 banda=(-22, -18, colors.HexColor("#2e9e6b"), "rango normal -22 a -18 °C"),
                 referencias=[(-15, colors.HexColor("#d97706"), "-15 °C crítico")]),
        _grafico(lecturas, ancho, "humedad", "Humedad relativa (%)", "%", colors.HexColor("#1f7fc4"), minimo=40, maximo=100),
    ]
    graficos = [g for g in graficos if g]
    if graficos:
        bloque = [Paragraph(f"Registro de temperatura y humedad del pedido ({len(lecturas)} lecturas)", sub)]
        for g in graficos:
            bloque += [g, Spacer(1, 6)]
        elementos.append(KeepTogether(bloque))
    elementos += [
        Spacer(1, 14),
        Paragraph(
            f"Verificación: escanee el código QR o ingrese a <b>{url}</b>. "
            f"Huella SHA-256 de los antecedentes: <font face='Courier' size='7'>{hash_contenido}</font>", normal),
        Paragraph("Documento generado automáticamente por Frío-Austral Track a partir de los antecedentes registrados. "
                  "No constituye firma electrónica avanzada.", ParagraphStyle("p", parent=normal, textColor=colors.grey, fontSize=7)),
    ]
    doc.build(elementos)
    return buffer.getvalue()
