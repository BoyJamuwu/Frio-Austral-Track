"""Procesamiento de lecturas y generación automática de alertas (Anexo B).

Todo se calcula en el backend con las fechas y horas de las lecturas
almacenadas (RN-B05, RN-B06), por lo que la simulación puede registrar
mediciones con fechas pasadas sin esperar tiempo real.
"""
import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.excepciones import ConflictoNegocio
from core.termico import clasificar, en_rango_normal, humedad_simulada, rachas_sobre
from core.utilidades import generar_codigo

from .models import AlertaTermica, LecturaTermica, SeguimientoIncidencia, Sensor
from .ubicacion import posicion_estimada

CFG = settings.CADENA_FRIO
FRECUENCIA = timedelta(minutes=CFG["FRECUENCIA_MINUTOS"])


def _validar_sensor(sensor):
    # RN-B02: sólo sensores activos y asignados a un vehículo.
    if sensor.estado != Sensor.Estado.ACTIVO:
        raise ValidationError({"sensor": [f"El sensor {sensor.codigo} no está activo ({sensor.get_estado_display()})."]})
    if sensor.camion_id is None:
        raise ValidationError({"sensor": [f"El sensor {sensor.codigo} no está asignado a ningún vehículo."]})


@transaction.atomic
def registrar_lectura(*, sensor_id, temperatura, fecha_hora, usuario, simulada=True, humedad=None,
                      latitud=None, longitud=None):
    """Registra una lectura validando RN-B02 y RN-B03 y la procesa (RN-B05..RN-B07).

    La ubicación llega desde el GPS del teléfono del conductor. Si una lectura simulada no la
    trae, se estima sobre la ruta del viaje que el camión realizaba a esa hora.
    """
    sensor = Sensor.objects.select_for_update().select_related("camion").get(pk=sensor_id)
    _validar_sensor(sensor)

    if fecha_hora > timezone.now() + timedelta(minutes=1):
        raise ValidationError({"fecha_hora": ["La fecha y hora de la medición no puede estar en el futuro."]})
    ultima = sensor.lecturas.order_by("-fecha_hora").first()
    if ultima and fecha_hora < ultima.fecha_hora + FRECUENCIA:
        raise ValidationError({"fecha_hora": [
            f"Las lecturas se registran cada {CFG['FRECUENCIA_MINUTOS']} minutos: la siguiente lectura de "
            f"{sensor.codigo} debe ser igual o posterior a {timezone.localtime(ultima.fecha_hora + FRECUENCIA):%d-%m-%Y %H:%M}."
        ]})

    if (latitud is None or longitud is None) and simulada:
        latitud, longitud = posicion_estimada(sensor.camion, fecha_hora) or (None, None)
    lectura = LecturaTermica.objects.create(
        sensor=sensor, camion=sensor.camion, temperatura=Decimal(str(temperatura)).quantize(Decimal("0.01")),
        humedad=None if humedad is None else Decimal(str(humedad)).quantize(Decimal("0.01")),
        latitud=None if latitud is None else Decimal(str(latitud)).quantize(Decimal("0.000001")),
        longitud=None if longitud is None else Decimal(str(longitud)).quantize(Decimal("0.000001")),
        fecha_hora=fecha_hora, condicion=clasificar(temperatura), simulada=simulada, registrada_por=usuario,
    )
    resultado = procesar_lectura(lectura)
    return lectura, resultado


def _racha_que_termina_en(lectura, umbral):
    desde = lectura.fecha_hora - timedelta(hours=24)
    serie = (
        LecturaTermica.objects.filter(sensor=lectura.sensor, fecha_hora__gte=desde, fecha_hora__lte=lectura.fecha_hora)
        .order_by("fecha_hora").values_list("fecha_hora", "temperatura")
    )
    rachas = rachas_sobre(serie, umbral)
    if rachas and rachas[-1].fin == lectura.fecha_hora:
        return rachas[-1]
    return None


def _seguimiento_sistema(alerta, texto):
    SeguimientoIncidencia.objects.create(alerta=alerta, tipo=SeguimientoIncidencia.Tipo.OBSERVACION, texto=texto, usuario=None)


