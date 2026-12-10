"""Entidades compartidas por los tres escenarios: usuarios y roles, sedes,
camiones, conductores y clientes (registros maestros)."""
from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

from .validadores import validar_rut

PATENTE_CHILENA = RegexValidator(
    r"^(?:[A-Z]{4}\d{2}|[A-Z]{2}\d{4})$",
    "Patente inválida. Formato esperado: ABCD12 o AB1234 (mayúsculas, sin guiones).",
)


class Rol(models.TextChoices):
    ADMIN = "ADMIN", "Administrador"
    OPERACIONES = "OPERACIONES", "Encargado de operaciones"
    CALIDAD = "CALIDAD", "Encargado de calidad"
    CONDUCTOR = "CONDUCTOR", "Conductor"
    CLIENTE = "CLIENTE", "Cliente"


class Usuario(AbstractUser):
    """Usuario del sistema con un único rol de negocio."""

    rol = models.CharField(max_length=20, choices=Rol.choices)
    email = models.EmailField("correo electrónico", unique=True)

    REQUIRED_FIELDS = ["email"]

    class Meta:
        ordering = ["username"]

    def __str__(self):
        return f"{self.username} ({self.get_rol_display()})"

    def save(self, *args, **kwargs):
        # Un superusuario creado con createsuperuser queda como ADMIN.
        if self.is_superuser and not self.rol:
            self.rol = Rol.ADMIN
        super().save(*args, **kwargs)

    @property
    def es_admin(self):
        return self.rol == Rol.ADMIN


class Sede(models.Model):
    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=60, unique=True)
    direccion = models.CharField(max_length=150, blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Conductor(models.Model):
    class Disponibilidad(models.TextChoices):
        DISPONIBLE = "DISPONIBLE", "Disponible"
        LICENCIA_MEDICA = "LICENCIA_MEDICA", "Licencia médica"
        VACACIONES = "VACACIONES", "Vacaciones"
        INACTIVO = "INACTIVO", "Inactivo"

    usuario = models.OneToOneField(
        Usuario, on_delete=models.PROTECT, related_name="conductor",
        limit_choices_to={"rol": Rol.CONDUCTOR},
    )
    rut = models.CharField(max_length=12, unique=True, validators=[validar_rut])
    nombre = models.CharField(max_length=100)
    telefono = models.CharField(max_length=20, blank=True)
    licencia_numero = models.CharField(max_length=20, unique=True)
    licencia_clase = models.CharField(max_length=5, default="A5")
    licencia_vencimiento = models.DateField()
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="conductores")
    disponibilidad = models.CharField(
        max_length=20, choices=Disponibilidad.choices, default=Disponibilidad.DISPONIBLE
    )

    class Meta:
        ordering = ["nombre"]
        verbose_name_plural = "conductores"

    def __str__(self):
        return f"{self.nombre} ({self.rut})"


class Camion(models.Model):
    class Estado(models.TextChoices):
        DISPONIBLE = "DISPONIBLE", "Disponible"
        EN_RUTA = "EN_RUTA", "En ruta"
        MANTENIMIENTO = "MANTENIMIENTO", "En mantenimiento"
        FUERA_SERVICIO = "FUERA_SERVICIO", "Fuera de servicio"

    ESTADOS_NO_ASIGNABLES = (Estado.MANTENIMIENTO, Estado.FUERA_SERVICIO)  # RN-A02

    patente = models.CharField(max_length=6, unique=True, validators=[PATENTE_CHILENA])  # RN-A01
    marca = models.CharField(max_length=40)
    modelo = models.CharField(max_length=50)
    anio = models.PositiveSmallIntegerField(validators=[MinValueValidator(1990)])
    capacidad_kg = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name="camiones")
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.DISPONIBLE)
    # Anexo B: conductor responsable del vehículo para el monitoreo térmico.
    conductor_asignado = models.ForeignKey(
        Conductor, on_delete=models.SET_NULL, null=True, blank=True, related_name="camiones_asignados"
    )

    class Meta:
        ordering = ["patente"]
        verbose_name_plural = "camiones"

    def __str__(self):
        return self.patente


class Cliente(models.Model):
    usuario = models.OneToOneField(
        Usuario, on_delete=models.PROTECT, related_name="cliente", null=True, blank=True,
        limit_choices_to={"rol": Rol.CLIENTE},
    )
    rut = models.CharField(max_length=12, unique=True, validators=[validar_rut])  # RN-C01
    razon_social = models.CharField(max_length=120)
    giro = models.CharField(max_length=100, blank=True)
    email = models.EmailField()
    telefono = models.CharField(max_length=20, blank=True)
    direccion = models.CharField(max_length=150)
    ciudad = models.CharField(max_length=60)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["razon_social"]

    def __str__(self):
        return self.razon_social
