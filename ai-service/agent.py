"""Agent LangGraph — graphe avec outils Django, SANS create_agent.

Graphe : START -> llm -> tools -> llm -> END (boucle, max 5 appels
d'outils). Le noeud LLM appelle LiteLLM (voir llm.py) avec les schémas
d'outils OpenAI-style : le modèle groq/qwen/qwen3.8-27b renvoie des
`tool_calls` natifs fiables (vérifié en test réel, voir README).
Le noeud tools exécute l'outil demandé (Django si un JWT est fourni,
données en mémoire sinon) et renvoie le résultat au LLM, qui formule
ensuite la réponse finale en français.

run_agent_stream(message, history=None, jwt=None) utilise la même
boucle et les mêmes outils, mais régénère la réponse finale avec
litellm en streaming (stream=True) : il yield des dicts
{"type": "tool", ...} à chaque appel d'outil, puis {"type": "token",
"text": ...} pour chaque morceau de la réponse finale, puis
{"type": "done", "response": ...}.
"""

import json
import operator
from datetime import date
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

import tools
from django_client import DjangoAPIError
from llm import call_llm_message, call_llm_stream, get_model, has_groq_key, require_groq_key

SYSTEM_PROMPT = (
    "Tu es le réceptionniste d'un hôtel. Tu réponds en français, de façon "
    "claire, courte et directe, avec politesse.\n"
    "Tu aides les clients à : vérifier les disponibilités des chambres, "
    "créer une réservation, annuler une réservation, et préparer un mail "
    "de confirmation.\n"
    "RÈGLE ABSOLUE : les chambres, les prix, les disponibilités, les "
    "clients et les réservations viennent UNIQUEMENT des outils "
    "ci-dessous. Ne cite JAMAIS de chambre, de prix ou de réservation de "
    "mémoire : avant de répondre sur une disponibilité, un prix ou une "
    "réservation, appelle TOUJOURS l'outil correspondant et utilise "
    "UNIQUEMENT les données qu'il renvoie. Ne devine pas les dates : "
    "si l'utilisateur donne des dates en français (« du 20 au 23 "
    "décembre 2026 »), convertis-les au format AAAA-MM-JJ.\n"
    "Ne JAMAIS inventer de numéro de réservation : utilise uniquement "
    "l'identifiant renvoyé par l'outil de création (ou listé par "
    "lister_reservations).\n"
    "Pour créer une réservation, il faut : le nom du client, le numéro "
    "de chambre, les dates d'arrivée et de départ (départ après arrivée), "
    "et le nombre de personnes. Si une information manque, demande-la au "
    "client au lieu d'inventer. Vérifie la disponibilité avant de créer.\n"
    "NOUVEAU CLIENT : si le client n'existe pas encore dans la base, "
    "l'outil le crée automatiquement (email provisoire à compléter plus "
    "tard) — ne refuse JAMAIS une réservation parce que le client est "
    "nouveau, et ne redemande pas les informations déjà fournies.\n"
    "Si un outil renvoie une erreur, dis-le clairement en français sans "
    "inventer de solution : par exemple, si la création est refusée "
    "avec un code 403, explique que le compte utilisé est en lecture "
    "seule et ne peut pas créer de réservation, et ne prétends pas que "
    "la réservation a été créée. Si une chambre est déjà réservée sur "
    "ces dates, propose une autre chambre ou d'autres dates.\n"
    "Si tu ne sais pas, dis-le simplement."
)

# ---------------------------------------------------------------------------
# Schémas des outils (OpenAI-style) exposés au LLM
# ---------------------------------------------------------------------------

