"""Control de acceso por rol (denegar por defecto).

Cada vista declara qué roles pueden leer (`roles_lectura`), cuáles pueden
escribir (`roles_escritura`) y, opcionalmente, reglas por acción
(`roles_por_accion`). El filtrado por propietario (conductor o cliente) se hace
en `get_queryset`, de modo que un recurso ajeno responde 404 y no se filtra su
existencia (protección contra IDOR, OWASP A01).
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Rol

INTERNOS = (Rol.ADMIN, Rol.OPERACIONES, Rol.CALIDAD)
TODOS = tuple(Rol.values)


class PermisoPorRol(BasePermission):
    message = "No tiene permisos para realizar esta acción con su rol."

    def has_permission(self, request, view):
        usuario = request.user
        if not usuario or not usuario.is_authenticated or not usuario.is_active:
            return False
        if request.method.lower() not in [m.lower() for m in getattr(view, "allowed_methods", [])]:
            return True  # se responde 405 (método no permitido) en vez de 403
        accion = getattr(view, "action", None)
        por_accion = getattr(view, "roles_por_accion", {}) or {}
        if accion in por_accion:
            return usuario.rol in por_accion[accion]
        if request.method in SAFE_METHODS:
            return usuario.rol in getattr(view, "roles_lectura", ())
        return usuario.rol in getattr(view, "roles_escritura", ())


class ViewSetConRoles:
    """Mixin: aplica PermisoPorRol a cualquier ViewSet."""

    permission_classes = [PermisoPorRol]
    roles_lectura = ()
    roles_escritura = ()
    roles_por_accion = {}
