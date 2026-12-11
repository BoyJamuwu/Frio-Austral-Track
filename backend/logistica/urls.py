from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("rutas", views.RutaViewSet, basename="ruta")
router.register("viajes", views.ViajeViewSet, basename="viaje")
router.register("cargas", views.CargaViewSet, basename="carga")

urlpatterns = [
    path("dashboard/", views.DashboardLogisticaView.as_view(), name="dashboard-logistica"),
    path("mi-panel/", views.MiPanelView.as_view(), name="mi-panel"),
] + router.urls