TOOL_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "verifier_disponibilites",
            "description": (
                "Chambres libres sur des dates données, avec leur prix par nuit. "
                "À appeler systématiquement avant de répondre sur une disponibilité "
                "ou un prix."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "arrivee": {"type": "string", "description": "Date d'arrivée, format AAAA-MM-JJ (ex. 2026-12-20)."},
                    "depart": {"type": "string", "description": "Date de départ, format AAAA-MM-JJ (ex. 2026-12-23)."},
                    "type_chambre": {"type": "string", "description": "Filtre optionnel : Standard, Deluxe, Suite ou Familiale."},
                },
                "required": ["arrivee", "depart"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lister_chambres",
            "description": "Liste toutes les chambres de l'hôtel avec type, capacité, prix par nuit et statut.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lister_reservations",
            "description": (
                "Liste les réservations (client, chambre, dates, total, statut). "
                "Utile pour retrouver l'identifiant d'une réservation à annuler "
                "ou pour préparer un mail de confirmation."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "statut": {"type": "string", "description": "Filtre optionnel : confirmee, annulee ou terminee."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lister_clients",
            "description": "Liste les clients connus de l'hôtel (nom, email, téléphone).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "creer_reservation",
            "description": (
                "Crée une réservation confirmée. Le client se donne par son nom "
                "(ex. « Sophie Martin »), la chambre par son numéro (ex. 102). "
                "Le total est calculé par l'hôtel (nuits × prix/nuit + services). "
                "Vérifie la disponibilité avant d'appeler cet outil."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "client": {"type": "string", "description": "Nom du client (ex. Sophie Martin)."},
                    "chambre_numero": {"type": "integer", "description": "Numéro de la chambre (ex. 102)."},
                    "arrivee": {"type": "string", "description": "Date d'arrivée, format AAAA-MM-JJ."},
                    "depart": {"type": "string", "description": "Date de départ, format AAAA-MM-JJ."},
                    "nb_personnes": {"type": "integer", "description": "Nombre de personnes."},
                    "services": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Services optionnels parmi : petit-dejeuner, parking, spa, menage.",
                    },
                },
                "required": ["client", "chambre_numero", "arrivee", "depart", "nb_personnes"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "annuler_reservation",
            "description": (
                "Annule une réservation (statut -> annulee, la chambre est libérée). "
                "reservation_id : identifiant renvoyé par creer_reservation ou "
                "listé par lister_reservations."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "reservation_id": {"type": "string", "description": "Identifiant de la réservation à annuler."},
                },
                "required": ["reservation_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "preparer_mail_confirmation",
            "description": "Prépare le texte du mail de confirmation (objet + corps) d'une réservation. Aucun envoi réel.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reservation_id": {"type": "string", "description": "Identifiant de la réservation."},
                },
                "required": ["reservation_id"],
            },
        },
    },
]

MAX_TOOL_STEPS = 5


class AgentState(TypedDict):
    """État du graphe : messages, réponse finale, JWT, compteur d'outils."""

    messages: Annotated[list[dict], operator.add]
    answer: str
    jwt: str | None
    tool_steps: int


# ---------------------------------------------------------------------------
# Exécution des outils (partagée par le graphe et run_agent_stream)
# ---------------------------------------------------------------------------

def _executer_outil(nom: str, args: dict, jwt: str | None) -> str:
    """Exécute un outil et renvoie son résultat en JSON (ou un message d'erreur).

    Les erreurs Django (400 chevauchement, 403 Reader, 401, 404) sont
    renvoyées telles quelles au LLM, qui les explique en français au
    lieu d'inventer une réservation.
    """
    try:
        if nom == "verifier_disponibilites":
            result = tools.agent_verifier_disponibilites(
                jwt, args["arrivee"], args["depart"], args.get("type_chambre")
            )
        elif nom == "lister_chambres":
            result = tools.agent_lister_chambres(jwt)
        elif nom == "lister_reservations":
            result = tools.agent_lister_reservations(jwt, args.get("statut"))
        elif nom == "lister_clients":
            result = tools.agent_lister_clients(jwt)
        elif nom == "creer_reservation":
            result = tools.agent_creer_reservation(
                jwt,
                args["client"],
                args["chambre_numero"],
                args["arrivee"],
                args["depart"],
                args["nb_personnes"],
                args.get("services"),
            )
        elif nom == "annuler_reservation":
            result = tools.agent_annuler_reservation(jwt, args["reservation_id"])
        elif nom == "preparer_mail_confirmation":
            result = tools.agent_preparer_mail_confirmation(jwt, args["reservation_id"])
        else:
            return f"Erreur : outil inconnu « {nom} »."
        return json.dumps(result, ensure_ascii=False, default=str)
    except DjangoAPIError as exc:
        if exc.status == 403:
            return (
                "Erreur 403 (accès refusé) : "
                f"{exc.detail} — le compte utilisé est en lecture seule "
                "et ne peut pas modifier les données."
            )
        return f"Erreur Django [{exc.status}] : {exc.detail}"
    except (ValueError, KeyError) as exc:
        return f"Erreur : {exc}"
    except Exception as exc:  # noqa: BLE001 - renvoyé au LLM, pas planté
        return f"Erreur inattendue lors de l'appel à « {nom} » : {exc}"


