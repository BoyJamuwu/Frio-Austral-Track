from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("usuarios", views.UsuarioViewSet, basename="usuario")
router.register("sedes", views.SedeViewSet, basename="sede")
router.register("camiones", views.CamionViewSet, basename="camion")
router.register("conductores", views.ConductorViewSet, basename="conductor")
router.register("clientes", views.ClienteViewSet, basename="cliente")

urlpatterns = [
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/refresh/", views.RefrescarTokenView.as_view(), name="refresh"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/me/", views.PerfilView.as_view(), name="perfil"),
    path("auth/cambiar-password/", views.CambiarPasswordView.as_view(), name="cambiar-password"),
    path("salud/", views.estado_api, name="salud"),
    path("catalogos/", views.catalogos, name="catalogos"),
] + router.urls
