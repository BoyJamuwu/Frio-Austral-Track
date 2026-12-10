from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import Camion, Cliente, Conductor, Rol, Sede, Usuario
from .permisos import INTERNOS, TODOS, ViewSetConRoles
from .serializers import (
    CambiarPasswordSerializer,
    CamionSerializer,
    ClienteSerializer,
    ConductorSerializer,
    LoginSerializer,
    LogoutSerializer,
    PerfilSerializer,
    SedeSerializer,
    UsuarioSerializer,
)


# ---------------------------------------------------------------------------
# Autenticación JWT
# ---------------------------------------------------------------------------
class LoginView(TokenObtainPairView):
    """POST /api/auth/login/  {username, password} -> {access, refresh, usuario}"""

    serializer_class = LoginSerializer
    throttle_scope = "login"

    def get_throttles(self):
        from rest_framework.throttling import ScopedRateThrottle

        return [ScopedRateThrottle()]


class RefrescarTokenView(TokenRefreshView):
    """POST /api/auth/refresh/  {refresh} -> {access, refresh} (rotación + lista negra)."""


class LogoutView(APIView):
    """POST /api/auth/logout/  {refresh}: invalida el refresh token (lista negra)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            if str(token.get("user_id")) != str(request.user.pk):
                return Response({"mensaje": "El token no pertenece a la sesión actual."}, status=status.HTTP_400_BAD_REQUEST)
            token.blacklist()
        except TokenError:
            return Response({"mensaje": "Token inválido o ya revocado."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"mensaje": "Sesión cerrada correctamente."}, status=status.HTTP_200_OK)


class PerfilView(APIView):
    """GET /api/auth/me/: datos del usuario autenticado."""

    def get(self, request):
        return Response(PerfilSerializer(request.user).data)


class CambiarPasswordView(APIView):
    def post(self, request):
        serializer = CambiarPasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["password_nueva"])
        request.user.save(update_fields=["password"])
        return Response({"mensaje": "Contraseña actualizada. Vuelva a iniciar sesión."})


@api_view(["GET"])
@permission_classes([AllowAny])
def estado_api(request):
    """GET /api/salud/: comprobación pública de que la API responde."""
    return Response({"estado": "ok", "servicio": "Frío-Austral Track API", "version": "1.0"})


@api_view(["GET"])
def catalogos(request):
    """Listas de valores (choices) para poblar formularios en el frontend."""
    from logistica.models import Carga, Viaje
    from monitoreo.models import AlertaTermica, Sensor
    from trazabilidad.models import OperacionTransporte, Producto

    def opciones(choices):
        return [{"valor": v, "nombre": n} for v, n in choices]

    return Response({
        "roles": opciones(Rol.choices),
        "estados_camion": opciones(Camion.Estado.choices),
        "disponibilidad_conductor": opciones(Conductor.Disponibilidad.choices),
        "estados_viaje": opciones(Viaje.Estado.choices),
        "tipos_producto": opciones(Carga.TipoProducto.choices),
        "estados_sensor": opciones(Sensor.Estado.choices),
        "estados_incidencia": opciones(AlertaTermica.Estado.choices),
        "estados_operacion": opciones(OperacionTransporte.Estado.choices),
        "estados_cumplimiento": opciones(OperacionTransporte.Cumplimiento.choices),
        "tipos_producto_trazabilidad": opciones(Producto.Tipo.choices),
    })


# ---------------------------------------------------------------------------
# Registros maestros
# ---------------------------------------------------------------------------
class UsuarioViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    """Gestión de usuarios y roles (sólo Administrador). No se eliminan: se desactivan."""

    serializer_class = UsuarioSerializer
    # Operaciones y Calidad sólo pueden LISTAR cuentas de conductores y clientes
    # (para vincularlas a sus fichas); únicamente el Administrador las gestiona.
    roles_lectura = (Rol.ADMIN, Rol.OPERACIONES, Rol.CALIDAD)
    roles_escritura = (Rol.ADMIN,)

    def get_queryset(self):
        qs = Usuario.objects.all()
        rol = self.request.user.rol
        if rol == Rol.OPERACIONES:
            qs = qs.filter(rol=Rol.CONDUCTOR, is_active=True)
        elif rol == Rol.CALIDAD:
            qs = qs.filter(rol=Rol.CLIENTE, is_active=True)
        return qs
    http_method_names = ["get", "post", "put", "patch", "head", "options"]
    filterset_fields = ["rol", "is_active"]
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["username", "rol", "date_joined"]


class SedeViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    queryset = Sede.objects.all()
    serializer_class = SedeSerializer
    roles_lectura = INTERNOS + (Rol.CONDUCTOR,)
    roles_escritura = (Rol.ADMIN,)
    filterset_fields = ["activa"]
    search_fields = ["nombre", "codigo"]


class CamionViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = CamionSerializer
    roles_lectura = INTERNOS + (Rol.CONDUCTOR,)
    roles_escritura = (Rol.ADMIN, Rol.OPERACIONES)
    filterset_fields = ["sede", "estado", "conductor_asignado"]
    search_fields = ["patente", "marca", "modelo"]
    ordering_fields = ["patente", "capacidad_kg", "estado"]

    def get_queryset(self):
        qs = Camion.objects.select_related("sede", "conductor_asignado")
        usuario = self.request.user
        if usuario.rol == Rol.CONDUCTOR:
            # Sólo el camión asignado o los camiones de sus propios viajes.
            qs = qs.filter(
                Q(conductor_asignado__usuario=usuario) | Q(viajes__conductor__usuario=usuario)
            ).distinct()
        return qs


class ConductorViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = ConductorSerializer
    roles_lectura = (Rol.ADMIN, Rol.OPERACIONES, Rol.CONDUCTOR)
    roles_escritura = (Rol.ADMIN, Rol.OPERACIONES)
    filterset_fields = ["sede", "disponibilidad"]
    search_fields = ["nombre", "rut", "licencia_numero"]
    ordering_fields = ["nombre", "licencia_vencimiento"]

    def get_queryset(self):
        qs = Conductor.objects.select_related("sede", "usuario")
        if self.request.user.rol == Rol.CONDUCTOR:
            qs = qs.filter(usuario=self.request.user)
        return qs


class ClienteViewSet(ViewSetConRoles, viewsets.ModelViewSet):
    serializer_class = ClienteSerializer
    roles_lectura = TODOS
    roles_escritura = (Rol.ADMIN, Rol.CALIDAD)
    filterset_fields = ["activo", "ciudad"]
    search_fields = ["razon_social", "rut", "email"]
    ordering_fields = ["razon_social", "rut"]

    def get_queryset(self):
        qs = Cliente.objects.select_related("usuario")
        if self.request.user.rol == Rol.CLIENTE:
            qs = qs.filter(usuario=self.request.user)
        elif self.request.user.rol == Rol.CONDUCTOR:
            qs = qs.filter(cargas__viaje__conductor__usuario=self.request.user).distinct()
        return qs
