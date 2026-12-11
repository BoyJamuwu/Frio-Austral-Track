import django_filters
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from core.excepciones import ConflictoNegocio
from core.filtros import DiaDesdeFilter, DiaHastaFilter, dia_local, inicio_dia
from core.models import Camion, Conductor, Rol, Sede
from core.permisos import PermisoPorRol, ViewSetConRoles

from . import servicios
from .models import Carga, Ruta, Viaje
from .serializers import AccionViajeSerializer, CambioEstadoSerializer, CargaSerializer, RutaSerializer, ViajeSerializer

GESTION = (Rol.ADMIN, Rol.OPERACIONES)


class RutaViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = RutaSerializer
    roles_lectura = GESTION + (Rol.CONDUCTOR,)
    roles_escritura = GESTION
    filterset_fields = ["sede", "activa"]
    search_fields = ["codigo", "origen", "destino"]
    ordering_fields = ["codigo", "distancia_km", "duracion_estimada_min"]

    def get_queryset(self):
        qs = Ruta.objects.select_related("sede")
        if self.request.user.rol == Rol.CONDUCTOR:  # RN-A08: sólo rutas de sus viajes
            qs = qs.filter(viajes__conductor__usuario=self.request.user).distinct()
        return qs


class FiltroViaje(django_filters.FilterSet):
    """RF-A07: historial con filtros por fechas, vehículo, conductor, sede y estado."""

    fecha_desde = DiaDesdeFilter(field_name="salida_programada")
    fecha_hasta = DiaHastaFilter(field_name="salida_programada")
    sede = django_filters.NumberFilter(field_name="ruta__sede")
    estado = django_filters.MultipleChoiceFilter(choices=Viaje.Estado.choices)

    class Meta:
        model = Viaje
        fields = ["camion", "conductor", "ruta", "sede", "estado", "fecha_desde", "fecha_hasta"]


class ViajeViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = ViajeSerializer
    filterset_class = FiltroViaje
    search_fields = ["codigo", "camion__patente", "conductor__nombre", "ruta__origen", "ruta__destino"]
    ordering_fields = ["salida_programada", "estado", "codigo"]
    roles_lectura = GESTION + (Rol.CONDUCTOR,)
    roles_escritura = GESTION
    roles_por_accion = {
        "iniciar": GESTION + (Rol.CONDUCTOR,),
        "finalizar": GESTION + (Rol.CONDUCTOR,),
        "cancelar": GESTION,
        "historial": GESTION + (Rol.CONDUCTOR,),
    }

    def get_queryset(self):
        qs = Viaje.objects.select_related("camion", "conductor", "ruta__sede").prefetch_related("cargas__cliente")
        if self.request.user.rol == Rol.CONDUCTOR:  # RN-A08
            qs = qs.filter(conductor__usuario=self.request.user)
        return qs

    def destroy(self, request, *args, **kwargs):
        viaje = self.get_object()
        # RN-A07 / RN-A09: sólo se elimina un viaje que nunca inició; el resto se conserva.
        if viaje.estado != Viaje.Estado.PROGRAMADO:
            raise ConflictoNegocio(
                "Sólo se pueden eliminar viajes programados. Los viajes iniciados, finalizados o cancelados se conservan como historial."
            )
        viaje.cargas.update(viaje=None)
        viaje.cambios_estado.all().delete()
        viaje.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _accion(self, request, nuevo_estado, mensaje):
        viaje = self.get_object()  # aplica el filtro de propiedad (404 si es ajeno)
        datos = AccionViajeSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        viaje = servicios.cambiar_estado(
            viaje.pk, nuevo_estado, request.user,
            observacion=datos.validated_data.get("observacion", ""),
            motivo=datos.validated_data.get("motivo", ""),
        )
        viaje = self.get_queryset().get(pk=viaje.pk)
        return Response({"mensaje": mensaje, "viaje": self.get_serializer(viaje).data})

    @action(detail=True, methods=["post"])
    def iniciar(self, request, pk=None):
        return self._accion(request, Viaje.Estado.EN_CURSO, "Viaje iniciado.")

    @action(detail=True, methods=["post"])
    def finalizar(self, request, pk=None):
        return self._accion(request, Viaje.Estado.FINALIZADO, "Viaje finalizado.")

    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        return self._accion(request, Viaje.Estado.CANCELADO, "Viaje cancelado.")

    @action(detail=True, methods=["get"])
    def historial(self, request, pk=None):
        viaje = self.get_object()
        return Response(CambioEstadoSerializer(viaje.cambios_estado.select_related("usuario"), many=True).data)


