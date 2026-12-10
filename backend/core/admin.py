from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Camion, Cliente, Conductor, Sede, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ("username", "email", "rol", "is_active")
    list_filter = ("rol", "is_active")
    fieldsets = UserAdmin.fieldsets + (("Rol de negocio", {"fields": ("rol",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Rol de negocio", {"fields": ("email", "rol")}),)


admin.site.register(Sede)
admin.site.register(Camion)
admin.site.register(Conductor)
admin.site.register(Cliente)
