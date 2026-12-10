from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("productos", views.ProductoViewSet, basename="producto")
router.register("lotes", views.LoteViewSet, basename="lote")
router.register("operaciones", views.OperacionViewSet, basename="operacion")
router.register("certificados", views.CertificadoViewSet, basename="certificado")

urlpatterns = [
    path("verificar/<str:codigo>/", views.VerificarCertificadoView.as_view(), name="verificar-certificado"),
    path("dashboard/", views.DashboardTrazabilidadView.as_view(), name="dashboard-trazabilidad"),
] + router.urls