def procesar_lectura(lectura):
    """Evalúa la anomalía térmica en curso del sensor y genera o actualiza la alerta."""
    abierta = AlertaTermica.objects.select_for_update().filter(sensor=lectura.sensor, anomalia_activa=True).first()
    resultado = {"alerta_generada": False, "alerta_id": None, "riesgo_perdida": False, "anomalia_cerrada": False}

    racha = _racha_que_termina_en(lectura, CFG["UMBRAL_CRITICO"])
    if racha is None:
        # La temperatura volvió a -15 °C o menos: termina la anomalía activa.
        if abierta:
            abierta.anomalia_activa = False
            abierta.fin_anomalia = lectura.fecha_hora
            abierta.save(update_fields=["anomalia_activa", "fin_anomalia"])
            _seguimiento_sistema(abierta, f"Temperatura bajo el umbral crítico ({lectura.temperatura} °C). Fin de la anomalía.")
            resultado.update(anomalia_cerrada=True, alerta_id=abierta.id)
        return resultado

    if abierta and abierta.inicio_anomalia != racha.inicio:
        # Hubo una brecha sin datos: la anomalía anterior se da por terminada.
        abierta.anomalia_activa = False
        abierta.fin_anomalia = racha.inicio
        abierta.save(update_fields=["anomalia_activa", "fin_anomalia"])
        _seguimiento_sistema(abierta, "Anomalía cerrada por falta de lecturas continuas del sensor.")
        abierta = None

    if abierta is None and racha.supera_limite:
        # RN-B05: más de 15 minutos continuos sobre -15 °C -> alerta crítica automática.
        # RN-B07: la restricción única (sensor, inicio_anomalia) evita duplicados.
        inicio = LecturaTermica.objects.get(sensor=lectura.sensor, fecha_hora=racha.inicio)
        try:
            with transaction.atomic():
                abierta = AlertaTermica.objects.create(
                    codigo=generar_codigo(AlertaTermica, "AL"), camion=lectura.camion, sensor=lectura.sensor,
                    lectura_inicio=inicio, lectura_disparo=lectura, inicio_anomalia=racha.inicio,
                    fecha_alerta=lectura.fecha_hora, temperatura_maxima=racha.temperatura_maxima,
                    minutos_sobre_umbral=Decimal(str(round(racha.minutos, 1))),
                )
        except IntegrityError:
            abierta = AlertaTermica.objects.get(sensor=lectura.sensor, inicio_anomalia=racha.inicio)
        else:
            resultado["alerta_generada"] = True
            _seguimiento_sistema(
                abierta,
                f"Alerta crítica: {round(racha.minutos)} min continuos sobre {CFG['UMBRAL_CRITICO']} °C "
                f"(máx. {racha.temperatura_maxima} °C).",
            )

    if abierta is not None:
        abierta.temperatura_maxima = max(abierta.temperatura_maxima, racha.temperatura_maxima)
        abierta.minutos_sobre_umbral = Decimal(str(round(racha.minutos, 1)))
        campos = ["temperatura_maxima", "minutos_sobre_umbral"]
        racha_perdida = _racha_que_termina_en(lectura, CFG["UMBRAL_PERDIDA"])
        if racha_perdida and racha_perdida.supera_limite and not abierta.riesgo_perdida:
            # RN-B06: riesgo de pérdida de carga reflejado en la incidencia.
            abierta.riesgo_perdida = True
            abierta.fecha_riesgo_perdida = lectura.fecha_hora
            campos += ["riesgo_perdida", "fecha_riesgo_perdida"]
            _seguimiento_sistema(
                abierta, f"RIESGO DE PÉRDIDA DE CARGA: más de {CFG['MINUTOS_CONTINUOS']} min sobre {CFG['UMBRAL_PERDIDA']} °C."
            )
        abierta.save(update_fields=campos)
        resultado.update(alerta_id=abierta.id, riesgo_perdida=abierta.riesgo_perdida)
    return resultado


# ---------------------------------------------------------------------------
# Simulación (Anexo B, punto 6)
# ---------------------------------------------------------------------------
ESCENARIOS = {
    "normal": "Temperaturas dentro del rango -22 a -18 °C",
    "desviacion": "Fuera del rango normal, sin llegar al umbral crítico (-17,5 a -15,5 °C)",
    "critica": "Sobre -15 °C (entre -14,5 y -12,5 °C)",
    "riesgo": "Sobre -12 °C (entre -11,5 y -9 °C): riesgo de pérdida de carga",
    "recuperacion": "Descenso progresivo hasta volver al rango normal",
}


def _temperatura_escenario(escenario, i, n):
    if escenario == "normal":
        return random.uniform(-21.5, -18.5)
    if escenario == "desviacion":
        return random.uniform(-17.5, -15.5)
    if escenario == "critica":
        return random.uniform(-14.5, -12.5)
    if escenario == "riesgo":
        return random.uniform(-11.5, -9.0)
    if escenario == "recuperacion":
        inicio, fin = -14.0, -20.0
        return inicio + (fin - inicio) * (i / max(n - 1, 1)) + random.uniform(-0.3, 0.3)
    raise ValidationError({"escenario": [f"Escenario desconocido. Opciones: {', '.join(ESCENARIOS)}."]})


