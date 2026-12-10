from django.contrib import admin

from .models import Certificado, EvaluacionTermica, LecturaOperacion, Lote, OperacionTransporte, Producto

admin.site.register(Producto)
admin.site.register(Lote)
admin.site.register(OperacionTransporte)


class SoloLectura(admin.ModelAdmin):
    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Certificado)
class CertificadoAdmin(SoloLectura):
    list_display = ("codigo", "operacion", "emitido_en")
    exclude = ("pdf",)


admin.site.register(LecturaOperacion, SoloLectura)
admin.site.register(EvaluacionTermica, SoloLectura)
