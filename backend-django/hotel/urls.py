"""URLs de l'app hotel : CRUD + disponibilité + proxy agent."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"chambres", views.ChambreViewSet, basename="chambre")
router.register(r"clients", views.ClientViewSet, basename="client")
router.register(r"reservations", views.ReservationViewSet, basename="reservation")
router.register(r"paiements", views.PaiementViewSet, basename="paiement")
router.register(r"services", views.ServiceViewSet, basename="service")

urlpatterns = [
    path("", include(router.urls)),
    path("agent/chat/", views.agent_chat, name="agent-chat"),
    path("agent/chat/stream/", views.agent_chat_stream, name="agent-chat-stream"),
    path("agent/health/", views.agent_health, name="agent-health"),
]
