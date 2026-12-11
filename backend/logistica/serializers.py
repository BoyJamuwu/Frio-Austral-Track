from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from core.excepciones import ConflictoNegocio
from core.serializers import MayusculasMixin
from core.utilidades import generar_codigo

from . import servicios
from .models import CambioEstadoViaje, Carga, Ruta, Viaje


class RutaSerializer(MayusculasMixin, serializers.ModelSerializer):
    sede_nombre = serializers.CharField(source="sede.nombre", read_only=True)

    class Meta:
        model = Ruta
        fields = [
            "id", "codigo", "sede", "sede_nombre", "origen", "destino", "distancia_km",
            "duracion_estimada_min", "descripcion", "activa", "origen_lat", "origen_lng", "destino_lat", "destino_lng",
        ]

    def validate(self, attrs):
        origen = attrs.get("origen", getattr(self.instance, "origen", ""))
        destino = attrs.get("destino", getattr(self.instance, "destino", ""))
        if origen.strip().lower() == destino.strip().lower():
            raise serializers.ValidationError({"destino": "El destino debe ser distinto del origen."})
        for punto in ("origen", "destino"):
            # Si cambia el nombre y no se envían coordenadas nuevas, se recalculan al guardar.
            if self.instance and attrs.get(punto, getattr(self.instance, punto)) != getattr(self.instance, punto) \
                    and f"{punto}_lat" not in attrs and f"{punto}_lng" not in attrs:
                attrs[f"{punto}_lat"] = attrs[f"{punto}_lng"] = None
            lat, lng = attrs.get(f"{punto}_lat"), attrs.get(f"{punto}_lng")
            if (lat is None) != (lng is None) and (f"{punto}_lat" in attrs or f"{punto}_lng" in attrs):
                raise serializers.ValidationError({f"{punto}_lat": "Indique latitud y longitud juntas (o deje ambas vacías)."})
            if lat is not None and not -90 <= lat <= 90:
                raise serializers.ValidationError({f"{punto}_lat": "La latitud debe estar entre -90 y 90."})
            if lng is not None and not -180 <= lng <= 180:
                raise serializers.ValidationError({f"{punto}_lng": "La longitud debe estar entre -180 y 180."})
        return attrs


class CargaSerializer(serializers.ModelSerializer):
    cliente_nombre = serializers.CharField(source="cliente.razon_social", read_only=True)
    tipo_producto_nombre = serializers.CharField(source="get_tipo_producto_display", read_only=True)
    viaje_codigo = serializers.CharField(source="viaje.codigo", read_only=True, default=None)
    viaje_estado = serializers.CharField(source="viaje.estado", read_only=True, default=None)

    class Meta:
        model = Carga
        fields = [
            "id", "codigo", "viaje", "viaje_codigo", "viaje_estado", "cliente", "cliente_nombre",
            "tipo_producto", "tipo_producto_nombre", "descripcion", "cantidad", "peso_kg",
            "temperatura_min", "temperatura_max", "condiciones_conservacion", "creado_en",
        ]
        # La asignación a viajes se hace desde el viaje (RF-A05), no desde la carga.
        read_only_fields = ["codigo", "viaje", "creado_en"]

    def validate_cliente(self, cliente):
        if not cliente.activo:
            raise serializers.ValidationError("El cliente está inactivo.")
        return cliente

    def validate(self, attrs):
        tmin = attrs.get("temperatura_min", getattr(self.instance, "temperatura_min", -22))
        tmax = attrs.get("temperatura_max", getattr(self.instance, "temperatura_max", -18))
        if tmin >= tmax:
            raise serializers.ValidationError({"temperatura_max": "La temperatura máxima debe ser mayor que la mínima."})
        if not (-40 <= tmin <= 10 and -40 <= tmax <= 10):
            raise serializers.ValidationError({"temperatura_min": "Las temperaturas de conservación deben estar entre -40 y 10 °C."})

        carga = self.instance
        if carga and carga.viaje_id:
            viaje = carga.viaje
            if viaje.estado != Viaje.Estado.PROGRAMADO:
                raise ConflictoNegocio("La carga pertenece a un viaje que ya inició o terminó; no puede modificarse.")
            nuevo_peso = attrs.get("peso_kg", carga.peso_kg)
            total = servicios.peso_asignado(viaje) - carga.peso_kg + nuevo_peso
            if total > viaje.camion.capacidad_kg:
                raise serializers.ValidationError(
                    {"peso_kg": f"Con este peso el viaje {viaje.codigo} sumaría {total} kg y superaría la capacidad del camión ({viaje.camion.capacidad_kg} kg)."}
                )
        return attrs

    def create(self, validated_data):
        validated_data["codigo"] = generar_codigo(Carga, "CG")
        return super().create(validated_data)


class CambioEstadoSerializer(serializers.ModelSerializer):
    usuario_nombre = serializers.SerializerMethodField()

    class Meta:
        model = CambioEstadoViaje
        fields = ["id", "estado_anterior", "estado_nuevo", "fecha_hora", "usuario", "usuario_nombre", "observacion"]

    def get_usuario_nombre(self, obj):
        return obj.usuario.get_full_name() or obj.usuario.username


