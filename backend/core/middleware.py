"""Cabeceras de seguridad adicionales para todas las respuestas de la API (E-02, OWASP A02:2025)."""


class CabecerasSeguridad:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        # La API sólo entrega JSON y PDF: no necesita cargar scripts, estilos ni marcos.
        respuesta.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        respuesta.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
        return respuesta
