"""Ficha del camión, ubicación de las lecturas y panel del conductor."""
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from core.tests.fabrica import BaseAPITest
from logistica.models import Carga, Ruta, Viaje
from monitoreo.models import LecturaTermica, Sensor


class DetalleCamionTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.sensor = Sensor.objects.create(codigo="SEN-1", modelo="T", camion=self.camion1)
        self.ruta = Ruta.objects.create(codigo="PM-OSO", sede=self.sede, origen="Puerto Montt", destino="Osorno",
                                        distancia_km=108, duracion_estimada_min=120)
        ahora = timezone.now().replace(second=0, microsecond=0)
        self.viaje = Viaje.objects.create(
            codigo="VJ-1", camion=self.camion1, conductor=self.cond1, ruta=self.ruta, salida_programada=ahora - timedelta(hours=1),
            llegada_estimada=ahora + timedelta(hours=1), estado=Viaje.Estado.EN_CURSO, inicio_real=ahora - timedelta(hours=1),
            creado_por=self.u["ope"],
        )
        Carga.objects.create(codigo="CG-1", viaje=self.viaje, cliente=self.cliente1, tipo_producto="SALMON",
                             descripcion="Salmón", cantidad=10, peso_kg=Decimal("300"))
        self.ahora = ahora

    def test_ruta_completa_coordenadas_de_ciudades_conocidas(self):
        self.assertIsNotNone(self.ruta.coordenadas_origen)
        self.assertAlmostEqual(float(self.ruta.destino_lat), -40.5739, places=3)

    def test_lectura_simulada_estima_posicion_sobre_la_ruta(self):
        self.como("ope")
        r = self.client.post("/api/monitoreo/lecturas/simular/", {
            "sensor": self.sensor.id, "escenario": "normal", "cantidad": 6,
            "inicio": (self.ahora - timedelta(minutes=30)).isoformat()}, format="json")
        self.assertEqual(r.status_code, 201)
        lectura = LecturaTermica.objects.order_by("-fecha_hora").first()
        self.assertIsNotNone(lectura.latitud)
        self.assertIsNotNone(lectura.humedad)
        # Entre Puerto Montt (-41.47) y Osorno (-40.57)
        self.assertTrue(-41.47 < float(lectura.latitud) < -40.57)

    def test_lectura_del_sensor_guarda_gps_del_telefono(self):
        self.como("cond1")
        r = self.client.post("/api/monitoreo/lecturas/", {
            "sensor": self.sensor.id, "temperatura": -20, "humedad": 60, "desde_sensor": True,
            "latitud": -41.2, "longitud": -73.0, "fecha_hora": (self.ahora - timedelta(minutes=2)).isoformat()}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(float(r.data["lectura"]["latitud"]), -41.2)
        r = self.client.post("/api/monitoreo/lecturas/", {
            "sensor": self.sensor.id, "temperatura": -20, "latitud": -41.2,
            "fecha_hora": self.ahora.isoformat()}, format="json")
        self.assertEqual(r.status_code, 400)  # latitud sin longitud

    def test_ficha_del_camion(self):
        LecturaTermica.objects.create(sensor=self.sensor, camion=self.camion1, temperatura=Decimal("-20"), humedad=Decimal("61"),
                                      latitud=Decimal("-41.0"), longitud=Decimal("-73.05"), fecha_hora=self.ahora - timedelta(minutes=10),
                                      condicion="NORMAL", registrada_por=self.u["ope"])
        # Lectura anterior al viaje: no entra en la serie de la ruta actual
        LecturaTermica.objects.create(sensor=self.sensor, camion=self.camion1, temperatura=Decimal("-21"),
                                      fecha_hora=self.ahora - timedelta(hours=3), condicion="NORMAL", registrada_por=self.u["ope"])
        self.como("ope")
        r = self.client.get(f"/api/monitoreo/camiones/{self.camion1.id}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["viaje_actual"]["codigo"], "VJ-1")
        self.assertEqual(r.data["conductor"]["nombre"], "Conductor Uno")
        self.assertEqual(r.data["serie"]["alcance"], "viaje_actual")
        self.assertEqual(len(r.data["serie"]["lecturas"]), 1)
        self.assertEqual(r.data["ultima_lectura"]["humedad"], 61.0)
        self.assertIn("km_al_destino", r.data["ultima_ubicacion"])

    def test_conductor_solo_ve_su_camion(self):
        self.como("cond1")
        self.assertEqual(self.client.get(f"/api/monitoreo/camiones/{self.camion1.id}/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/monitoreo/camiones/{self.camion2.id}/").status_code, 404)
        self.como("cal")
        self.assertEqual(self.client.get(f"/api/monitoreo/camiones/{self.camion1.id}/").status_code, 403)

    def test_detalle_del_sensor(self):
        self.como("ope")
        r = self.client.get(f"/api/monitoreo/sensores/{self.sensor.id}/detalle/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["ficha_camion"]["camion"]["patente"], "ABCD12")

    def test_panel_del_conductor(self):
        self.como("cond1")
        r = self.client.get("/api/logistica/mi-panel/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["viaje"]["codigo"], "VJ-1")
        self.assertEqual(r.data["viaje"]["acciones_permitidas"], ["finalizar"])
        self.assertEqual(r.data["viaje"]["ruta"]["destino"], "Osorno")
        self.assertIsNotNone(r.data["viaje"]["ruta"]["destino_coords"])
        self.como("cond2")
        r = self.client.get("/api/logistica/mi-panel/")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.data["viaje"])
        self.como("ope")
        self.assertEqual(self.client.get("/api/logistica/mi-panel/").status_code, 403)

    def test_filtro_alertas_abiertas(self):
        self.como("ope")
        self.assertEqual(self.client.get("/api/monitoreo/alertas/", {"abiertas": "true"}).status_code, 200)
