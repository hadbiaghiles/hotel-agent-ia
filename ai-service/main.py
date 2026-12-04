"""Microservice IA — FastAPI + agent LangGraph (LiteLLM / Groq).

Endpoints :
- GET  /health            : état du service
- GET  /counter           : valeur actuelle du compteur
- POST /counter/increment : +1 (ou +step)
- POST /counter/decrement : -1 (ou -step)
- POST /counter/reset     : remise à zéro
- POST /agent/chat        : question à l'agent
- POST /agent/chat/stream : question à l'agent, réponse en SSE (tokens)
- GET  /agent/health      : état de l'agent (modèle, clé configurée ?)
- POST /copilotkit        : relais simple compatible CopilotKit (REST)
- POST /copilotkit/stream : alias streaming SSE du relais CopilotKit
- POST /copilotkit/ag-ui  : serveur AG-UI minimal (HttpAgent @ag-ui/client)
- POST /api/copilotkit    : alias du relais ci-dessus
- GET  /hotel/disponibilites : chambres libres sur des dates
- GET  /hotel/reservations   : liste des réservations
- POST /hotel/reservations   : créer une réservation
- POST /hotel/reservations/{id}/annuler : annuler une réservation

Si GROQ_API_KEY est absente, les endpoints agent renvoient HTTP 503
avec un message en français, sans planter le service ni le compteur.
Les endpoints /hotel/* fonctionnent sans clé LLM (données en mémoire).
"""

import json
import threading
from collections.abc import Iterator
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

load_dotenv()

from agent import _system_prompt, agent_status, run_agent  # noqa: E402
from llm import MISSING_KEY_MESSAGE, get_model, has_groq_key  # noqa: E402

# run_agent_stream est implémenté par le chantier 1 (agent.py) : générateur
# qui yield {"type": "token", "text": ...} / {"type": "tool", ...} /
# {"type": "done", "response": ...}. Tant qu'il n'existe pas, le fallback
# ci-dessous (_fallback_stream) streame directement la réponse finale via
# LiteLLM ; voir la section « Streaming » en fin de fichier.
try:
    from agent import run_agent_stream  # noqa: E402
except ImportError:  # chantier 1 pas encore fusionné
    run_agent_stream = None  # type: ignore[assignment]
from tools import (  # noqa: E402
    CHAMBRES,
    SERVICES,
    annuler_reservation,
    creer_reservation,
    lister_reservations,
    preparer_mail_confirmation,
    verifier_disponibilite,
)

app = FastAPI(title="ai-service", version="0.1.0")

# ---------------------------------------------------------------------------
# Compteur en mémoire, thread-safe
# ---------------------------------------------------------------------------
_counter_lock = threading.Lock()
_counter_value = 0


class CounterResponse(BaseModel):
    value: int


class CounterStep(BaseModel):
    step: int = Field(default=1, ge=1)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "ai-service"}


@app.get("/counter", response_model=CounterResponse)
def get_counter() -> CounterResponse:
    with _counter_lock:
        return CounterResponse(value=_counter_value)


@app.post("/counter/increment", response_model=CounterResponse)
def increment_counter(body: CounterStep | None = None) -> CounterResponse:
    global _counter_value
    step = body.step if body is not None else 1
    with _counter_lock:
        _counter_value += step
        return CounterResponse(value=_counter_value)


@app.post("/counter/decrement", response_model=CounterResponse)
def decrement_counter(body: CounterStep | None = None) -> CounterResponse:
    global _counter_value
    step = body.step if body is not None else 1
    with _counter_lock:
        _counter_value -= step
        return CounterResponse(value=_counter_value)


@app.post("/counter/reset", response_model=CounterResponse)
def reset_counter() -> CounterResponse:
    global _counter_value
    with _counter_lock:
        _counter_value = 0
        return CounterResponse(value=_counter_value)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
class HistoryMessage(BaseModel):
    role: str = "user"
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    history: list[HistoryMessage] | None = None
    # JWT Django de l'utilisateur (optionnel) : transmis à run_agent_stream
    # pour les outils qui appellent Django. Absent = lecture seule.
    jwt: str | None = None


