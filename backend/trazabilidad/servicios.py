"""Reglas de negocio del Anexo C: lecturas, evaluación de cumplimiento y certificados."""
import hashlib
import json
import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.excepciones import ConflictoNegocio
from core.models import Camion
from core.termico import clasificar, en_rango_normal, humedad_simulada, rachas_sobre
from core.utilidades import generar_codigo

from .models import Certificado, EvaluacionTermica, LecturaOperacion, OperacionTransporte

CFG = settings.CADENA_FRIO
FRECUENCIA = timedelta(minutes=CFG["FRECUENCIA_MINUTOS"])
TOLERANCIA = timedelta(minutes=CFG["TOLERANCIA_BRECHA_MINUTOS"])
Estado = OperacionTransporte.Estado
Cumplimiento = OperacionTransporte.Cumplimiento


# ---------------------------------------------------------------------------
# Estados de la operación
# ---------------------------------------------------------------------------
def _fecha_evento(fecha, minimo, nombre):
    ahora = timezone.now()
    fecha = fecha or ahora
    if fecha > ahora + timedelta(minutes=1):
        raise ValidationError({"fecha_hora": [f"La fecha de {nombre} no puede estar en el futuro."]})
    if minimo and fecha < minimo:
        raise ValidationError({"fecha_hora": [f"La fecha de {nombre} debe ser posterior a {timezone.localtime(minimo):%d-%m-%Y %H:%M}."]})
    return fecha


@transaction.atomic
def cambiar_estado(op_id, nuevo, usuario, fecha=None, motivo=""):
    op = OperacionTransporte.objects.select_for_update().get(pk=op_id)
    if nuevo not in OperacionTransporte.TRANSICIONES[op.estado]:
        raise ConflictoNegocio(
            f"No se puede pasar de '{op.get_estado_display()}' a '{Estado(nuevo).label}'. "
            "Secuencia válida: Programada → En tránsito → Finalizada (o Programada → Cancelada)."
        )
    if nuevo == Estado.EN_TRANSITO:
        if not op.lotes.exists():
            raise ConflictoNegocio("La operación debe tener al menos un lote asociado (RN-C02).")
        if op.camion.estado in Camion.ESTADOS_NO_ASIGNABLES:
            raise ConflictoNegocio(f"El camión {op.camion.patente} está '{op.camion.get_estado_display()}'.")
        op.fecha_salida = _fecha_evento(fecha, op.creado_en - timedelta(days=2), "salida")
    elif nuevo == Estado.FINALIZADA:
        ultima = op.lecturas.order_by("-fecha_hora").first()
        minimo = max(op.fecha_salida, ultima.fecha_hora) if ultima else op.fecha_salida
        op.fecha_llegada = _fecha_evento(fecha, minimo, "llegada")
    elif nuevo == Estado.CANCELADA:
        if not motivo.strip():
            raise ValidationError({"motivo": ["Debe indicar el motivo de la cancelación."]})
        op.motivo_cancelacion = motivo.strip()[:255]
    op.estado = nuevo
    op.save()
    if nuevo == Estado.FINALIZADA:
        evaluar(op, usuario=usuario, guardar_historial=True)
    return op


@transaction.atomic
def registrar_entrega(op_id, *, fecha_entrega, receptor_nombre, receptor_rut="", observaciones="", usuario=None):
    op = OperacionTransporte.objects.select_for_update().get(pk=op_id)
    if op.estado != Estado.FINALIZADA:
        raise ConflictoNegocio("La entrega sólo puede registrarse cuando la operación de transporte está finalizada.")
    if op.entrega_registrada:
        raise ConflictoNegocio("La entrega de esta operación ya fue registrada.")
    op.fecha_entrega = _fecha_evento(fecha_entrega, op.fecha_llegada, "entrega")
    op.receptor_nombre = receptor_nombre.strip()
    op.receptor_rut = receptor_rut.strip()
    op.observaciones_entrega = observaciones.strip()
    op.save()
    return op


