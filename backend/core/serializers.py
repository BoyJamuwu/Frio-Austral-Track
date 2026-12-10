from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Camion, Cliente, Conductor, Rol, Sede, Usuario
from .validadores import normalizar_rut


class MayusculasMixin:
    """Normaliza a mayúsculas (y sin espacios extremos) ciertos campos ANTES de
    validarlos, para que la unicidad no dependa de mayúsculas/minúsculas."""

    campos_mayusculas = ("codigo",)
    quitar = ""

    def to_internal_value(self, data):
        if hasattr(data, "get"):
            data = data.dict() if hasattr(data, "dict") else dict(data)
            for campo in self.campos_mayusculas:
                if isinstance(data.get(campo), str):
                    valor = data[campo].strip().upper()
                    for caracter in self.quitar:
                        valor = valor.replace(caracter, "")
                    data[campo] = valor
        return super().to_internal_value(data)


# ---------------------------------------------------------------------------
# Autenticación
# ---------------------------------------------------------------------------
class PerfilSerializer(serializers.ModelSerializer):
    rol_nombre = serializers.CharField(source="get_rol_display", read_only=True)
    nombre_completo = serializers.SerializerMethodField()
    conductor_id = serializers.SerializerMethodField()
    cliente_id = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = [
            "id", "username", "email", "first_name", "last_name", "nombre_completo",
            "rol", "rol_nombre", "conductor_id", "cliente_id",
        ]

    def get_nombre_completo(self, obj):
        return obj.get_full_name() or obj.username

    def get_conductor_id(self, obj):
        return getattr(getattr(obj, "conductor", None), "id", None)

    def get_cliente_id(self, obj):
        return getattr(getattr(obj, "cliente", None), "id", None)


class LoginSerializer(TokenObtainPairSerializer):
    """Agrega el rol al token y devuelve el perfil junto con los tokens."""

    default_error_messages = {
        "no_active_account": "Usuario o contraseña incorrectos, o la cuenta está desactivada."
    }

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["rol"] = user.rol
        return token

    def validate(self, attrs):
        datos = super().validate(attrs)
        datos["usuario"] = PerfilSerializer(self.user).data
        return datos


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class CambiarPasswordSerializer(serializers.Serializer):
    password_actual = serializers.CharField(write_only=True)
    password_nueva = serializers.CharField(write_only=True)

    def validate_password_actual(self, valor):
        if not self.context["request"].user.check_password(valor):
            raise serializers.ValidationError("La contraseña actual no es correcta.")
        return valor

    def validate(self, attrs):
        try:
            password_validation.validate_password(attrs["password_nueva"], self.context["request"].user)
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password_nueva": list(e.messages)})
        return attrs


# ---------------------------------------------------------------------------
# Usuarios (sólo Administrador)
# ---------------------------------------------------------------------------
class UsuarioSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, style={"input_type": "password"})
    rol_nombre = serializers.CharField(source="get_rol_display", read_only=True)

    class Meta:
        model = Usuario
        fields = [
            "id", "username", "email", "first_name", "last_name", "rol", "rol_nombre",
            "is_active", "last_login", "date_joined", "password",
        ]
        read_only_fields = ["last_login", "date_joined"]

    def validate(self, attrs):
        if self.instance is None and not attrs.get("password"):
            raise serializers.ValidationError({"password": "La contraseña es obligatoria al crear un usuario."})
        if attrs.get("password"):
            candidato = Usuario(**{k: v for k, v in attrs.items() if k != "password"})
            try:
                password_validation.validate_password(attrs["password"], candidato)
            except DjangoValidationError as e:
                raise serializers.ValidationError({"password": list(e.messages)})
        solicitante = self.context["request"].user
        if self.instance and self.instance.pk == solicitante.pk:
            if attrs.get("is_active") is False:
                raise serializers.ValidationError({"is_active": "No puede desactivar su propia cuenta."})
            if attrs.get("rol") and attrs["rol"] != solicitante.rol:
                raise serializers.ValidationError({"rol": "No puede cambiar su propio rol."})
        if self.instance and attrs.get("rol") and attrs["rol"] != self.instance.rol:
            if hasattr(self.instance, "conductor") or hasattr(self.instance, "cliente"):
                raise serializers.ValidationError(
                    {"rol": "El usuario está vinculado a una ficha de conductor o cliente; no se puede cambiar su rol."}
                )
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        usuario = Usuario(**validated_data)
        usuario.set_password(password)
        usuario.save()
        return usuario

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for campo, valor in validated_data.items():
            setattr(instance, campo, valor)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


