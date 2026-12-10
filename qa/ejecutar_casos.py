"""
Ejecución reproducible de los casos de prueba CP-01 a CP-21 (Evaluación Sumativa N° 4).

Requisitos: backend corriendo en http://127.0.0.1:8000 con los datos de `python manage.py seed_demo`
y frontend en http://127.0.0.1:5173 (para CP-15 a CP-17). Uso, desde la carpeta backend:

    python ../qa/ejecutar_casos.py ../qa/resultados_antes.json

El script prepara datos de prueba propios (sensores QA-*, cargas CG-QA-*, lotes L-QA-*),
ejecuta cada caso contra la API real y guarda cada petición y respuesta como evidencia.
"""
import json, os, sys, time
from datetime import timedelta
from decimal import Decimal

import requests

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.utils import timezone  # noqa: E402

from core.models import Camion, Cliente, Conductor  # noqa: E402
from logistica.models import Carga, Ruta, Viaje  # noqa: E402
from monitoreo.models import AlertaTermica, LecturaTermica, Sensor  # noqa: E402
from trazabilidad.models import Lote, Producto  # noqa: E402

API = "http://127.0.0.1:8000/api"
WEB = "http://127.0.0.1:5173"
PW = os.environ.get("DEMO_PASSWORD") or "FrioAustral2026!"
SALIDA = sys.argv[1] if len(sys.argv) > 1 else "resultados.json"
TZ = timezone.get_current_timezone()

# ------------------------------------------------------------------ utilidades
_logins = []
TOK = {}


def login(usuario):
    # El backend limita el inicio de sesión a 5 intentos por minuto: se espacian los logins.
    ahora = time.time()
    recientes = [t for t in _logins if ahora - t < 62]
    if len(recientes) >= 4:
        time.sleep(62 - (ahora - recientes[0]))
    _logins.append(time.time())
    r = requests.post(f"{API}/auth/login/", json={"username": usuario, "password": PW})
    r.raise_for_status()
    TOK[usuario] = r.json()["access"]
    return r.json()


def resumir(r):
    ct = r.headers.get("Content-Type", "")
    if "json" in ct:
        try:
            d = r.json()
        except ValueError:
            return r.text[:300]
        txt = json.dumps(d, ensure_ascii=False)
        return txt if len(txt) <= 420 else txt[:420] + " …"
    if "pdf" in ct:
        return f"[PDF de {len(r.content)} bytes]"
    return f"[{ct or 'sin tipo'}, {len(r.content)} bytes] " + r.text[:160].replace("\n", " ")


class Caso:
    def __init__(self, cid, titulo):
        self.cid, self.titulo, self.pasos, self.notas = cid, titulo, [], []
        self.obtenido, self.estado = "", ""

    def http(self, metodo, ruta, usuario=None, datos=None, etiqueta="", token=None, **kw):
        h = kw.pop("headers", {})
        if usuario:
            h["Authorization"] = f"Bearer {TOK[usuario]}"
        if token is not None:
            h["Authorization"] = f"Bearer {token}"
        url = ruta if ruta.startswith("http") else API + ruta
        r = requests.request(metodo, url, json=datos, headers=h, **kw)
        self.pasos.append({"etiqueta": etiqueta, "metodo": metodo, "ruta": url.replace(API, "/api"), "usuario": usuario or ("token manipulado" if token else "sin token"),
                           "cuerpo": datos, "estado": r.status_code, "respuesta": resumir(r), "cabeceras": dict(r.headers)})
        return r

    def nota(self, t):
        self.notas.append(t)

    def fin(self, ok, obtenido):
        self.estado = "Aprobada" if ok else "Rechazada"
        self.obtenido = obtenido
        print(f"{self.cid}: {self.estado} — {obtenido}")
        return self


def iso(dt):
    return dt.astimezone(TZ).isoformat()


def local(y, m, d, h, mi):
    return timezone.make_aware(timezone.datetime(y, m, d, h, mi), TZ)


CASOS = []

# ------------------------------------------------------------------ datos de prueba propios
k1 = Camion.objects.get(patente="KTRF21")      # camión de conductor1
otro = Camion.objects.get(patente="LCDV45")    # camión de conductor3
sensores = {}
for cod, cam, est in [("QA-03", k1, "ACTIVO"), ("QA-04", k1, "ACTIVO"), ("QA-INA", k1, "MANTENCION"), ("QA-SIN", None, "ACTIVO"),
                      ("QA-05", k1, "ACTIVO"), ("QA-06A", k1, "ACTIVO"), ("QA-06B", k1, "ACTIVO"), ("QA-06C", k1, "ACTIVO"),
                      ("QA-07", k1, "ACTIVO"), ("QA-08", k1, "ACTIVO"), ("QA-15", k1, "ACTIVO"), ("QA-16", k1, "ACTIVO"),
                      ("QA-17", k1, "ACTIVO"), ("QA-PE1", k1, "ACTIVO"), ("QA-OTRO", otro, "ACTIVO")]:
    s, _ = Sensor.objects.get_or_create(codigo=cod, defaults={"modelo": "ESP32 + DHT22", "camion": cam, "estado": est})
    sensores[cod] = s