class FiltroCarga(django_filters.FilterSet):
    fecha_desde = DiaDesdeFilter(field_name="viaje__salida_programada")
    fecha_hasta = DiaHastaFilter(field_name="viaje__salida_programada")
    sin_viaje = django_filters.BooleanFilter(field_name="viaje", lookup_expr="isnull")
    camion = django_filters.NumberFilter(field_name="viaje__camion")
    conductor = django_filters.NumberFilter(field_name="viaje__conductor")
    sede = django_filters.NumberFilter(field_name="viaje__ruta__sede")
    estado_viaje = django_filters.ChoiceFilter(field_name="viaje__estado", choices=Viaje.Estado.choices)

    class Meta:
        model = Carga
        fields = ["cliente", "tipo_producto", "viaje", "sin_viaje", "camion", "conductor", "sede", "estado_viaje"]


class CargaViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = CargaSerializer
    filterset_class = FiltroCarga
    search_fields = ["codigo", "descripcion", "cliente__razon_social"]
    ordering_fields = ["creado_en", "peso_kg"]
    roles_lectura = GESTION + (Rol.CONDUCTOR,)
    roles_escritura = GESTION

    def get_queryset(self):
        qs = Carga.objects.select_related("cliente", "viaje__camion")
        if self.request.user.rol == Rol.CONDUCTOR:
            qs = qs.filter(viaje__conductor__usuario=self.request.user)
        return qs

    def destroy(self, request, *args, **kwargs):
        carga = self.get_object()
        if carga.viaje_id and carga.viaje.estado != Viaje.Estado.PROGRAMADO:
            raise ConflictoNegocio("La carga forma parte de un viaje iniciado o finalizado y se conserva como historial (RN-A09).")
        return super().destroy(request, *args, **kwargs)


class MiPanelView(APIView):
    """GET /api/logistica/mi-panel/: panel de inicio del conductor.

    Viaje en curso (o el próximo programado) con su origen, destino y la última ubicación del
    camión, el estado térmico actual, los próximos viajes y algunos indicadores propios.
    """

    permission_classes = [PermisoPorRol]
    roles_lectura = (Rol.CONDUCTOR,)

    def get(self, request):
        from monitoreo.detalle import conductor_json, detalle_camion, viaje_json

        conductor = Conductor.objects.select_related("sede").filter(usuario=request.user).first()
        if not conductor:
            return Response({"mensaje": "Su usuario no está registrado como conductor."}, status=status.HTTP_404_NOT_FOUND)
        viajes = Viaje.objects.select_related("ruta", "camion", "conductor").filter(conductor=conductor)
        en_curso = viajes.filter(estado=Viaje.Estado.EN_CURSO).order_by("-inicio_real").first()
        programados = list(viajes.filter(estado=Viaje.Estado.PROGRAMADO).order_by("salida_programada")[:5])
        principal = en_curso or (programados[0] if programados else None)

        camion = principal.camion if principal else (conductor.camiones_asignados.select_related("sede").first())
        ficha = detalle_camion(camion) if camion else None
        hace_30 = timezone.now() - timezone.timedelta(days=30)
        finalizados_30 = viajes.filter(estado=Viaje.Estado.FINALIZADO, fin_real__gte=hace_30)

        datos_principal = viaje_json(principal)
        if principal:
            datos_principal["acciones_permitidas"] = (
                ["iniciar"] if principal.estado == Viaje.Estado.PROGRAMADO else ["finalizar"]
            )
        return Response({
            "conductor": conductor_json(conductor),
            "viaje": datos_principal,
            "ficha_camion": ficha,
            "proximos_viajes": [
                {"id": v.id, "codigo": v.codigo, "salida_programada": v.salida_programada, "llegada_estimada": v.llegada_estimada,
                 "ruta": f"{v.ruta.origen} → {v.ruta.destino}", "camion": v.camion.patente}
                for v in programados if v != principal
            ],
            "estadisticas": {
                "viajes_finalizados_30_dias": finalizados_30.count(),
                "km_30_dias": float(finalizados_30.aggregate(t=Sum("ruta__distancia_km"))["t"] or 0),
                "kg_30_dias": float(Carga.objects.filter(viaje__in=finalizados_30).aggregate(t=Sum("peso_kg"))["t"] or 0),
                "viajes_totales": viajes.filter(estado=Viaje.Estado.FINALIZADO).count(),
            },
            "generado_en": timezone.now(),
        })


