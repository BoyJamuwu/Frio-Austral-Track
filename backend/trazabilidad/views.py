import json

import django_filters
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from core.excepciones import ConflictoNegocio
from core.filtros import DiaDesdeFilter, DiaHastaFilter, dia_local
from core.models import Rol
from core.permisos import PermisoPorRol, ViewSetConRoles

from . import servicios
from .models import Certificado, Lote, OperacionTransporte, Producto
from .serializers import (
    CertificadoSerializer,
    EntregaSerializer,
    EvaluacionSerializer,
    FechaEventoSerializer,
    LecturaOperacionSerializer,
    LoteSerializer,
    OperacionSerializer,
    ProductoSerializer,
)

CALIDAD = (Rol.ADMIN, Rol.CALIDAD)
CON_CLIENTE = CALIDAD + (Rol.CLIENTE,)


def solo_cliente(qs, usuario, campo):
    """RN-C09: el cliente sólo ve sus propios antecedentes."""
    if usuario.rol == Rol.CLIENTE:
        return qs.filter(**{f"{campo}__usuario": usuario})
    return qs


class ProductoViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = ProductoSerializer
    roles_lectura = CON_CLIENTE
    roles_escritura = CALIDAD
    filterset_fields = ["tipo", "activo"]
    search_fields = ["codigo", "nombre"]

    def get_queryset(self):
        qs = Producto.objects.all()
        if self.request.user.rol == Rol.CLIENTE:
            qs = qs.filter(lotes__cliente__usuario=self.request.user).distinct()
        return qs


class FiltroLote(django_filters.FilterSet):
    fecha_desde = django_filters.DateFilter(field_name="fecha_produccion", lookup_expr="gte")
    fecha_hasta = django_filters.DateFilter(field_name="fecha_produccion", lookup_expr="lte")
    sin_operacion = django_filters.BooleanFilter(method="filtrar_sin_operacion")

    class Meta:
        model = Lote
        fields = ["producto", "cliente", "fecha_desde", "fecha_hasta"]

    def filtrar_sin_operacion(self, qs, nombre, valor):
        activas = Q(operaciones__isnull=False) & ~Q(operaciones__estado=OperacionTransporte.Estado.CANCELADA)
        return qs.exclude(activas).distinct() if valor else qs.filter(activas).distinct()


class LoteViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = LoteSerializer
    filterset_class = FiltroLote
    roles_lectura = CON_CLIENTE
    roles_escritura = CALIDAD
    search_fields = ["codigo", "producto__nombre", "cliente__razon_social"]
    ordering_fields = ["creado_en", "fecha_produccion", "peso_kg"]

    def get_queryset(self):
        qs = Lote.objects.select_related("producto", "cliente").prefetch_related("operaciones")
        return solo_cliente(qs, self.request.user, "cliente")

    def destroy(self, request, *args, **kwargs):
        lote = self.get_object()
        if lote.operaciones.exists():
            raise ConflictoNegocio("El lote está asociado a operaciones de transporte y se conserva por trazabilidad.")
        return super().destroy(request, *args, **kwargs)


class FiltroOperacion(django_filters.FilterSet):
    fecha_desde = DiaDesdeFilter(field_name="salida_programada")
    fecha_hasta = DiaHastaFilter(field_name="salida_programada")
    lote = django_filters.NumberFilter(field_name="lotes")
    producto = django_filters.NumberFilter(field_name="lotes__producto")
    con_certificado = django_filters.BooleanFilter(field_name="certificado", lookup_expr="isnull", exclude=True)
    entregada = django_filters.BooleanFilter(field_name="fecha_entrega", lookup_expr="isnull", exclude=True)
    evaluada = django_filters.BooleanFilter(method="filtrar_evaluada")

    def filtrar_evaluada(self, qs, nombre, valor):
        """evaluada=true: finalizadas con resultado (conforme o no conforme), como en el panel."""
        if valor is None:
            return qs
        evaluadas = Q(estado=OperacionTransporte.Estado.FINALIZADA) & ~Q(estado_cumplimiento=OperacionTransporte.Cumplimiento.PENDIENTE)
        return qs.filter(evaluadas) if valor else qs.exclude(evaluadas)

    class Meta:
        model = OperacionTransporte
        fields = ["cliente", "camion", "estado", "estado_cumplimiento", "lote", "producto", "riesgo_perdida", "anomalia_critica"]


class OperacionViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = OperacionSerializer
    filterset_class = FiltroOperacion
    search_fields = ["codigo", "cliente__razon_social", "origen", "destino", "camion__patente"]
    ordering_fields = ["salida_programada", "estado", "estado_cumplimiento"]
    roles_lectura = CON_CLIENTE
    roles_escritura = CALIDAD
    roles_por_accion = {
        "lecturas": CON_CLIENTE,           # GET para todos; POST se valida dentro
        "evaluaciones": CON_CLIENTE,
    }

    def get_queryset(self):
        qs = (OperacionTransporte.objects.select_related("cliente", "camion", "certificado")
              .prefetch_related("lotes__producto", "lotes__cliente", "lotes__operaciones", "evaluaciones"))
        return solo_cliente(qs, self.request.user, "cliente").distinct()

    def destroy(self, request, *args, **kwargs):
        op = self.get_object()
        if op.estado != OperacionTransporte.Estado.PROGRAMADA:
            raise ConflictoNegocio("Sólo se eliminan operaciones programadas; el resto se conserva por trazabilidad.")
        return super().destroy(request, *args, **kwargs)

    def _estado(self, request, nuevo, mensaje):
        op = self.get_object()
        datos = FechaEventoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        servicios.cambiar_estado(op.pk, nuevo, request.user, fecha=datos.validated_data.get("fecha_hora"),
                                 motivo=datos.validated_data.get("motivo", ""))
        op = self.get_queryset().get(pk=op.pk)
        return Response({"mensaje": mensaje, "operacion": self.get_serializer(op).data})

    @action(detail=True, methods=["post"])
    def iniciar(self, request, pk=None):
        return self._estado(request, OperacionTransporte.Estado.EN_TRANSITO, "Operación en tránsito.")

    @action(detail=True, methods=["post"])
    def finalizar(self, request, pk=None):
        return self._estado(request, OperacionTransporte.Estado.FINALIZADA, "Operación finalizada y evaluada.")

    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        return self._estado(request, OperacionTransporte.Estado.CANCELADA, "Operación cancelada.")

    @action(detail=True, methods=["post"])
    def entrega(self, request, pk=None):
        op = self.get_object()
        datos = EntregaSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        d = datos.validated_data
        servicios.registrar_entrega(op.pk, fecha_entrega=d.get("fecha_entrega"), receptor_nombre=d["receptor_nombre"],
                                    receptor_rut=d.get("receptor_rut", ""), observaciones=d.get("observaciones", ""), usuario=request.user)
        op = self.get_queryset().get(pk=op.pk)
        return Response({"mensaje": "Entrega registrada.", "operacion": self.get_serializer(op).data})

    @action(detail=True, methods=["get", "post"])
    def lecturas(self, request, pk=None):
        op = self.get_object()
        if request.method == "GET":
            return Response(LecturaOperacionSerializer(op.lecturas.all(), many=True).data)
        if request.user.rol not in CALIDAD:
            return Response({"mensaje": "No tiene permisos para registrar lecturas."}, status=status.HTTP_403_FORBIDDEN)
        datos = LecturaOperacionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        lectura = servicios.registrar_lectura(op.pk, temperatura=datos.validated_data["temperatura"],
                                              humedad=datos.validated_data.get("humedad"),
                                              fecha_hora=datos.validated_data["fecha_hora"], usuario=request.user)
        op.refresh_from_db()
        return Response({
            "mensaje": "Lectura registrada.", "lectura": LecturaOperacionSerializer(lectura).data,
            "estado_cumplimiento": op.estado_cumplimiento,
        }, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="simular-lecturas")
    def simular_lecturas(self, request, pk=None):
        op = self.get_object()
        cantidad = servicios.simular_lecturas(op.pk, request.data.get("escenario", ""), request.user)
        op = self.get_queryset().get(pk=op.pk)
        return Response({"mensaje": f"Se registraron {cantidad} lecturas simuladas.", "operacion": self.get_serializer(op).data},
                        status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="escenarios-simulacion")
    def escenarios(self, request):
        return Response([{"valor": k, "nombre": v} for k, v in servicios.ESCENARIOS.items()])

    @action(detail=True, methods=["post"])
    def evaluar(self, request, pk=None):
        op = self.get_object()
        resultado, motivo, analisis, evaluacion = servicios.evaluar(op, usuario=request.user, guardar_historial=True)
        return Response({"mensaje": f"Evaluación: {OperacionTransporte.Cumplimiento(resultado).label}. {motivo}",
                         "evaluacion": EvaluacionSerializer(evaluacion).data})

    @action(detail=True, methods=["get"])
    def evaluaciones(self, request, pk=None):
        return Response(EvaluacionSerializer(self.get_object().evaluaciones.all(), many=True).data)