# ---------------------------------------------------------------------------
# Lecturas térmicas (RN-C03)
# ---------------------------------------------------------------------------
def validar_nueva_lectura(op, fecha_hora):
    if hasattr(op, "certificado"):
        raise ConflictoNegocio("La operación ya tiene un certificado emitido; sus antecedentes no pueden modificarse (RN-C08).")
    if op.estado not in (Estado.EN_TRANSITO, Estado.FINALIZADA):
        raise ConflictoNegocio("Sólo se registran lecturas de operaciones en tránsito o finalizadas.")
    fin = op.fecha_llegada or timezone.now()
    if not (op.fecha_salida <= fecha_hora <= fin):
        raise ValidationError({"fecha_hora": [
            f"La lectura debe corresponder al período del viaje: entre {timezone.localtime(op.fecha_salida):%d-%m-%Y %H:%M} "
            f"y {timezone.localtime(fin):%d-%m-%Y %H:%M}."
        ]})
    cercana = op.lecturas.filter(fecha_hora__gt=fecha_hora - FRECUENCIA, fecha_hora__lt=fecha_hora + FRECUENCIA).first()
    if cercana:
        raise ValidationError({"fecha_hora": [
            f"Ya existe una lectura a las {timezone.localtime(cercana.fecha_hora):%H:%M}; la frecuencia de medición es de "
            f"{CFG['FRECUENCIA_MINUTOS']} minutos."
        ]})


@transaction.atomic
def registrar_lectura(op_id, *, temperatura, fecha_hora, usuario, humedad=None):
    op = OperacionTransporte.objects.select_for_update().get(pk=op_id)
    validar_nueva_lectura(op, fecha_hora)
    lectura = LecturaOperacion.objects.create(
        operacion=op, temperatura=Decimal(str(temperatura)).quantize(Decimal("0.01")), fecha_hora=fecha_hora,
        humedad=None if humedad is None else Decimal(str(humedad)).quantize(Decimal("0.01")),
        condicion=clasificar(temperatura), registrada_por=usuario,
    )
    evaluar(op)
    return lectura


ESCENARIOS = {
    "conforme": "Todas las lecturas dentro del rango normal y sin brechas",
    "desviacion": "Algunas lecturas fuera de rango sin llegar a -15 °C",
    "critica": "Anomalía crítica: más de 15 min sobre -15 °C",
    "riesgo": "Riesgo de pérdida: más de 15 min sobre -12 °C",
    "incompleta": "Antecedentes insuficientes: faltan lecturas de la segunda mitad del viaje",
}


@transaction.atomic
def simular_lecturas(op_id, escenario, usuario):
    """Genera lecturas cada 5 minutos durante todo el período del viaje."""
    op = OperacionTransporte.objects.select_for_update().get(pk=op_id)
    if escenario not in ESCENARIOS:
        raise ValidationError({"escenario": [f"Opciones: {', '.join(ESCENARIOS)}."]})
    if op.lecturas.exists():
        raise ConflictoNegocio("La operación ya tiene lecturas registradas; la simulación sólo se aplica a operaciones sin lecturas.")
    if op.estado not in (Estado.EN_TRANSITO, Estado.FINALIZADA):
        raise ConflictoNegocio("Inicie la operación (En tránsito) antes de simular lecturas.")
    if hasattr(op, "certificado"):
        raise ConflictoNegocio("La operación ya tiene certificado.")
    fin = op.fecha_llegada or timezone.now()
    marcas = []
    t = op.fecha_salida
    while t <= fin and len(marcas) < 2000:
        marcas.append(t)
        t += FRECUENCIA
    if len(marcas) < 2:
        raise ConflictoNegocio("El período del viaje es demasiado corto para simular lecturas (mínimo 5 minutos).")

    n = len(marcas)
    medio = n // 2
    lecturas = []
    for i, fecha in enumerate(marcas):
        temp = random.uniform(-21.5, -18.5)
        if escenario == "desviacion" and medio - 1 <= i <= medio + 1:
            temp = random.uniform(-17.5, -16.0)
        elif escenario == "critica" and medio <= i <= medio + 5:
            temp = random.uniform(-14.5, -13.0)
        elif escenario == "riesgo" and medio <= i <= medio + 5:
            temp = random.uniform(-11.5, -9.5)
        elif escenario == "incompleta" and i > medio:
            continue
        lecturas.append(LecturaOperacion(
            operacion=op, temperatura=Decimal(str(round(temp, 2))), fecha_hora=fecha,
            humedad=Decimal(str(humedad_simulada(temp))),
            condicion=clasificar(temp), registrada_por=usuario,
        ))
    LecturaOperacion.objects.bulk_create(lecturas)
    evaluar(op, usuario=usuario, guardar_historial=op.estado == Estado.FINALIZADA)
    return len(lecturas)