class DashboardLogisticaView(APIView):
    """RF-A08 / RN-A10: indicadores calculados con consultas a la base de datos."""

    permission_classes = [PermisoPorRol]
    roles_lectura = GESTION

    def get(self, request):
        sede = request.query_params.get("sede")
        camiones = Camion.objects.all()
        viajes = Viaje.objects.all()
        conductores = Conductor.objects.all()
        if sede:
            camiones = camiones.filter(sede_id=sede)
            viajes = viajes.filter(ruta__sede_id=sede)
            conductores = conductores.filter(sede_id=sede)

        por_estado_camion = dict(camiones.values_list("estado").annotate(n=Count("id")))
        por_estado_viaje = dict(viajes.values_list("estado").annotate(n=Count("id")))
        hoy = timezone.localdate()
        desde = hoy - timezone.timedelta(days=13)

        por_sede = []
        for s in Sede.objects.filter(activa=True).order_by("nombre"):
            if sede and str(s.pk) != str(sede):
                continue
            conteo = Viaje.objects.filter(ruta__sede=s).aggregate(
                programados=Count("id", filter=Q(estado=Viaje.Estado.PROGRAMADO)),
                en_curso=Count("id", filter=Q(estado=Viaje.Estado.EN_CURSO)),
                finalizados=Count("id", filter=Q(estado=Viaje.Estado.FINALIZADO)),
                cancelados=Count("id", filter=Q(estado=Viaje.Estado.CANCELADO)),
            )
            por_sede.append({
                "sede": s.id, "sede_nombre": s.nombre, **conteo,
                "camiones": s.camiones.count(),
                "camiones_disponibles": s.camiones.filter(estado=Camion.Estado.DISPONIBLE).count(),
            })

        # Agrupación por día local en Python (no depende de las tablas de zona horaria de MySQL)
        conteo_dias = {desde + timezone.timedelta(days=i): 0 for i in range(14)}
        for fin in viajes.filter(estado=Viaje.Estado.FINALIZADO, fin_real__gte=inicio_dia(desde)).values_list("fin_real", flat=True):
            if dia_local(fin) in conteo_dias:
                conteo_dias[dia_local(fin)] += 1
        finalizados_por_dia = [{"dia": d, "total": n} for d, n in conteo_dias.items()]
        proximos = viajes.filter(estado=Viaje.Estado.PROGRAMADO).select_related("camion", "conductor", "ruta").order_by("salida_programada")[:5]

        return Response({
            "camiones": {
                "total": camiones.count(),
                "por_estado": {e: por_estado_camion.get(e, 0) for e in Camion.Estado.values},
                "disponibles": por_estado_camion.get(Camion.Estado.DISPONIBLE, 0),
            },
            "conductores": {
                "total": conductores.count(),
                "disponibles": conductores.filter(disponibilidad=Conductor.Disponibilidad.DISPONIBLE).count(),
            },
            "viajes": {
                "total": viajes.count(),
                "programados": por_estado_viaje.get(Viaje.Estado.PROGRAMADO, 0),
                "en_curso": por_estado_viaje.get(Viaje.Estado.EN_CURSO, 0),
                "finalizados": por_estado_viaje.get(Viaje.Estado.FINALIZADO, 0),
                "cancelados": por_estado_viaje.get(Viaje.Estado.CANCELADO, 0),
            },
            "kg_transportados": float(
                Carga.objects.filter(viaje__in=viajes.filter(estado=Viaje.Estado.FINALIZADO)).aggregate(t=Sum("peso_kg"))["t"] or 0
            ),
            "por_sede": por_sede,
            "finalizados_por_dia": [{"dia": f["dia"].isoformat(), "total": f["total"]} for f in finalizados_por_dia],
            "proximos_viajes": [
                {"id": v.id, "codigo": v.codigo, "salida_programada": v.salida_programada, "camion": v.camion.patente,
                 "conductor": v.conductor.nombre, "ruta": f"{v.ruta.origen} → {v.ruta.destino}"}
                for v in proximos
            ],
            "generado_en": timezone.now(),
        })
