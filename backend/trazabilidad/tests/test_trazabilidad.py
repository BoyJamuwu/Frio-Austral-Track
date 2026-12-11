from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from core.tests.fabrica import BaseAPITest
from trazabilidad.models import Certificado, Lote, OperacionTransporte, Producto


class TrazabilidadTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.prod = Producto.objects.create(codigo="SAL", nombre="Salmón", tipo="SALMON")
        hoy = date.today()
        self.lote1 = Lote.objects.create(codigo="L-1", producto=self.prod, cliente=self.cliente1, cantidad=10, peso_kg=Decimal("300"),
                                         fecha_produccion=hoy - timedelta(days=3), fecha_vencimiento=hoy + timedelta(days=90))
        self.lote2 = Lote.objects.create(codigo="L-2", producto=self.prod, cliente=self.cliente2, cantidad=10, peso_kg=Decimal("300"),
                                         fecha_produccion=hoy - timedelta(days=3), fecha_vencimiento=hoy + timedelta(days=90))
        self.salida = timezone.now().replace(second=0, microsecond=0) - timedelta(hours=3)
        self.como("cal")

    def crear_operacion(self, lotes=None, cliente=None):
        return self.client.post("/api/trazabilidad/operaciones/", {
            "cliente": (cliente or self.cliente1).id, "camion": self.camion1.id, "lotes": lotes or [self.lote1.id],
            "origen": "Planta PM", "destino": "Hotel del Sur", "salida_programada": self.salida.isoformat()}, format="json")

    def operacion_finalizada(self, temps, duracion_min=None):
        oid = self.crear_operacion().data["id"]
        url = f"/api/trazabilidad/operaciones/{oid}"
        self.client.post(f"{url}/iniciar/", {"fecha_hora": self.salida.isoformat()}, format="json")
        for i, t in enumerate(temps):
            r = self.client.post(f"{url}/lecturas/", {"temperatura": t, "fecha_hora": (self.salida + timedelta(minutes=5 * i)).isoformat()}, format="json")
            assert r.status_code == 201, r.data
        fin = self.salida + timedelta(minutes=duracion_min if duracion_min is not None else 5 * (len(temps) - 1))
        r = self.client.post(f"{url}/finalizar/", {"fecha_hora": fin.isoformat()}, format="json")
        assert r.status_code == 200, r.data
        return oid, url

    def test_rn_c02_lotes_del_mismo_cliente_y_al_menos_uno(self):
        self.assertEqual(self.crear_operacion(lotes=[self.lote2.id]).status_code, 400)
        r = self.client.post("/api/trazabilidad/operaciones/", {"cliente": self.cliente1.id, "camion": self.camion1.id, "lotes": [],
                             "origen": "a", "destino": "b", "salida_programada": self.salida.isoformat()}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.crear_operacion().status_code, 201)
        self.assertEqual(self.crear_operacion().status_code, 400)  # lote ya usado en otra operación

    def test_rn_c03_lecturas_dentro_del_periodo_y_frecuencia(self):
        oid = self.crear_operacion().data["id"]
        url = f"/api/trazabilidad/operaciones/{oid}"
        r = self.client.post(f"{url}/lecturas/", {"temperatura": -20, "fecha_hora": self.salida.isoformat()}, format="json")
        self.assertEqual(r.status_code, 409)  # aún programada
        self.client.post(f"{url}/iniciar/", {"fecha_hora": self.salida.isoformat()}, format="json")
        antes = (self.salida - timedelta(minutes=10)).isoformat()
        self.assertEqual(self.client.post(f"{url}/lecturas/", {"temperatura": -20, "fecha_hora": antes}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{url}/lecturas/", {"temperatura": -20, "fecha_hora": self.salida.isoformat()}, format="json").status_code, 201)
        casi = (self.salida + timedelta(minutes=2)).isoformat()
        self.assertEqual(self.client.post(f"{url}/lecturas/", {"temperatura": -20, "fecha_hora": casi}, format="json").status_code, 400)

    def test_rn_c06_conforme(self):
        oid, url = self.operacion_finalizada([-20] * 13)
        self.assertEqual(OperacionTransporte.objects.get(pk=oid).estado_cumplimiento, "CONFORME")

    def test_rn_c06_no_conforme_con_desviacion(self):
        oid, url = self.operacion_finalizada([-20] * 5 + [-17] + [-20] * 5)
        self.assertEqual(OperacionTransporte.objects.get(pk=oid).estado_cumplimiento, "NO_CONFORME")

    def test_rn_c05_anomalia_critica_y_riesgo(self):
        oid, url = self.operacion_finalizada([-20] * 2 + [-11] * 5 + [-20] * 2)
        op = OperacionTransporte.objects.get(pk=oid)
        self.assertTrue(op.anomalia_critica)
        self.assertTrue(op.riesgo_perdida)
        self.assertEqual(op.estado_cumplimiento, "NO_CONFORME")

    def test_rn_c06_pendiente_por_antecedentes_insuficientes(self):
        oid, url = self.operacion_finalizada([-20] * 4, duracion_min=120)  # faltan lecturas al final
        self.assertEqual(OperacionTransporte.objects.get(pk=oid).estado_cumplimiento, "PENDIENTE")

    def test_rn_c07_emision_de_certificado(self):
        oid, url = self.operacion_finalizada([-20] * 13)
        emitir = lambda: self.client.post("/api/trazabilidad/certificados/emitir/", {"operacion": oid}, format="json")
        self.assertEqual(emitir().status_code, 409)  # falta registrar la entrega
        self.assertEqual(self.client.post(f"{url}/entrega/", {"receptor_nombre": "Jefe de bodega"}, format="json").status_code, 200)
        r = emitir()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(emitir().status_code, 409)  # sin duplicados
        cid = r.data["certificado"]["id"]
        pdf = self.client.get(f"/api/trazabilidad/certificados/{cid}/pdf/")
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        pdf = self.client.get(f"/api/trazabilidad/certificados/{cid}/pdf/", HTTP_ACCEPT="application/pdf")
        self.assertEqual(pdf.status_code, 200)
        # El certificado incluye la serie completa de lecturas del pedido (para el gráfico del PDF).
        from trazabilidad.models import Certificado
        self.assertEqual(len(Certificado.objects.get(pk=cid).contenido["lecturas"]), 13)

    def test_rn_c07_no_conforme_no_se_certifica(self):
        oid, url = self.operacion_finalizada([-20] * 5 + [-17] + [-20] * 5)
        self.client.post(f"{url}/entrega/", {"receptor_nombre": "Jefe de bodega"}, format="json")
        self.assertEqual(self.client.post("/api/trazabilidad/certificados/emitir/", {"operacion": oid}, format="json").status_code, 409)

    def test_rn_c08_certificado_inmutable_y_verificable(self):
        oid, url = self.operacion_finalizada([-20] * 13)
        self.client.post(f"{url}/entrega/", {"receptor_nombre": "Jefe de bodega"}, format="json")
        cert = self.client.post("/api/trazabilidad/certificados/emitir/", {"operacion": oid}, format="json").data["certificado"]
        self.assertEqual(self.client.delete(f"/api/trazabilidad/certificados/{cert['id']}/").status_code, 405)
        self.assertEqual(self.client.patch(f"/api/trazabilidad/certificados/{cert['id']}/", {}, format="json").status_code, 405)
        # no se agregan lecturas después de certificar
        r = self.client.post(f"{url}/lecturas/", {"temperatura": -20, "fecha_hora": (self.salida + timedelta(minutes=2)).isoformat()}, format="json")
        self.assertEqual(r.status_code, 409)
        self.client.credentials()  # consulta pública, sin token
        r = self.client.get(f"/api/trazabilidad/verificar/{cert['codigo']}/")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["integridad_verificada"])
        self.assertEqual(self.client.get("/api/trazabilidad/verificar/CCF-NO-EXISTE/").status_code, 404)

    def test_integridad_detecta_alteracion(self):
        from trazabilidad.servicios import verificar_integridad

        oid, url = self.operacion_finalizada([-20] * 13)
        self.client.post(f"{url}/entrega/", {"receptor_nombre": "Jefe de bodega"}, format="json")
        self.client.post("/api/trazabilidad/certificados/emitir/", {"operacion": oid}, format="json")
        cert = Certificado.objects.get()
        cert.contenido["evaluacion"]["temperatura_maxima"] = "-5"
        self.assertFalse(verificar_integridad(cert))

    def test_rn_c09_cliente_solo_lo_suyo_y_no_emite(self):
        oid, url = self.operacion_finalizada([-20] * 13)
        self.client.post(f"{url}/entrega/", {"receptor_nombre": "Jefe de bodega"}, format="json")
        self.como("cli2")
        self.assertEqual(self.client.get("/api/trazabilidad/operaciones/").data["count"], 0)
        self.assertEqual(self.client.get(f"/api/trazabilidad/operaciones/{oid}/").status_code, 404)
        self.assertEqual(self.client.get("/api/trazabilidad/lotes/").data["count"], 1)
        self.assertEqual(self.client.post("/api/trazabilidad/certificados/emitir/", {"operacion": oid}, format="json").status_code, 403)
        self.como("admin")  # la emisión es exclusiva del Encargado de calidad
        self.assertEqual(self.client.post("/api/trazabilidad/certificados/emitir/", {"operacion": oid}, format="json").status_code, 403)
        self.como("cli1")
        self.assertEqual(self.client.get(f"/api/trazabilidad/operaciones/{oid}/").status_code, 200)
        self.assertEqual(self.client.post(f"{url}/lecturas/", {"temperatura": -20, "fecha_hora": self.salida.isoformat()}, format="json").status_code, 403)

    def test_rn_c10_dashboard(self):
        self.operacion_finalizada([-20] * 13)
        r = self.client.get("/api/trazabilidad/dashboard/")
        self.assertEqual(r.data["cumplimiento"]["conformes"], 1)
        self.assertEqual(r.data["certificados_emitidos"], 0)
        self.como("cli2")
        self.assertEqual(self.client.get("/api/trazabilidad/dashboard/").data["operaciones"]["total"], 0)

    def test_simulacion_por_escenario(self):
        oid = self.crear_operacion().data["id"]
        url = f"/api/trazabilidad/operaciones/{oid}"
        self.client.post(f"{url}/iniciar/", {"fecha_hora": self.salida.isoformat()}, format="json")
        self.client.post(f"{url}/finalizar/", {"fecha_hora": (self.salida + timedelta(hours=2)).isoformat()}, format="json")
        r = self.client.post(f"{url}/simular-lecturas/", {"escenario": "critica"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["operacion"]["estado_cumplimiento"], "NO_CONFORME")
        self.assertTrue(r.data["operacion"]["anomalia_critica"])