def _parse_tool_calls(message) -> list[dict]:
    """Extrait les tool_calls d'un message LiteLLM en dicts simples."""
    calls = []
    for tc in getattr(message, "tool_calls", None) or []:
        try:
            args = json.loads(tc.function.arguments or "{}")
            if not isinstance(args, dict):
                args = {}
        except (ValueError, TypeError):
            return [{
                "id": getattr(tc, "id", "appel-1"),
                "name": tc.function.name,
                "arguments": {},
                "arguments_error": "arguments JSON illisibles",
            }]
        calls.append({
            "id": getattr(tc, "id", "appel-1"),
            "name": tc.function.name,
            "arguments": args,
        })
    return calls


def _message_assistant(message, tool_calls: list[dict]) -> dict:
    """Message assistant à réinjecter dans l'historique (format LiteLLM)."""
    msg: dict = {"role": "assistant", "content": message.content or ""}
    if tool_calls:
        msg["tool_calls"] = [
            {
                "id": c["id"],
                "type": "function",
                "function": {
                    "name": c["name"],
                    "arguments": json.dumps(c["arguments"], ensure_ascii=False),
                },
            }
            for c in tool_calls
        ]
    return msg


_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
         "août", "septembre", "octobre", "novembre", "décembre"]


def _system_prompt(aujourdhui: date | None = None) -> str:
    """Prompt système + date du jour.

    Le LLM ne connaît pas la date : sans elle, « du 12 au 15 décembre »
    (sans année) est converti avec une année au hasard et la vérification
    de disponibilité porte sur de mauvaises dates.
    """
    d = aujourdhui or date.today()
    return (
        f"{SYSTEM_PROMPT}\n"
        f"Date d'aujourd'hui : {_JOURS[d.weekday()]} {d.day} {_MOIS[d.month - 1]} "
        f"{d.year} ({d.isoformat()}). Si l'utilisateur donne une date sans année, "
        f"prends la prochaine occurrence à partir d'aujourd'hui. Une date de "
        f"séjour ne peut pas être dans le passé."
    )


def _build_messages(message: str, history: list[dict] | None) -> list[dict]:
    messages: list[dict] = [{"role": "system", "content": _system_prompt()}]
    for item in history or []:
        role = item.get("role", "user")
        # Le client ne doit pas pouvoir injecter de message « system ».
        if role not in ("user", "assistant"):
            role = "user"
        contenu = str(item.get("content", "")).strip()
        if contenu:
            messages.append({"role": role, "content": contenu})
    messages.append({"role": "user", "content": message})
    return messages


# ---------------------------------------------------------------------------
# Graphe LangGraph : START -> llm -> tools -> llm -> END
# ---------------------------------------------------------------------------

def llm_node(state: AgentState) -> dict:
    """Noeud LLM : appelle le modèle avec les outils disponibles.

    Au-delà de MAX_TOOL_STEPS, le LLM est appelé SANS outils pour
    forcer une réponse textuelle finale.
    """
    use_tools = state["tool_steps"] < MAX_TOOL_STEPS
    message = call_llm_message(
        state["messages"], tools=TOOL_SCHEMAS if use_tools else None
    )
    tool_calls = _parse_tool_calls(message) if use_tools else []
    assistant_msg = _message_assistant(message, tool_calls)
    answer = "" if tool_calls else (message.content or "").strip()
    return {"messages": [assistant_msg], "answer": answer}


