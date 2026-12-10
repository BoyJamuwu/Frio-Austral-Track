"""Reglas de negocio del Anexo A. Se ejecutan siempre en el backend,
independientemente de las validaciones del frontend."""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.excepciones import ConflictoNegocio
from core.models import Camion, Conductor

from .models import CambioEstadoViaje, Viaje


def validar_asignacion(*, camion, conductor, ruta, salida, llegada, cargas, viaje=None):
    """Verifica disponibilidad y capacidad de los recursos (RF-A05, RN-A02..RN-A04)."""
    errores = {}

    # RN-A02: vehículo fuera de servicio o en mantenimiento.
    if camion.estado in Camion.ESTADOS_NO_ASIGNABLES:
        errores["camion"] = [f"El camión {camion.patente} está '{camion.get_estado_display()}' y no puede asignarse a un viaje."]

    if conductor.disponibilidad != Conductor.Disponibilidad.DISPONIBLE:
        errores["conductor"] = [f"El conductor no está disponible ({conductor.get_disponibilidad_display()})."]
    elif conductor.licencia_vencimiento < llegada.date():
        errores["conductor"] = ["La licencia de conducir del conductor vence antes del término del viaje."]

    if not ruta.activa:
        errores["ruta"] = ["La ruta seleccionada está inactiva."]

    # RN-A03: períodos superpuestos para el mismo camión o conductor.
    ocupados = Viaje.objects.filter(
        estado__in=Viaje.ESTADOS_QUE_OCUPAN, salida_programada__lt=llegada, llegada_estimada__gt=salida
    )
    if viaje is not None:
        ocupados = ocupados.exclude(pk=viaje.pk)
    choque = ocupados.filter(camion=camion).first()
    if choque:
        errores.setdefault("camion", []).append(
            f"El camión ya está asignado al viaje {choque.codigo} en un período superpuesto."
        )
    choque = ocupados.filter(conductor=conductor).first()
    if choque:
        errores.setdefault("conductor", []).append(
            f"El conductor ya está asignado al viaje {choque.codigo} en un período superpuesto."
        )

    # Cargas: no pueden estar en otro viaje.
    for carga in cargas:
        if carga.viaje_id and (viaje is None or carga.viaje_id != viaje.pk):
            errores.setdefault("cargas", []).append(f"La carga {carga.codigo} ya está asignada a otro viaje.")

    # RN-A04: capacidad máxima del vehículo.
    peso_total = sum((c.peso_kg for c in cargas), Decimal("0"))
    if peso_total > camion.capacidad_kg:
        errores.setdefault("cargas", []).append(
            f"El peso total de las cargas ({peso_total} kg) supera la capacidad del camión ({camion.capacidad_kg} kg)."
        )

    if errores:
        raise ValidationError(errores)


def registrar_cambio(viaje, anterior, nuevo, usuario, observacion="", fecha=None):
    return CambioEstadoViaje.objects.create(
        viaje=viaje, estado_anterior=anterior or "", estado_nuevo=nuevo,
        fecha_hora=fecha or timezone.now(), usuario=usuario, observacion=observacion[:255],
    )


@transaction.atomic
def cambiar_estado(viaje_id, nuevo_estado, usuario, observacion="", motivo=""):
    """Aplica una transición de estado validando RN-A05, RN-A06 y RN-A07."""
    viaje = Viaje.objects.select_for_update().select_related("camion").get(pk=viaje_id)
    anterior = viaje.estado
    if nuevo_estado not in Viaje.TRANSICIONES[anterior]:
        raise ConflictoNegocio(
            f"No se puede pasar de '{viaje.get_estado_display()}' a "
            f"'{Viaje.Estado(nuevo_estado).label}'. Secuencia válida: Programado → En curso → Finalizado "
            "(o Programado → Cancelado)."
        )
    ahora = timezone.now()
    camion = Camion.objects.select_for_update().get(pk=viaje.camion_id)

    if nuevo_estado == Viaje.Estado.EN_CURSO:
        # RN-A05: vehículo, conductor, ruta y al menos una carga antes de iniciar.
        if not viaje.cargas.exists():
            raise ConflictoNegocio("El viaje debe tener al menos una carga asignada antes de iniciar.")
        if camion.estado in Camion.ESTADOS_NO_ASIGNABLES:
            raise ConflictoNegocio(f"El camión {camion.patente} está '{camion.get_estado_display()}'; no puede iniciar el viaje.")
        otro = Viaje.objects.filter(camion=camion, estado=Viaje.Estado.EN_CURSO).exclude(pk=viaje.pk).first()
        if otro:
            raise ConflictoNegocio(f"El camión aún tiene el viaje {otro.codigo} en curso.")
        otro = Viaje.objects.filter(conductor=viaje.conductor, estado=Viaje.Estado.EN_CURSO).exclude(pk=viaje.pk).first()
        if otro:
            raise ConflictoNegocio(f"El conductor aún tiene el viaje {otro.codigo} en curso.")
        if viaje.salida_programada - ahora > timedelta(hours=12):
            raise ConflictoNegocio("El viaje no puede iniciarse con más de 12 horas de anticipación a su salida programada.")
        viaje.inicio_real = ahora
        camion.estado = Camion.Estado.EN_RUTA
        camion.save(update_fields=["estado"])

    elif nuevo_estado == Viaje.Estado.FINALIZADO:
        viaje.fin_real = ahora
        if camion.estado == Camion.Estado.EN_RUTA:
            camion.estado = Camion.Estado.DISPONIBLE
            camion.save(update_fields=["estado"])

    elif nuevo_estado == Viaje.Estado.CANCELADO:
        if not motivo.strip():
            raise ValidationError({"motivo": ["Debe indicar el motivo de la cancelación."]})
        viaje.cancelado_en = ahora
        viaje.motivo_cancelacion = motivo.strip()[:255]
        liberadas = list(viaje.cargas.values_list("codigo", flat=True))
        viaje.cargas.update(viaje=None)  # quedan disponibles para reprogramarse
        if liberadas:
            observacion = (observacion + f" Cargas liberadas: {', '.join(liberadas)}.").strip()

    viaje.estado = nuevo_estado
    viaje.save()
    registrar_cambio(viaje, anterior, nuevo_estado, usuario, observacion or motivo, fecha=ahora)
    return viaje


def peso_asignado(viaje):
    return viaje.cargas.aggregate(total=Sum("peso_kg"))["total"] or Decimal("0")
