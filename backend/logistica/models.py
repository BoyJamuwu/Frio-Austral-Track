"""Anexo A — Gestión logística y operacional."""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from core.models import Camion, Cliente, Conductor, Sede


class Ruta(models.Model):
    codigo = models.CharField(max_length=20, unique=True)
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="rutas")
    origen = models.CharField(max_length=100)
    destino = models.CharField(max_length=100)
    distancia_km = models.DecimalField(max_digits=7, decimal_places=1, validators=[MinValueValidator(Decimal("0.1"))])
    duracion_estimada_min = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    descripcion = models.CharField(max_length=255, blank=True)
    activa = models.BooleanField(default=True)
    # Coordenadas del origen y destino para mostrar la ruta en el mapa. Si se dejan vacías y el
    # nombre corresponde a una ciudad conocida, se completan automáticamente (core/geo.py).
    origen_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    origen_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destino_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destino_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        ordering = ["codigo"]
        constraints = [
            models.CheckConstraint(condition=~Q(origen=models.F("destino")), name="ruta_origen_distinto_destino"),
        ]

    def __str__(self):
        return f"{self.codigo}: {self.origen} → {self.destino}"

    @property
    def coordenadas_origen(self):
        return (self.origen_lat, self.origen_lng) if self.origen_lat is not None and self.origen_lng is not None else None

    @property
    def coordenadas_destino(self):
        return (self.destino_lat, self.destino_lng) if self.destino_lat is not None and self.destino_lng is not None else None

    def completar_coordenadas(self):
        """Completa las coordenadas vacías con las de una ciudad conocida (si la hay)."""
        from core.geo import coordenadas_ciudad

        if self.coordenadas_origen is None and (c := coordenadas_ciudad(self.origen)):
            self.origen_lat, self.origen_lng = c
        if self.coordenadas_destino is None and (c := coordenadas_ciudad(self.destino)):
            self.destino_lat, self.destino_lng = c

    def save(self, *args, **kwargs):
        self.completar_coordenadas()
        super().save(*args, **kwargs)


class Viaje(models.Model):
    class Estado(models.TextChoices):
        PROGRAMADO = "PROGRAMADO", "Programado"
        EN_CURSO = "EN_CURSO", "En curso"
        FINALIZADO = "FINALIZADO", "Finalizado"
        CANCELADO = "CANCELADO", "Cancelado"

    # RN-A06: secuencia coherente de estados.
    TRANSICIONES = {
        Estado.PROGRAMADO: {Estado.EN_CURSO, Estado.CANCELADO},
        Estado.EN_CURSO: {Estado.FINALIZADO},
        Estado.FINALIZADO: set(),   # RN-A07: no vuelve a un estado anterior
        Estado.CANCELADO: set(),
    }
    ESTADOS_QUE_OCUPAN = (Estado.PROGRAMADO, Estado.EN_CURSO)

    codigo = models.CharField(max_length=20, unique=True, editable=False)
    camion = models.ForeignKey(Camion, on_delete=models.PROTECT, related_name="viajes")
    conductor = models.ForeignKey(Conductor, on_delete=models.PROTECT, related_name="viajes")
    ruta = models.ForeignKey(Ruta, on_delete=models.PROTECT, related_name="viajes")
    salida_programada = models.DateTimeField()
    llegada_estimada = models.DateTimeField()
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PROGRAMADO, db_index=True)
    inicio_real = models.DateTimeField(null=True, blank=True)
    fin_real = models.DateTimeField(null=True, blank=True)
    cancelado_en = models.DateTimeField(null=True, blank=True)
    motivo_cancelacion = models.CharField(max_length=255, blank=True)
    observaciones = models.TextField(blank=True)
    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="viajes_creados")
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-salida_programada"]
        indexes = [models.Index(fields=["camion", "salida_programada"]), models.Index(fields=["conductor", "salida_programada"])]
        constraints = [
            models.CheckConstraint(condition=Q(llegada_estimada__gt=models.F("salida_programada")), name="viaje_llegada_posterior_salida"),
        ]

    def __str__(self):
        return self.codigo

    @property
    def sede(self):
        return self.ruta.sede

    def calcular_llegada(self):
        return self.salida_programada + timedelta(minutes=self.ruta.duracion_estimada_min)


class Carga(models.Model):
    class TipoProducto(models.TextChoices):
        SALMON = "SALMON", "Salmón premium"
        CENTOLLA = "CENTOLLA", "Centolla"
        MARISCOS = "MARISCOS", "Otros mariscos"
        OTRO = "OTRO", "Otro producto refrigerado"

    codigo = models.CharField(max_length=20, unique=True, editable=False)
    viaje = models.ForeignKey(Viaje, on_delete=models.PROTECT, related_name="cargas", null=True, blank=True)
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="cargas")
    tipo_producto = models.CharField(max_length=10, choices=TipoProducto.choices)
    descripcion = models.CharField(max_length=150)
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)], help_text="Número de cajas o bultos")
    peso_kg = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    temperatura_min = models.DecimalField(max_digits=5, decimal_places=2, default=-22)
    temperatura_max = models.DecimalField(max_digits=5, decimal_places=2, default=-18)
    condiciones_conservacion = models.CharField(max_length=255, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
        constraints = [
            models.CheckConstraint(condition=Q(temperatura_min__lt=models.F("temperatura_max")), name="carga_rango_temperatura_valido"),
        ]

    def __str__(self):
        return f"{self.codigo} ({self.peso_kg} kg)"


class CambioEstadoViaje(models.Model):
    """RF-A06: bitácora inmutable de cada cambio de estado con fecha y hora."""

    viaje = models.ForeignKey(Viaje, on_delete=models.PROTECT, related_name="cambios_estado")
    estado_anterior = models.CharField(max_length=12, blank=True)
    estado_nuevo = models.CharField(max_length=12)
    fecha_hora = models.DateTimeField()
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    observacion = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["fecha_hora", "id"]
