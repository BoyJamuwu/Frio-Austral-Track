from datetime import timedelta

import django_filters
from django.db.models import Avg, Count, Max, Min, Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from core.filtros import DiaDesdeFilter, DiaHastaFilter
from core.models import Camion, Rol, Sede
from core.permisos import PermisoPorRol, ViewSetConRoles
from core.termico import Condicion, clasificar

from . import servicios
from .detalle import detalle_camion
from .models import AlertaTermica, LecturaTermica, SeguimientoIncidencia, Sensor
from .serializers import (
    AlertaSerializer,
    LecturaSerializer,
    ResolverSerializer,
    SeguimientoSerializer,
    SensorSerializer,
    SimulacionSerializer,
)

GESTION = (Rol.ADMIN, Rol.OPERACIONES)
CON_CONDUCTOR = GESTION + (Rol.CONDUCTOR,)


def filtrar_por_conductor(qs, usuario, campo_camion="camion"):
    """RN-B09: el conductor sólo ve la información de su vehículo asignado."""
    if usuario.rol == Rol.CONDUCTOR:
        return qs.filter(**{f"{campo_camion}__conductor_asignado__usuario": usuario})
    return qs


class SensorViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = SensorSerializer
    roles_lectura = CON_CONDUCTOR
    roles_escritura = GESTION
    filterset_fields = ["camion", "estado"]
    search_fields = ["codigo", "modelo", "camion__patente"]
    ordering_fields = ["codigo", "estado"]

    def get_queryset(self):
        return filtrar_por_conductor(Sensor.objects.select_related("camion"), self.request.user)

    @action(detail=True, methods=["get"])
    def detalle(self, request, pk=None):
        """GET /api/monitoreo/sensores/<id>/detalle/: ficha del sensor con la serie de la ruta actual."""
        sensor = self.get_object()
        datos = self.get_serializer(sensor).data
        ultima = sensor.lecturas.order_by("-fecha_hora").first()
        datos["total_lecturas"] = sensor.lecturas.count()
        datos["primera_lectura"] = sensor.lecturas.order_by("fecha_hora").values_list("fecha_hora", flat=True).first()
        datos["ultima_lectura"] = {
            "temperatura": float(ultima.temperatura), "humedad": float(ultima.humedad) if ultima.humedad is not None else None,
            "fecha_hora": ultima.fecha_hora, "condicion": ultima.condicion,
        } if ultima else None
        datos["ficha_camion"] = detalle_camion(sensor.camion, sensor=sensor) if sensor.camion_id else None
        return Response(datos)


class FiltroLectura(django_filters.FilterSet):
    fecha_desde = django_filters.IsoDateTimeFilter(field_name="fecha_hora", lookup_expr="gte")
    fecha_hasta = django_filters.IsoDateTimeFilter(field_name="fecha_hora", lookup_expr="lte")
    dia_desde = DiaDesdeFilter(field_name="fecha_hora")
    dia_hasta = DiaHastaFilter(field_name="fecha_hora")
    sede = django_filters.NumberFilter(field_name="camion__sede")

    class Meta:
        model = LecturaTermica
        fields = ["camion", "sensor", "sede", "condicion"]


