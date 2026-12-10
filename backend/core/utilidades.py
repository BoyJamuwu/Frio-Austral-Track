import secrets

from django.utils import timezone


def generar_codigo(modelo, prefijo: str, campo: str = "codigo") -> str:
    """Código legible y único, p. ej. VJ-2612-3F9A1C."""
    while True:
        codigo = f"{prefijo}-{timezone.localtime():%y%m}-{secrets.token_hex(3).upper()}"
        if not modelo.objects.filter(**{campo: codigo}).exists():
            return codigo
