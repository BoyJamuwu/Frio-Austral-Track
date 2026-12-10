"""Manejador global de errores: toda respuesta de error es JSON con la forma

    {"mensaje": "texto para el usuario", "errores": {campo: [mensajes]}}

y nunca expone trazas internas (OWASP A05/A09)."""
import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError, RestrictedError
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("frio_austral")


class ConflictoNegocio(APIException):
    """Operación válida en forma pero no permitida por el estado actual (409)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "La operación no está permitida en el estado actual del registro."
    default_code = "conflicto"


def _primer_mensaje(errores):
    if isinstance(errores, dict):
        for valor in errores.values():
            return _primer_mensaje(valor)
    if isinstance(errores, (list, tuple)) and errores:
        return _primer_mensaje(errores[0])
    return str(errores)


def manejador_excepciones(exc, context):
    if isinstance(exc, DjangoValidationError):
        exc = ValidationError(exc.message_dict if hasattr(exc, "error_dict") else exc.messages)
    elif isinstance(exc, (ProtectedError, RestrictedError)):
        exc = ConflictoNegocio(
            "No se puede eliminar: el registro está asociado a operaciones existentes. "
            "Puede desactivarlo o cambiar su estado en su lugar."
        )
    elif isinstance(exc, IntegrityError):
        logger.warning("IntegrityError: %s", exc)
        exc = ConflictoNegocio("El registro entra en conflicto con datos existentes (valor duplicado o relación inválida).")

    respuesta = exception_handler(exc, context)
    if respuesta is None:
        logger.exception("Error no controlado en %s", context.get("view"))
        return Response(
            {"mensaje": "Ocurrió un error interno. Intente nuevamente o contacte al administrador."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    datos = respuesta.data
    if isinstance(exc, ValidationError):
        errores = datos if isinstance(datos, dict) else {"non_field_errors": datos}
        cuerpo = {"mensaje": _primer_mensaje(errores), "errores": errores}
    elif isinstance(datos, dict) and "detail" in datos:
        cuerpo = {"mensaje": str(datos["detail"])}
        if "code" in datos:
            cuerpo["codigo"] = datos["code"]
    else:
        cuerpo = {"mensaje": _primer_mensaje(datos), "errores": datos}
    respuesta.data = cuerpo
    return respuesta


def error_404(request, exception=None):
    """Ruta inexistente: respuesta JSON genérica, sin listar las rutas de la API (E-02)."""
    from django.http import JsonResponse
    return JsonResponse({"mensaje": "Recurso no encontrado."}, status=404)


def error_500(request):
    """Error interno: se registra en el log del servidor y al cliente sólo se le informa el error (E-02)."""
    from django.http import JsonResponse
    return JsonResponse({"mensaje": "Ocurrió un error interno. Intente nuevamente más tarde."}, status=500)
