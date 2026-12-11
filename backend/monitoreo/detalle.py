"""Ficha completa de un camión: datos del vehículo y del conductor, viaje actual, última
ubicación, estado térmico actual y la serie de lecturas de la ruta actual."""
from datetime import timedelta

from django.db.models import Avg, Count, Max, Min, Q
from django.utils import timezone

from core.geo import distancia_km
from core.termico import Condicion, clasificar

from .models import AlertaTermica, LecturaTermica

HORAS_SIN_VIAJE = 6  # alcance de la serie cuando el camión no tiene viajes iniciados


def _f(valor):
    return None if valor is None else float(valor)


def _coords(par):
    return [float(par[0]), float(par[1])] if par else None


def conductor_json(c):
    if not c:
        return None
    hoy = timezone.localdate()
    return {
        "id": c.id, "nombre": c.nombre, "rut": c.rut, "telefono": c.telefono,
        "licencia_numero": c.licencia_numero, "licencia_clase": c.licencia_clase,
        "licencia_vencimiento": c.licencia_vencimiento,
        "licencia_dias_restantes": (c.licencia_vencimiento - hoy).days,
        "sede": c.sede.nombre, "disponibilidad": c.disponibilidad, "disponibilidad_nombre": c.get_disponibilidad_display(),
    }


def viaje_json(v):
    if not v:
        return None
    ruta = v.ruta
    ahora = timezone.now()
    progreso = None
    if v.estado == "EN_CURSO" and v.inicio_real:
        progreso = min(round(100 * (ahora - v.inicio_real).total_seconds() / (ruta.duracion_estimada_min * 60), 1), 100.0)
    elif v.estado == "FINALIZADO":
        progreso = 100.0
    return {
        "id": v.id, "codigo": v.codigo, "estado": v.estado, "estado_nombre": v.get_estado_display(),
        "salida_programada": v.salida_programada, "llegada_estimada": v.llegada_estimada,
        "inicio_real": v.inicio_real, "fin_real": v.fin_real,
        "llegada_estimada_real": v.inicio_real + timedelta(minutes=ruta.duracion_estimada_min) if v.inicio_real else v.llegada_estimada,
        "progreso_tiempo": progreso,
        "conductor": v.conductor.nombre,
        "camion": v.camion.patente,
        "ruta": {
            "id": ruta.id, "codigo": ruta.codigo, "origen": ruta.origen, "destino": ruta.destino,
            "distancia_km": _f(ruta.distancia_km), "duracion_estimada_min": ruta.duracion_estimada_min,
            "origen_coords": _coords(ruta.coordenadas_origen), "destino_coords": _coords(ruta.coordenadas_destino),
        },
        "cargas": [
            {"id": c.id, "codigo": c.codigo, "descripcion": c.descripcion, "cliente": c.cliente.razon_social,
             "cantidad": c.cantidad, "peso_kg": _f(c.peso_kg), "temperatura_min": _f(c.temperatura_min),
             "temperatura_max": _f(c.temperatura_max)}
            for c in v.cargas.select_related("cliente")
        ],
        "peso_total_kg": float(sum(c.peso_kg for c in v.cargas.all())),
    }


def _lectura_json(l):
    return {
        "id": l.id, "fecha_hora": l.fecha_hora, "temperatura": float(l.temperatura), "humedad": _f(l.humedad),
        "condicion": l.condicion, "sensor": l.sensor.codigo, "latitud": _f(l.latitud), "longitud": _f(l.longitud),
        "simulada": l.simulada,
    }


def viaje_actual(camion):
    from logistica.models import Viaje

    return (Viaje.objects.select_related("ruta", "conductor__sede", "camion")
            .filter(camion=camion, estado=Viaje.Estado.EN_CURSO).order_by("-inicio_real").first())


def ultimo_viaje(camion):
    from logistica.models import Viaje

    return (Viaje.objects.select_related("ruta", "conductor__sede", "camion")
            .filter(camion=camion, estado=Viaje.Estado.FINALIZADO).order_by("-fin_real").first())


