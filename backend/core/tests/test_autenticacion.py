
from .fabrica import CLAVE, BaseAPITest, rut


class AutenticacionJWTTests(BaseAPITest):
    def test_login_entrega_tokens_y_rol(self):
        r = self.client.post("/api/auth/login/", {"username": "ope", "password": CLAVE}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)
        self.assertIn("refresh", r.data)
        self.assertEqual(r.data["usuario"]["rol"], "OPERACIONES")

    def test_login_incorrecto_responde_401_en_json(self):
        r = self.client.post("/api/auth/login/", {"username": "ope", "password": "mala"}, format="json")
        self.assertEqual(r.status_code, 401)
        self.assertIn("mensaje", r.data)

    def test_endpoint_protegido_sin_token(self):
        r = self.client.get("/api/camiones/")
        self.assertEqual(r.status_code, 401)

    def test_token_alterado_es_rechazado(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer abc.def.ghi")
        self.assertEqual(self.client.get("/api/camiones/").status_code, 401)

    def test_logout_invalida_refresh_token(self):
        r = self.client.post("/api/auth/login/", {"username": "ope", "password": CLAVE}, format="json")
        acceso, refresh = r.data["access"], r.data["refresh"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {acceso}")
        self.assertEqual(self.client.post("/api/auth/logout/", {"refresh": refresh}, format="json").status_code, 200)
        r = self.client.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_refresh_rota_el_token(self):
        r = self.client.post("/api/auth/login/", {"username": "ope", "password": CLAVE}, format="json")
        r2 = self.client.post("/api/auth/refresh/", {"refresh": r.data["refresh"]}, format="json")
        self.assertEqual(r2.status_code, 200)
        self.assertNotEqual(r2.data["refresh"], r.data["refresh"])
        # el refresh anterior quedó en lista negra
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": r.data["refresh"]}, format="json").status_code, 401)

    def test_usuario_desactivado_no_puede_iniciar_sesion(self):
        self.u["cond2"].is_active = False
        self.u["cond2"].save()
        r = self.client.post("/api/auth/login/", {"username": "cond2", "password": CLAVE}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_perfil(self):
        r = self.como("cond1").client.get("/api/auth/me/")
        self.assertEqual(r.data["rol"], "CONDUCTOR")
        self.assertEqual(r.data["conductor_id"], self.cond1.id)


class AutorizacionTests(BaseAPITest):
    def test_solo_admin_gestiona_usuarios(self):
        self.assertEqual(self.como("cond1").client.get("/api/usuarios/").status_code, 403)
        self.assertEqual(self.como("admin").client.get("/api/usuarios/").data["count"], 7)
        # Operaciones sólo ve cuentas de conductores y no puede crear usuarios
        r = self.como("ope").client.get("/api/usuarios/")
        self.assertEqual({u["rol"] for u in r.data["results"]}, {"CONDUCTOR"})
        self.assertEqual(self.client.post("/api/usuarios/", {"username": "x"}, format="json").status_code, 403)

    def test_admin_crea_usuario_con_password_robusta(self):
        self.como("admin")
        r = self.client.post("/api/usuarios/", {"username": "nuevo", "email": "n@n.cl", "rol": "CALIDAD", "password": "123"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("password", r.data["errores"])
        r = self.client.post("/api/usuarios/", {"username": "nuevo", "email": "n@n.cl", "rol": "CALIDAD", "password": "Robusta#2026x"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("password", r.data)

    def test_usuarios_no_se_eliminan(self):
        self.como("admin")
        self.assertEqual(self.client.delete(f"/api/usuarios/{self.u['cal'].id}/").status_code, 405)

    def test_conductor_solo_ve_su_camion(self):
        r = self.como("cond1").client.get("/api/camiones/")
        self.assertEqual([c["patente"] for c in r.data["results"]], ["ABCD12"])
        self.assertEqual(self.client.get(f"/api/camiones/{self.camion2.id}/").status_code, 404)

    def test_conductor_no_puede_crear_camiones(self):
        r = self.como("cond1").client.post("/api/camiones/", {}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_cliente_solo_ve_su_ficha(self):
        r = self.como("cli1").client.get("/api/clientes/")
        self.assertEqual(r.data["count"], 1)
        self.assertEqual(self.client.get(f"/api/clientes/{self.cliente2.id}/").status_code, 404)


class MaestrosValidacionTests(BaseAPITest):
    def test_patente_unica_y_con_formato(self):
        self.como("ope")
        base = {"marca": "Scania", "modelo": "R", "anio": 2021, "capacidad_kg": 9000, "sede": self.sede.id}
        r = self.client.post("/api/camiones/", {**base, "patente": "abcd-12"}, format="json")
        self.assertEqual(r.status_code, 400)  # RN-A01: ya existe (se normaliza a ABCD12)
        r = self.client.post("/api/camiones/", {**base, "patente": "XX"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/camiones/", {**base, "patente": "wxyz99"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["patente"], "WXYZ99")

    def test_rut_invalido(self):
        self.como("cal")
        r = self.client.post("/api/clientes/", {"rut": "11111111-2", "razon_social": "X", "email": "x@x.cl",
                                                "direccion": "x", "ciudad": "x"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("rut", r.data["errores"])
        r = self.client.post("/api/clientes/", {"rut": rut(78111222), "razon_social": "X", "email": "x@x.cl",
                                                "direccion": "x", "ciudad": "x"}, format="json")
        self.assertEqual(r.status_code, 201)

    def test_estado_en_ruta_no_se_asigna_manualmente(self):
        r = self.como("ope").client.patch(f"/api/camiones/{self.camion1.id}/", {"estado": "EN_RUTA"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_errores_en_formato_json_uniforme(self):
        r = self.como("ope").client.post("/api/camiones/", {}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("mensaje", r.data)
        self.assertIn("errores", r.data)


class ConfiguracionSeguraTests(BaseAPITest):
    def test_e02_ruta_inexistente_no_expone_informacion_interna(self):
        # E-02 (CP-19): la respuesta es JSON genérico, sin la lista de rutas ni trazas.
        r = self.client.get("/api/ruta-que-no-existe/")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r["Content-Type"], "application/json")
        self.assertNotIn(b"URLconf", r.content)
        self.assertEqual(r["Content-Security-Policy"], "default-src 'none'; frame-ancestors 'none'")