# ---------------------------------------------------------------------------
# Evaluación de cumplimiento (RF-C05 / RN-C05 / RN-C06)
# ---------------------------------------------------------------------------
def analizar(op):
    serie = list(op.lecturas.order_by("fecha_hora").values_list("fecha_hora", "temperatura"))
    temps = [t for _, t in serie]
    fuera = [(f, t) for f, t in serie if not en_rango_normal(t)]
    criticas = [r for r in rachas_sobre(serie, CFG["UMBRAL_CRITICO"]) if r.supera_limite]
    perdidas = [r for r in rachas_sobre(serie, CFG["UMBRAL_PERDIDA"]) if r.supera_limite]

    faltantes = []
    max_brecha = 0.0
    if len(serie) < 2:
        faltantes.append("se requieren al menos 2 lecturas")
    if serie and op.fecha_salida:
        if serie[0][0] - op.fecha_salida > TOLERANCIA:
            faltantes.append("no hay lecturas al inicio del viaje")
        for (a, _), (b, _) in zip(serie, serie[1:]):
            max_brecha = max(max_brecha, (b - a).total_seconds() / 60)
        if max_brecha > TOLERANCIA.total_seconds() / 60:
            faltantes.append(f"hay brechas sin lecturas de hasta {round(max_brecha)} min")
        if op.fecha_llegada and op.fecha_llegada - serie[-1][0] > TOLERANCIA:
            faltantes.append("no hay lecturas al final del viaje")

    return {
        "total_lecturas": len(serie),
        "lecturas_fuera_rango": len(fuera),
        "temperatura_minima": min(temps) if temps else None,
        "temperatura_maxima": max(temps) if temps else None,
        "antecedentes_completos": not faltantes,
        "faltantes": faltantes,
        "max_brecha_minutos": round(max_brecha, 1),
        "anomalias_criticas": [{"inicio": r.inicio, "fin": r.fin, "minutos": round(r.minutos, 1), "maxima": r.temperatura_maxima} for r in criticas],
        "riesgos_perdida": [{"inicio": r.inicio, "fin": r.fin, "minutos": round(r.minutos, 1), "maxima": r.temperatura_maxima} for r in perdidas],
        "primeras_desviaciones": [{"fecha_hora": f, "temperatura": t} for f, t in fuera[:10]],
    }


def evaluar(op, usuario=None, guardar_historial=False):
    """Clasifica la operación como CONFORME, NO_CONFORME o PENDIENTE (RN-C06)."""
    a = analizar(op)
    if a["lecturas_fuera_rango"]:
        resultado = Cumplimiento.NO_CONFORME
        motivo = f"{a['lecturas_fuera_rango']} lectura(s) fuera del rango -22 a -18 °C (máx. {a['temperatura_maxima']} °C)."
        if a["riesgos_perdida"]:
            motivo += " Riesgo de pérdida de carga: más de 15 min sobre -12 °C."
        elif a["anomalias_criticas"]:
            motivo += " Anomalía crítica: más de 15 min sobre -15 °C."
    elif op.estado != Estado.FINALIZADA:
        resultado, motivo = Cumplimiento.PENDIENTE, "La operación aún no ha finalizado."
    elif not a["antecedentes_completos"]:
        resultado, motivo = Cumplimiento.PENDIENTE, "Antecedentes térmicos insuficientes: " + "; ".join(a["faltantes"]) + "."
    else:
        resultado, motivo = Cumplimiento.CONFORME, f"{a['total_lecturas']} lecturas, todas dentro del rango normal."

    op.estado_cumplimiento = resultado
    op.anomalia_critica = bool(a["anomalias_criticas"])
    op.riesgo_perdida = bool(a["riesgos_perdida"])
    op.evaluada_en = timezone.now()
    op.save(update_fields=["estado_cumplimiento", "anomalia_critica", "riesgo_perdida", "evaluada_en"])

    evaluacion = None
    if guardar_historial:
        detalle = json.loads(json.dumps(a, cls=DjangoJSONEncoder))
        evaluacion = EvaluacionTermica.objects.create(
            operacion=op, resultado=resultado, motivo=motivo[:500], total_lecturas=a["total_lecturas"],
            lecturas_fuera_rango=a["lecturas_fuera_rango"], temperatura_minima=a["temperatura_minima"],
            temperatura_maxima=a["temperatura_maxima"], antecedentes_completos=a["antecedentes_completos"],
            anomalia_critica=op.anomalia_critica, riesgo_perdida=op.riesgo_perdida, detalle=detalle, evaluada_por=usuario,
        )
    return resultado, motivo, a, evaluacion


