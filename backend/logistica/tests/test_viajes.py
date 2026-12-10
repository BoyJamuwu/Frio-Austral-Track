from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from core.models import Camion
from core.tests.fabrica import BaseAPITest
from logistica.models import Carga, Ruta, Viaje


class ViajesTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.ruta = Ruta.objects.create(codigo="PM-OSO", sede=self.sede, origen="Puerto Montt", destino="Osorno",
                                        distancia_km=108, duracion_estimada_min=120)
        self.carga1 = Carga.objects.create(codigo="CG-1", cliente=self.cliente1, tipo_producto="SALMON", descripcion="Salmón",
                                           cantidad=10, peso_kg=Decimal("3000"))
        self.carga2 = Carga.objects.create(codigo="CG-2", cliente=self.cliente1, tipo_producto="SALMON", descripcion="Salmón",
                                           cantidad=10, peso_kg=Decimal("2500"))
        self.salida = timezone.now() + timedelta(hours=2)
        self.como("ope")

    def crear(self, **extra):
        datos = {"camion": self.camion1.id, "conductor": self.cond1.id, "ruta": self.ruta.id,
                 "salida_programada": self.salida.isoformat(), "cargas": [self.carga1.id]}
        datos.update(extra)
        return self.client.post("/api/logistica/viajes/", datos, format="json")

    def test_programar_viaje(self):
        r = self.crear()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["estado"], "PROGRAMADO")
        self.assertEqual(r.data["peso_total_kg"], 3000.0)
        self.carga1.refresh_from_db()
        self.assertEqual(self.carga1.viaje_id, r.data["id"])

    def test_rn_a02_camion_en_mantenimiento(self):
        Camion.objects.filter(pk=self.camion1.pk).update(estado=Camion.Estado.MANTENIMIENTO)
        r = self.crear()
        self.assertEqual(r.status_code, 400)
        self.assertIn("camion", r.data["errores"])

    def test_rn_a03_superposicion_de_camion_y_conductor(self):
        self.assertEqual(self.crear().status_code, 201)
        r = self.crear(cargas=[self.carga2.id], salida_programada=(self.salida + timedelta(minutes=60)).isoformat())
        self.assertEqual(r.status_code, 400)
        self.assertIn("camion", r.data["errores"])
        self.assertIn("conductor", r.data["errores"])
        # Sin superposición (después de la llegada estimada) sí se permite
        r = self.crear(cargas=[self.carga2.id], salida_programada=(self.salida + timedelta(minutes=121)).isoformat())
        self.assertEqual(r.status_code, 201)

    def test_rn_a04_capacidad_maxima(self):
        r = self.crear(cargas=[self.carga1.id, self.carga2.id])  # 5500 kg > 5000 kg
        self.assertEqual(r.status_code, 400)
        self.assertIn("capacidad", str(r.data["errores"]["cargas"]))

    def test_rn_a05_no_inicia_sin_cargas(self):
        r = self.crear(cargas=[])
        r = self.client.post(f"/api/logistica/viajes/{r.data['id']}/iniciar/", {}, format="json")
        self.assertEqual(r.status_code, 409)

    def test_rn_a06_secuencia_de_estados_y_estado_del_camion(self):
        vid = self.crear().data["id"]
        self.assertEqual(self.client.post(f"/api/logistica/viajes/{vid}/finalizar/").status_code, 409)
        r = self.client.post(f"/api/logistica/viajes/{vid}/iniciar/")
        self.assertEqual(r.status_code, 200)
        self.camion1.refresh_from_db()
        self.assertEqual(self.camion1.estado, Camion.Estado.EN_RUTA)
        self.assertEqual(self.client.post(f"/api/logistica/viajes/{vid}/cancelar/", {"motivo": "x"}).status_code, 409)
        self.assertEqual(self.client.post(f"/api/logistica/viajes/{vid}/finalizar/").status_code, 200)
        self.camion1.refresh_from_db()
        self.assertEqual(self.camion1.estado, Camion.Estado.DISPONIBLE)
        historial = self.client.get(f"/api/logistica/viajes/{vid}/historial/").data
        self.assertEqual([h["estado_nuevo"] for h in historial], ["PROGRAMADO", "EN_CURSO", "FINALIZADO"])

    def test_rn_a07_finalizado_no_retrocede_ni_se_elimina(self):
        vid = self.crear().data["id"]
        self.client.post(f"/api/logistica/viajes/{vid}/iniciar/")
        self.client.post(f"/api/logistica/viajes/{vid}/finalizar/")
        self.assertEqual(self.client.post(f"/api/logistica/viajes/{vid}/iniciar/").status_code, 409)
        self.assertEqual(self.client.delete(f"/api/logistica/viajes/{vid}/").status_code, 409)
        self.assertEqual(self.client.patch(f"/api/logistica/viajes/{vid}/", {"observaciones": "x"}, format="json").status_code, 409)
        self.assertTrue(Viaje.objects.filter(pk=vid).exists())

    def test_cancelacion_exige_motivo_y_libera_cargas(self):
        vid = self.crear().data["id"]
        self.assertEqual(self.client.post(f"/api/logistica/viajes/{vid}/cancelar/", {}).status_code, 400)
        self.assertEqual(self.client.post(f"/api/logistica/viajes/{vid}/cancelar/", {"motivo": "Cliente reprograma"}).status_code, 200)
        self.carga1.refresh_from_db()
        self.assertIsNone(self.carga1.viaje_id)

    def test_rn_a08_conductor_solo_sus_viajes(self):
        vid = self.crear().data["id"]
        self.como("cond2")
        self.assertEqual(self.client.get("/api/logistica/viajes/").data["count"], 0)
        self.assertEqual(self.client.get(f"/api/logistica/viajes/{vid}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/logistica/viajes/{vid}/iniciar/").status_code, 404)
        self.como("cond1")
        self.assertEqual(self.client.post(f"/api/logistica/viajes/{vid}/cancelar/", {"motivo": "x"}).status_code, 403)
        self.assertEqual(self.client.post(f"/api/logistica/viajes/{vid}/iniciar/").status_code, 200)

    def test_rn_a09_carga_de_viaje_finalizado_no_se_elimina(self):
        vid = self.crear().data["id"]
        self.client.post(f"/api/logistica/viajes/{vid}/iniciar/")
        self.assertEqual(self.client.delete(f"/api/logistica/cargas/{self.carga1.id}/").status_code, 409)

    def test_rn_a10_dashboard_desde_bd(self):
        self.crear()
        r = self.client.get("/api/logistica/dashboard/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["viajes"]["programados"], 1)
        self.assertEqual(r.data["camiones"]["total"], 2)
        self.como("cond1")
        self.assertEqual(self.client.get("/api/logistica/dashboard/").status_code, 403)

    def test_historial_con_filtros(self):
        self.crear()
        r = self.client.get("/api/logistica/viajes/", {"estado": "PROGRAMADO", "camion": self.camion1.id, "sede": self.sede.id,
                                                       "fecha_desde": timezone.localdate().isoformat()})
        self.assertEqual(r.data["count"], 1)
        r = self.client.get("/api/logistica/viajes/", {"estado": "FINALIZADO"})
        self.assertEqual(r.data["count"], 0)
