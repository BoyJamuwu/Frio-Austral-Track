"""Carga datos ficticios y usuarios de prueba para revisar los tres escenarios.

    python manage.py seed_demo                 # contraseña de los usuarios demo: DEMO_PASSWORD o FrioAustral2026!
    python manage.py seed_demo --reset         # borra TODOS los datos y vuelve a cargar
    python manage.py seed_demo --password "OtraClave#2026"
"""
import os
import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Camion, Cliente, Conductor, Rol, Sede, Usuario

USUARIOS = [
    # username, nombre, apellido, rol
    ("admin", "Ana", "Administradora", Rol.ADMIN),
    ("operaciones", "Óscar", "Operaciones", Rol.OPERACIONES),
    ("calidad", "Carla", "Calidad", Rol.CALIDAD),
    ("conductor1", "Juan", "Pérez", Rol.CONDUCTOR),
    ("conductor2", "Pedro", "Soto", Rol.CONDUCTOR),
    ("conductor3", "María", "Muñoz", Rol.CONDUCTOR),
    ("conductor4", "Luis", "Vargas", Rol.CONDUCTOR),
    ("conductor5", "Rosa", "Barría", Rol.CONDUCTOR),
    ("conductor6", "Diego", "Oyarzo", Rol.CONDUCTOR),
    ("cliente_hotel", "Hotel", "del Sur", Rol.CLIENTE),
    ("cliente_super", "Supermercados", "Patagonia", Rol.CLIENTE),
]


def dv(cuerpo: int) -> str:
    suma, factor = 0, 2
    for d in reversed(str(cuerpo)):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - suma % 11
    return {11: "0", 10: "K"}.get(resto, str(resto))


def rut(cuerpo: int) -> str:
    return f"{cuerpo}-{dv(cuerpo)}"


