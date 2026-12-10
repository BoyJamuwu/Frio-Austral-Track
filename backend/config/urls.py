from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),  # sólo soporte técnico; los usuarios operan desde React
    path("api/", include("core.urls")),
    path("api/logistica/", include("logistica.urls")),
    path("api/monitoreo/", include("monitoreo.urls")),
    path("api/trazabilidad/", include("trazabilidad.urls")),
]

# E-02: las rutas inexistentes y los errores internos responden JSON genérico, sin detalles.
handler404 = "core.excepciones.error_404"
handler500 = "core.excepciones.error_500"