def simular_lecturas(*, sensor, escenario, cantidad, usuario, inicio=None):
    """Genera `cantidad` lecturas cada 5 minutos, procesadas por las mismas reglas que una lectura manual."""
    _validar_sensor(sensor)
    ahora = timezone.now()
    ultima = sensor.lecturas.order_by("-fecha_hora").first()
    minimo = ultima.fecha_hora + FRECUENCIA if ultima else None
    if inicio is None:
        # Continúa desde la última lectura del sensor (o termina en la hora actual si no tiene lecturas).
        inicio = minimo or ahora - FRECUENCIA * (cantidad - 1)
    elif minimo and inicio < minimo:
        raise ValidationError({"inicio": [f"El sensor ya tiene lecturas hasta {timezone.localtime(ultima.fecha_hora):%d-%m-%Y %H:%M}; el inicio debe ser posterior."]})
    fin = inicio + FRECUENCIA * (cantidad - 1)
    if fin > ahora + timedelta(minutes=1):
        raise ConflictoNegocio(
            "No hay espacio para simular esa cantidad de lecturas sin llegar al futuro: el sensor ya tiene "
            "lecturas recientes. Reduzca la cantidad o espere."
        )

    generadas, alertas, riesgo = [], set(), False
    for i in range(cantidad):
        temp = round(_temperatura_escenario(escenario, i, cantidad), 2)
        lectura, res = registrar_lectura(
            sensor_id=sensor.pk, temperatura=temp, humedad=humedad_simulada(temp), fecha_hora=inicio + FRECUENCIA * i,
            usuario=usuario, simulada=True,
        )
        generadas.append(lectura)
        if res["alerta_generada"]:
            alertas.add(res["alerta_id"])
        riesgo = riesgo or res["riesgo_perdida"]
    return generadas, sorted(alertas), riesgo


# ---------------------------------------------------------------------------
# Gestión de incidencias (RN-B08)
# ---------------------------------------------------------------------------
@transaction.atomic
def cambiar_estado_incidencia(alerta_id, nuevo_estado, usuario, acciones=""):
    alerta = AlertaTermica.objects.select_for_update().get(pk=alerta_id)
    if nuevo_estado not in AlertaTermica.TRANSICIONES[alerta.estado]:
        raise ConflictoNegocio(
            f"No se puede pasar de '{alerta.get_estado_display()}' a '{AlertaTermica.Estado(nuevo_estado).label}'. "
            "Secuencia válida: Pendiente → En atención → Resuelta."
        )
    ahora = timezone.now()
    if nuevo_estado == AlertaTermica.Estado.EN_ATENCION:
        alerta.atendida_por, alerta.atendida_en = usuario, ahora
    else:
        acciones = (acciones or "").strip()
        hay_acciones = acciones or alerta.seguimientos.filter(tipo=SeguimientoIncidencia.Tipo.ACCION).exists()
        if not hay_acciones:
            raise ValidationError({"acciones_correctivas": ["Debe registrar las acciones realizadas antes de resolver la incidencia."]})
        ultima = alerta.sensor.lecturas.order_by("-fecha_hora").first()
        if alerta.anomalia_activa or ultima is None or not en_rango_normal(ultima.temperatura):
            raise ConflictoNegocio(
                "La incidencia sólo puede resolverse cuando el vehículo recupera el rango normal (-22 a -18 °C). "
                f"Última lectura: {ultima.temperatura if ultima else 'sin datos'} °C."
            )
        if acciones:
            alerta.acciones_correctivas = (alerta.acciones_correctivas + "\n" + acciones).strip()
            SeguimientoIncidencia.objects.create(alerta=alerta, tipo=SeguimientoIncidencia.Tipo.ACCION, texto=acciones, usuario=usuario)
        alerta.resuelta_por, alerta.resuelta_en = usuario, ahora
    anterior = alerta.get_estado_display()
    alerta.estado = nuevo_estado
    alerta.save()
    SeguimientoIncidencia.objects.create(
        alerta=alerta, tipo=SeguimientoIncidencia.Tipo.CAMBIO_ESTADO,
        texto=f"{anterior} → {alerta.get_estado_display()}", usuario=usuario,
    )
    return alerta