class FiltroCertificado(django_filters.FilterSet):
    fecha_desde = DiaDesdeFilter(field_name="emitido_en")
    fecha_hasta = DiaHastaFilter(field_name="emitido_en")
    cliente = django_filters.NumberFilter(field_name="operacion__cliente")

    class Meta:
        model = Certificado
        fields = ["cliente", "operacion"]


class PDFRenderer(BaseRenderer):
    """Permite negociar 'Accept: application/pdf' en la descarga del certificado."""

    media_type = "application/pdf"
    format = "pdf"
    charset = None
    render_style = "binary"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")


class CertificadoViewSet(ViewSetConRoles, viewsets.ReadOnlyModelViewSet):
    """Certificados: se emiten y consultan; no se modifican ni eliminan (RN-C08)."""

    serializer_class = CertificadoSerializer
    filterset_class = FiltroCertificado
    search_fields = ["codigo", "operacion__codigo", "operacion__cliente__razon_social"]
    roles_lectura = CON_CLIENTE
    roles_por_accion = {"emitir": (Rol.CALIDAD,), "pdf": CON_CLIENTE}  # RN-C09: emisión sólo Encargado de calidad

    def get_queryset(self):
        qs = Certificado.objects.select_related("operacion__cliente", "emitido_por").defer("pdf")
        return solo_cliente(qs, self.request.user, "operacion__cliente")

    @action(detail=False, methods=["post"])
    def emitir(self, request):
        """POST /api/trazabilidad/certificados/emitir/ {operacion}"""
        try:
            op = OperacionTransporte.objects.get(pk=int(request.data.get("operacion")))
        except (TypeError, ValueError, OperacionTransporte.DoesNotExist):
            return Response({"mensaje": "Operación de transporte no encontrada.", "errores": {"operacion": ["Valor inválido."]}},
                            status=status.HTTP_400_BAD_REQUEST)
        cert = servicios.emitir_certificado(op.pk, request.user)
        return Response({"mensaje": f"Certificado {cert.codigo} emitido.", "certificado": CertificadoSerializer(cert).data},
                        status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], renderer_classes=[PDFRenderer, JSONRenderer])
    def pdf(self, request, pk=None):
        cert = Certificado.objects.only("codigo", "pdf").get(pk=self.get_object().pk)
        respuesta = HttpResponse(bytes(cert.pdf), content_type="application/pdf")
        respuesta["Content-Disposition"] = f'attachment; filename="{cert.codigo}.pdf"'
        return respuesta


