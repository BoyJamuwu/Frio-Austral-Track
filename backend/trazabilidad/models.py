"""Anexo C — Trazabilidad y certificación de cadena de frío."""
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from core.models import Camion, Cliente
from core.termico import Condicion


class Producto(models.Model):
    class Tipo(models.TextChoices):
        SALMON = "SALMON", "Salmón premium"
        CENTOLLA = "CENTOLLA", "Centolla"
        MARISCOS = "MARISCOS", "Otros mariscos"
        OTRO = "OTRO", "Otro"

    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    descripcion = models.CharField(max_length=255, blank=True)
    temperatura_min = models.DecimalField(max_digits=5, decimal_places=2, default=-22)
    temperatura_max = models.DecimalField(max_digits=5, decimal_places=2, default=-18)
    condiciones_conservacion = models.CharField(max_length=255, default="Congelado entre -22 °C y -18 °C")
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        constraints = [
            models.CheckConstraint(condition=Q(temperatura_min__lt=models.F("temperatura_max")), name="producto_rango_valido"),
        ]

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"


class Lote(models.Model):
    codigo = models.CharField(max_length=30, unique=True)  # RN-C01
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="lotes")
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="lotes")
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)], help_text="Cajas o unidades")
    peso_kg = models.DecimalField(max_digits=9, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    fecha_produccion = models.DateField()
    fecha_vencimiento = models.DateField()
    condiciones_conservacion = models.CharField(max_length=255, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
        constraints = [
            models.CheckConstraint(condition=Q(fecha_vencimiento__gt=models.F("fecha_produccion")), name="lote_vencimiento_posterior"),
        ]

    def __str__(self):
        return self.codigo


class OperacionTransporte(models.Model):
    class Estado(models.TextChoices):
        PROGRAMADA = "PROGRAMADA", "Programada"
        EN_TRANSITO = "EN_TRANSITO", "En tránsito"
        FINALIZADA = "FINALIZADA", "Finalizada"
        CANCELADA = "CANCELADA", "Cancelada"

    class Cumplimiento(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente de evaluación"
        CONFORME = "CONFORME", "Conforme"
        NO_CONFORME = "NO_CONFORME", "No conforme"

    TRANSICIONES = {
        Estado.PROGRAMADA: {Estado.EN_TRANSITO, Estado.CANCELADA},
        Estado.EN_TRANSITO: {Estado.FINALIZADA},
        Estado.FINALIZADA: set(),
        Estado.CANCELADA: set(),
    }

    codigo = models.CharField(max_length=20, unique=True, editable=False)
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="operaciones")
    camion = models.ForeignKey(Camion, on_delete=models.PROTECT, related_name="operaciones_transporte")
    lotes = models.ManyToManyField(Lote, related_name="operaciones")
    origen = models.CharField(max_length=100)
    destino = models.CharField(max_length=150)
    salida_programada = models.DateTimeField()
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PROGRAMADA, db_index=True)
    fecha_salida = models.DateTimeField(null=True, blank=True)
    fecha_llegada = models.DateTimeField(null=True, blank=True)
    # Entrega
    fecha_entrega = models.DateTimeField(null=True, blank=True)
    receptor_nombre = models.CharField(max_length=100, blank=True)
    receptor_rut = models.CharField(max_length=12, blank=True)
    observaciones_entrega = models.CharField(max_length=500, blank=True)
    # Resultado vigente de la evaluación térmica (RF-C05 / RN-C06)
    estado_cumplimiento = models.CharField(max_length=12, choices=Cumplimiento.choices, default=Cumplimiento.PENDIENTE, db_index=True)
    evaluada_en = models.DateTimeField(null=True, blank=True)
    anomalia_critica = models.BooleanField(default=False)
    riesgo_perdida = models.BooleanField(default=False)
    motivo_cancelacion = models.CharField(max_length=255, blank=True)
    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-salida_programada"]
        verbose_name = "operación de transporte"
        verbose_name_plural = "operaciones de transporte"

    def __str__(self):
        return self.codigo

    @property
    def entrega_registrada(self):
        return self.fecha_entrega is not None


class LecturaOperacion(models.Model):
    """Lectura térmica asociada a una operación de transporte (RN-C03). Inmutable."""

    operacion = models.ForeignKey(OperacionTransporte, on_delete=models.PROTECT, related_name="lecturas")
    temperatura = models.DecimalField(max_digits=5, decimal_places=2)
    # Humedad relativa (%): antecedente complementario que se informa en el certificado.
    humedad = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True,
                                  validators=[MinValueValidator(0), MaxValueValidator(100)])
    fecha_hora = models.DateTimeField()
    condicion = models.CharField(max_length=12, choices=Condicion.CHOICES)
    registrada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    registrada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_hora"]
        constraints = [models.UniqueConstraint(fields=["operacion", "fecha_hora"], name="lectura_operacion_unica")]


class EvaluacionTermica(models.Model):
    """Historial de evaluaciones de cumplimiento de una operación."""

    operacion = models.ForeignKey(OperacionTransporte, on_delete=models.PROTECT, related_name="evaluaciones")
    resultado = models.CharField(max_length=12, choices=OperacionTransporte.Cumplimiento.choices)
    motivo = models.CharField(max_length=500)
    total_lecturas = models.PositiveIntegerField()
    lecturas_fuera_rango = models.PositiveIntegerField()
    temperatura_minima = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    temperatura_maxima = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    antecedentes_completos = models.BooleanField()
    anomalia_critica = models.BooleanField()
    riesgo_perdida = models.BooleanField()
    detalle = models.JSONField(default=dict)
    evaluada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-id"]


class Certificado(models.Model):
    """Certificado de cadena de frío. Inmutable una vez emitido (RN-C08)."""

    codigo = models.CharField(max_length=30, unique=True, editable=False)                 # RN-C01
    token_verificacion = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    operacion = models.OneToOneField(OperacionTransporte, on_delete=models.PROTECT, related_name="certificado")  # RN-C07: sin duplicados
    evaluacion = models.ForeignKey(EvaluacionTermica, on_delete=models.PROTECT, related_name="+")
    emitido_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    emitido_en = models.DateTimeField()
    contenido = models.JSONField(help_text="Antecedentes congelados al momento de la emisión")
    hash_contenido = models.CharField(max_length=64)
    pdf = models.BinaryField()
    hash_pdf = models.CharField(max_length=64)

    class Meta:
        ordering = ["-emitido_en"]

    def __str__(self):
        return self.codigo
