from django.contrib import admin

from .models import AlertaTermica, LecturaTermica, SeguimientoIncidencia, Sensor

admin.site.register(Sensor)


class SoloLectura(admin.ModelAdmin):
    """Lecturas e incidencias históricas no se modifican ni eliminan (RN-B09)."""

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LecturaTermica)
class LecturaAdmin(SoloLectura):
    list_display = ("sensor", "camion", "temperatura", "fecha_hora", "condicion")
    list_filter = ("condicion",)


@admin.register(AlertaTermica)
class AlertaAdmin(SoloLectura):
    list_display = ("codigo", "camion", "fecha_alerta", "estado", "riesgo_perdida")


admin.site.register(SeguimientoIncidencia, SoloLectura)
