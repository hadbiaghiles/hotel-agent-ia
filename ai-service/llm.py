"""Couche LLM via LiteLLM.

Le modèle et la clé sont lus depuis l'environnement (.env) :
- LLM_MODEL : par défaut "groq/qwen/qwen3.8-27b"
- GROQ_API_KEY : obligatoire pour appeler le modèle.

Aucune clé en dur ici : si GROQ_API_KEY est absente, les fonctions
lèvent une RuntimeError avec un message clair en français, et c'est
l'API (main.py) qui la transforme en HTTP 503 sans planter le service.
"""

import os
import re

from dotenv import load_dotenv

load_dotenv()


def _sanitize_no_proxy() -> None:
    """Nettoie NO_PROXY/no_proxy avant tout import de litellm.

    Contournement d'un bug litellm/httpx : les entrées IPv6 entre
    crochets (ex. "[::1]", "[fd8b:...::1]") dans NO_PROXY font planter
    l'import de litellm (httpx.InvalidURL: Invalid port: ':1]').
    On ne garde que les hôtes simples (localhost, IPv4) ; le reste
    n'est pas utile pour appeler l'API Groq.
    """
    _simple_host = re.compile(r"^[A-Za-z0-9._-]+$")
    for var in ("NO_PROXY", "no_proxy"):
        raw = os.environ.get(var, "")
        if not raw:
            continue
        kept = [e.strip() for e in raw.split(",") if _simple_host.match(e.strip())]
        os.environ[var] = ",".join(kept)


_sanitize_no_proxy()

DEFAULT_MODEL = "groq/qwen/qwen3.8-27b"

# Plafond de tokens en sortie par appel LLM. Le tier gratuit Groq
# (on_demand) limite à 1000 tokens de sortie par minute (OTPM) : sans
# ce plafond, LiteLLM demande ~1200 tokens et Groq rejette la requête
# en 429 (RateLimitError). 512 suffit pour les réponses courtes de
# l'agent ; configurable via LLM_MAX_TOKENS.
def get_max_tokens() -> int:
    """Nombre max de tokens en sortie par appel LLM (défaut 512)."""
    try:
        return max(64, int(os.getenv("LLM_MAX_TOKENS", "512")))
    except ValueError:
        return 512

MISSING_KEY_MESSAGE = (
    "clé GROQ_API_KEY manquante, ajoutez-la dans .env"
)


def get_model() -> str:
    """Nom du modèle LLM (env LLM_MODEL, défaut groq/qwen/qwen3.8-27b)."""
    return os.getenv("LLM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def has_groq_key() -> bool:
    """Vrai si une clé GROQ_API_KEY non vide est configurée."""
    return bool(os.getenv("GROQ_API_KEY", "").strip())


def require_groq_key() -> None:
    """Lève une RuntimeError en français si la clé est absente."""
    if not has_groq_key():
        raise RuntimeError(MISSING_KEY_MESSAGE)


def call_llm(messages: list[dict]) -> str:
    """Appelle le LLM via LiteLLM et renvoie le texte de la réponse.

    messages : liste de {"role": "system"|"user"|"assistant", "content": str}
    """
    require_groq_key()

    # Import local : litellm n'est chargé que quand on appelle vraiment le LLM.
    import litellm

    response = litellm.completion(
        model=get_model(),
        messages=messages,
        temperature=0,
        max_tokens=get_max_tokens(),
    )
    content = response.choices[0].message.content
    return (content or "").strip()


def call_llm_message(messages: list[dict], tools: list[dict] | None = None):
    """Appelle le LLM et renvoie l'objet message LiteLLM complet.

    Avec `tools` (schémas OpenAI-style), le modèle peut renvoyer des
    `tool_calls` au lieu de (ou en plus de) du texte : c'est ce qui
    permet à l'agent d'appeler les outils Django. Sans `tools`, se
    comporte comme call_llm mais renvoie le message brut.
    temperature=0 : appels d'outils déterministes et fiables.
    """
    require_groq_key()

    import litellm

    kwargs: dict = {
        "model": get_model(),
        "messages": messages,
        "temperature": 0,
        "max_tokens": get_max_tokens(),
    }
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = "auto"
    response = litellm.completion(**kwargs)
    return response.choices[0].message


def call_llm_stream(messages: list[dict]):
    """Génère les morceaux de texte de la réponse finale (stream=True).

    Utilisé par run_agent_stream pour la réponse finale uniquement :
    les appels d'outils restent non-streamés (voir agent.py).
    """
    require_groq_key()

    import litellm

    response = litellm.completion(
        model=get_model(),
        messages=messages,
        temperature=0,
        max_tokens=get_max_tokens(),
        stream=True,
    )
    for chunk in response:
        delta = chunk.choices[0].delta
        text = getattr(delta, "content", None)
        if text:
            yield text