class VerificarCertificadoView(APIView):
    """GET /api/trazabilidad/verificar/<codigo>/ — consulta pública (RN-C08)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AnonRateThrottle]

    def get(self, request, codigo):
        cert = Certificado.objects.select_related("operacion").filter(codigo=codigo.strip().upper()[:30]).first()
        if not cert:
            raise NotFound("No existe un certificado con ese código.")
        c = cert.contenido
        return Response({
            "valido": True,
            "integridad_verificada": servicios.verificar_integridad(cert),
            "codigo": cert.codigo,
            "emitido_en": cert.emitido_en,
            "cliente": c["cliente"]["razon_social"],
            "operacion": c["operacion"]["codigo"],
            "origen": c["operacion"]["origen"],
            "destino": c["operacion"]["destino"],
            "lotes": [{"codigo": l["codigo"], "producto": l["producto"], "peso_kg": l["peso_kg"]} for l in c["lotes"]],
            "evaluacion": c["evaluacion"],
            "hash_contenido": cert.hash_contenido,
            "hash_pdf": cert.hash_pdf,
        })


class DashboardTrazabilidadView(APIView):
    """RF-C08 / RN-C10: indicadores calculados con la información almacenada."""

    permission_classes = [PermisoPorRol]
    roles_lectura = CON_CLIENTE

    def get(self, request):
        ops = solo_cliente(OperacionTransporte.objects.all(), request.user, "cliente")
        certs = solo_cliente(Certificado.objects.all(), request.user, "operacion__cliente")
        if request.query_params.get("cliente") and request.user.rol != Rol.CLIENTE:
            ops = ops.filter(cliente_id=request.query_params["cliente"])
            certs = certs.filter(operacion__cliente_id=request.query_params["cliente"])
        C = OperacionTransporte.Cumplimiento
        finalizadas = ops.filter(estado=OperacionTransporte.Estado.FINALIZADA)
        evaluadas = finalizadas.exclude(estado_cumplimiento=C.PENDIENTE)
        conformes = finalizadas.filter(estado_cumplimiento=C.CONFORME).count()
        por_cliente = list(
            ops.values("cliente", "cliente__razon_social").annotate(
                total=Count("id", distinct=True),
                conformes=Count("id", filter=Q(estado_cumplimiento=C.CONFORME), distinct=True),
                no_conformes=Count("id", filter=Q(estado_cumplimiento=C.NO_CONFORME), distinct=True),
                certificados=Count("certificado", distinct=True),
            ).order_by("cliente__razon_social")
        )
        meses = {}
        for llegada, cumplimiento in finalizadas.filter(fecha_llegada__isnull=False).values_list("fecha_llegada", "estado_cumplimiento"):
            mes = dia_local(llegada).strftime("%Y-%m")
            fila = meses.setdefault(mes, {"mes": mes, "total": 0, "conformes": 0, "no_conformes": 0})
            fila["total"] += 1
            fila["conformes"] += cumplimiento == C.CONFORME
            fila["no_conformes"] += cumplimiento == C.NO_CONFORME
        por_mes = [meses[m] for m in sorted(meses)]
        return Response({
            "operaciones": {
                "total": ops.count(),
                "por_estado": {e: ops.filter(estado=e).count() for e in OperacionTransporte.Estado.values},
            },
            "entregas_realizadas": ops.filter(fecha_entrega__isnull=False).count(),
            "operaciones_evaluadas": evaluadas.count(),
            "cumplimiento": {
                "conformes": conformes,
                "no_conformes": ops.filter(estado_cumplimiento=C.NO_CONFORME).count(),
                "pendientes": ops.filter(estado_cumplimiento=C.PENDIENTE).exclude(estado=OperacionTransporte.Estado.CANCELADA).count(),
                "porcentaje_conformidad": round(100 * conformes / evaluadas.count(), 1) if evaluadas.count() else None,
            },
            "con_anomalia_critica": ops.filter(anomalia_critica=True).count(),
            "con_riesgo_perdida": ops.filter(riesgo_perdida=True).count(),
            "certificados_emitidos": certs.count(),
            "pendientes_de_certificar": finalizadas.filter(estado_cumplimiento=C.CONFORME, fecha_entrega__isnull=False, certificado__isnull=True).count(),
            "kg_entregados": float(Lote.objects.filter(operaciones__in=ops.filter(fecha_entrega__isnull=False)).aggregate(t=Sum("peso_kg"))["t"] or 0),
            "por_cliente": por_cliente,
            "por_mes": por_mes,
            "generado_en": timezone.now(),
        })