# ---------------------------------------------------------------------------
# Registros maestros
# ---------------------------------------------------------------------------
class SedeSerializer(MayusculasMixin, serializers.ModelSerializer):
    class Meta:
        model = Sede
        fields = ["id", "codigo", "nombre", "direccion", "activa"]


class RutMixin:
    def validate_rut(self, valor):
        return normalizar_rut(valor)


class ConductorSerializer(RutMixin, serializers.ModelSerializer):
    sede_nombre = serializers.CharField(source="sede.nombre", read_only=True)
    usuario_username = serializers.CharField(source="usuario.username", read_only=True)
    disponibilidad_nombre = serializers.CharField(source="get_disponibilidad_display", read_only=True)

    class Meta:
        model = Conductor
        fields = [
            "id", "usuario", "usuario_username", "rut", "nombre", "telefono",
            "licencia_numero", "licencia_clase", "licencia_vencimiento",
            "sede", "sede_nombre", "disponibilidad", "disponibilidad_nombre",
        ]

    def validate_usuario(self, usuario):
        if usuario.rol != Rol.CONDUCTOR:
            raise serializers.ValidationError("El usuario vinculado debe tener rol Conductor.")
        return usuario

    def validate_sede(self, sede):
        if not sede.activa:
            raise serializers.ValidationError("La sede seleccionada está inactiva.")
        return sede


class CamionSerializer(MayusculasMixin, serializers.ModelSerializer):
    campos_mayusculas = ("patente",)
    quitar = "- ."

    sede_nombre = serializers.CharField(source="sede.nombre", read_only=True)
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    conductor_asignado_nombre = serializers.CharField(source="conductor_asignado.nombre", read_only=True, default=None)

    class Meta:
        model = Camion
        fields = [
            "id", "patente", "marca", "modelo", "anio", "capacidad_kg", "sede", "sede_nombre",
            "estado", "estado_nombre", "conductor_asignado", "conductor_asignado_nombre",
        ]


    def validate_capacidad_kg(self, valor):
        if valor > 40000:
            raise serializers.ValidationError("La capacidad no puede superar 40.000 kg.")
        return valor

    def validate(self, attrs):
        from logistica.models import Viaje  # importación diferida para evitar ciclos

        if self.instance is not None:
            nuevo_estado = attrs.get("estado", self.instance.estado)
            en_curso = Viaje.objects.filter(camion=self.instance, estado=Viaje.Estado.EN_CURSO).exists()
            if en_curso and nuevo_estado != Camion.Estado.EN_RUTA:
                raise serializers.ValidationError(
                    {"estado": "El camión tiene un viaje en curso; su estado se actualizará al finalizar el viaje."}
                )
            capacidad = attrs.get("capacidad_kg")
            if capacidad is not None:
                from django.db.models import Sum

                maximo = (
                    Viaje.objects.filter(camion=self.instance, estado=Viaje.Estado.PROGRAMADO)
                    .annotate(total=Sum("cargas__peso_kg"))
                    .order_by("-total")
                    .values_list("total", flat=True)
                    .first()
                )
                if maximo and capacidad < maximo:
                    raise serializers.ValidationError(
                        {"capacidad_kg": f"Hay viajes programados con {maximo} kg asignados; la capacidad no puede ser menor."}
                    )
        if attrs.get("estado") == Camion.Estado.EN_RUTA and (
            self.instance is None or self.instance.estado != Camion.Estado.EN_RUTA
        ):
            raise serializers.ValidationError(
                {"estado": "El estado 'En ruta' lo asigna el sistema al iniciar un viaje."}
            )
        return attrs


class ClienteSerializer(RutMixin, serializers.ModelSerializer):
    usuario_username = serializers.CharField(source="usuario.username", read_only=True, default=None)

    class Meta:
        model = Cliente
        fields = [
            "id", "usuario", "usuario_username", "rut", "razon_social", "giro", "email",
            "telefono", "direccion", "ciudad", "activo",
        ]

    def validate_usuario(self, usuario):
        if usuario and usuario.rol != Rol.CLIENTE:
            raise serializers.ValidationError("El usuario vinculado debe tener rol Cliente.")
        return usuario
