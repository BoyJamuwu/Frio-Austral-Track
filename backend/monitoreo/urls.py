from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("sensores", views.SensorViewSet, basename="sensor")
router.register("lecturas", views.LecturaViewSet, basename="lectura")
router.register("alertas", views.AlertaViewSet, basename="alerta")

urlpatterns = [
    path("estado-camiones/", views.EstadoCamionesView.as_view(), name="estado-camiones"),
    path("camiones/<int:pk>/", views.DetalleCamionView.as_view(), name="detalle-camion"),
    path("dashboard/", views.DashboardMonitoreoView.as_view(), name="dashboard-monitoreo"),
] + router.urls
