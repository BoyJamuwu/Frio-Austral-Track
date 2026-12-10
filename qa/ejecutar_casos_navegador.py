"""
CP-15 a CP-17 (en el navegador, con un sensor Bluetooth simulado), prueba exploratoria PE-01 y CP-21.

El navegador automatizado no tiene Bluetooth, por lo que se reemplaza navigator.bluetooth por un
sensor simulado que entrega lecturas con el mismo formato JSON que el ESP32. Así se prueba toda la
lógica de la aplicación web; la prueba con el ESP32 físico se documenta aparte.

Uso (desde la carpeta backend, con backend y frontend corriendo):
    python ../qa/ejecutar_casos_navegador.py ../qa/resultados_antes.json ../qa/capturas_antes
"""
import asyncio, json, os, sys, time
from datetime import timedelta

import requests

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"  # consultas de verificación desde el script de pruebas
import django  # noqa: E402

django.setup()
from django.contrib.auth import get_user_model  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402
from rest_framework_simplejwt.tokens import AccessToken  # noqa: E402

from monitoreo.models import LecturaTermica, Sensor  # noqa: E402

API = "http://127.0.0.1:8000/api"
WEB = "http://127.0.0.1:5173"
PW = os.environ.get("DEMO_PASSWORD") or "FrioAustral2026!"
RES, CAPS = sys.argv[1], sys.argv[2]
os.makedirs(CAPS, exist_ok=True)
datos = json.load(open(RES))
SEN = {k: Sensor.objects.get(codigo=k) for k in ["QA-15", "QA-16", "QA-17", "QA-PE1"]}

MOCK_BLE = """
(() => {
  const oyentes = {}; const oyentesDisp = {};
  const caract = { addEventListener: (t, f) => { (oyentes[t] = oyentes[t] || []).push(f); }, startNotifications: async () => caract };
  const disp = { name: 'FrioAustral-ESP32 (simulado)', addEventListener: (t, f) => { (oyentesDisp[t] = oyentesDisp[t] || []).push(f); },
    gatt: { connected: false,
      connect: async () => { disp.gatt.connected = true; return { getPrimaryService: async () => ({ getCharacteristic: async () => caract }) }; },
      disconnect: () => { disp.gatt.connected = false; (oyentesDisp.gattserverdisconnected || []).forEach(f => f()); } } };
  Object.defineProperty(navigator, 'bluetooth', { configurable: true, value: { requestDevice: async (o) => { window.__filtrosBle = o; return disp; } } });
  window.__emitirLectura = (obj) => { const b = new TextEncoder().encode(JSON.stringify(obj));
    (oyentes.characteristicvaluechanged || []).forEach(f => f({ target: { value: new DataView(b.buffer) } })); };
})();
"""


class Caso:
    def __init__(self, cid, titulo):
        self.cid, self.titulo, self.pasos, self.notas, self.capturas = cid, titulo, [], [], []
        self.obtenido = self.estado = ""

    def paso(self, etiqueta, detalle):
        self.pasos.append({"etiqueta": etiqueta, "detalle": detalle})

    def nota(self, t):
        self.notas.append(t)

    def fin(self, ok, obtenido):
        self.estado = "Aprobada" if ok else "Rechazada"
        self.obtenido = obtenido
        print(f"{self.cid}: {self.estado} — {obtenido}")
        return self


async def login_ui(page, usuario):
    await page.goto(WEB + "/login")
    await page.locator("input").nth(0).fill(usuario)
    await page.locator("input").nth(1).fill(PW)
    await page.get_by_role("button", name="Iniciar sesión").click()
    await page.wait_for_timeout(1800)


async def abrir_sensor(page, codigo):
    await page.goto(WEB + "/monitoreo/sensor")
    await page.wait_for_timeout(1500)
    sel = page.locator(".encabezado select")
    valor = await sel.locator("option", has_text=codigo).get_attribute("value")
    await sel.select_option(valor)
    await page.get_by_role("button", name="Conectar sensor").click()
    await page.wait_for_timeout(800)