class ChatResponse(BaseModel):
    response: str


def _ask_agent(
    message: str, history: list[dict] | None, jwt: str | None = None
) -> str:
    """Appelle l'agent ; convertit l'absence de clé en HTTP 503.

    jwt : JWT Django de l'utilisateur (optionnel) — transmis à run_agent
    pour que les outils appellent les vraies données Django. Sans jwt,
    l'agent répond en lecture seule depuis les données en mémoire.
    """
    try:
        return run_agent(message, history=history, jwt=jwt)
    except RuntimeError as exc:
        # Cas attendu : clé GROQ_API_KEY manquante.
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # erreur LLM / réseau : service toujours debout
        raise HTTPException(
            status_code=502, detail=f"erreur de l'agent IA : {exc}"
        ) from exc


@app.post("/agent/chat", response_model=ChatResponse)
def agent_chat(body: ChatRequest) -> ChatResponse:
    history = (
        [item.model_dump() for item in body.history] if body.history else None
    )
    return ChatResponse(response=_ask_agent(body.message, history, jwt=body.jwt))


@app.get("/agent/health")
def agent_health() -> dict:
    return agent_status()


# ---------------------------------------------------------------------------
# Streaming SSE — POST /agent/chat/stream (+ alias /copilotkit/stream)
#
# Protocole (événements `data: {...}`) :
#   {"type": "token", "text": "..."}   morceaux de la réponse, au fur et à mesure
#   {"type": "tool", "name": "...", "result": "..."}  appel d'outil (si l'agent en fait)
#   {"type": "done", "response": "..."}  fin du flux, réponse complète
#   {"type": "error", "error": "..."}  erreur (ex. clé Groq manquante) puis fin propre
#
# Voie normale : agent.run_agent_stream(message, history, jwt) (chantier 1).
# Fallback temporaire (tant que run_agent_stream n'existe pas) : streaming
# LiteLLM direct de la réponse finale (_fallback_stream ci-dessous). Le
# fallback ne passe PAS par le graphe LangGraph et ne fait pas d'outils :
# il sera remplacé par run_agent_stream dès que le chantier 1 le livre.
# ---------------------------------------------------------------------------
def _sse_event(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _fallback_stream(
    message: str, history: list[dict] | None
) -> Iterator[dict[str, Any]]:
    """Streaming LiteLLM direct (fallback tant que run_agent_stream manque).

    Reconstruit les messages comme run_agent (même SYSTEM_PROMPT), puis
    streame les deltas. Ne fait aucun appel d'outil.
    """
    import os

    import litellm

    messages: list[dict] = [{"role": "system", "content": _system_prompt()}]
    for item in history or []:
        role = item.get("role", "user")
        if role not in ("user", "assistant"):
            role = "user"
        messages.append({"role": role, "content": str(item.get("content", ""))})
    messages.append({"role": "user", "content": message})

    full_text = ""
    stream = litellm.completion(
        model=get_model(),
        messages=messages,
        api_key=os.getenv("GROQ_API_KEY"),
        stream=True,
    )
    for chunk in stream:
        delta = ""
        try:
            delta = chunk.choices[0].delta.content or ""
        except (AttributeError, IndexError):
            delta = ""
        if delta:
            full_text += delta
            yield {"type": "token", "text": delta}
    yield {"type": "done", "response": full_text.strip()}


def _stream_agent_events(
    message: str, history: list[dict] | None, jwt: str | None
) -> Iterator[str]:
    """Générateur SSE : yield des lignes `data: {...}` (str)."""
    if not has_groq_key():
        yield _sse_event({"type": "error", "error": MISSING_KEY_MESSAGE})
        return
    try:
        if run_agent_stream is not None:
            events = run_agent_stream(message, history=history, jwt=jwt)
        else:
            events = _fallback_stream(message, history)
        for event in events:
            if isinstance(event, dict) and event.get("type"):
                yield _sse_event(event)
    except RuntimeError as exc:
        # Clé manquante ou autre erreur attendue : événement error, fin propre.
        yield _sse_event({"type": "error", "error": str(exc)})
    except Exception as exc:  # erreur LLM / réseau : ne pas planter le flux
        yield _sse_event({"type": "error", "error": f"erreur de l'agent IA : {exc}"})


def _stream_response(message: str, history: list[dict] | None, jwt: str | None) -> StreamingResponse:
    return StreamingResponse(
        _stream_agent_events(message, history, jwt),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/agent/chat/stream")
def agent_chat_stream(body: ChatRequest) -> StreamingResponse:
    """Version streaming de /agent/chat : SSE, tokens au fur et à mesure."""
    history = (
        [item.model_dump() for item in body.history] if body.history else None
    )
    return _stream_response(body.message, history, body.jwt)


@app.post("/copilotkit/stream")
def copilotkit_stream(payload: dict[str, Any]) -> StreamingResponse:
    """Alias streaming du relais CopilotKit : accepte {"message": ...} ou
    un corps CopilotKit {"messages": [...]}, plus "jwt" optionnel."""
    message = _extract_message(payload)
    if not message:
        # Pas de message : SSE avec une erreur, pas un plantage HTTP.
        def _err() -> Iterator[str]:
            yield _sse_event(
                {
                    "type": "error",
                    "error": "message manquant : envoyez {\"message\": \"...\"}",
                }
            )

        return StreamingResponse(
            _err(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    jwt = payload.get("jwt") if isinstance(payload.get("jwt"), str) else None
    return _stream_response(message, _extract_history(payload), jwt)


# ---------------------------------------------------------------------------
# Endpoint AG-UI (protocole CopilotKit / AG-UI) — POST /copilotkit/ag-ui
#
# Reçoit un RunAgentInput AG-UI : {"threadId", "runId", "messages":
# [{"role": "user", "content": "..."}], ...} et renvoie un flux SSE
# d'événements AG-UI : RUN_STARTED, TEXT_MESSAGE_START,
# TEXT_MESSAGE_CONTENT (deltas), TEXT_MESSAGE_END, RUN_FINISHED
# (ou RUN_ERROR si la clé Groq manque / le LLM échoue).
# Le client de référence est HttpAgent de @ag-ui/client.
# ---------------------------------------------------------------------------
def _extract_ag_ui_message(payload: dict[str, Any]) -> str:
    """Dernier message utilisateur d'un RunAgentInput AG-UI."""
    messages = payload.get("messages")
    if isinstance(messages, list):
        for item in reversed(messages):
            if not isinstance(item, dict):
                continue
            if item.get("role") != "user":
                continue
            content = item.get("content")
            if isinstance(content, str) and content.strip():
                return content
            if isinstance(content, list):
                texts = [
                    block.get("text", "")
                    for block in content
                    if isinstance(block, dict) and block.get("text")
                ]
                if texts:
                    return " ".join(texts)
    return _extract_message(payload)


def _ag_ui_events(
    message: str, history: list[dict] | None, jwt: str | None,
    thread_id: str, run_id: str, message_id: str,
) -> Iterator[str]:
    """Traduit le flux interne (token/done/error) en événements AG-UI."""
    yield _sse_event({"type": "RUN_STARTED", "threadId": thread_id, "runId": run_id})
    if not has_groq_key():
        yield _sse_event(
            {
                "type": "RUN_ERROR",
                "threadId": thread_id,
                "runId": run_id,
                "message": MISSING_KEY_MESSAGE,
            }
        )
        return
    yield _sse_event(
        {"type": "TEXT_MESSAGE_START", "messageId": message_id, "role": "assistant"}
    )
    try:
        if run_agent_stream is not None:
            events = run_agent_stream(message, history=history, jwt=jwt)
        else:
            events = _fallback_stream(message, history)
        for event in events:
            if not isinstance(event, dict):
                continue
            if event.get("type") == "token" and event.get("text"):
                yield _sse_event(
                    {
                        "type": "TEXT_MESSAGE_CONTENT",
                        "messageId": message_id,
                        "delta": event["text"],
                    }
                )
            elif event.get("type") == "error":
                yield _sse_event(
                    {
                        "type": "RUN_ERROR",
                        "threadId": thread_id,
                        "runId": run_id,
                        "message": str(event.get("error", "erreur de l'agent IA")),
                    }
                )
                return
            # Les événements "tool" / "done" ne produisent pas de delta texte.
    except RuntimeError as exc:
        yield _sse_event(
            {
                "type": "RUN_ERROR",
                "threadId": thread_id,
                "runId": run_id,
                "message": str(exc),
            }
        )
        return
    except Exception as exc:
        yield _sse_event(
            {
                "type": "RUN_ERROR",
                "threadId": thread_id,
                "runId": run_id,
                "message": f"erreur de l'agent IA : {exc}",
            }
        )
        return
    yield _sse_event({"type": "TEXT_MESSAGE_END", "messageId": message_id})
    yield _sse_event({"type": "RUN_FINISHED", "threadId": thread_id, "runId": run_id})


@app.post("/copilotkit/ag-ui")
def copilotkit_ag_ui(payload: dict[str, Any], request: Request) -> StreamingResponse:
    """Serveur AG-UI minimal pour HttpAgent (@ag-ui/client)."""
    import uuid

    message = _extract_ag_ui_message(payload)
    thread_id = payload.get("threadId") or f"thread-{uuid.uuid4().hex[:12]}"
    run_id = payload.get("runId") or f"run-{uuid.uuid4().hex[:12]}"
    message_id = f"msg-{run_id}"
    jwt = payload.get("jwt") if isinstance(payload.get("jwt"), str) else None
    if jwt is None and request is not None:
        # JWT transmis en header Authorization par le runtime CopilotKit
        # (HttpAgent relaie le header) : "Bearer <jwt>".
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            jwt = auth[7:].strip() or None
    if not message:
        def _err() -> Iterator[str]:
            yield _sse_event(
                {"type": "RUN_STARTED", "threadId": thread_id, "runId": run_id}
            )
            yield _sse_event(
                {
                    "type": "RUN_ERROR",
                    "threadId": thread_id,
                    "runId": run_id,
                    "message": "message manquant : envoyez un RunAgentInput AG-UI avec messages",
                }
            )

        return StreamingResponse(
            _err(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    history: list[dict] | None = None
    messages = payload.get("messages")
    if isinstance(messages, list) and len(messages) > 1:
        history = [
            {"role": m.get("role", "user"), "content": m.get("content", "")}
            for m in messages[:-1]
            if isinstance(m, dict) and isinstance(m.get("content"), str)
        ] or None
    return StreamingResponse(
        _ag_ui_events(message, history, jwt, thread_id, run_id, message_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Relais CopilotKit (REST simple)
# ---------------------------------------------------------------------------
def _extract_message(payload: dict[str, Any]) -> str:
    """Extrait le message utilisateur d'un corps CopilotKit / générique.

    Formes acceptées :
    - {"message": "..."}
    - {"input": "..."}
    - {"messages": [{"role": "user", "content": "..."}, ...]} (dernier user)
    - {"messages": ["...", "..."]} (dernier élément)
    """
    if isinstance(payload.get("message"), str) and payload["message"].strip():
        return payload["message"]
    if isinstance(payload.get("input"), str) and payload["input"].strip():
        return payload["input"]
    messages = payload.get("messages")
    if isinstance(messages, list) and messages:
        for item in reversed(messages):
            if isinstance(item, str) and item.strip():
                return item
            if isinstance(item, dict):
                content = item.get("content")
                if isinstance(content, str) and content.strip():
                    return content
                # Contenu CopilotKit : liste de blocs {"type": "text", "text": ...}
                if isinstance(content, list):
                    texts = [
                        block.get("text", "")
                        for block in content
                        if isinstance(block, dict) and block.get("text")
                    ]
                    if texts:
                        return " ".join(texts)
    return ""


def _extract_history(payload: dict[str, Any]) -> list[dict] | None:
    """Historique optionnel [{role, content}] d'un corps JSON générique."""
    raw = payload.get("history")
    if not isinstance(raw, list):
        return None
    items = [
        {"role": m.get("role", "user"), "content": m["content"]}
        for m in raw
        if isinstance(m, dict) and isinstance(m.get("content"), str) and m["content"].strip()
    ]
    return items or None


@app.post("/copilotkit", response_model=ChatResponse)
def copilotkit_relay(payload: dict[str, Any]) -> ChatResponse:
    message = _extract_message(payload)
    if not message:
        raise HTTPException(
            status_code=400,
            detail="message manquant : envoyez {\"message\": \"...\"}",
        )
    jwt = payload.get("jwt") if isinstance(payload.get("jwt"), str) else None
    return ChatResponse(response=_ask_agent(message, _extract_history(payload), jwt=jwt))


@app.post("/api/copilotkit", response_model=ChatResponse)
def copilotkit_relay_alias(payload: dict[str, Any]) -> ChatResponse:
    """Alias de /copilotkit (même relais simple)."""
    return copilotkit_relay(payload)


# ---------------------------------------------------------------------------
# Hôtel — outils exposés en REST (fonctionnent sans clé LLM)
# ---------------------------------------------------------------------------
class ReservationRequest(BaseModel):
    client: str | dict = Field(min_length=1)
    chambre_numero: int
    arrivee: str
    depart: str
    nb_personnes: int = Field(ge=1)
    services: list[str] = Field(default_factory=list)


class MailConfirmationResponse(BaseModel):
    destinataire: str
    objet: str
    corps: str


@app.get("/hotel/disponibilites")
def hotel_disponibilites(
    arrivee: str, depart: str, type: str | None = None
) -> dict:
    """Chambres libres sur [arrivee, depart[ ; ?type=Standard|Deluxe|Suite|Familiale."""
    try:
        return verifier_disponibilite(arrivee, depart, type_chambre=type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/hotel/chambres")
def hotel_chambres() -> dict:
    """Les 8 chambres de l'hôtel et les services en option."""
    return {"chambres": [dict(c) for c in CHAMBRES], "services": dict(SERVICES)}


@app.get("/hotel/reservations")
def hotel_liste_reservations(statut: str | None = None) -> dict:
    """Toutes les réservations ; ?statut=confirmee|annulee pour filtrer."""
    try:
        return {"reservations": lister_reservations(statut)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/hotel/reservations", status_code=201)
def hotel_creer_reservation(body: ReservationRequest) -> dict:
    """Crée une réservation confirmée (400 si dates invalides ou chevauchement)."""
    try:
        return creer_reservation(
            client=body.client,
            chambre_numero=body.chambre_numero,
            arrivee=body.arrivee,
            depart=body.depart,
            nb_personnes=body.nb_personnes,
            services=body.services,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/hotel/reservations/{reservation_id}/annuler")
def hotel_annuler_reservation(reservation_id: str) -> dict:
    """Annule une réservation (404 si introuvable, 400 si déjà annulée)."""
    try:
        return annuler_reservation(reservation_id)
    except KeyError as exc:
        # str(KeyError) ajoute des guillemets : on prend le message brut.
        detail = exc.args[0] if exc.args else str(exc)
        raise HTTPException(status_code=404, detail=detail) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get(
    "/hotel/reservations/{reservation_id}/mail-confirmation",
    response_model=MailConfirmationResponse,
)
def hotel_mail_confirmation(reservation_id: str) -> MailConfirmationResponse:
    """Texte du mail de confirmation (objet + corps, sans envoi réel)."""
    try:
        reservations = {r["id"]: r for r in lister_reservations()}
        resa = reservations[reservation_id]
    except KeyError:
        raise HTTPException(
            status_code=404, detail=f"réservation {reservation_id} introuvable"
        ) from None
    return MailConfirmationResponse(**preparer_mail_confirmation(resa))
