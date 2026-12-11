"""Ubicación de los camiones a partir de las lecturas térmicas."""
from core.geo import interpolar


def viaje_en_fecha(camion, fecha_hora):
    """Viaje (en curso o finalizado) que el camión realizaba en esa fecha y hora, si lo hay."""
    from logistica.models import Viaje

    return (
        Viaje.objects.select_related("ruta")
        .filter(camion=camion, inicio_real__isnull=False, inicio_real__lte=fecha_hora,
                estado__in=[Viaje.Estado.EN_CURSO, Viaje.Estado.FINALIZADO])
        .exclude(fin_real__lt=fecha_hora)
        .order_by("-inicio_real")
        .first()
    )


def posicion_estimada(camion, fecha_hora):
    """Posición estimada del camión sobre la línea recta origen → destino de su viaje.

    Se usa sólo en las lecturas simuladas (las del sensor real traen el GPS del teléfono).
    Devuelve (latitud, longitud) o None si el camión no estaba en un viaje con coordenadas.
    """
    viaje = viaje_en_fecha(camion, fecha_hora)
    if not viaje or not viaje.ruta.coordenadas_origen or not viaje.ruta.coordenadas_destino:
        return None
    if viaje.fin_real:
        total = (viaje.fin_real - viaje.inicio_real).total_seconds()
        tope = 1.0
    else:
        total = viaje.ruta.duracion_estimada_min * 60
        tope = 0.97  # un viaje en curso no se da por llegado hasta que el conductor lo finaliza
    fraccion = min((fecha_hora - viaje.inicio_real).total_seconds() / max(total, 1), tope)
    return interpolar(viaje.ruta.coordenadas_origen, viaje.ruta.coordenadas_destino, fraccion)
