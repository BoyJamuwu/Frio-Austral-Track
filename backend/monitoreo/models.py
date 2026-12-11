"""Anexo B — Monitoreo térmico y gestión de alertas."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import Camion
from core.termico import Condicion


class Sensor(models.Model):
    class Estado(models.TextChoices):
        ACTIVO = "ACTIVO", "Activo"
        INACTIVO = "INACTIVO", "Inactivo"
        MANTENCION = "MANTENCION", "En mantención"

    codigo = models.CharField(max_length=30, unique=True)  # RN-B01
    modelo = models.CharField(max_length=60)
    # RN-B01: un sensor pertenece como máximo a un vehículo a la vez (FK simple).
    camion = models.ForeignKey(Camion, on_delete=models.PROTECT, null=True, blank=True, related_name="sensores")
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.ACTIVO)
    fecha_instalacion = models.DateField(null=True, blank=True)
    observaciones = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["codigo"]
        verbose_name_plural = "sensores"

    def __str__(self):
        return self.codigo

    @property
    def disponible(self):
        return self.estado == self.Estado.ACTIVO and self.camion_id is None


class LecturaTermica(models.Model):
    """Lectura inmutable: no se modifica ni elimina por las operaciones habituales (RN-B09)."""

    sensor = models.ForeignKey(Sensor, on_delete=models.PROTECT, related_name="lecturas")
    camion = models.ForeignKey(Camion, on_delete=models.PROTECT, related_name="lecturas")
    temperatura = models.DecimalField(max_digits=5, decimal_places=2)
    # Humedad relativa (%) enviada por el sensor ESP32. Es un antecedente complementario:
    # las alertas y el cumplimiento se calculan sólo con la temperatura.
    humedad = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True,
                                  validators=[MinValueValidator(0), MaxValueValidator(100)])
    fecha_hora = models.DateTimeField()
    # Ubicación del camión al momento de la lectura (GPS del teléfono del conductor o
    # posición estimada sobre la ruta en las lecturas simuladas).
    latitud = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True,
                                  validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitud = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True,
                                   validators=[MinValueValidator(-180), MaxValueValidator(180)])
    condicion = models.CharField(max_length=12, choices=Condicion.CHOICES, db_index=True)
    simulada = models.BooleanField(default=True)  # False = recibida desde el sensor ESP32 por Bluetooth
    registrada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    registrada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_hora"]
        constraints = [models.UniqueConstraint(fields=["sensor", "fecha_hora"], name="lectura_unica_por_sensor_y_hora")]
        indexes = [models.Index(fields=["camion", "fecha_hora"]), models.Index(fields=["sensor", "fecha_hora"])]

    def __str__(self):
        return f"{self.sensor} {self.temperatura} °C {self.fecha_hora:%Y-%m-%d %H:%M}"


class AlertaTermica(models.Model):
    """Alerta crítica generada automáticamente y la incidencia asociada a su gestión."""

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        EN_ATENCION = "EN_ATENCION", "En atención"
        RESUELTA = "RESUELTA", "Resuelta"

    TRANSICIONES = {
        Estado.PENDIENTE: {Estado.EN_ATENCION},
        Estado.EN_ATENCION: {Estado.RESUELTA},
        Estado.RESUELTA: set(),
    }

    codigo = models.CharField(max_length=20, unique=True)
    camion = models.ForeignKey(Camion, on_delete=models.PROTECT, related_name="alertas")
    sensor = models.ForeignKey(Sensor, on_delete=models.PROTECT, related_name="alertas")
    lectura_inicio = models.ForeignKey(LecturaTermica, on_delete=models.PROTECT, related_name="+")
    lectura_disparo = models.ForeignKey(LecturaTermica, on_delete=models.PROTECT, related_name="+")
    inicio_anomalia = models.DateTimeField()
    fecha_alerta = models.DateTimeField(help_text="Fecha/hora de la lectura que superó los 15 minutos")
    fin_anomalia = models.DateTimeField(null=True, blank=True, help_text="Primera lectura de vuelta en o bajo -15 °C")
    anomalia_activa = models.BooleanField(default=True, db_index=True)
    temperatura_maxima = models.DecimalField(max_digits=5, decimal_places=2)
    minutos_sobre_umbral = models.DecimalField(max_digits=7, decimal_places=1)
    # RN-B06: riesgo de pérdida de carga (sobre -12 °C por más de 15 minutos).
    riesgo_perdida = models.BooleanField(default=False)
    fecha_riesgo_perdida = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE, db_index=True)
    acciones_correctivas = models.TextField(blank=True)
    atendida_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    atendida_en = models.DateTimeField(null=True, blank=True)
    resuelta_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    resuelta_en = models.DateTimeField(null=True, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_alerta"]
        verbose_name = "alerta térmica / incidencia"
        verbose_name_plural = "alertas térmicas / incidencias"
        constraints = [
            # RN-B07: una sola alerta por anomalía (sensor + inicio de la anomalía).
            models.UniqueConstraint(fields=["sensor", "inicio_anomalia"], name="alerta_unica_por_anomalia"),
        ]

    def __str__(self):
        return self.codigo


class SeguimientoIncidencia(models.Model):
    """Observaciones y acciones registradas sobre una incidencia (no editables)."""

    class Tipo(models.TextChoices):
        OBSERVACION = "OBSERVACION", "Observación"
        ACCION = "ACCION", "Acción correctiva"
        CAMBIO_ESTADO = "CAMBIO_ESTADO", "Cambio de estado"

    alerta = models.ForeignKey(AlertaTermica, on_delete=models.PROTECT, related_name="seguimientos")
    tipo = models.CharField(max_length=14, choices=Tipo.choices)
    texto = models.TextField(max_length=1000)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
                                help_text="Vacío cuando el registro lo genera el sistema")
    fecha_hora = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_hora", "id"]