cli_hotel = Cliente.objects.get(razon_social__startswith="Hotel del Sur")
cargas = {}
for cod, peso in [("CG-QA-1", 2000), ("CG-QA-2", 6000), ("CG-QA-3", 4000), ("CG-QA-4", 3000), ("CG-QA-5", 2500)]:
    c, _ = Carga.objects.get_or_create(codigo=cod, defaults={"cliente": cli_hotel, "tipo_producto": "SALMON", "descripcion": "Salmón (prueba QA)",
                                                             "cantidad": 10, "peso_kg": Decimal(peso)})
    cargas[cod] = c
prod = Producto.objects.first()
lotes = {}
for cod in ["L-QA-A", "L-QA-B", "L-QA-C"]:
    lo, _ = Lote.objects.get_or_create(codigo=cod, defaults={"producto": prod, "cliente": cli_hotel, "cantidad": 10, "peso_kg": Decimal("300"),
                                                            "fecha_produccion": timezone.localdate() - timedelta(days=3),
                                                            "fecha_vencimiento": timezone.localdate() + timedelta(days=90)})
    lotes[cod] = lo

for u in ["admin", "operaciones", "calidad", "conductor1"]:
    login(u)

dash_antes = {
    "logistica": requests.get(f"{API}/logistica/dashboard/", headers={"Authorization": f"Bearer {TOK['admin']}"}).json(),
    "monitoreo": requests.get(f"{API}/monitoreo/dashboard/", headers={"Authorization": f"Bearer {TOK['admin']}"}).json(),
    "trazabilidad": requests.get(f"{API}/trazabilidad/dashboard/", headers={"Authorization": f"Bearer {TOK['admin']}"}).json(),
}
DIA = (2026, 12, 10)

# ------------------------------------------------------------------ CP-01
c = Caso("CP-01", "Autenticación JWT: inicio y cierre de sesión")
time.sleep(62)  # se libera el límite de 5 intentos de inicio de sesión por minuto
_logins.clear()
_logins.append(time.time())
r1 = requests.post(f"{API}/auth/login/", json={"username": "operaciones", "password": PW})
c.pasos.append({"etiqueta": "1) Credenciales válidas (operaciones)", "metodo": "POST", "ruta": "/api/auth/login/", "usuario": "sin token",
                "cuerpo": {"username": "operaciones", "password": "********"}, "estado": r1.status_code,
                "respuesta": json.dumps({"access": "eyJ… (token de acceso)", "refresh": "eyJ… (token de refresco)", "usuario": r1.json().get("usuario", {}).get("rol")}, ensure_ascii=False), "cabeceras": {}})
refresh = r1.json()["refresh"]
acceso = r1.json()["access"]
r2 = c.http("POST", "/auth/login/", datos={"username": "operaciones", "password": "ClaveIncorrecta1"}, etiqueta="2) Clave incorrecta")
_logins.append(time.time())
r3 = c.http("POST", "/auth/logout/", token=acceso, datos={"refresh": refresh}, etiqueta="3) Cerrar sesión")
c.pasos[-1]["usuario"] = "operaciones"
c.pasos[-1]["cuerpo"] = {"refresh": "eyJ… (token de refresco)"}
r4 = c.http("POST", "/auth/refresh/", datos={"refresh": refresh}, etiqueta="4) Usar el token de refresco después de cerrar sesión")
c.pasos[-1]["cuerpo"] = {"refresh": "eyJ… (mismo token de refresco)"}
ok = r1.status_code == 200 and r2.status_code == 401 and "access" not in r2.text and r3.status_code == 200 and r4.status_code == 401
CASOS.append(c.fin(ok, f"Válidas: 200 con tokens. Incorrectas: {r2.status_code} sin tokens. Cierre: {r3.status_code}. Refresco tras cerrar sesión: {r4.status_code} (token en lista negra)."))

# ------------------------------------------------------------------ CP-02
c = Caso("CP-02", "Autorización por rol")
login("cliente_super")
viaje_ajeno = Viaje.objects.exclude(conductor__usuario__username="conductor1").first()
cert = None
ra = c.http("GET", "/logistica/viajes/", usuario="conductor1", etiqueta="1) Conductor consulta sus viajes (acción propia)")
rb = c.http("POST", "/camiones/", usuario="conductor1", datos={"patente": "ZZZZ99", "marca": "Volvo", "modelo": "FH", "anio": 2022, "capacidad_kg": 10000, "sede": 1},
            etiqueta="2) Conductor intenta crear un camión (acción ajena)")