class Command(BaseCommand):
    help = "Crea usuarios de prueba (uno por rol) y datos ficticios de los Anexos A, B y C."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Elimina todos los datos antes de cargar.")
        parser.add_argument("--password", default=None, help="Contraseña para todos los usuarios de prueba.")

    def handle(self, *args, **opciones):
        if opciones["reset"]:
            call_command("flush", interactive=False, verbosity=0)
        elif Usuario.objects.filter(username="admin").exists():
            raise CommandError("Los datos de prueba ya existen. Use --reset para recargarlos (borra todo).")
        password = opciones["password"] or os.environ.get("DEMO_PASSWORD") or "FrioAustral2026!"
        random.seed(2026)
        with transaction.atomic():
            u = self._usuarios(password)
            base = self._maestros(u)
        self._logistica(u, base)
        self._monitoreo(u, base)
        self._trazabilidad(u, base)
        self.stdout.write(self.style.SUCCESS("\nDatos de prueba cargados. Usuarios (contraseña: la indicada):"))
        for username, *_ , rol in USUARIOS:
            self.stdout.write(f"  {username:<15} {Rol(rol).label}")

    # ------------------------------------------------------------------
    def _usuarios(self, password):
        usuarios = {}
        for username, nombre, apellido, rol in USUARIOS:
            usuario = Usuario(username=username, first_name=nombre, last_name=apellido, rol=rol,
                              email=f"{username}@frioaustral.demo", is_staff=(rol == Rol.ADMIN), is_superuser=(rol == Rol.ADMIN))
            usuario.set_password(password)
            usuario.save()
            usuarios[username] = usuario
        return usuarios

    def _maestros(self, u):
        pm = Sede.objects.create(codigo="PMO", nombre="Puerto Montt", direccion="Ruta 5 Sur km 1.020")
        ca = Sede.objects.create(codigo="CAS", nombre="Castro", direccion="Av. Pedro Montt 1500")
        pa = Sede.objects.create(codigo="PUQ", nombre="Punta Arenas", direccion="Zona Franca, Galpón 12")
        sedes = [pm, ca, pa]

        conductores = []
        for i, (username, nombre, apellido, _) in enumerate([x for x in USUARIOS if x[3] == Rol.CONDUCTOR]):
            conductores.append(Conductor.objects.create(
                usuario=u[username], rut=rut(12_345_670 + i * 1_111_111), nombre=f"{nombre} {apellido}",
                telefono=f"+5699{random.randint(1000000, 9999999)}", licencia_numero=f"LIC-{40100 + i}",
                licencia_clase="A5", licencia_vencimiento=date.today() + timedelta(days=400 + 60 * i), sede=sedes[i % 3],
            ))
        conductores[5].disponibilidad = Conductor.Disponibilidad.VACACIONES
        conductores[5].save()

        datos_camion = [
            ("KTRF21", pm, 12000), ("KTRF22", pm, 12000), ("LCDV45", pm, 18000), ("LCDV46", pm, 18000),
            ("HJPX10", ca, 9000), ("HJPX11", ca, 9000), ("JWZK33", ca, 12000), ("RBGS70", pa, 15000),
            ("RBGS71", pa, 15000), ("PTYC08", pa, 12000), ("BBKL55", pm, 8000), ("FXWD90", ca, 8000),
        ]
        camiones = []
        for i, (patente, sede, cap) in enumerate(datos_camion):
            camiones.append(Camion.objects.create(
                patente=patente, marca=random.choice(["Volvo", "Scania", "Mercedes-Benz"]), modelo="FH Frigorífico",
                anio=2018 + i % 6, capacidad_kg=cap, sede=sede,
            ))
        camiones[10].estado = Camion.Estado.MANTENIMIENTO
        camiones[11].estado = Camion.Estado.FUERA_SERVICIO
        camiones[10].save(); camiones[11].save()
        # Anexo B: conductor responsable de cada camión monitoreado
        for camion, conductor in zip(camiones[:5], conductores[:5]):
            camion.conductor_asignado = conductor
            camion.save()

        cli_u = {"cliente_hotel": u["cliente_hotel"], "cliente_super": u["cliente_super"]}
        clientes = [
            Cliente.objects.create(usuario=cli_u["cliente_hotel"], rut=rut(76_543_210), razon_social="Hotel del Sur S.A.",
                                   giro="Hotelería", email="compras@hoteldelsur.demo", telefono="+56652223344",
                                   direccion="Av. Costanera 1200", ciudad="Puerto Montt"),
            Cliente.objects.create(usuario=cli_u["cliente_super"], rut=rut(77_888_999), razon_social="Supermercados Patagonia SpA",
                                   giro="Supermercados", email="logistica@superpatagonia.demo", telefono="+56612223344",
                                   direccion="Av. Bulnes 0550", ciudad="Punta Arenas"),
            Cliente.objects.create(rut=rut(78_111_222), razon_social="Restaurante Mar Austral Ltda.", giro="Gastronomía",
                                   email="contacto@marautral.demo", direccion="Lillo 80", ciudad="Castro"),
            Cliente.objects.create(rut=rut(79_333_444), razon_social="Exportadora Fiordos SpA", giro="Exportación",
                                   email="ventas@fiordos.demo", direccion="Camino Chinquihue km 6", ciudad="Puerto Montt"),
        ]
        return {"sedes": sedes, "conductores": conductores, "camiones": camiones, "clientes": clientes}

    # ------------------------------------------------------------------
    def _logistica(self, u, b):
        from logistica.models import CambioEstadoViaje, Carga, Ruta, Viaje

        pm, ca, pa = b["sedes"]
        rutas = [
            Ruta.objects.create(codigo="PM-OSO", sede=pm, origen="Puerto Montt", destino="Osorno", distancia_km=108, duracion_estimada_min=120),
            Ruta.objects.create(codigo="PM-CAS", sede=pm, origen="Puerto Montt", destino="Castro", distancia_km=190, duracion_estimada_min=240, descripcion="Incluye cruce en transbordador por el Canal de Chacao"),
            Ruta.objects.create(codigo="CAS-QUE", sede=ca, origen="Castro", destino="Quellón", distancia_km=98, duracion_estimada_min=110),
            Ruta.objects.create(codigo="PA-PNA", sede=pa, origen="Punta Arenas", destino="Puerto Natales", distancia_km=247, duracion_estimada_min=210),
            Ruta.objects.create(codigo="PM-STGO", sede=pm, origen="Puerto Montt", destino="Santiago", distancia_km=1030, duracion_estimada_min=900),
            Ruta.objects.create(codigo="PA-POR", sede=pa, origen="Punta Arenas", destino="Porvenir", distancia_km=60, duracion_estimada_min=150, descripcion="Cruce del Estrecho de Magallanes"),
        ]
        C, Cam = b["clientes"], b["camiones"]
        cond = b["conductores"]

        def carga(cliente, tipo, desc, cant, peso):
            from core.utilidades import generar_codigo
            return Carga.objects.create(codigo=generar_codigo(Carga, "CG"), cliente=cliente, tipo_producto=tipo,
                                        descripcion=desc, cantidad=cant, peso_kg=peso,
                                        condiciones_conservacion="Congelado -22 °C a -18 °C")

        ahora = timezone.now()

        def viaje(camion, conductor, ruta, salida, cargas, estado, motivo=""):
            from core.utilidades import generar_codigo
            v = Viaje.objects.create(codigo=generar_codigo(Viaje, "VJ"), camion=camion, conductor=conductor, ruta=ruta,
                                     salida_programada=salida, llegada_estimada=salida + timedelta(minutes=ruta.duracion_estimada_min),
                                     creado_por=u["operaciones"])
            for c in cargas:
                c.viaje = v
                c.save()
            registros = [("", "PROGRAMADO", salida - timedelta(days=1), "Viaje programado")]
            if estado in ("EN_CURSO", "FINALIZADO"):
                v.inicio_real = salida + timedelta(minutes=10)
                registros.append(("PROGRAMADO", "EN_CURSO", v.inicio_real, "Salida desde la sede"))
            if estado == "FINALIZADO":
                v.fin_real = v.llegada_estimada + timedelta(minutes=random.randint(-15, 30))
                registros.append(("EN_CURSO", "FINALIZADO", v.fin_real, "Entrega completada"))
            if estado == "CANCELADO":
                v.cancelado_en = salida - timedelta(hours=3)
                v.motivo_cancelacion = motivo
                registros.append(("PROGRAMADO", "CANCELADO", v.cancelado_en, motivo))
                Carga.objects.filter(viaje=v).update(viaje=None)
            v.estado = estado
            v.save()
            for ant, nuevo, fecha, obs in registros:
                CambioEstadoViaje.objects.create(viaje=v, estado_anterior=ant, estado_nuevo=nuevo, fecha_hora=fecha,
                                                 usuario=u["operaciones"], observacion=obs)
            return v

        hoy = ahora.replace(minute=0, second=0, microsecond=0)
        # Historial de viajes finalizados de los últimos 10 días
        for d in range(10, 0, -1):
            for k in range(2):
                idx = (d + k) % 9
                ruta = rutas[[0, 1, 2, 3, 0, 1, 3, 5, 2][idx]]
                candidatos = [c for c in Cam[:10] if c.sede_id == ruta.sede_id]
                camion = candidatos[(d + k) % len(candidatos)]
                conductor = cond[(d + k) % 5]
                salida = hoy - timedelta(days=d, hours=-8 - 5 * k)
                cg = [carga(random.choice(C), random.choice(["SALMON", "CENTOLLA"]), random.choice(["Filete de salmón congelado", "Centolla entera cocida", "Salmón entero HG"]),
                            random.randint(20, 120), Decimal(random.randint(800, 4000)))]
                viaje(camion, conductor, ruta, salida, cg, "FINALIZADO")
        # En curso
        viaje(Cam[0], cond[0], rutas[1], ahora - timedelta(hours=1), [carga(C[0], "SALMON", "Filete de salmón premium", 80, Decimal("2400"))], "EN_CURSO")
        Cam[0].estado = Camion.Estado.EN_RUTA; Cam[0].save()
        # María Muñoz (conductor3) va en su camión LCDV45, que tiene la falla de frío en curso.
        viaje(Cam[2], cond[2], rutas[0], ahora - timedelta(minutes=70), [carga(C[1], "CENTOLLA", "Centolla entera congelada", 50, Decimal("1500"))], "EN_CURSO")
        Cam[2].estado = Camion.Estado.EN_RUTA; Cam[2].save()
        # Programados
        viaje(Cam[2], cond[3], rutas[4], hoy + timedelta(days=1, hours=8), [carga(C[3], "SALMON", "Salmón entero HG exportación", 300, Decimal("9500")),
                                                                         carga(C[3], "SALMON", "Porciones de salmón", 120, Decimal("3000"))], "PROGRAMADO")
        viaje(Cam[4], cond[1], rutas[2], hoy + timedelta(days=1, hours=10), [carga(C[2], "CENTOLLA", "Carne de centolla", 40, Decimal("600"))], "PROGRAMADO")
        viaje(Cam[0], cond[0], rutas[0], hoy + timedelta(days=1, hours=14), [carga(C[3], "SALMON", "Filete de salmón congelado", 90, Decimal("2700"))], "PROGRAMADO")
        viaje(Cam[8], cond[4], rutas[5], hoy + timedelta(days=2, hours=9), [carga(C[1], "MARISCOS", "Choritos congelados", 60, Decimal("1800"))], "PROGRAMADO")
        # Cancelado
        viaje(Cam[3], cond[3], rutas[0], hoy + timedelta(days=3), [carga(C[0], "SALMON", "Salmón ahumado", 30, Decimal("450"))], "CANCELADO", "Cliente reprogramó la recepción")
        # Cargas sin asignar (para programar desde la interfaz)
        carga(C[0], "CENTOLLA", "Centolla entera — pedido semanal", 25, Decimal("750"))
        carga(C[1], "SALMON", "Filete de salmón sin piel", 100, Decimal("3000"))
        carga(C[2], "SALMON", "Salmón porciones 200 g", 60, Decimal("900"))
        self.stdout.write("  Anexo A: rutas, cargas y viajes creados")

    # ------------------------------------------------------------------
    def _monitoreo(self, u, b):
        from core.termico import humedad_simulada
        from monitoreo import servicios
        from monitoreo.models import AlertaTermica, Sensor

        Cam = b["camiones"]
        sensores = []
        for i, camion in enumerate(Cam[:8]):
            sensores.append(Sensor.objects.create(codigo=f"SEN-{camion.sede.codigo}-{i + 1:03d}", modelo="ThermoTrack BLE T-20",
                                                  camion=camion, fecha_instalacion=date.today() - timedelta(days=200)))
        Sensor.objects.create(codigo="SEN-RESERVA-001", modelo="ThermoTrack BLE T-20")
        Sensor.objects.create(codigo="SEN-RESERVA-002", modelo="ThermoTrack BLE T-20", estado=Sensor.Estado.MANTENCION)

        ahora = timezone.now().replace(second=0, microsecond=0)
        n = 72  # 6 horas de lecturas cada 5 minutos
        inicio = ahora - timedelta(minutes=5 * (n - 1))

        def perfil(i, tipo):
            if tipo == "resuelta" and 20 <= i < 28:
                return random.uniform(-14.5, -13.0)       # anomalía crítica pasada (40 min)
            if tipo == "riesgo" and i >= n - 8:
                return random.uniform(-11.5, -10.0)       # falla en curso con riesgo de pérdida
            if tipo == "desviacion" and i >= n - 4:
                return random.uniform(-17.5, -16.0)       # desviación leve
            if tipo == "corta" and 40 <= i < 43:
                return random.uniform(-14.0, -13.0)       # 10 min sobre -15 °C: no genera alerta
            return random.uniform(-21.5, -18.5)

        tipos = ["normal", "resuelta", "riesgo", "desviacion", "corta", "normal", "normal", "normal"]
        for k, (sensor, tipo) in enumerate(zip(sensores, tipos)):
            # Los 3 últimos sensores terminan 2 horas antes, para dejar espacio a la simulación desde la interfaz.
            desfase = timedelta(hours=2) if k >= 5 else timedelta(0)
            for i in range(n):
                temperatura = round(perfil(i, tipo), 2)
                servicios.registrar_lectura(sensor_id=sensor.pk, temperatura=temperatura, humedad=humedad_simulada(temperatura),
                                            fecha_hora=inicio - desfase + timedelta(minutes=5 * i), usuario=u["operaciones"])
        pasada = AlertaTermica.objects.filter(sensor=sensores[1]).first()
        if pasada:
            servicios.cambiar_estado_incidencia(pasada.pk, AlertaTermica.Estado.EN_ATENCION, u["operaciones"])
            servicios.cambiar_estado_incidencia(pasada.pk, AlertaTermica.Estado.RESUELTA, u["operaciones"],
                                                acciones="Conductor detuvo el camión, reinició el equipo de frío y se verificó la puerta de la cámara.")
        self.stdout.write("  Anexo B: sensores, lecturas (6 h) y alertas generadas por el sistema")

    # ------------------------------------------------------------------
    def _trazabilidad(self, u, b):
        from core.utilidades import generar_codigo
        from trazabilidad import servicios
        from trazabilidad.models import Lote, OperacionTransporte, Producto

        P = [
            Producto.objects.create(codigo="SAL-FIL", nombre="Filete de salmón Atlántico premium", tipo="SALMON"),
            Producto.objects.create(codigo="SAL-HG", nombre="Salmón entero HG", tipo="SALMON"),
            Producto.objects.create(codigo="CEN-ENT", nombre="Centolla entera cocida", tipo="CENTOLLA"),
            Producto.objects.create(codigo="CEN-CAR", nombre="Carne de centolla", tipo="CENTOLLA"),
        ]
        C, Cam = b["clientes"], b["camiones"]
        hoy = date.today()

        def lote(i, producto, cliente, peso):
            return Lote.objects.create(codigo=f"L-{hoy:%y%m}-{i:04d}", producto=producto, cliente=cliente,
                                       cantidad=int(peso / 25), peso_kg=Decimal(peso), fecha_produccion=hoy - timedelta(days=10),
                                       fecha_vencimiento=hoy + timedelta(days=170), condiciones_conservacion=producto.condiciones_conservacion)

        lotes = [lote(i + 1, P[i % 4], C[i % 3], 500 + 150 * i) for i in range(14)]
        ahora = timezone.now().replace(second=0, microsecond=0)

        def operacion(lts, camion, destino, horas_atras, duracion_h, escenario, finalizar=True, entregar=True, certificar=False):
            cliente = lts[0].cliente
            op = OperacionTransporte.objects.create(
                codigo=generar_codigo(OperacionTransporte, "OT"), cliente=cliente, camion=camion,
                origen=f"Planta {camion.sede.nombre}", destino=destino,
                salida_programada=ahora - timedelta(hours=horas_atras), creado_por=u["calidad"],
            )
            op.lotes.set(lts)
            if horas_atras is None:
                return op
            salida = ahora - timedelta(hours=horas_atras)
            servicios.cambiar_estado(op.pk, OperacionTransporte.Estado.EN_TRANSITO, u["calidad"], fecha=salida)
            if finalizar:
                servicios.cambiar_estado(op.pk, OperacionTransporte.Estado.FINALIZADA, u["calidad"], fecha=salida + timedelta(hours=duracion_h))
            if escenario:
                servicios.simular_lecturas(op.pk, escenario, u["calidad"])
            if finalizar and entregar:
                servicios.registrar_entrega(op.pk, fecha_entrega=salida + timedelta(hours=duracion_h, minutes=20),
                                            receptor_nombre="Jefe de bodega", receptor_rut="", observaciones="Recibido conforme")
            if certificar:
                servicios.emitir_certificado(op.pk, u["calidad"])
            return op

        # Hotel del Sur (C[0]) y Supermercados Patagonia (C[1]) tienen usuario de prueba
        operacion([lotes[0], lotes[3]], Cam[1], "Hotel del Sur, Puerto Montt", 30, 3, "conforme", certificar=True)
        operacion([lotes[6]], Cam[2], "Hotel del Sur, Puerto Montt", 20, 2.5, "conforme")                       # lista para certificar
        operacion([lotes[1], lotes[4]], Cam[7], "Supermercados Patagonia, Punta Arenas", 26, 4, "critica")
        operacion([lotes[7]], Cam[8], "Supermercados Patagonia, Punta Arenas", 15, 3, "riesgo")
        operacion([lotes[9]], Cam[5], "Hotel del Sur, Puerto Montt", 10, 3, "incompleta")
        operacion([lotes[10]], Cam[6], "Supermercados Patagonia, Punta Arenas", 2, 0, "conforme", finalizar=False, entregar=False)
        operacion([lotes[2]], Cam[4], "Restaurante Mar Austral, Castro", 8, 2, "desviacion")
        op = OperacionTransporte.objects.create(
            codigo=generar_codigo(OperacionTransporte, "OT"), cliente=C[0], camion=Cam[3], origen="Planta Puerto Montt",
            destino="Hotel del Sur, Puerto Montt", salida_programada=ahora + timedelta(days=1), creado_por=u["calidad"])
        op.lotes.set([lotes[12]])
        self.stdout.write("  Anexo C: productos, lotes, operaciones (conforme, no conforme, pendiente) y 1 certificado")