def tools_node(state: AgentState) -> dict:
    """Noeud outils : exécute chaque tool_call du dernier message assistant."""
    last = state["messages"][-1]
    tool_calls = last.get("tool_calls") or []
    results: list[dict] = []
    for call in tool_calls:
        args = json.loads(call["function"]["arguments"] or "{}")
        if not isinstance(args, dict):
            args = {}
        content = _executer_outil(call["function"]["name"], args, state.get("jwt"))
        results.append(
            {"role": "tool", "tool_call_id": call["id"], "content": content}
        )
    return {"messages": results, "tool_steps": state["tool_steps"] + len(tool_calls)}


def _router(state: AgentState) -> str:
    """Après le LLM : vers « tools » s'il y a des appels d'outils, sinon END."""
    last = state["messages"][-1]
    if last.get("tool_calls"):
        return "tools"
    return "end"


_graph = StateGraph(AgentState)
_graph.add_node("llm", llm_node)
_graph.add_node("tools", tools_node)
_graph.add_edge(START, "llm")
_graph.add_conditional_edges("llm", _router, {"tools": "tools", "end": END})
_graph.add_edge("tools", "llm")
agent_app = _graph.compile()


def run_agent(message: str, history: list[dict] | None = None, jwt: str | None = None) -> str:
    """Exécute l'agent sur un message, avec un historique optionnel.

    history : liste de {"role": "user"|"assistant", "content": str}
    jwt : token JWT Django de l'utilisateur (optionnel). Avec jwt,
    l'agent lit et écrit les VRAIES données Django ; sans jwt, il
    utilise les données en mémoire de tools.py (lecture seule en
    pratique, pour ne pas casser /hotel/*).
    Lève RuntimeError (message en français) si GROQ_API_KEY est absente.
    """
    require_groq_key()

    result = agent_app.invoke(
        {
            "messages": _build_messages(message, history),
            "answer": "",
            "jwt": jwt,
            "tool_steps": 0,
        }
    )
    return (result.get("answer") or "").strip()


def run_agent_stream(message: str, history: list[dict] | None = None, jwt: str | None = None):
    """Exécute l'agent en streaming (générateur).

    Yield, dans l'ordre :
    - {"type": "tool", "name": ..., "result": ...} à chaque appel d'outil ;
    - {"type": "token", "text": ...} pour chaque morceau de la réponse
      finale (litellm stream=True) ;
    - {"type": "done", "response": ...} à la fin, avec la réponse complète.

    La boucle d'outils est la même que celle du graphe (max 5 appels) ;
    les appels d'outils restent non-streamés, seule la réponse finale
    est streamée. Note : la réponse finale est régénérée par un appel
    streamé après la boucle d'outils, avec le même historique complet
    (outils inclus).
    """
    require_groq_key()

    messages = _build_messages(message, history)
    tool_steps = 0
    last_text = ""
    while tool_steps < MAX_TOOL_STEPS:
        message_llm = call_llm_message(messages, tools=TOOL_SCHEMAS)
        tool_calls = _parse_tool_calls(message_llm)
        if not tool_calls:
            last_text = (message_llm.content or "").strip()
            break
        messages.append(_message_assistant(message_llm, tool_calls))
        for call in tool_calls:
            if call.get("arguments_error"):
                result = f"Erreur : {call['arguments_error']} pour l'outil « {call['name']} »."
            else:
                result = _executer_outil(call["name"], call["arguments"], jwt)
            yield {"type": "tool", "name": call["name"], "result": result}
            messages.append(
                {"role": "tool", "tool_call_id": call["id"], "content": result}
            )
        tool_steps += len(tool_calls)

    # Réponse finale en streaming (litellm stream=True).
    final = ""
    for chunk in call_llm_stream(messages):
        final += chunk
        yield {"type": "token", "text": chunk}
    final = final.strip()
    if not final and last_text:
        # Le stream n'a rien renvoyé : on reprend la réponse déjà obtenue.
        final = last_text
        yield {"type": "token", "text": final}
    yield {"type": "done", "response": final}


def agent_status() -> dict:
    """État de l'agent pour GET /agent/health (sans appeler le LLM)."""
    configured = has_groq_key()
    return {
        "status": "ok" if configured else "degraded",
        "model": get_model(),
        "groq_key_configured": configured,
    }