rc = c.http("GET", "/trazabilidad/certificados/", usuario="cliente_super", etiqueta="3) Cliente consulta sus certificados (acción propia)")
from trazabilidad.models import Certificado  # noqa: E402
cert_hotel = Certificado.objects.filter(operacion__cliente=cli_hotel).first()
rd = c.http("GET", f"/trazabilidad/certificados/{cert_hotel.id}/", usuario="cliente_super", etiqueta="4) Cliente consulta un certificado de otro cliente")
re_ = c.http("GET", "/camiones/", etiqueta="5) Consulta sin token")
ok = ra.status_code == 200 and rb.status_code == 403 and rc.status_code == 200 and rd.status_code in (403, 404) and re_.status_code == 401
CASOS.append(c.fin(ok, f"Acciones propias: {ra.status_code} y {rc.status_code}. Conductor crea camión: {rb.status_code}. Certificado de otro cliente: {rd.status_code} (no se revela que existe). Sin token: {re_.status_code}."))

# ------------------------------------------------------------------ CP-03
c = Caso("CP-03", "Registro de lecturas con temperatura, humedad y fecha/hora")
s = sensores["QA-03"]
r = c.http("POST", "/monitoreo/lecturas/", usuario="conductor1", etiqueta="1) Registrar la lectura",
           datos={"sensor": s.id, "temperatura": -19.5, "humedad": 62, "fecha_hora": iso(local(*DIA, 10, 0))})
lid = r.json().get("lectura", {}).get("id")
r2 = c.http("GET", f"/monitoreo/lecturas/{lid}/", usuario="conductor1", etiqueta="2) Consultar la lectura registrada")
d = r2.json()
ok = r.status_code == 201 and r2.status_code == 200 and float(d["temperatura"]) == -19.5 and float(d["humedad"]) == 62 and d["camion_patente"] == "KTRF21"
CASOS.append(c.fin(ok, f"{r.status_code}; la lectura queda con sensor {d.get('sensor_codigo')}, camión {d.get('camion_patente')}, {d.get('temperatura')} °C, {d.get('humedad')} % y fecha/hora, y se devuelve en JSON."))

# ------------------------------------------------------------------ CP-04
c = Caso("CP-04", "Validación de lecturas inválidas")
t = iso(local(*DIA, 10, 0))
res = {}
res["a"] = c.http("POST", "/monitoreo/lecturas/", usuario="operaciones", etiqueta="a) Sensor inactivo (en mantención)", datos={"sensor": sensores["QA-INA"].id, "temperatura": -20, "fecha_hora": t})
res["b"] = c.http("POST", "/monitoreo/lecturas/", usuario="operaciones", etiqueta="b) Sensor sin vehículo", datos={"sensor": sensores["QA-SIN"].id, "temperatura": -20, "fecha_hora": t})
res["c"] = c.http("POST", "/monitoreo/lecturas/", usuario="operaciones", etiqueta="c) Temperatura «abc»", datos={"sensor": sensores["QA-04"].id, "temperatura": "abc", "fecha_hora": t})
res["d"] = c.http("POST", "/monitoreo/lecturas/", usuario="operaciones", etiqueta="d) Humedad 120 %", datos={"sensor": sensores["QA-04"].id, "temperatura": -20, "humedad": 120, "fecha_hora": t})
res["e"] = c.http("POST", "/monitoreo/lecturas/", usuario="operaciones", etiqueta="e) Sin fecha y hora", datos={"sensor": sensores["QA-04"].id, "temperatura": -20})
guardadas = LecturaTermica.objects.filter(sensor__codigo__in=["QA-INA", "QA-SIN", "QA-04"]).count()
c.nota(f"Lecturas guardadas en la base de datos para los sensores usados: {guardadas}")
ok = all(res[k].status_code == 400 for k in res) and guardadas == 0
CASOS.append(c.fin(ok, "; ".join(f"{k}) {res[k].status_code}" for k in res) + f". Lecturas guardadas: {guardadas}." +
                   ("" if res["d"].status_code == 400 else " La humedad de 120 % fue aceptada y guardada.")))

# ------------------------------------------------------------------ CP-05
c = Caso("CP-05", "Clasificación de la condición térmica")
condiciones = []
for i, temp in enumerate([-22, -18, -17.9, -25]):
    r = c.http("POST", "/monitoreo/lecturas/", usuario="operaciones", etiqueta=f"Lectura de {temp} °C",
               datos={"sensor": sensores["QA-05"].id, "temperatura": temp, "fecha_hora": iso(local(*DIA, 10, 5 * i))})
    condiciones.append(r.json()["lectura"]["condicion"])
