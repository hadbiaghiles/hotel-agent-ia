"""ViewSets métier + proxy BFF vers le microservice FastAPI + LangGraph."""
from datetime import datetime

import httpx
from django.conf import settings
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Chambre, Client, Paiement, Reservation, Service
from .permissions import IsAdminOrReadOnly, est_admin
from .serializers import (
    ChambreSerializer,
    ClientSerializer,
    PaiementSerializer,
    ReservationSerializer,
    ServiceSerializer,
)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    """GET /api/auth/me/ : utilisateur connecté et son rôle réel.

    Le rôle vient des groupes Django (Admin / superuser -> « Admin », sinon
    « Reader »), pas du nom d'utilisateur : le frontend s'en sert pour
    l'affichage, Django restant seul juge des autorisations (403).
    """
    return Response(
        {
            "username": request.user.get_username(),
            "role": "Admin" if est_admin(request.user) else "Reader",
        }
    )


class ChambreViewSet(viewsets.ModelViewSet):
    queryset = Chambre.objects.all()
    serializer_class = ChambreSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["type", "statut"]
    search_fields = ["numero"]
    ordering_fields = ["numero", "prix_nuit", "capacite"]

    @action(detail=False, methods=["get"], url_path="disponibles")
    def disponibles(self, request):
        """GET /api/chambres/disponibles/?arrivee=YYYY-MM-DD&depart=YYYY-MM-DD[&type=Standard]

        Retourne les chambres au statut « libre », sans réservation
        confirmée chevauchante sur la période demandée.
        """
        arrivee_s = request.query_params.get("arrivee")
        depart_s = request.query_params.get("depart")
        if not arrivee_s or not depart_s:
            return Response(
                {"detail": "Paramètres obligatoires : arrivee et depart (format YYYY-MM-DD)."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            arrivee = datetime.strptime(arrivee_s, "%Y-%m-%d").date()
            depart = datetime.strptime(depart_s, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                {"detail": "Dates invalides : utilisez le format YYYY-MM-DD."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if depart <= arrivee:
            return Response(
                {"detail": "La date de départ doit être après la date d'arrivée."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        occupees = Reservation.objects.filter(
            statut=Reservation.Statut.CONFIRMEE,
            date_arrivee__lt=depart,
            date_depart__gt=arrivee,
        ).values_list("chambre_id", flat=True)
        qs = Chambre.objects.filter(statut=Chambre.Statut.LIBRE).exclude(pk__in=occupees)
        type_filtre = request.query_params.get("type")
        if type_filtre:
            qs = qs.filter(type=type_filtre)
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(ChambreSerializer(page, many=True).data)
        return Response(ChambreSerializer(qs, many=True).data)


class ClientViewSet(viewsets.ModelViewSet):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    permission_classes = [IsAdminOrReadOnly]
    search_fields = ["nom", "email"]
    ordering_fields = ["nom", "email"]


class ReservationViewSet(viewsets.ModelViewSet):
    queryset = Reservation.objects.select_related("client", "chambre").all()
    serializer_class = ReservationSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["statut", "client", "chambre"]
    search_fields = ["client__nom", "client__email", "chambre__numero"]
    ordering_fields = ["date_arrivee", "date_depart", "total"]

    def get_queryset(self):
        qs = super().get_queryset()
        # Filtres par dates : ?arrivee=YYYY-MM-DD&depart=YYYY-MM-DD
        # (réservations qui chevauchent la période demandée).
        arrivee = self.request.query_params.get("arrivee")
        depart = self.request.query_params.get("depart")
        if arrivee:
            qs = qs.filter(date_depart__gt=arrivee)
        if depart:
            qs = qs.filter(date_arrivee__lt=depart)
        return qs


class PaiementViewSet(viewsets.ModelViewSet):
    queryset = Paiement.objects.select_related("reservation").all()
    serializer_class = PaiementSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["methode", "statut", "reservation"]
    search_fields = ["reservation__client__nom"]
    ordering_fields = ["date_paiement", "montant"]


class ServiceViewSet(viewsets.ModelViewSet):
    queryset = Service.objects.select_related("reservation").all()
    serializer_class = ServiceSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["reservation"]
    search_fields = ["nom", "description"]
    ordering_fields = ["nom", "prix"]


# ---------------------------------------------------------------------------
# Proxy BFF vers FastAPI + LangGraph (non-streaming)
# Next.js -> Django (/api/agent/...) -> FastAPI http://localhost:8001/agent/...
# Le proxy /api/agent/chat/ attend la réponse complète de FastAPI puis la
# renvoie. Le streaming SSE est implémenté séparément dans
# agent_chat_stream (/api/agent/chat/stream/) ci-dessous, qui relaie le
# flux FastAPI chunk par chunk avec httpx.stream, sans jamais attendre
# la réponse complète.
# ---------------------------------------------------------------------------
FASTAPI_TIMEOUT = 30.0
FASTAPI_STREAM_TIMEOUT = httpx.Timeout(120.0, connect=10.0)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def agent_chat(request):
    """Relaye une question vers l'agent FastAPI + LangGraph.

    Corps attendu (transmis à FastAPI) : {"message": "...", ...}
    Exige un JWT valide. Le JWT de l'utilisateur est transmis à FastAPI
    dans le champ ``jwt`` : les outils de l'agent appellent alors les
    vraies données Django avec les droits de cet utilisateur (un Reader
    qui demande une création reçoit 403, comme en direct sur l'API).
    """
    payload = dict(request.data) if isinstance(request.data, dict) else {}
    token = request.auth
    if token:
        payload["jwt"] = str(token)
    try:
        with httpx.Client(timeout=FASTAPI_TIMEOUT, trust_env=False) as client:
            resp = client.post(
                f"{settings.FASTAPI_AGENT_URL}/agent/chat",
                json=payload,
            )
    except (httpx.ConnectError, httpx.InvalidURL):
        return Response(
            {"detail": "Microservice FastAPI indisponible (connexion refusée sur "
                       f"{settings.FASTAPI_AGENT_URL}). Vérifiez qu'il tourne sur le port 8001."},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    except httpx.TimeoutException:
        return Response(
            {"detail": "Microservice FastAPI indisponible (délai dépassé, timeout 30 s)."},
            status=status.HTTP_504_GATEWAY_TIMEOUT,
        )
    except httpx.HTTPError as exc:
        return Response(
            {"detail": f"Erreur en contactant le microservice FastAPI : {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    # Renvoie le statut et le JSON de FastAPI (ou le texte brut si non-JSON).
    try:
        data = resp.json()
    except ValueError:
        data = {"detail": resp.text}
    return Response(data, status=resp.status_code)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def agent_chat_stream(request):
    """Relaye en streaming SSE une question vers FastAPI /agent/chat/stream.

    JWT requis (IsAuthenticated). Le JWT de l'utilisateur est transmis à
    FastAPI dans le champ ``jwt`` du JSON, pour les outils qui appellent
    Django. Le flux FastAPI est relayé chunk par chunk avec httpx.stream :
    le proxy n'attend JAMAIS la réponse complète.

    FastAPI down -> 502 propre (avant tout octet streamé). FastAPI non-200
    -> le statut et le corps d'erreur de FastAPI sont renvoyés tels quels.
    """
    import json

    from django.http import StreamingHttpResponse

    payload = dict(request.data) if isinstance(request.data, dict) else {}
    # JWT brut de l'utilisateur (SimpleJWT : request.auth est le token).
    token = str(request.auth) if request.auth is not None else ""
    if token:
        payload["jwt"] = token

    client = httpx.Client(timeout=FASTAPI_STREAM_TIMEOUT, trust_env=False)
    try:
        stream_ctx = client.stream(
            "POST",
            f"{settings.FASTAPI_AGENT_URL}/agent/chat/stream",
            json=payload,
        )
        upstream = stream_ctx.__enter__()
    except (httpx.ConnectError, httpx.InvalidURL):
        client.close()
        return Response(
            {"detail": "Microservice FastAPI indisponible (connexion refusée sur "
                       f"{settings.FASTAPI_AGENT_URL}). Vérifiez qu'il tourne sur le port 8001."},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    except httpx.TimeoutException:
        client.close()
        return Response(
            {"detail": "Microservice FastAPI indisponible (délai de connexion dépassé)."},
            status=status.HTTP_504_GATEWAY_TIMEOUT,
        )
    except httpx.HTTPError as exc:
        client.close()
        return Response(
            {"detail": f"Erreur en contactant le microservice FastAPI : {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    # FastAPI a répondu (headers reçus) : si ce n'est pas du SSE 200, on
    # renvoie son erreur telle quelle au lieu de streamer du vide.
    if upstream.status_code != 200:
        try:
            body = upstream.read()
        except httpx.HTTPError:
            body = b""
        stream_ctx.__exit__(None, None, None)
        client.close()
        try:
            data = json.loads(body.decode("utf-8")) if body else {}
        except ValueError:
            data = {"detail": body.decode("utf-8", "replace") if body else "Erreur FastAPI."}
        if not isinstance(data, dict):
            data = {"detail": str(data)}
        return Response(data, status=upstream.status_code)

    def _relay():
        try:
            for chunk in upstream.iter_bytes(chunk_size=4096):
                if chunk:
                    yield chunk
        finally:
            stream_ctx.__exit__(None, None, None)
            client.close()

    response = StreamingHttpResponse(
        _relay(), content_type="text/event-stream"
    )
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def agent_health(request):
    """Relaye le health-check du microservice FastAPI."""
    try:
        with httpx.Client(timeout=10.0, trust_env=False) as client:
            resp = client.get(f"{settings.FASTAPI_AGENT_URL}/agent/health")
    except httpx.HTTPError:
        return Response(
            {"detail": "Microservice FastAPI indisponible.", "fastapi": "down", "django": "ok"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    try:
        data = resp.json()
    except ValueError:
        data = {"detail": resp.text}
    if isinstance(data, dict):
        data.setdefault("django", "ok")
    return Response(data, status=resp.status_code)