# ---------------------------------------------------------------------------
# Certificados (RF-C06 / RN-C07 / RN-C08)
# ---------------------------------------------------------------------------
def _hash(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


@transaction.atomic
def emitir_certificado(op_id, usuario):
    from .pdf import generar_pdf_certificado

    op = OperacionTransporte.objects.select_for_update().select_related("cliente", "camion").get(pk=op_id)
    if Certificado.objects.filter(operacion=op).exists():
        raise ConflictoNegocio("La operación ya tiene un certificado emitido; no se emiten duplicados (RN-C07).")
    if op.estado != Estado.FINALIZADA:
        raise ConflictoNegocio("Sólo se certifican operaciones finalizadas.")
    if not op.entrega_registrada:
        raise ConflictoNegocio("Debe registrarse la entrega antes de emitir el certificado.")
    resultado, motivo, analisis, evaluacion = evaluar(op, usuario=usuario, guardar_historial=True)
    if resultado != Cumplimiento.CONFORME:
        raise ConflictoNegocio(f"La evaluación térmica no es conforme ({Cumplimiento(resultado).label}): {motivo}")

    ahora = timezone.now()
    humedades = [h for h in op.lecturas.values_list("humedad", flat=True) if h is not None]
    codigo = generar_codigo(Certificado, "CCF")
    contenido = {
        "certificado": {"codigo": codigo, "emitido_en": ahora, "emitido_por": usuario.get_full_name() or usuario.username},
        "empresa": "Distribuidora Alimenticia Frío-Austral S.A.",
        "cliente": {"rut": op.cliente.rut, "razon_social": op.cliente.razon_social, "direccion": op.cliente.direccion, "ciudad": op.cliente.ciudad},
        "operacion": {
            "codigo": op.codigo, "camion": op.camion.patente, "origen": op.origen, "destino": op.destino,
            "salida": op.fecha_salida, "llegada": op.fecha_llegada, "entrega": op.fecha_entrega,
            "receptor": op.receptor_nombre, "receptor_rut": op.receptor_rut,
        },
        "lotes": [
            {"codigo": l.codigo, "producto": l.producto.nombre, "tipo": l.producto.get_tipo_display(),
             "cantidad": l.cantidad, "peso_kg": l.peso_kg, "vencimiento": l.fecha_vencimiento}
            for l in op.lotes.select_related("producto").order_by("codigo")
        ],
        # Serie completa de temperatura y humedad del pedido: se grafica en el PDF.
        "lecturas": [
            {"fecha_hora": f, "temperatura": t, "humedad": h}
            for f, t, h in op.lecturas.order_by("fecha_hora").values_list("fecha_hora", "temperatura", "humedad")
        ],
        "evaluacion": {
            "resultado": "CONFORME", "motivo": motivo, "rango_normal": f"{CFG['RANGO_NORMAL_MIN']} °C a {CFG['RANGO_NORMAL_MAX']} °C",
            "total_lecturas": analisis["total_lecturas"], "temperatura_minima": analisis["temperatura_minima"],
            "temperatura_maxima": analisis["temperatura_maxima"], "frecuencia_minutos": CFG["FRECUENCIA_MINUTOS"],
            "humedad_minima": min(humedades) if humedades else None,
            "humedad_maxima": max(humedades) if humedades else None,
        },
    }
    contenido = json.loads(json.dumps(contenido, cls=DjangoJSONEncoder))
    hash_contenido = _hash(json.dumps(contenido, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    token = Certificado._meta.get_field("token_verificacion").default()
    pdf = generar_pdf_certificado(contenido, hash_contenido)
    return Certificado.objects.create(
        codigo=codigo, token_verificacion=token, operacion=op, evaluacion=evaluacion, emitido_por=usuario,
        emitido_en=ahora, contenido=contenido, hash_contenido=hash_contenido, pdf=pdf, hash_pdf=_hash(pdf),
    )


def verificar_integridad(cert):
    contenido_ok = _hash(json.dumps(cert.contenido, sort_keys=True, ensure_ascii=False).encode("utf-8")) == cert.hash_contenido
    pdf_ok = _hash(bytes(cert.pdf)) == cert.hash_pdf
    return contenido_ok and pdf_ok