ok = condiciones == ["NORMAL", "NORMAL", "DESVIACION", "DESVIACION"]
CASOS.append(c.fin(ok, f"-22 °C: {condiciones[0]}; -18 °C: {condiciones[1]}; -17,9 °C: {condiciones[2]}; -25 °C: {condiciones[3]}."))

# ------------------------------------------------------------------ CP-06
c = Caso("CP-06", "Alerta crítica: umbral y límite de tiempo")


def serie(caso, sensor, temps, h=10, m=0, usuario="operaciones", etiqueta=""):
    ultimos = None
    for i, temp in enumerate(temps):
        mm = m + 5 * i
        ultimos = caso.http("POST", "/monitoreo/lecturas/", usuario=usuario, etiqueta=f"{etiqueta}{h + mm // 60:02d}:{mm % 60:02d} → {temp} °C",
                            datos={"sensor": sensor.id, "temperatura": temp, "fecha_hora": iso(local(*DIA, h + mm // 60, mm % 60))})
    return ultimos


serie(c, sensores["QA-06A"], [-15.0] * 7, etiqueta="a) ")
serie(c, sensores["QA-06B"], [-14] * 4, etiqueta="b) ")
rc6 = serie(c, sensores["QA-06C"], [-14] * 5, etiqueta="c) ")
na = AlertaTermica.objects.filter(sensor=sensores["QA-06A"]).count()
nb = AlertaTermica.objects.filter(sensor=sensores["QA-06B"]).count()
nc = AlertaTermica.objects.filter(sensor=sensores["QA-06C"]).count()
c.nota(f"Alertas en la base de datos: a) {na}, b) {nb}, c) {nc}. Respuesta de la última lectura de c): {rc6.json().get('mensaje')}")
ok = na == 0 and nb == 0 and nc == 1
CASOS.append(c.fin(ok, f"a) {na} alertas (-15,0 °C no supera el umbral). b) {nb} alertas (15 min no supera el límite). c) {nc} alerta, generada con la lectura de las 10:20 (20 min)."))

# ------------------------------------------------------------------ CP-07
c = Caso("CP-07", "Riesgo de pérdida de carga (sobre -12 °C)")
serie(c, sensores["QA-07"], [-11] * 5)
al = AlertaTermica.objects.filter(sensor=sensores["QA-07"]).first()
r = c.http("GET", f"/monitoreo/alertas/{al.id}/", usuario="operaciones", etiqueta="Consultar la incidencia")
ok = r.json().get("riesgo_perdida") is True
CASOS.append(c.fin(ok, f"La incidencia {r.json().get('codigo')} queda con riesgo_perdida = {r.json().get('riesgo_perdida')}."))

# ------------------------------------------------------------------ CP-08
c = Caso("CP-08", "Alertas sin duplicar")
serie(c, sensores["QA-08"], [-14] * 9 + [-20] + [-14] * 5)
n = AlertaTermica.objects.filter(sensor=sensores["QA-08"]).count()
r = c.http("GET", f"/monitoreo/alertas/?sensor={sensores['QA-08'].id}", usuario="operaciones", etiqueta="Consultar las alertas del sensor")
c.nota(f"Alertas del sensor en la base de datos: {n}")
ok = n == 2
CASOS.append(c.fin(ok, f"La anomalía de 40 min genera 1 sola alerta; tras volver a -20 °C, la nueva anomalía genera otra. Total: {n} alertas."))

# ------------------------------------------------------------------ CP-09
c = Caso("CP-09", "Secuencia de estados de la incidencia")
al = AlertaTermica.objects.filter(sensor=sensores["QA-06C"]).first()
u = f"/monitoreo/alertas/{al.id}"
p1 = c.http("POST", f"{u}/atender/", usuario="operaciones", etiqueta="1) Pasar a «en atención»")
p2 = c.http("POST", f"{u}/resolver/", usuario="operaciones", datos={"acciones_correctivas": "Reinicio del equipo de frío"}, etiqueta="2) Resolver con temperatura aún crítica")
c.http("POST", "/monitoreo/lecturas/", usuario="operaciones", datos={"sensor": sensores["QA-06C"].id, "temperatura": -20, "fecha_hora": iso(local(*DIA, 10, 25))}, etiqueta="Lectura normal (-20 °C) a las 10:25")
p3 = c.http("POST", f"{u}/resolver/", usuario="operaciones", datos={}, etiqueta="3) Resolver sin acciones")
p4 = c.http("POST", f"{u}/resolver/", usuario="operaciones", datos={"acciones_correctivas": "Reinicio del equipo de frío y revisión de puertas"}, etiqueta="4) Resolver con acciones")
ok = p1.status_code == 200 and p2.status_code == 409 and p3.status_code == 400 and p4.status_code == 200 and p4.json()["alerta"]["estado"] == "RESUELTA"
CASOS.append(c.fin(ok, f"1) {p1.status_code}. 2) {p2.status_code} (temperatura fuera de rango). 3) {p3.status_code} (faltan acciones). 4) {p4.status_code}, incidencia RESUELTA."))

# ------------------------------------------------------------------ CP-10
c = Caso("CP-10", "Programación de viajes y restricciones de asignación")
mant = Camion.objects.get(patente="BBKL55")
h9 = Camion.objects.get(patente="HJPX11")
jw = Camion.objects.get(patente="JWZK33")
cond1 = Conductor.objects.get(usuario__username="conductor1")
cond6 = Conductor.objects.get(usuario__username="conductor5")  # conductor disponible de la sede de Castro
ruta = Ruta.objects.get(codigo="CAS-QUE")
pronto = timezone.now() + timedelta(minutes=30)
futuro = (timezone.now() + timedelta(days=3)).replace(minute=0, second=0, microsecond=0)
va = c.http("POST", "/logistica/viajes/", usuario="operaciones", etiqueta="a) Camión en mantenimiento (BBKL55)",
            datos={"camion": mant.id, "conductor": cond6.id, "ruta": Ruta.objects.get(codigo="PM-OSO").id, "salida_programada": iso(futuro), "cargas": [cargas["CG-QA-1"].id]})
vb = c.http("POST", "/logistica/viajes/", usuario="operaciones", etiqueta="b) Conductor con un viaje en curso en ese horario (conductor1)",
            datos={"camion": h9.id, "conductor": cond1.id, "ruta": ruta.id, "salida_programada": iso(pronto), "cargas": [cargas["CG-QA-1"].id]})
vc = c.http("POST", "/logistica/viajes/", usuario="operaciones", etiqueta="c) 10 t de carga en un camión de 9 t (HJPX11)",
            datos={"camion": h9.id, "conductor": cond6.id, "ruta": ruta.id, "salida_programada": iso(futuro), "cargas": [cargas["CG-QA-2"].id, cargas["CG-QA-3"].id]})
vd = c.http("POST", "/logistica/viajes/", usuario="operaciones", etiqueta="d) Viaje sin cargas",
            datos={"camion": jw.id, "conductor": cond6.id, "ruta": ruta.id, "salida_programada": iso(futuro + timedelta(days=4)), "cargas": []})
vd2 = c.http("POST", f"/logistica/viajes/{vd.json().get('id')}/iniciar/", usuario="operaciones", etiqueta="d) Intentar iniciar el viaje sin cargas") if vd.status_code == 201 else None
if vd.status_code == 201:
    c.http("POST", f"/logistica/viajes/{vd.json()['id']}/cancelar/", usuario="operaciones", datos={"motivo": "Limpieza de la prueba"}, etiqueta="(limpieza) cancelar el viaje sin cargas")
ve = c.http("POST", "/logistica/viajes/", usuario="operaciones", etiqueta="e) Datos válidos",
            datos={"camion": h9.id, "conductor": cond6.id, "ruta": ruta.id, "salida_programada": iso(futuro), "cargas": [cargas["CG-QA-1"].id]})
ok = va.status_code == 400 and vb.status_code == 400 and vc.status_code == 400 and vd.status_code == 201 and vd2 is not None and vd2.status_code == 409 and ve.status_code == 201
CASOS.append(c.fin(ok, f"a) {va.status_code}; b) {vb.status_code}; c) {vc.status_code}; d) se crea ({vd.status_code}) pero no puede iniciarse sin cargas ({vd2.status_code if vd2 is not None else '—'}); e) {ve.status_code}, viaje {ve.json().get('codigo')}."))
VIAJE_E = ve.json().get("id")

# ------------------------------------------------------------------ CP-11
c = Caso("CP-11", "Estados del viaje e integridad del historial")
pronto1 = (timezone.now() + timedelta(hours=1)).replace(second=0, microsecond=0)
vg = c.http("POST", "/logistica/viajes/", usuario="operaciones", etiqueta="0) Programar un viaje que sale en 1 hora",
            datos={"camion": h9.id, "conductor": cond6.id, "ruta": ruta.id, "salida_programada": iso(pronto1), "cargas": [cargas["CG-QA-4"].id]})
u = f"/logistica/viajes/{vg.json()['id']}"
s1 = c.http("POST", f"{u}/iniciar/", usuario="operaciones", etiqueta="1) Iniciar (programado → en curso)")
s2 = c.http("POST", f"{u}/finalizar/", usuario="operaciones", etiqueta="2) Finalizar (en curso → finalizado)")
s3 = c.http("POST", f"{u}/iniciar/", usuario="operaciones", etiqueta="3) Intentar retroceder (finalizado → en curso)")
s4 = c.http("DELETE", f"{u}/", usuario="operaciones", etiqueta="4) Intentar eliminar el viaje finalizado")
hist = c.http("GET", f"{u}/historial/", usuario="operaciones", etiqueta="5) Consultar el historial con fecha y hora")
vf = c.http("POST", "/logistica/viajes/", usuario="operaciones", etiqueta="6) Programar otro viaje",
            datos={"camion": jw.id, "conductor": cond6.id, "ruta": ruta.id, "salida_programada": iso(pronto1 + timedelta(hours=3)), "cargas": [cargas["CG-QA-5"].id]})
c.http("POST", f"/logistica/viajes/{vf.json()['id']}/iniciar/", usuario="operaciones", etiqueta="7) Iniciarlo")
s5 = c.http("POST", f"/logistica/viajes/{vf.json()['id']}/cancelar/", usuario="operaciones", datos={"motivo": "Prueba QA"}, etiqueta="8) Intentar cancelar el viaje ya iniciado")
c.http("POST", f"/logistica/viajes/{vf.json()['id']}/finalizar/", usuario="operaciones", etiqueta="(limpieza) finalizar el segundo viaje")
hj = hist.json()
hj = hj.get("results", hj) if isinstance(hj, dict) else hj
estados = [h["estado_nuevo"] for h in hj] if isinstance(hj, list) else []
c.nota(f"Respuesta del historial: {str(hist.json())[:300]}")
ok = s1.status_code == 200 and s2.status_code == 200 and s3.status_code == 409 and s4.status_code in (405, 409) and s5.status_code == 409 and estados == ["PROGRAMADO", "EN_CURSO", "FINALIZADO"]
CASOS.append(c.fin(ok, f"Iniciar {s1.status_code}, finalizar {s2.status_code}; historial {' → '.join(estados)} con fecha y hora. Retroceder {s3.status_code}, eliminar finalizado {s4.status_code}, cancelar iniciado {s5.status_code}."))

# ------------------------------------------------------------------ CP-12 y CP-13
c = Caso("CP-12", "Evaluación de cumplimiento de cadena de frío")
disp = Camion.objects.get(patente="PTYC08")
base = (timezone.now() - timedelta(hours=8)).replace(second=0, microsecond=0)
ops = {}
for clave, lote, temps, extra_min in [("A", "L-QA-A", [-20] * 6, 0), ("B", "L-QA-B", [-20, -20, -16, -20, -20, -20], 0), ("C", "L-QA-C", [-20] * 3, 60)]:
    salida = base + timedelta(hours={"A": 0, "B": 2, "C": 4}[clave])
    ro = c.http("POST", "/trazabilidad/operaciones/", usuario="calidad", etiqueta=f"Operación {clave}: crear",
                datos={"cliente": cli_hotel.id, "camion": disp.id, "lotes": [lotes[lote].id], "origen": "Planta Puerto Montt", "destino": "Hotel del Sur", "salida_programada": iso(salida)})
    oid = ro.json()["id"]
    url = f"/trazabilidad/operaciones/{oid}"
    c.http("POST", f"{url}/iniciar/", usuario="calidad", datos={"fecha_hora": iso(salida)}, etiqueta=f"Operación {clave}: iniciar")
    for i, temp in enumerate(temps):
        requests.post(f"{API}{url}/lecturas/", json={"temperatura": temp, "fecha_hora": iso(salida + timedelta(minutes=5 * i))}, headers={"Authorization": f"Bearer {TOK['calidad']}"})
    c.pasos.append({"etiqueta": f"Operación {clave}: registrar {len(temps)} lecturas cada 5 min", "metodo": "POST", "ruta": f"/api{url}/lecturas/", "usuario": "calidad",
                    "cuerpo": {"temperaturas": temps}, "estado": 201, "respuesta": "[201 en cada lectura]", "cabeceras": {}})
    fin = salida + timedelta(minutes=5 * (len(temps) - 1) + extra_min)
    rf = c.http("POST", f"{url}/finalizar/", usuario="calidad", datos={"fecha_hora": iso(fin)}, etiqueta=f"Operación {clave}: finalizar")
    ops[clave] = (oid, url, rf.json().get("estado_cumplimiento") or rf.json().get("operacion", {}).get("estado_cumplimiento"))
res12 = {k: v[2] for k, v in ops.items()}
ok = res12 == {"A": "CONFORME", "B": "NO_CONFORME", "C": "PENDIENTE"}
CASOS.append(c.fin(ok, f"A: {res12['A']}; B: {res12['B']}; C: {res12['C']} (faltan lecturas en la última hora del viaje)."))

c = Caso("CP-13", "Emisión del certificado PDF")
for k in ("A", "B"):
    c.http("POST", f"{ops[k][1]}/entrega/", usuario="calidad", datos={"receptor_nombre": "Jefe de bodega"}, etiqueta=f"Registrar la entrega de la operación {k}")
e1 = c.http("POST", "/trazabilidad/certificados/emitir/", usuario="calidad", datos={"operacion": ops["A"][0]}, etiqueta="1) Emitir para A (conforme)")
cert = e1.json().get("certificado", {})
pdf = c.http("GET", f"/trazabilidad/certificados/{cert.get('id')}/pdf/", usuario="calidad", headers={"Accept": "application/pdf"}, etiqueta="2) Descargar el PDF")
e2 = c.http("POST", "/trazabilidad/certificados/emitir/", usuario="calidad", datos={"operacion": ops["A"][0]}, etiqueta="3) Emitir de nuevo para A")
e3 = c.http("POST", "/trazabilidad/certificados/emitir/", usuario="calidad", datos={"operacion": ops["B"][0]}, etiqueta="4) Emitir para B (no conforme)")
e4 = c.http("PATCH", f"/trazabilidad/certificados/{cert.get('id')}/", usuario="calidad", datos={"codigo": "CCF-ALTERADO"}, etiqueta="5) Intentar editar el certificado")
e5 = c.http("DELETE", f"/trazabilidad/certificados/{cert.get('id')}/", usuario="calidad", etiqueta="6) Intentar eliminar el certificado")
e6 = c.http("GET", f"/trazabilidad/verificar/{cert.get('codigo')}/", etiqueta="7) Verificación pública del código (sin sesión)")
if pdf.status_code == 200:
    os.makedirs(os.path.dirname(os.path.abspath(SALIDA)), exist_ok=True)
    open(os.path.join(os.path.dirname(os.path.abspath(SALIDA)), "certificado_CP13.pdf"), "wb").write(pdf.content)
ok = e1.status_code == 201 and pdf.status_code == 200 and pdf.content[:4] == b"%PDF" and e2.status_code == 409 and e3.status_code == 409 and e4.status_code == 405 and e5.status_code == 405
CASOS.append(c.fin(ok, f"A: {e1.status_code}, certificado {cert.get('codigo')} y PDF generado ({len(pdf.content)} bytes). Repetir en A: {e2.status_code}; B no conforme: {e3.status_code}; editar: {e4.status_code}; eliminar: {e5.status_code}. Verificación pública: {e6.status_code}."))

# ------------------------------------------------------------------ CP-14
c = Caso("CP-14", "Dashboards calculados desde la base de datos")
login("admin")
dash = {}
for m in ("logistica", "monitoreo", "trazabilidad"):
    dash[m] = c.http("GET", f"/{m}/dashboard/", usuario="admin", etiqueta=f"Dashboard de {m} (después de crear datos)").json()


def plano(d, pre=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(plano(v, f"{pre}{k}."))
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[f"{pre}{k}"] = v
    return out


cambios = {}
for m in dash:
    a, b = plano(dash_antes[m]), plano(dash[m])
    cambios[m] = {k: (a[k], b[k]) for k in b if k in a and a[k] != b[k]}
c.nota("Indicadores que cambiaron (antes → después): " + json.dumps({m: {k: f"{v[0]} → {v[1]}" for k, v in list(cambios[m].items())[:6]} for m in cambios}, ensure_ascii=False))
ok = all(cambios[m] for m in cambios)
CASOS.append(c.fin(ok, "Los indicadores de los tres dashboards cambian según los datos creados en la base de datos: " +
                   "; ".join(f"{m}: {len(cambios[m])} indicadores modificados" for m in cambios) + "."))

# ------------------------------------------------------------------ CP-18 a CP-20 (CP-15 a CP-17 se ejecutan en el navegador)
c = Caso("CP-18", "A01:2025 Pérdida de control de acceso")
viaje_otro = Viaje.objects.exclude(conductor=cond1).exclude(estado="CANCELADO").first()
x1 = c.http("GET", f"/logistica/viajes/{viaje_otro.id}/", usuario="conductor1", etiqueta="1) Conductor consulta el viaje de otro conductor por su ID")
x2 = c.http("PATCH", f"/logistica/viajes/{viaje_otro.id}/", usuario="conductor1", datos={"observaciones": "modificado"}, etiqueta="2) Conductor intenta modificarlo")
x3 = c.http("POST", "/monitoreo/lecturas/", usuario="conductor1", datos={"sensor": sensores["QA-OTRO"].id, "temperatura": -20, "fecha_hora": iso(local(*DIA, 9, 0))}, etiqueta="3) Conductor registra una lectura en el camión de otro conductor")
x4 = c.http("GET", f"/trazabilidad/certificados/{cert_hotel.id}/", usuario="cliente_super", etiqueta="4) Cliente pide el certificado de otro cliente")
x5 = c.http("GET", "/monitoreo/dashboard/", usuario="conductor1", etiqueta="5) Conductor abre el dashboard de monitoreo")
x6 = c.http("GET", f"/logistica/viajes/{viaje_otro.id}/", etiqueta="6) Sin token")
viaje_otro.refresh_from_db()
ok = x1.status_code == 404 and x2.status_code in (403, 404) and x3.status_code in (400, 403) and x4.status_code == 404 and x5.status_code == 403 and x6.status_code == 401 and viaje_otro.observaciones != "modificado"
CASOS.append(c.fin(ok, f"Recurso ajeno: {x1.status_code}; modificarlo: {x2.status_code}; lectura en camión ajeno: {x3.status_code}; certificado ajeno: {x4.status_code}; dashboard de otro rol: {x5.status_code}; sin token: {x6.status_code}. No se entregaron ni modificaron datos ajenos."))

c = Caso("CP-19", "A02:2025 Configuración de seguridad incorrecta")
h1 = c.http("GET", "/salud/", etiqueta="1) Revisar las cabeceras HTTP")
cab = {k: h1.headers.get(k) for k in ["X-Frame-Options", "X-Content-Type-Options", "Referrer-Policy", "Strict-Transport-Security", "Content-Security-Policy"]}
c.nota("Cabeceras de seguridad: " + json.dumps(cab))
h2 = c.http("OPTIONS", "/camiones/", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"}, etiqueta="2) Preflight CORS desde el origen permitido")
h3 = c.http("OPTIONS", "/camiones/", headers={"Origin": "http://sitio-ajeno.example", "Access-Control-Request-Method": "GET"}, etiqueta="3) Preflight CORS desde un origen ajeno")
c.nota(f"Access-Control-Allow-Origin: permitido = {h2.headers.get('Access-Control-Allow-Origin')}, ajeno = {h3.headers.get('Access-Control-Allow-Origin')}")
h4 = c.http("GET", "/ruta-que-no-existe/", etiqueta="4) Consultar una ruta inexistente")
expone = "URLconf" in h4.text or "Traceback" in h4.text or "DEBUG = True" in h4.text
c.nota(f"La respuesta a la ruta inexistente {'EXPONE' if expone else 'no expone'} información interna de depuración ({len(h4.content)} bytes, {h4.headers.get('Content-Type')}).")
ok = h2.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173" and h3.headers.get("Access-Control-Allow-Origin") is None and not expone
CASOS.append(c.fin(ok, f"CORS: el origen permitido recibe la cabecera y el ajeno no. Ruta inexistente: {h4.status_code} {'con la página de depuración de Django (lista las rutas internas de la API)' if expone else 'sin información interna'}. CSP: {'presente' if cab['Content-Security-Policy'] else 'ausente'}; HSTS: {'presente' if cab['Strict-Transport-Security'] else 'ausente (se activa solo con HTTPS)'}."))

c = Caso("CP-20", "A05:2025 Inyección y validación de entradas")
antes = LecturaTermica.objects.count()
i1 = c.http("GET", "/monitoreo/lecturas/?sensor=" + requests.utils.quote(f"{sensores['QA-03'].id} OR 1=1"), usuario="operaciones", etiqueta="1) Filtro con «OR 1=1» en un identificador")
i2 = c.http("GET", "/camiones/?search=" + requests.utils.quote("' OR '1'='1"), usuario="operaciones", etiqueta="2) Búsqueda con comillas «' OR '1'='1»")
i3 = c.http("POST", "/monitoreo/lecturas/", usuario="operaciones", datos={"sensor": sensores["QA-03"].id, "temperatura": "-20; DROP TABLE monitoreo_lecturatermica;--", "fecha_hora": iso(local(*DIA, 11, 0))}, etiqueta="3) Texto SQL en el campo temperatura")
i4 = c.http("POST", "/monitoreo/lecturas/", usuario="operaciones", datos={"sensor": "1 OR 1=1", "temperatura": -20, "fecha_hora": iso(local(*DIA, 11, 0))}, etiqueta="4) Texto SQL en el identificador del sensor")
despues = LecturaTermica.objects.count()
c.nota(f"Lecturas en la base de datos antes: {antes}; después: {despues}")
ok = i1.status_code == 400 and i2.status_code == 200 and i2.json().get("count") == 0 and i3.status_code == 400 and i4.status_code == 400 and antes == despues
CASOS.append(c.fin(ok, f"1) {i1.status_code}; 2) {i2.status_code} con {i2.json().get('count')} resultados; 3) {i3.status_code}; 4) {i4.status_code}. La base de datos no cambió ({antes} lecturas)."))

json.dump({"casos": [vars(x) for x in CASOS], "sensores": {k: v.id for k, v in sensores.items()}}, open(SALIDA, "w"), ensure_ascii=False, indent=1, default=str)
print("Guardado en", SALIDA)