class ViajeSerializer(serializers.ModelSerializer):
    cargas = serializers.PrimaryKeyRelatedField(many=True, queryset=Carga.objects.all(), required=False)
    cargas_detalle = CargaSerializer(source="cargas", many=True, read_only=True)
    camion_patente = serializers.CharField(source="camion.patente", read_only=True)
    camion_capacidad_kg = serializers.DecimalField(source="camion.capacidad_kg", max_digits=8, decimal_places=2, read_only=True)
    conductor_nombre = serializers.CharField(source="conductor.nombre", read_only=True)
    ruta_detalle = RutaSerializer(source="ruta", read_only=True)
    sede = serializers.IntegerField(source="ruta.sede_id", read_only=True)
    sede_nombre = serializers.CharField(source="ruta.sede.nombre", read_only=True)
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    peso_total_kg = serializers.SerializerMethodField()
    acciones_permitidas = serializers.SerializerMethodField()

    class Meta:
        model = Viaje
        fields = [
            "id", "codigo", "camion", "camion_patente", "camion_capacidad_kg", "conductor", "conductor_nombre",
            "ruta", "ruta_detalle", "sede", "sede_nombre", "salida_programada", "llegada_estimada",
            "estado", "estado_nombre", "inicio_real", "fin_real", "cancelado_en", "motivo_cancelacion",
            "observaciones", "cargas", "cargas_detalle", "peso_total_kg", "acciones_permitidas",
            "creado_en", "actualizado_en",
        ]
        read_only_fields = [
            "codigo", "llegada_estimada", "estado", "inicio_real", "fin_real", "cancelado_en",
            "motivo_cancelacion", "creado_en", "actualizado_en",
        ]

    def get_peso_total_kg(self, obj):
        return float(sum(c.peso_kg for c in obj.cargas.all()))

    def get_acciones_permitidas(self, obj):
        """Acciones de estado que el usuario actual puede ejecutar (orientativo para la interfaz;
        el backend vuelve a validar cada acción)."""
        nombres = {Viaje.Estado.EN_CURSO: "iniciar", Viaje.Estado.FINALIZADO: "finalizar", Viaje.Estado.CANCELADO: "cancelar"}
        request = self.context.get("request")
        rol = getattr(getattr(request, "user", None), "rol", None)
        acciones = [nombres[e] for e in Viaje.TRANSICIONES[obj.estado]]
        if rol == "CONDUCTOR":
            acciones = [a for a in acciones if a != "cancelar"]
        return acciones

    def validate_salida_programada(self, valor):
        if self.instance is None and valor < timezone.now() - timedelta(minutes=5):
            raise serializers.ValidationError("La salida programada no puede estar en el pasado.")
        return valor

    def validate(self, attrs):
        if self.instance is not None and self.instance.estado != Viaje.Estado.PROGRAMADO:
            raise ConflictoNegocio("Sólo se pueden modificar viajes en estado Programado.")
        datos = {
            campo: attrs.get(campo, getattr(self.instance, campo, None))
            for campo in ("camion", "conductor", "ruta", "salida_programada")
        }
        faltantes = [c for c, v in datos.items() if v is None]
        if faltantes:
            raise serializers.ValidationError({c: "Este campo es obligatorio." for c in faltantes})
        cargas = attrs.get("cargas")
        if cargas is None:
            cargas = list(self.instance.cargas.all()) if self.instance else []
        llegada = datos["salida_programada"] + timedelta(minutes=datos["ruta"].duracion_estimada_min)
        servicios.validar_asignacion(
            camion=datos["camion"], conductor=datos["conductor"], ruta=datos["ruta"],
            salida=datos["salida_programada"], llegada=llegada, cargas=cargas, viaje=self.instance,
        )
        attrs["llegada_estimada"] = llegada
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        cargas = validated_data.pop("cargas", [])
        usuario = self.context["request"].user
        viaje = Viaje.objects.create(codigo=generar_codigo(Viaje, "VJ"), creado_por=usuario, **validated_data)
        Carga.objects.filter(pk__in=[c.pk for c in cargas]).update(viaje=viaje)
        servicios.registrar_cambio(viaje, "", Viaje.Estado.PROGRAMADO, usuario, "Viaje programado")
        return viaje

    @transaction.atomic
    def update(self, instance, validated_data):
        cargas = validated_data.pop("cargas", None)
        viaje = super().update(instance, validated_data)
        if cargas is not None:
            viaje.cargas.exclude(pk__in=[c.pk for c in cargas]).update(viaje=None)
            Carga.objects.filter(pk__in=[c.pk for c in cargas]).update(viaje=viaje)
        return viaje


class AccionViajeSerializer(serializers.Serializer):
    observacion = serializers.CharField(required=False, allow_blank=True, max_length=255)
    motivo = serializers.CharField(required=False, allow_blank=True, max_length=255)
