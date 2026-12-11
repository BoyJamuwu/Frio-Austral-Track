from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from core.excepciones import ConflictoNegocio
from core.models import Camion
from core.serializers import MayusculasMixin
from core.utilidades import generar_codigo
from core.validadores import normalizar_rut, validar_rut

from .models import Certificado, EvaluacionTermica, LecturaOperacion, Lote, OperacionTransporte, Producto

CFG = settings.CADENA_FRIO


class ProductoSerializer(MayusculasMixin, serializers.ModelSerializer):
    tipo_nombre = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model = Producto
        fields = ["id", "codigo", "nombre", "tipo", "tipo_nombre", "descripcion", "temperatura_min",
                  "temperatura_max", "condiciones_conservacion", "activo"]

    def validate(self, attrs):
        tmin = attrs.get("temperatura_min", getattr(self.instance, "temperatura_min", -22))
        tmax = attrs.get("temperatura_max", getattr(self.instance, "temperatura_max", -18))
        if tmin >= tmax:
            raise serializers.ValidationError({"temperatura_max": "Debe ser mayor que la temperatura mínima."})
        return attrs


class LoteSerializer(MayusculasMixin, serializers.ModelSerializer):
    producto_nombre = serializers.CharField(source="producto.nombre", read_only=True)
    cliente_nombre = serializers.CharField(source="cliente.razon_social", read_only=True)
    operaciones = serializers.SerializerMethodField()

    class Meta:
        model = Lote
        fields = ["id", "codigo", "producto", "producto_nombre", "cliente", "cliente_nombre", "cantidad", "peso_kg",
                  "fecha_produccion", "fecha_vencimiento", "condiciones_conservacion", "creado_en", "operaciones"]
        read_only_fields = ["creado_en"]

    def get_operaciones(self, obj):
        return [{"id": o.id, "codigo": o.codigo, "estado": o.estado, "estado_cumplimiento": o.estado_cumplimiento}
                for o in obj.operaciones.all()]

    def validate(self, attrs):
        prod = attrs.get("fecha_produccion", getattr(self.instance, "fecha_produccion", None))
        venc = attrs.get("fecha_vencimiento", getattr(self.instance, "fecha_vencimiento", None))
        if prod and venc and venc <= prod:
            raise serializers.ValidationError({"fecha_vencimiento": "Debe ser posterior a la fecha de producción."})
        if prod and prod > timezone.localdate():
            raise serializers.ValidationError({"fecha_produccion": "No puede ser una fecha futura."})
        if self.instance and self.instance.operaciones.exclude(estado=OperacionTransporte.Estado.CANCELADA).exists():
            raise ConflictoNegocio("El lote ya forma parte de una operación de transporte; sus antecedentes se conservan sin cambios.")
        producto = attrs.get("producto")
        if producto and not attrs.get("condiciones_conservacion") and not getattr(self.instance, "condiciones_conservacion", ""):
            attrs["condiciones_conservacion"] = producto.condiciones_conservacion
        return attrs


class LecturaOperacionSerializer(serializers.ModelSerializer):
    condicion_nombre = serializers.CharField(source="get_condicion_display", read_only=True)

    class Meta:
        model = LecturaOperacion
        fields = ["id", "operacion", "temperatura", "humedad", "fecha_hora", "condicion", "condicion_nombre", "registrada_en"]
        read_only_fields = ["operacion", "condicion", "registrada_en"]

    def validate_temperatura(self, valor):
        if not CFG["LIMITE_FISICO_MIN"] <= float(valor) <= CFG["LIMITE_FISICO_MAX"]:
            raise serializers.ValidationError(f"Temperatura fuera del rango físico ({CFG['LIMITE_FISICO_MIN']} a {CFG['LIMITE_FISICO_MAX']} °C).")
        return valor


class EvaluacionSerializer(serializers.ModelSerializer):
    resultado_nombre = serializers.CharField(source="get_resultado_display", read_only=True)

    class Meta:
        model = EvaluacionTermica
        fields = ["id", "resultado", "resultado_nombre", "motivo", "total_lecturas", "lecturas_fuera_rango",
                  "temperatura_minima", "temperatura_maxima", "antecedentes_completos", "anomalia_critica",
                  "riesgo_perdida", "detalle", "fecha"]


