from django.contrib import admin

from .models import CambioEstadoViaje, Carga, Ruta, Viaje

admin.site.register(Ruta)
admin.site.register(Carga)


@admin.register(Viaje)
class ViajeAdmin(admin.ModelAdmin):
    list_display = ("codigo", "camion", "conductor", "ruta", "salida_programada", "estado")
    list_filter = ("estado", "ruta__sede")


@admin.register(CambioEstadoViaje)
class CambioEstadoViajeAdmin(admin.ModelAdmin):
    list_display = ("viaje", "estado_anterior", "estado_nuevo", "fecha_hora", "usuario")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