def detalle_camion(camion, sensor=None):
    """Arma la ficha del camión. Si se indica `sensor`, la serie considera sólo ese sensor."""
    actual = viaje_actual(camion)
    anterior = None if actual else ultimo_viaje(camion)
    lecturas = LecturaTermica.objects.filter(camion=camion).select_related("sensor")
    if sensor is not None:
        lecturas = lecturas.filter(sensor=sensor)

    # Serie: sólo la ruta actual. Sin viaje en curso, el último viaje finalizado; si no hay, las últimas horas.
    ultima = lecturas.order_by("-fecha_hora").first()
    if actual:
        alcance, desde, hasta = "viaje_actual", actual.inicio_real, None
    elif anterior:
        alcance, desde, hasta = "ultimo_viaje", anterior.inicio_real, anterior.fin_real
    else:
        alcance = "ultimas_horas"
        desde = (ultima.fecha_hora if ultima else timezone.now()) - timedelta(hours=HORAS_SIN_VIAJE)
        hasta = None
    serie_qs = lecturas.filter(fecha_hora__gte=desde)
    if hasta:
        serie_qs = serie_qs.filter(fecha_hora__lte=hasta)
    if alcance == "ultimo_viaje" and not serie_qs.exists():
        # El último viaje no tiene lecturas registradas: se muestran las últimas horas del sensor.
        alcance, hasta = "ultimas_horas", None
        desde = (ultima.fecha_hora if ultima else timezone.now()) - timedelta(hours=HORAS_SIN_VIAJE)
        serie_qs = lecturas.filter(fecha_hora__gte=desde)
    serie = [_lectura_json(l) for l in serie_qs.order_by("fecha_hora")[:3000]]

    resumen = serie_qs.aggregate(
        total=Count("id"), minima=Min("temperatura"), maxima=Max("temperatura"), promedio=Avg("temperatura"),
        humedad_promedio=Avg("humedad"), humedad_minima=Min("humedad"), humedad_maxima=Max("humedad"),
        fuera_rango=Count("id", filter=~Q(condicion=Condicion.NORMAL)),
        criticas=Count("id", filter=Q(condicion=Condicion.CRITICA)),
    )

    con_ubicacion = lecturas.filter(latitud__isnull=False, longitud__isnull=False).order_by("-fecha_hora").first()
    ubicacion = None
    if con_ubicacion:
        ubicacion = {"latitud": float(con_ubicacion.latitud), "longitud": float(con_ubicacion.longitud),
                     "fecha_hora": con_ubicacion.fecha_hora, "estimada": con_ubicacion.simulada,
                     "sensor": con_ubicacion.sensor.codigo}
        if actual and actual.ruta.coordenadas_destino:
            ubicacion["km_al_destino"] = round(distancia_km((ubicacion["latitud"], ubicacion["longitud"]), actual.ruta.coordenadas_destino), 1)
        if actual and actual.ruta.coordenadas_origen:
            ubicacion["km_desde_origen"] = round(distancia_km(actual.ruta.coordenadas_origen, (ubicacion["latitud"], ubicacion["longitud"])), 1)

    activa = camion.alertas.filter(anomalia_activa=True).order_by("-fecha_alerta").first()
    if activa:
        condicion = Condicion.CRITICA
    elif ultima:
        condicion = clasificar(ultima.temperatura)
    else:
        condicion = None

    conductor = actual.conductor if actual else camion.conductor_asignado
    alertas = camion.alertas.select_related("sensor").order_by("-fecha_alerta")
    if sensor is not None:
        alertas = alertas.filter(sensor=sensor)

    return {
        "camion": {
            "id": camion.id, "patente": camion.patente, "marca": camion.marca, "modelo": camion.modelo, "anio": camion.anio,
            "capacidad_kg": float(camion.capacidad_kg), "sede": camion.sede.nombre, "estado": camion.estado,
            "estado_nombre": camion.get_estado_display(),
        },
        "conductor": conductor_json(conductor),
        "conductor_asignado": camion.conductor_asignado.nombre if camion.conductor_asignado else None,
        "sensores": [
            {"id": s.id, "codigo": s.codigo, "modelo": s.modelo, "estado": s.estado, "estado_nombre": s.get_estado_display()}
            for s in camion.sensores.all().order_by("codigo")
        ],
        "viaje_actual": viaje_json(actual),
        "ultimo_viaje": viaje_json(anterior),
        "ultima_lectura": _lectura_json(ultima) if ultima else None,
        "ultima_ubicacion": ubicacion,
        "condicion": condicion,
        "alerta_activa": {
            "id": activa.id, "codigo": activa.codigo, "minutos": float(activa.minutos_sobre_umbral),
            "riesgo_perdida": activa.riesgo_perdida, "temperatura_maxima": float(activa.temperatura_maxima),
        } if activa else None,
        "alertas": [
            {"id": a.id, "codigo": a.codigo, "fecha_alerta": a.fecha_alerta, "estado": a.estado, "estado_nombre": a.get_estado_display(),
             "temperatura_maxima": float(a.temperatura_maxima), "minutos": float(a.minutos_sobre_umbral),
             "riesgo_perdida": a.riesgo_perdida, "anomalia_activa": a.anomalia_activa, "sensor": a.sensor.codigo}
            for a in alertas[:10]
        ],
        "incidencias_abiertas": camion.alertas.exclude(estado=AlertaTermica.Estado.RESUELTA).count(),
        "serie": {
            "alcance": alcance, "desde": desde, "hasta": hasta, "lecturas": serie,
            "resumen": {
                "total": resumen["total"], "minima": _f(resumen["minima"]), "maxima": _f(resumen["maxima"]),
                "promedio": round(float(resumen["promedio"]), 2) if resumen["promedio"] is not None else None,
                "humedad_promedio": round(float(resumen["humedad_promedio"]), 1) if resumen["humedad_promedio"] is not None else None,
                "humedad_minima": _f(resumen["humedad_minima"]), "humedad_maxima": _f(resumen["humedad_maxima"]),
                "fuera_rango": resumen["fuera_rango"], "criticas": resumen["criticas"],
            },
        },
        "generado_en": timezone.now(),
    }
