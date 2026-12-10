"""Datos mínimos reutilizables por las pruebas automáticas."""
from datetime import date, timedelta
from decimal import Decimal

from django.core.cache import cache
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from core.models import Camion, Cliente, Conductor, Rol, Sede, Usuario

CLAVE = "ClaveDePrueba#2026"


def rut(cuerpo):
    suma, factor = 0, 2
    for d in reversed(str(cuerpo)):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - suma % 11
    return f"{cuerpo}-{ {11: '0', 10: 'K'}.get(resto, str(resto)) }".replace(" ", "")


class BaseAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.sede = Sede.objects.create(codigo="PMO", nombre="Puerto Montt")
        cls.u = {}
        for nombre, rol in [("admin", Rol.ADMIN), ("ope", Rol.OPERACIONES), ("cal", Rol.CALIDAD),
                            ("cond1", Rol.CONDUCTOR), ("cond2", Rol.CONDUCTOR), ("cli1", Rol.CLIENTE), ("cli2", Rol.CLIENTE)]:
            usuario = Usuario(username=nombre, email=f"{nombre}@test.cl", rol=rol)
            usuario.set_password(CLAVE)
            usuario.save()
            cls.u[nombre] = usuario
        cls.cond1 = Conductor.objects.create(usuario=cls.u["cond1"], rut=rut(11111111), nombre="Conductor Uno",
                                             licencia_numero="L1", licencia_vencimiento=date.today() + timedelta(days=365), sede=cls.sede)
        cls.cond2 = Conductor.objects.create(usuario=cls.u["cond2"], rut=rut(12222222), nombre="Conductor Dos",
                                             licencia_numero="L2", licencia_vencimiento=date.today() + timedelta(days=365), sede=cls.sede)
        cls.camion1 = Camion.objects.create(patente="ABCD12", marca="Volvo", modelo="FH", anio=2020,
                                            capacidad_kg=Decimal("5000"), sede=cls.sede, conductor_asignado=cls.cond1)
        cls.camion2 = Camion.objects.create(patente="ABCD13", marca="Volvo", modelo="FH", anio=2020,
                                            capacidad_kg=Decimal("5000"), sede=cls.sede, conductor_asignado=cls.cond2)
        cls.cliente1 = Cliente.objects.create(usuario=cls.u["cli1"], rut=rut(76543210), razon_social="Hotel del Sur",
                                              email="a@a.cl", direccion="x", ciudad="Puerto Montt")
        cls.cliente2 = Cliente.objects.create(usuario=cls.u["cli2"], rut=rut(77888999), razon_social="Super Patagonia",
                                              email="b@b.cl", direccion="y", ciudad="Punta Arenas")

    def setUp(self):
        cache.clear()  # reinicia los contadores de throttling entre pruebas

    def como(self, nombre):
        """Autentica el cliente de pruebas con un JWT real del usuario indicado."""
        token = RefreshToken.for_user(self.u[nombre])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token.access_token}")
        return self