class LecturaViewSet(ViewSetConRoles, mixins.CreateModelMixin, mixins.ListModelMixin,
                     mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Lecturas térmicas: se crean y consultan; nunca se modifican ni eliminan (RN-B09)."""

    serializer_class = LecturaSerializer
    filterset_class = FiltroLectura
    ordering_fields = ["fecha_hora", "temperatura"]
    roles_lectura = CON_CONDUCTOR
    roles_escritura = CON_CONDUCTOR

    def get_queryset(self):
        qs = LecturaTermica.objects.select_related("sensor", "camion__sede")
        return filtrar_por_conductor(qs, self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lectura = serializer.save()
        res = serializer.resultado
        mensaje = "Lectura registrada."
        if res["alerta_generada"]:
            mensaje = "Lectura registrada. ¡Se generó una ALERTA CRÍTICA automática!"
        elif res["riesgo_perdida"]:
            mensaje = "Lectura registrada. La incidencia activa presenta riesgo de pérdida de carga."
        elif res["anomalia_cerrada"]:
            mensaje = "Lectura registrada. La temperatura volvió bajo el umbral crítico."
        return Response(
            {"mensaje": mensaje, "lectura": self.get_serializer(lectura).data, "procesamiento": res},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["post"])
    def simular(self, request):
        """POST /api/monitoreo/lecturas/simular/ {sensor, escenario, cantidad, inicio?}"""
        datos = SimulacionSerializer(data=request.data, context={"request": request})
        datos.is_valid(raise_exception=True)
        lecturas, alertas, riesgo = servicios.simular_lecturas(
            sensor=datos.validated_data["sensor"], escenario=datos.validated_data["escenario"],
            cantidad=datos.validated_data["cantidad"], usuario=request.user,
            inicio=datos.validated_data.get("inicio"),
        )
        mensaje = f"Se registraron {len(lecturas)} lecturas simuladas."
        if alertas:
            mensaje += f" Se generaron {len(alertas)} alerta(s) crítica(s)."
        return Response({
            "mensaje": mensaje,
            "cantidad": len(lecturas),
            "desde": lecturas[0].fecha_hora,
            "hasta": lecturas[-1].fecha_hora,
            "alertas_generadas": alertas,
            "riesgo_perdida": riesgo,
        }, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def escenarios(self, request):
        return Response([{"valor": k, "nombre": v} for k, v in servicios.ESCENARIOS.items()])


class FiltroAlerta(django_filters.FilterSet):
    abiertas = django_filters.BooleanFilter(method="filtrar_abiertas")
    fecha_desde = DiaDesdeFilter(field_name="fecha_alerta")
    fecha_hasta = DiaHastaFilter(field_name="fecha_alerta")
    sede = django_filters.NumberFilter(field_name="camion__sede")

    class Meta:
        model = AlertaTermica
        fields = ["camion", "sensor", "sede", "estado", "riesgo_perdida", "anomalia_activa"]

    def filtrar_abiertas(self, qs, nombre, valor):
        """abiertas=true: pendientes o en atención (las que muestra el panel como «activas»)."""
        if valor is None:
            return qs
        return qs.exclude(estado=AlertaTermica.Estado.RESUELTA) if valor else qs.filter(estado=AlertaTermica.Estado.RESUELTA)


class AlertaViewSet(ViewSetConRoles, viewsets.ReadOnlyModelViewSet):
    """Las alertas las crea el sistema; aquí se consultan y gestionan como incidencias."""

    serializer_class = AlertaSerializer
    filterset_class = FiltroAlerta
    search_fields = ["codigo", "camion__patente", "sensor__codigo"]
    ordering_fields = ["fecha_alerta", "temperatura_maxima", "estado"]
    roles_lectura = CON_CONDUCTOR
    roles_por_accion = {
        "atender": GESTION,
        "resolver": GESTION,
        "seguimiento": CON_CONDUCTOR,
    }

    def get_queryset(self):
        qs = AlertaTermica.objects.select_related("camion__sede", "camion__conductor_asignado", "sensor").prefetch_related("seguimientos__usuario")
        return filtrar_por_conductor(qs, self.request.user)

    def _respuesta(self, alerta, mensaje):
        return Response({"mensaje": mensaje, "alerta": self.get_serializer(self.get_queryset().get(pk=alerta.pk)).data})

    @action(detail=True, methods=["post"])
    def atender(self, request, pk=None):
        alerta = servicios.cambiar_estado_incidencia(self.get_object().pk, AlertaTermica.Estado.EN_ATENCION, request.user)
        return self._respuesta(alerta, "Incidencia en atención.")

    @action(detail=True, methods=["post"])
    def resolver(self, request, pk=None):
        datos = ResolverSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        alerta = servicios.cambiar_estado_incidencia(
            self.get_object().pk, AlertaTermica.Estado.RESUELTA, request.user,
            acciones=datos.validated_data.get("acciones_correctivas", ""),
        )
        return self._respuesta(alerta, "Incidencia resuelta.")

    @action(detail=True, methods=["post"])
    def seguimiento(self, request, pk=None):
        """Registrar una observación o acción realizada (conductor de ese vehículo u operaciones)."""
        alerta = self.get_object()
        if alerta.estado == AlertaTermica.Estado.RESUELTA:
            return Response({"mensaje": "La incidencia ya está resuelta; su historial no puede modificarse."}, status=status.HTTP_409_CONFLICT)
        datos = SeguimientoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        datos.save(alerta=alerta, usuario=request.user)
        if datos.validated_data["tipo"] == SeguimientoIncidencia.Tipo.ACCION:
            alerta.acciones_correctivas = (alerta.acciones_correctivas + "\n" + datos.validated_data["texto"]).strip()
            alerta.save(update_fields=["acciones_correctivas"])
        return Response({"mensaje": "Registro agregado a la incidencia.", "seguimiento": datos.data}, status=status.HTTP_201_CREATED)


class EstadoCamionesView(APIView):
    """RF-B04: última temperatura de cada vehículo y su condición térmica."""

    permission_classes = [PermisoPorRol]
    roles_lectura = CON_CONDUCTOR

    def get(self, request):
        camiones = Camion.objects.select_related("sede", "conductor_asignado").filter(sensores__isnull=False).distinct()
        if request.user.rol == Rol.CONDUCTOR:
            camiones = camiones.filter(conductor_asignado__usuario=request.user)
        if request.query_params.get("sede"):
            camiones = camiones.filter(sede_id=request.query_params["sede"])
        resultado = []
        for camion in camiones.order_by("patente"):
            ultima = camion.lecturas.select_related("sensor").order_by("-fecha_hora").first()
            activa = camion.alertas.filter(anomalia_activa=True).order_by("-fecha_alerta").first()
            abiertas = camion.alertas.exclude(estado=AlertaTermica.Estado.RESUELTA).count()
            if activa:
                condicion = Condicion.CRITICA
            elif ultima:
                condicion = clasificar(ultima.temperatura)
            else:
                condicion = None
            resultado.append({
                "camion": camion.id, "patente": camion.patente, "sede": camion.sede.nombre,
                "conductor": camion.conductor_asignado.nombre if camion.conductor_asignado else None,
                "sensores": list(camion.sensores.values("id", "codigo", "estado")),
                "ultima_lectura": {
                    "temperatura": float(ultima.temperatura), "fecha_hora": ultima.fecha_hora,
                    "humedad": float(ultima.humedad) if ultima.humedad is not None else None,
                    "sensor": ultima.sensor.codigo, "condicion": ultima.condicion,
                } if ultima else None,
                "condicion": condicion,
                "alerta_activa": {
                    "id": activa.id, "codigo": activa.codigo, "minutos": float(activa.minutos_sobre_umbral),
                    "riesgo_perdida": activa.riesgo_perdida,
                } if activa else None,
                "incidencias_abiertas": abiertas,
            })
        return Response(resultado)


class DetalleCamionView(APIView):
    """GET /api/monitoreo/camiones/<id>/: ficha completa del camión (vehículo, conductor, viaje actual,
    última ubicación, estado térmico y lecturas de temperatura y humedad de la ruta actual)."""

    permission_classes = [PermisoPorRol]
    roles_lectura = CON_CONDUCTOR

    def get(self, request, pk):
        camiones = Camion.objects.select_related("sede", "conductor_asignado__sede")
        if request.user.rol == Rol.CONDUCTOR:
            # RN-B09: sólo su camión asignado o el del viaje que está realizando.
            camiones = camiones.filter(
                Q(conductor_asignado__usuario=request.user)
                | Q(viajes__conductor__usuario=request.user, viajes__estado="EN_CURSO")
            ).distinct()
        camion = camiones.filter(pk=pk).first()
        if not camion:
            return Response({"mensaje": "Camión no encontrado."}, status=status.HTTP_404_NOT_FOUND)
        sensor = None
        if request.query_params.get("sensor"):
            sensor = camion.sensores.filter(pk=request.query_params["sensor"]).first()
        return Response(detalle_camion(camion, sensor=sensor))


class DashboardMonitoreoView(APIView):
    """RF-B08 / RN-B10: indicadores y series calculados desde la base de datos."""

    permission_classes = [PermisoPorRol]
    roles_lectura = GESTION

    def get(self, request):
        horas = min(max(int(request.query_params.get("horas", 24) or 24), 1), 24 * 30)
        desde = timezone.now() - timedelta(hours=horas)
        sede = request.query_params.get("sede")

        lecturas = LecturaTermica.objects.filter(fecha_hora__gte=desde)
        alertas = AlertaTermica.objects.all()
        camiones = Camion.objects.filter(sensores__estado="ACTIVO").distinct()
        if sede:
            lecturas = lecturas.filter(camion__sede_id=sede)
            alertas = alertas.filter(camion__sede_id=sede)
            camiones = camiones.filter(sede_id=sede)

        resumen = lecturas.aggregate(total=Count("id"), promedio=Avg("temperatura"), minima=Min("temperatura"), maxima=Max("temperatura"))
        por_condicion = dict(lecturas.values_list("condicion").annotate(n=Count("id")))

        por_camion = list(
            lecturas.values("camion", "camion__patente", "camion__sede__nombre").annotate(
                normales=Count("id", filter=Q(condicion=Condicion.NORMAL)),
                desviaciones=Count("id", filter=Q(condicion=Condicion.DESVIACION)),
                criticas=Count("id", filter=Q(condicion=Condicion.CRITICA)),
                promedio=Avg("temperatura"),
            ).order_by("camion__patente")
        )
        por_sede = []
        for s in Sede.objects.filter(activa=True).order_by("nombre"):
            if sede and str(s.pk) != str(sede):
                continue
            ls = LecturaTermica.objects.filter(fecha_hora__gte=desde, camion__sede=s)
            por_sede.append({
                "sede": s.nombre, "sede_id": s.id,
                "normales": ls.filter(condicion=Condicion.NORMAL).count(),
                "desviaciones": ls.filter(condicion=Condicion.DESVIACION).count(),
                "criticas": ls.filter(condicion=Condicion.CRITICA).count(),
                "alertas_activas": AlertaTermica.objects.filter(camion__sede=s).exclude(estado=AlertaTermica.Estado.RESUELTA).count(),
            })

        # Serie de temperatura de un camión (por defecto, el que tiene la lectura más reciente).
        camion_id = request.query_params.get("camion") or (lecturas.order_by("-fecha_hora").values_list("camion", flat=True).first())
        serie = []
        if camion_id:
            serie = [
                {"fecha_hora": f, "temperatura": float(t), "humedad": float(h) if h is not None else None, "sensor": s}
                for f, t, h, s in LecturaTermica.objects.filter(camion_id=camion_id, fecha_hora__gte=desde)
                .order_by("fecha_hora").values_list("fecha_hora", "temperatura", "humedad", "sensor__codigo")[:2000]
            ]

        return Response({
            "periodo_horas": horas,
            "vehiculos_monitoreados": camiones.count(),
            "sensores_activos": Sensor.objects.filter(estado="ACTIVO", camion__isnull=False, **({"camion__sede_id": sede} if sede else {})).count(),
            "lecturas": {
                "total": resumen["total"],
                "promedio": round(float(resumen["promedio"]), 2) if resumen["promedio"] is not None else None,
                "minima": float(resumen["minima"]) if resumen["minima"] is not None else None,
                "maxima": float(resumen["maxima"]) if resumen["maxima"] is not None else None,
                "por_condicion": {c: por_condicion.get(c, 0) for c, _ in Condicion.CHOICES},
            },
            "alertas": {
                "activas": alertas.exclude(estado=AlertaTermica.Estado.RESUELTA).count(),
                "pendientes": alertas.filter(estado=AlertaTermica.Estado.PENDIENTE).count(),
                "en_atencion": alertas.filter(estado=AlertaTermica.Estado.EN_ATENCION).count(),
                "resueltas": alertas.filter(estado=AlertaTermica.Estado.RESUELTA).count(),
                "con_riesgo_perdida": alertas.filter(riesgo_perdida=True).count(),
                "anomalias_en_curso": alertas.filter(anomalia_activa=True).count(),
            },
            "por_camion": [
                {**c, "promedio": round(float(c["promedio"]), 2) if c["promedio"] is not None else None} for c in por_camion
            ],
            "por_sede": por_sede,
            "serie_camion": int(camion_id) if camion_id else None,
            "serie": serie,
            "generado_en": timezone.now(),
        })
