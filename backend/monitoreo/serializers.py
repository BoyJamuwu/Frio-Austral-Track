from django.conf import settings
from rest_framework import serializers

from core.models import Rol
from core.serializers import MayusculasMixin

from . import servicios
from .models import AlertaTermica, LecturaTermica, SeguimientoIncidencia, Sensor

CFG = settings.CADENA_FRIO


class SensorSerializer(MayusculasMixin, serializers.ModelSerializer):
    camion_patente = serializers.CharField(source="camion.patente", read_only=True, default=None)
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    disponible = serializers.BooleanField(read_only=True)
    ultima_lectura = serializers.SerializerMethodField()

    class Meta:
        model = Sensor
        fields = [
            "id", "codigo", "modelo", "camion", "camion_patente", "estado", "estado_nombre",
            "disponible", "fecha_instalacion", "observaciones", "ultima_lectura",
        ]

    def get_ultima_lectura(self, obj):
        lectura = obj.lecturas.order_by("-fecha_hora").first()
        if not lectura:
            return None
        return {"temperatura": float(lectura.temperatura), "fecha_hora": lectura.fecha_hora, "condicion": lectura.condicion}

    def validate(self, attrs):
        sensor = self.instance
        if sensor is not None and "camion" in attrs and attrs["camion"] != sensor.camion:
            if sensor.alertas.filter(anomalia_activa=True).exists():
                raise serializers.ValidationError(
                    {"camion": "El sensor tiene una anomalía térmica activa; no puede reasignarse hasta que termine."}
                )
        return attrs


class LecturaSerializer(serializers.ModelSerializer):
    sensor_codigo = serializers.CharField(source="sensor.codigo", read_only=True)
    camion_patente = serializers.CharField(source="camion.patente", read_only=True)
    sede_nombre = serializers.CharField(source="camion.sede.nombre", read_only=True)
    condicion_nombre = serializers.CharField(source="get_condicion_display", read_only=True)
    # La app web envía desde_sensor=true cuando la lectura llegó del ESP32 por Bluetooth.
    desde_sensor = serializers.BooleanField(write_only=True, required=False, default=False)

    class Meta:
        model = LecturaTermica
        fields = [
            "id", "sensor", "sensor_codigo", "camion", "camion_patente", "sede_nombre", "temperatura", "humedad",
            "latitud", "longitud", "fecha_hora", "condicion", "condicion_nombre", "simulada", "desde_sensor", "registrada_en",
        ]
        read_only_fields = ["camion", "condicion", "simulada", "registrada_en"]

    def validate_temperatura(self, valor):
        # RN-B03: temperatura válida (dentro del rango físico del sensor).
        if not CFG["LIMITE_FISICO_MIN"] <= float(valor) <= CFG["LIMITE_FISICO_MAX"]:
            raise serializers.ValidationError(
                f"Temperatura fuera del rango físico del sensor ({CFG['LIMITE_FISICO_MIN']} a {CFG['LIMITE_FISICO_MAX']} °C)."
            )
        return valor

    def validate_humedad(self, valor):
        # E-01: la humedad relativa sólo puede estar entre 0 y 100 % (CP-04 d).
        if valor is not None and not 0 <= float(valor) <= 100:
            raise serializers.ValidationError("La humedad relativa debe estar entre 0 y 100 %.")
        return valor

    def validate(self, attrs):
        if (attrs.get("latitud") is None) != (attrs.get("longitud") is None):
            raise serializers.ValidationError({"latitud": "Envíe latitud y longitud juntas, o ninguna."})
        return attrs

    def validate_sensor(self, sensor):
        usuario = self.context["request"].user
        if usuario.rol == Rol.CONDUCTOR:
            # RN-B09: el conductor sólo registra lecturas del vehículo que tiene asignado.
            camion = sensor.camion
            if not camion or not camion.conductor_asignado or camion.conductor_asignado.usuario_id != usuario.pk:
                raise serializers.ValidationError("Sólo puede registrar lecturas de sensores del vehículo que tiene asignado.")
        return sensor

    def create(self, validated_data):
        lectura, resultado = servicios.registrar_lectura(
            sensor_id=validated_data["sensor"].pk, temperatura=validated_data["temperatura"],
            humedad=validated_data.get("humedad"), fecha_hora=validated_data["fecha_hora"],
            latitud=validated_data.get("latitud"), longitud=validated_data.get("longitud"),
            usuario=self.context["request"].user, simulada=not validated_data.get("desde_sensor", False),
        )
        self.resultado = resultado
        return lectura


class SimulacionSerializer(serializers.Serializer):
    sensor = serializers.PrimaryKeyRelatedField(queryset=Sensor.objects.select_related("camion__conductor_asignado"))
    escenario = serializers.ChoiceField(choices=list(servicios.ESCENARIOS))
    cantidad = serializers.IntegerField(min_value=1, max_value=288)
    inicio = serializers.DateTimeField(required=False, allow_null=True)

    validate_sensor = LecturaSerializer.validate_sensor


class SeguimientoSerializer(serializers.ModelSerializer):
    usuario_nombre = serializers.SerializerMethodField()
    tipo_nombre = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model = SeguimientoIncidencia
        fields = ["id", "tipo", "tipo_nombre", "texto", "usuario", "usuario_nombre", "fecha_hora"]
        read_only_fields = ["usuario", "fecha_hora"]

    def get_usuario_nombre(self, obj):
        if obj.usuario is None:
            return "Sistema"
        return obj.usuario.get_full_name() or obj.usuario.username

    def validate_tipo(self, valor):
        if valor == SeguimientoIncidencia.Tipo.CAMBIO_ESTADO:
            raise serializers.ValidationError("Los cambios de estado se registran automáticamente.")
        return valor

    def validate_texto(self, valor):
        valor = valor.strip()
        if len(valor) < 5:
            raise serializers.ValidationError("Describa la observación o acción (mínimo 5 caracteres).")
        return valor


class AlertaSerializer(serializers.ModelSerializer):
    camion_patente = serializers.CharField(source="camion.patente", read_only=True)
    sede_nombre = serializers.CharField(source="camion.sede.nombre", read_only=True)
    sensor_codigo = serializers.CharField(source="sensor.codigo", read_only=True)
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    conductor_nombre = serializers.CharField(source="camion.conductor_asignado.nombre", read_only=True, default=None)
    seguimientos = SeguimientoSerializer(many=True, read_only=True)

    class Meta:
        model = AlertaTermica
        fields = [
            "id", "codigo", "camion", "camion_patente", "sede_nombre", "sensor", "sensor_codigo", "conductor_nombre",
            "inicio_anomalia", "fecha_alerta", "fin_anomalia", "anomalia_activa", "temperatura_maxima",
            "minutos_sobre_umbral", "riesgo_perdida", "fecha_riesgo_perdida", "estado", "estado_nombre",
            "acciones_correctivas", "atendida_en", "resuelta_en", "creada_en", "seguimientos",
        ]
        read_only_fields = fields


class ResolverSerializer(serializers.Serializer):
    acciones_correctivas = serializers.CharField(required=False, allow_blank=True, max_length=2000)