async def emitir(page, t, h, edad_s, espera=1500):
    await page.evaluate("(o) => window.__emitirLectura(o)", {"t": t, "h": h, "edad_s": edad_s})
    await page.wait_for_timeout(espera)


async def cola(page):
    return json.loads(await page.evaluate("localStorage.getItem('fat_lecturas_pendientes') || '[]'"))


def lecturas(sensor):
    return list(LecturaTermica.objects.filter(sensor=sensor).order_by("fecha_hora").values("fecha_hora", "temperatura", "humedad", "simulada"))


def fmt(ls):
    return "; ".join(f"{l['fecha_hora']:%H:%M} {l['temperatura']} °C {l['humedad']} % ({'sensor' if not l['simulada'] else 'simulada'})" for l in ls) or "ninguna"


async def main():
    casos = []
    async with async_playwright() as p:
        nav = await p.chromium.launch()
        ctx = await nav.new_context(viewport={"width": 1280, "height": 1000}, timezone_id="America/Santiago", locale="es-CL")
        await ctx.add_init_script(MOCK_BLE)
        page = await ctx.new_page()
        await asyncio.sleep(62)
        await login_ui(page, "conductor1")

        # ---------------------------------------------------------- CP-15
        c = Caso("CP-15", "Recepción de lecturas desde el sensor por Bluetooth")
        await abrir_sensor(page, "QA-15")
        filtros = await page.evaluate("window.__filtrosBle")
        c.paso("1) Presionar «Conectar sensor» y elegir el dispositivo", f"Filtro de búsqueda usado por la app: {json.dumps(filtros)}. Estado: {await page.locator('.kpi').first.inner_text()}".replace("\n", " "))
        for edad, t, h in [(600, -19.6, 61.5), (300, -19.8, 61.0), (0, -20.1, 60.4)]:
            await emitir(page, t, h, edad)
            c.paso(f"Notificación del sensor (edad {edad // 60} min)", json.dumps({"t": t, "h": h, "edad_s": edad}))
        await page.screenshot(path=f"{CAPS}/CP-15.png")
        c.capturas.append("CP-15.png")
        ls = lecturas(SEN["QA-15"])
        c.paso("Lecturas registradas en la base de datos", fmt(ls))
        ok = len(ls) == 3 and all(not x["simulada"] and x["humedad"] is not None for x in ls)
        casos.append(c.fin(ok, f"Llegan {len(ls)} lecturas con temperatura, humedad y fecha/hora; se muestran al conductor y quedan en la API marcadas como lecturas del sensor."))
        await page.get_by_role("button", name="Desconectar sensor").click()

        # ---------------------------------------------------------- CP-16
        c = Caso("CP-16", "Funcionamiento sin internet y sincronización")
        await abrir_sensor(page, "QA-16")
        await ctx.set_offline(True)
        await page.wait_for_timeout(500)
        c.paso("1) Desactivar internet", "navigator.onLine = " + str(await page.evaluate("navigator.onLine")))
        for edad, t, h in [(600, -19.5, 62.0), (300, -19.7, 62.2), (0, -19.9, 62.5)]:
            await emitir(page, t, h, edad, espera=700)
        q = await cola(page)
        c.paso("2) Recibir 3 lecturas sin internet", f"Lecturas en localStorage: {len(q)} — " + "; ".join(f"{x['fecha_hora'][11:16]} UTC {x['temperatura']} °C ({x['estado']})" for x in q))
        c.paso("Lecturas en la base de datos mientras no hay internet", fmt(lecturas(SEN["QA-16"])))
        await page.screenshot(path=f"{CAPS}/CP-16a.png")
        await ctx.set_offline(False)
        await page.wait_for_timeout(4000)
        q2 = await cola(page)
        ls = lecturas(SEN["QA-16"])
        c.paso("3) Reactivar internet (evento «online»)", f"Lecturas en localStorage: {len(q2)}. Lecturas en la base de datos: {fmt(ls)}")
        await page.screenshot(path=f"{CAPS}/CP-16b.png")
        c.capturas += ["CP-16a.png", "CP-16b.png"]
        ok = len(q) == 3 and len(q2) == 0 and len(ls) == 3 and len({x["fecha_hora"] for x in ls}) == 3
        casos.append(c.fin(ok, f"Sin internet las {len(q)} lecturas se siguen mostrando y quedan en localStorage como «Pendiente de sincronizar»; al reconectar llegan {len(ls)} al servidor, sin pérdidas ni duplicados."))
        await page.get_by_role("button", name="Desconectar sensor").click()

        # ---------------------------------------------------------- CP-17
        c = Caso("CP-17", "Recarga o cierre de la página sin conexión")
        await abrir_sensor(page, "QA-17")
        await ctx.set_offline(True)
        await page.wait_for_timeout(500)
        await emitir(page, -20.0, 60.0, 0, espera=700)
        dialogos = []

        async def al_dialogo(d):
            dialogos.append(d.type)
            await d.dismiss()
        page.on("dialog", al_dialogo)
        await page.close(run_before_unload=True)
        await asyncio.sleep(1.5)
        c.paso("1) Intentar cerrar la pestaña sin internet con el sensor conectado", f"Diálogo mostrado por el navegador: {dialogos or 'ninguno'} (se eligió «Permanecer en la página»). Página abierta: {not page.is_closed()}")
        await page.screenshot(path=f"{CAPS}/CP-17a.png")
        # Recarga sin acceso a la API: se bloquean las peticiones de lecturas para simular la falta de internet
        await page.route("**/api/monitoreo/lecturas/", lambda r: r.abort() if r.request.method == "POST" else r.continue_())
        await ctx.set_offline(False)
        await page.reload()
        await page.wait_for_timeout(2500)
        q = await cola(page)
        estado_sensor = (await page.locator(".kpi").first.inner_text()).replace("\n", " ")
        boton = await page.get_by_role("button", name="Conectar sensor").count()
        c.paso("2) Recargar la página sin acceso a internet", f"Estado del sensor: {estado_sensor}. Botón «Conectar sensor» visible: {bool(boton)}. Lecturas conservadas en localStorage: {len(q)}")
        await page.screenshot(path=f"{CAPS}/CP-17b.png")
        await page.unroute("**/api/monitoreo/lecturas/")
        await page.get_by_role("button", name="Sincronizar ahora").click()
        await page.wait_for_timeout(2500)
        c.paso("3) Con internet, «Sincronizar ahora»", f"Lecturas en la base de datos: {fmt(lecturas(SEN['QA-17']))}")
        c.capturas += ["CP-17a.png", "CP-17b.png"]
        ok = dialogos == ["beforeunload"] and boton == 1 and len(q) == 1 and len(lecturas(SEN["QA-17"])) == 1
        casos.append(c.fin(ok, "Al intentar cerrar sin internet el navegador muestra la advertencia; tras recargar, la app pide conectar el sensor de nuevo y conserva la lectura guardada, que luego se sincroniza."))

        # ---------------------------------------------------------- PE-01 (exploratoria)
        c = Caso("PE-01", "Exploratoria: cambio de conductor en el mismo teléfono con lecturas pendientes")
        await abrir_sensor(page, "QA-PE1")
        await ctx.set_offline(True)
        await page.wait_for_timeout(500)
        await emitir(page, -19.0, 63.0, 300, espera=600)
        await emitir(page, -19.2, 63.1, 0, espera=600)
        c.paso("1) conductor1 recibe 2 lecturas sin internet", f"Lecturas en localStorage: {len(await cola(page))}")
        await page.route("**/api/monitoreo/lecturas/", lambda r: r.abort() if r.request.method == "POST" else r.continue_())
        await ctx.set_offline(False)
        await page.wait_for_timeout(1500)
        await page.get_by_role("button", name="Desconectar sensor").click()
        await page.get_by_role("button", name="Cerrar sesión").click()
        await page.wait_for_timeout(1500)
        c.paso("2) conductor1 cierra sesión antes de que vuelva la conexión con la API", f"Lecturas que quedan en localStorage: {len(await cola(page))}")
        await page.unroute("**/api/monitoreo/lecturas/")
        avisos = []
        page.on("console", lambda m: None)
        await asyncio.sleep(62)  # límite de 5 inicios de sesión por minuto
        await login_ui(page, "conductor3")
        await page.wait_for_timeout(3000)
        try:
            avisos = await page.locator(".aviso").all_inner_texts()
        except Exception:
            avisos = []
        q = await cola(page)
        ls = lecturas(SEN["QA-PE1"])
        c.paso("3) conductor3 inicia sesión en el mismo teléfono con internet", f"Avisos: {avisos}. Lecturas en localStorage: {len(q)}. Lecturas de conductor1 en la base de datos: {fmt(ls)}")
        await page.screenshot(path=f"{CAPS}/PE-01a.png")
        c.capturas.append("PE-01a.png")
        await page.get_by_role("button", name="Cerrar sesión").click()
        await page.wait_for_timeout(1000)
        await asyncio.sleep(62)
        await login_ui(page, "conductor1")
        await page.wait_for_timeout(3000)
        ls2 = lecturas(SEN["QA-PE1"])
        c.paso("4) conductor1 vuelve a iniciar sesión", f"Lecturas en localStorage: {len(await cola(page))}. Lecturas en la base de datos: {fmt(ls2)}")
        await page.screenshot(path=f"{CAPS}/PE-01b.png")
        c.capturas.append("PE-01b.png")
        ok = len(ls2) == 2
        casos.append(c.fin(ok, f"Lecturas de conductor1 que llegaron al servidor: {len(ls2)} de 2." +
                           ("" if ok else " La app las envió con la cuenta de conductor3, la API las rechazó y se borraron del teléfono: se perdieron.")))
        await nav.close()

    # -------------------------------------------------------------- CP-21 (al final: agota el límite de intentos de login)
    c = Caso("CP-21", "A07:2025 Fallas de autenticación")
    time.sleep(61)
    r = requests.post(f"{API}/auth/login/", json={"username": "operaciones", "password": "ClaveIncorrecta1"})
    c.paso("1) Contraseña incorrecta", f"{r.status_code} {r.text[:160]}")
    r2 = requests.get(f"{API}/auth/me/")
    c.paso("2) Endpoint protegido sin token", f"{r2.status_code} {r2.text[:160]}")
    ok_login = requests.post(f"{API}/auth/login/", json={"username": "operaciones", "password": PW}).json()["access"]
    alterado = ok_login[:-4] + ("AAAA" if not ok_login.endswith("AAAA") else "BBBB")
    r3 = requests.get(f"{API}/auth/me/", headers={"Authorization": f"Bearer {alterado}"})
    c.paso("3) Token alterado (firma modificada)", f"{r3.status_code} {r3.text[:160]}")
    vencido = AccessToken.for_user(get_user_model().objects.get(username="operaciones"))
    vencido.set_exp(lifetime=-timedelta(minutes=1))
    r4 = requests.get(f"{API}/auth/me/", headers={"Authorization": f"Bearer {vencido}"})
    c.paso("4) Token vencido", f"{r4.status_code} {r4.text[:160]}")
    codigos = []
    for _ in range(4):
        codigos.append(requests.post(f"{API}/auth/login/", json={"username": "operaciones", "password": "Intento-x"}).status_code)
    c.paso("5) Intentos repetidos con contraseña incorrecta", f"Códigos de respuesta: {codigos}")
    sin_clave = all(PW not in x["detalle"] and "password" not in x["detalle"].lower() for x in c.pasos)
    c.nota(f"Ninguna respuesta contiene la contraseña: {sin_clave}")
    ok = r.status_code == 401 and "access" not in r.text and r2.status_code == 401 and r3.status_code == 401 and r4.status_code == 401 and 429 in codigos and sin_clave
    casos.append(c.fin(ok, f"Contraseña incorrecta {r.status_code} sin tokens; sin token {r2.status_code}; token alterado {r3.status_code}; token vencido {r4.status_code}; tras varios intentos fallidos el servidor responde 429. Las respuestas no revelan contraseñas."))

    datos["casos"] += [vars(x) for x in casos]
    json.dump(datos, open(RES, "w"), ensure_ascii=False, indent=1, default=str)
    print("Guardado en", RES)

asyncio.run(main())