class OperacionSerializer(serializers.ModelSerializer):
    lotes_detalle = LoteSerializer(source="lotes", many=True, read_only=True)
    cliente_nombre = serializers.CharField(source="cliente.razon_social", read_only=True)
    camion_patente = serializers.CharField(source="camion.patente", read_only=True)
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    estado_cumplimiento_nombre = serializers.CharField(source="get_estado_cumplimiento_display", read_only=True)
    total_lecturas = serializers.SerializerMethodField()
    peso_total_kg = serializers.SerializerMethodField()
    certificado = serializers.SerializerMethodField()
    ultima_evaluacion = serializers.SerializerMethodField()

    class Meta:
        model = OperacionTransporte
        fields = [
            "id", "codigo", "cliente", "cliente_nombre", "camion", "camion_patente", "lotes", "lotes_detalle",
            "origen", "destino", "salida_programada", "estado", "estado_nombre", "fecha_salida", "fecha_llegada",
            "fecha_entrega", "receptor_nombre", "receptor_rut", "observaciones_entrega", "estado_cumplimiento",
            "estado_cumplimiento_nombre", "evaluada_en", "anomalia_critica", "riesgo_perdida", "motivo_cancelacion",
            "total_lecturas", "peso_total_kg", "certificado", "ultima_evaluacion", "creado_en",
        ]
        read_only_fields = [
            "codigo", "estado", "fecha_salida", "fecha_llegada", "fecha_entrega", "receptor_nombre", "receptor_rut",
            "observaciones_entrega", "estado_cumplimiento", "evaluada_en", "anomalia_critica", "riesgo_perdida",
            "motivo_cancelacion", "creado_en",
        ]
        extra_kwargs = {"lotes": {"required": True, "allow_empty": False}}

    def get_total_lecturas(self, obj):
        return obj.lecturas.count()

    def get_peso_total_kg(self, obj):
        return float(sum(l.peso_kg for l in obj.lotes.all()))

    def get_certificado(self, obj):
        cert = getattr(obj, "certificado", None)
        return {"id": cert.id, "codigo": cert.codigo, "emitido_en": cert.emitido_en} if cert else None

    def get_ultima_evaluacion(self, obj):
        ev = obj.evaluaciones.first()
        return EvaluacionSerializer(ev).data if ev else None

    def validate_camion(self, camion):
        if camion.estado in Camion.ESTADOS_NO_ASIGNABLES:
            raise serializers.ValidationError(f"El camión está '{camion.get_estado_display()}'.")
        return camion

    def validate(self, attrs):
        if self.instance and self.instance.estado != OperacionTransporte.Estado.PROGRAMADA:
            raise ConflictoNegocio("Sólo se pueden modificar operaciones en estado Programada.")
        cliente = attrs.get("cliente", getattr(self.instance, "cliente", None))
        lotes = attrs.get("lotes")
        if lotes is not None:
            errores = []
            for lote in lotes:
                # RN-C02: los lotes deben pertenecer al cliente de la operación.
                if lote.cliente_id != cliente.id:
                    errores.append(f"El lote {lote.codigo} pertenece a otro cliente ({lote.cliente.razon_social}).")
                otra = lote.operaciones.exclude(estado=OperacionTransporte.Estado.CANCELADA)
                if self.instance:
                    otra = otra.exclude(pk=self.instance.pk)
                if otra.exists():
                    errores.append(f"El lote {lote.codigo} ya está asociado a la operación {otra.first().codigo}.")
            if errores:
                raise serializers.ValidationError({"lotes": errores})
        if attrs.get("origen", "x").strip().lower() == attrs.get("destino", "y").strip().lower():
            raise serializers.ValidationError({"destino": "El destino debe ser distinto del origen."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        lotes = validated_data.pop("lotes")
        op = OperacionTransporte.objects.create(
            codigo=generar_codigo(OperacionTransporte, "OT"), creado_por=self.context["request"].user, **validated_data
        )
        op.lotes.set(lotes)
        return op


class FechaEventoSerializer(serializers.Serializer):
    fecha_hora = serializers.DateTimeField(required=False, allow_null=True)
    motivo = serializers.CharField(required=False, allow_blank=True, max_length=255)


class EntregaSerializer(serializers.Serializer):
    fecha_entrega = serializers.DateTimeField(required=False, allow_null=True)
    receptor_nombre = serializers.CharField(max_length=100)
    receptor_rut = serializers.CharField(max_length=12, required=False, allow_blank=True)
    observaciones = serializers.CharField(max_length=500, required=False, allow_blank=True)

    def validate_receptor_nombre(self, v):
        if len(v.strip()) < 3:
            raise serializers.ValidationError("Indique el nombre de quien recibe.")
        return v

    def validate_receptor_rut(self, v):
        if v:
            validar_rut(v)
            return normalizar_rut(v)
        return v


class CertificadoSerializer(serializers.ModelSerializer):
    operacion_codigo = serializers.CharField(source="operacion.codigo", read_only=True)
    cliente_nombre = serializers.CharField(source="operacion.cliente.razon_social", read_only=True)
    emitido_por_nombre = serializers.SerializerMethodField()

    class Meta:
        model = Certificado
        fields = ["id", "codigo", "operacion", "operacion_codigo", "cliente_nombre", "emitido_por_nombre",
                  "emitido_en", "contenido", "hash_contenido", "hash_pdf"]

    def get_emitido_por_nombre(self, obj):
        return obj.emitido_por.get_full_name() or obj.emitido_por.username
