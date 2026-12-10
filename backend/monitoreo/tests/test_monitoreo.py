from datetime import timedelta

from django.utils import timezone

from core.tests.fabrica import BaseAPITest
from monitoreo.models import AlertaTermica, Sensor


class MonitoreoTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.sensor = Sensor.objects.create(codigo="SEN-1", modelo="T", camion=self.camion1)
        self.sensor2 = Sensor.objects.create(codigo="SEN-2", modelo="T", camion=self.camion2)
        self.t0 = timezone.now().replace(second=0, microsecond=0) - timedelta(hours=5)
        self.i = 0
        self.como("ope")

    def lectura(self, temp, sensor=None, minutos=None):
        if minutos is None:
            minutos = self.i * 5
            self.i += 1
        return self.client.post("/api/monitoreo/lecturas/", {
            "sensor": (sensor or self.sensor).id, "temperatura": temp,
            "fecha_hora": (self.t0 + timedelta(minutes=minutos)).isoformat()}, format="json")

    def serie(self, temps):
        return [self.lectura(t) for t in temps]

    def test_clasificacion_de_lecturas(self):
        self.assertEqual(self.lectura(-20).data["lectura"]["condicion"], "NORMAL")
        self.assertEqual(self.lectura(-22).data["lectura"]["condicion"], "NORMAL")   # inclusive
        self.assertEqual(self.lectura(-18).data["lectura"]["condicion"], "NORMAL")   # inclusive
        self.assertEqual(self.lectura(-17).data["lectura"]["condicion"], "DESVIACION")
        self.assertEqual(self.lectura(-25).data["lectura"]["condicion"], "DESVIACION")
        self.assertEqual(self.lectura(-14).data["lectura"]["condicion"], "CRITICA")

    def test_rn_b01_codigo_unico(self):
        r = self.client.post("/api/monitoreo/sensores/", {"codigo": "sen-1", "modelo": "x"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_rn_b02_sensor_inactivo_o_sin_vehiculo(self):
        Sensor.objects.filter(pk=self.sensor.pk).update(estado=Sensor.Estado.INACTIVO)
        self.assertEqual(self.lectura(-20).status_code, 400)
        libre = Sensor.objects.create(codigo="SEN-LIBRE", modelo="T")
        self.assertEqual(self.lectura(-20, sensor=libre).status_code, 400)

    def test_rn_b03_frecuencia_temperatura_y_fecha(self):
        self.assertEqual(self.lectura(-20, minutos=0).status_code, 201)
        self.assertEqual(self.lectura(-20, minutos=3).status_code, 400)      # menos de 5 min
        self.assertEqual(self.lectura(-20, minutos=-10).status_code, 400)    # anterior a la última
        self.assertEqual(self.lectura(99, minutos=10).status_code, 400)      # fuera de rango físico
        self.assertEqual(self.lectura("abc", minutos=10).status_code, 400)
        r = self.client.post("/api/monitoreo/lecturas/", {"sensor": self.sensor.id, "temperatura": -20,
                             "fecha_hora": (timezone.now() + timedelta(hours=1)).isoformat()}, format="json")
        self.assertEqual(r.status_code, 400)                                  # futuro

    def test_rn_b05_alerta_solo_si_supera_15_minutos(self):
        self.serie([-20, -14, -14, -14])
        r = self.lectura(-14)   # 15 min exactos sobre -15 °C: aún no
        self.assertFalse(r.data["procesamiento"]["alerta_generada"])
        self.assertEqual(AlertaTermica.objects.count(), 0)
        r = self.lectura(-13.5)  # 20 min: alerta crítica automática
        self.assertTrue(r.data["procesamiento"]["alerta_generada"])
        alerta = AlertaTermica.objects.get()
        self.assertEqual(alerta.estado, "PENDIENTE")
        self.assertEqual(float(alerta.minutos_sobre_umbral), 20.0)

    def test_excursion_corta_no_genera_alerta(self):
        self.serie([-20, -14, -14, -14, -20, -14, -14, -20])
        self.assertEqual(AlertaTermica.objects.count(), 0)

    def test_rn_b07_sin_duplicados_y_nueva_anomalia_genera_nueva_alerta(self):
        self.serie([-14] * 10)
        self.assertEqual(AlertaTermica.objects.count(), 1)
        self.serie([-20])  # recuperación
        self.assertFalse(AlertaTermica.objects.get().anomalia_activa)
        self.serie([-14] * 6)
        self.assertEqual(AlertaTermica.objects.count(), 2)

    def test_rn_b06_riesgo_de_perdida(self):
        self.serie([-14] * 5)
        alerta = AlertaTermica.objects.get()
        self.assertFalse(alerta.riesgo_perdida)
        self.serie([-11] * 5)  # 20 min sobre -12 °C
        alerta.refresh_from_db()
        self.assertTrue(alerta.riesgo_perdida)

    def test_rn_b08_resolucion_de_incidencias(self):
        self.serie([-14] * 6)
        alerta = AlertaTermica.objects.get()
        url = f"/api/monitoreo/alertas/{alerta.id}"
        self.assertEqual(self.client.post(f"{url}/resolver/", {"acciones_correctivas": "x"}).status_code, 409)  # pendiente -> resuelta no
        self.assertEqual(self.client.post(f"{url}/atender/").status_code, 200)
        self.assertEqual(self.client.post(f"{url}/resolver/", {"acciones_correctivas": "Reinicio de equipo"}).status_code, 409)  # aún fuera de rango
        self.serie([-16])  # bajo -15 pero no en rango normal
        self.assertEqual(self.client.post(f"{url}/resolver/", {"acciones_correctivas": "Reinicio de equipo"}).status_code, 409)
        self.serie([-20])
        self.assertEqual(self.client.post(f"{url}/resolver/", {}).status_code, 400)  # faltan acciones
        r = self.client.post(f"{url}/resolver/", {"acciones_correctivas": "Reinicio del equipo de frío"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["alerta"]["estado"], "RESUELTA")
        self.assertEqual(self.client.post(f"{url}/seguimiento/", {"tipo": "OBSERVACION", "texto": "tarde"}).status_code, 409)

    def test_rn_b09_lecturas_inmutables(self):
        lid = self.lectura(-20).data["lectura"]["id"]
        self.assertEqual(self.client.put(f"/api/monitoreo/lecturas/{lid}/", {"temperatura": -19}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(f"/api/monitoreo/lecturas/{lid}/").status_code, 405)
        self.serie([-14] * 6)
        alerta = AlertaTermica.objects.get()
        self.assertEqual(self.client.delete(f"/api/monitoreo/alertas/{alerta.id}/").status_code, 405)

    def test_rn_b09_conductor_solo_su_vehiculo(self):
        self.serie([-14] * 6)
        self.como("cond2")
        self.assertEqual(self.lectura(-20, sensor=self.sensor, minutos=200).status_code, 400)
        self.assertEqual(self.client.get("/api/monitoreo/alertas/").data["count"], 0)
        self.assertEqual(self.lectura(-20, sensor=self.sensor2, minutos=200).status_code, 201)
        self.como("cond1")
        alerta = AlertaTermica.objects.get()
        r = self.client.post(f"/api/monitoreo/alertas/{alerta.id}/seguimiento/", {"tipo": "ACCION", "texto": "Revisé la puerta de la cámara"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.post(f"/api/monitoreo/alertas/{alerta.id}/atender/").status_code, 403)

    def test_simulacion_genera_alerta_sin_esperar_tiempo_real(self):
        r = self.client.post("/api/monitoreo/lecturas/simular/", {"sensor": self.sensor.id, "escenario": "critica", "cantidad": 6}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(len(r.data["alertas_generadas"]), 1)

    def test_rn_b10_dashboard_y_estado_actual(self):
        self.serie([-20, -17, -14])
        r = self.client.get("/api/monitoreo/dashboard/", {"horas": 24})
        self.assertEqual(r.data["lecturas"]["por_condicion"], {"NORMAL": 1, "DESVIACION": 1, "CRITICA": 1})
        r = self.client.get("/api/monitoreo/estado-camiones/")
        fila = next(f for f in r.data if f["patente"] == "ABCD12")
        self.assertEqual(fila["condicion"], "CRITICA")

    def test_lectura_desde_sensor_con_humedad(self):
        # Lectura enviada por la app web al recibirla del ESP32 por Bluetooth.
        r = self.client.post("/api/monitoreo/lecturas/", {
            "sensor": self.sensor.id, "temperatura": -19.5, "humedad": 62.4, "desde_sensor": True,
            "fecha_hora": self.t0.isoformat()}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(float(r.data["lectura"]["humedad"]), 62.4)
        self.assertFalse(r.data["lectura"]["simulada"])
        # Sin humedad sigue funcionando (lecturas simuladas o manuales).
        r = self.lectura(-20, minutos=5)
        self.assertEqual(r.status_code, 201)
        self.assertIsNone(r.data["lectura"]["humedad"])
        self.assertTrue(r.data["lectura"]["simulada"])

    def test_e01_humedad_fuera_de_rango_se_rechaza(self):
        # E-01 (CP-04 d): la humedad relativa debe estar entre 0 y 100 %.
        for humedad in (120, -5):
            r = self.client.post("/api/monitoreo/lecturas/", {
                "sensor": self.sensor.id, "temperatura": -20, "humedad": humedad,
                "fecha_hora": self.t0.isoformat()}, format="json")
            self.assertEqual(r.status_code, 400)
            self.assertIn("humedad", r.data["errores"])
        self.assertFalse(self.sensor.lecturas.exists())
