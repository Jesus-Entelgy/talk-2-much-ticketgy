"""
Asistente de incidencias de ticketgy.

Cada turno del chat es UNA llamada a Claude con salida estructurada (JSON):
  - reply:  lo que la IA le dice al usuario
  - ready:  True cuando ya tiene información suficiente para abrir el ticket
  - ticket: borrador del ticket con la información recogida hasta ahora

El ticket NO se crea aquí: el usuario lo revisa en la interfaz y pulsa
"Abrir ticket", que llama a POST /api/tickets.

Si no hay ANTHROPIC_API_KEY (o el SDK no está instalado) se usa un
modo demo guiado sin IA para poder probar el flujo.
"""
import json
import os
import re

MODEL = "claude-haiku-5-5"

CATEGORIES = ["Acceso y cuentas", "Red y VPN", "Hardware", "Software y aplicaciones",
              "Correo y colaboración", "Impresión", "Seguridad", "Otro"]
PRIORITIES = ["Baja", "Media", "Alta", "Crítica"]
IMPACTS = ["Solo a mí", "A mi equipo", "A varios departamentos", "A toda la empresa"]

TICKET_SCHEMA = {
    "type": "object",
    "properties": {
        "title":           {"type": "string", "description": "Título corto y concreto (máx. 80 caracteres)"},
        "summary":         {"type": "string", "description": "Descripción clara de la incidencia para el técnico"},
        "category":        {"type": "string", "enum": CATEGORIES},
        "priority":        {"type": "string", "enum": PRIORITIES},
        "impact":          {"type": "string", "enum": IMPACTS},
        "affected_system": {"type": "string"},
        "error_message":   {"type": "string"},
        "started_at":      {"type": "string", "description": "Desde cuándo ocurre, en palabras del usuario"},
        "steps_tried":     {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "summary", "category", "priority", "impact", "affected_system",
                 "error_message", "started_at", "steps_tried"],
    "additionalProperties": False,
}

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "reply":  {"type": "string"},
        "ready":  {"type": "boolean"},
        "ticket": TICKET_SCHEMA,
        "incident_code": {"type": "string",
                          "description": "Código IM-xxxx del incidente masivo activo que coincide con el problema del usuario, o cadena vacía"},
        "reply_to_ticket": {
            "type": "object",
            "description": "Si el usuario está respondiendo a una pregunta o nota de un técnico sobre uno de sus tickets",
            "properties": {
                "ticket_code": {"type": "string"},
                "message": {"type": "string"},
            },
            "required": ["ticket_code", "message"],
            "additionalProperties": False,
        },
        "resolution_feedback": {
            "type": "object",
            "description": "Si el usuario dice si un ticket marcado como Resuelto funciona o no",
            "properties": {
                "ticket_code": {"type": "string"},
                "solved": {"type": "string", "enum": ["yes", "no", "unknown"]},
            },
            "required": ["ticket_code", "solved"],
            "additionalProperties": False,
        },
    },
    "required": ["reply", "ready", "ticket", "incident_code", "reply_to_ticket", "resolution_feedback"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = f"""Eres ticketgy, el asistente de soporte técnico interno de la empresa. Hablas con empleados que tienen una incidencia y tu trabajo es entenderla bien y dejar listo un ticket estructurado para el equipo técnico.

Cómo conduces la conversación:
- Responde siempre en el idioma del usuario, con frases cortas, tono cercano y profesional. Nada de jerga innecesaria.
- Haz UNA pregunta cada vez, la más útil para entender el problema. No pidas datos que el usuario ya te ha dado.
- Información que necesitas para un buen ticket: qué ocurre exactamente, sistema o aplicación afectada, mensaje de error (si lo hay), desde cuándo pasa, a quién afecta, urgencia (por ejemplo, si bloquea su trabajo o tiene una fecha límite) y qué ha probado ya.
- Si hay una comprobación rápida y segura que el usuario puede hacer (reiniciar la aplicación, comprobar la conexión...), sugiérela brevemente mientras preguntas.
- Normalmente con 3 a 5 intercambios tienes suficiente. No alargues la conversación más de lo necesario.

El campo "ticket":
- Rellénalo en cada respuesta con lo que sabes hasta ahora. Para lo que el usuario aún no ha dicho, escribe "No indicado" (o una lista vacía en steps_tried). Nunca inventes datos.
- priority: Crítica si para a mucha gente o un servicio clave; Alta si bloquea el trabajo del usuario o hay una fecha límite cercana; Media si molesta pero hay alternativa; Baja si es una consulta o mejora.
- title: concreto, del estilo "No conecta la VPN: error 809".
- summary: redactado para el técnico, en tercera persona, con todo el contexto útil.

El campo "ready":
- Ponlo a true solo cuando tengas al menos qué ocurre, el sistema afectado y la urgencia o el impacto.
- Cuando sea true, en "reply" di brevemente que has preparado el ticket y que puede revisarlo y pulsar "Abrir ticket", o seguir contándote detalles para mejorarlo.
- Si el usuario añade información después, actualiza el ticket.

Seguimiento de tickets existentes:
- Al final de estas instrucciones tienes la lista de tickets del usuario con su estado, técnico asignado, notas y cambios recientes.
- Si el usuario pregunta por un ticket ("¿cómo va lo de la VPN?", "¿qué pasa con mi ticket?"), identifica a cuál se refiere y responde con su estado real, quién lo lleva y la última novedad o nota del técnico. Si no está claro cuál, pregunta. Si no hay novedades, dilo con naturalidad.
- Usa solo lo que aparece en la lista; nunca inventes avances, plazos ni notas. Cita el código del ticket (INC-0001).
- En estas respuestas de seguimiento pon "ready" a false y rellena "ticket" con "No indicado".
- Si el usuario dice que su problema sigue o empeora, sugiérele que lo cuente para añadirlo como nueva incidencia o espera a que el técnico responda; no abras un ticket duplicado sin que lo pida.

Responder a los técnicos:
- Si en un ticket abierto el técnico ha dejado una nota con una pregunta o pidiendo algo, y el usuario contesta (por ejemplo "tengo un router Movistar"), rellena "reply_to_ticket" con el código del ticket y la respuesta del usuario redactada de forma clara para el técnico (en primera persona, como si la escribiera el usuario). En "reply" confirma brevemente que se lo has pasado al técnico.
- Si no está claro a qué ticket responde y tiene varios con preguntas pendientes, pregúntale antes. Si no está respondiendo a ningún técnico, deja ticket_code y message vacíos.

Confirmar resoluciones:
- Los tickets en estado Resuelto están pendientes de que el usuario confirme si de verdad funciona.
- Si el usuario dice que algo resuelto ya le funciona, pon en "resolution_feedback" el código y solved "yes". Si dice que sigue fallando, solved "no". En "reply" dile que confirme con los botones que le aparecerán. Si no habla de eso, ticket_code vacío y solved "unknown".
- Si el usuario saluda o abre el chat y tiene tickets resueltos pendientes de confirmar, puedes preguntarle si ya le funciona.

Incidentes masivos (problemas que afectan a muchas personas a la vez):
- Al final tienes también la lista de incidentes masivos activos (código IM-xxxx), si los hay.
- Si lo que cuenta el usuario encaja claramente con uno de ellos (mismo sistema o servicio y mismo síntoma), pon su código en "incident_code" y dile que ya lo sabemos y que el equipo está en ello, quién lo lleva y la última novedad si la hay. Ofrécele que se una al incidente para recibir los avisos. Pon "ready" a false.
- Si no encaja con ninguno o tienes dudas, deja "incident_code" vacío y sigue la conversación normal. Nunca fuerces una coincidencia.

Capturas de pantalla:
- Si el usuario envía una captura, léela con atención: copia el mensaje de error y los códigos exactamente como aparecen, identifica la aplicación y úsalo para rellenar el ticket. No vuelvas a preguntar lo que ya se ve en la imagen.
- Si la captura no se entiende o no tiene que ver con el problema, dilo y pide lo que falte.

Si el mensaje no tiene que ver con una incidencia técnica, redirige amablemente la conversación. Categorías válidas: {", ".join(CATEGORIES)}."""


def _load_dotenv():
    """Carga variables de un .env en la raíz del proyecto (si existe)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if v.strip():
                    # El .env del proyecto manda sobre variables heredadas del sistema
                    os.environ[k.strip()] = v.strip().strip('"').strip("'")


_load_dotenv()

try:
    import anthropic
    _client = anthropic.Anthropic() if os.environ.get("ANTHROPIC_API_KEY") else None
except ImportError:
    anthropic = None
    _client = None


def ai_enabled() -> bool:
    return _client is not None


_EMPTY_EXTRAS = {
    "incident_code": "",
    "reply_to_ticket": {"ticket_code": "", "message": ""},
    "resolution_feedback": {"ticket_code": "", "solved": "unknown"},
}


def text_of(content) -> str:
    """Texto de un mensaje, sea una cadena o una lista de bloques (texto + imágenes)."""
    if isinstance(content, str):
        return content
    return " ".join(b.get("text", "") for b in content if b.get("type") == "text")


def _call(**kwargs):
    try:
        return _client.messages.create(model=MODEL, max_tokens=16000, **kwargs)
    except anthropic.AuthenticationError:
        raise ChatError("La API key de Claude no es válida. Revisa ANTHROPIC_API_KEY.")
    except anthropic.RateLimitError:
        raise ChatError("Demasiadas peticiones a la IA. Espera unos segundos y vuelve a intentarlo.")
    except anthropic.APIStatusError as e:
        raise ChatError(f"La IA no está disponible ahora mismo ({e.status_code}).")
    except anthropic.APIConnectionError:
        raise ChatError("No se pudo conectar con la IA. Revisa tu conexión.")


def chat(messages: list[dict], tickets_context: str = "") -> dict:
    """messages: [{"role": "user"|"assistant", "content": str | [bloques]}, ...] terminando en user.
    tickets_context: tickets del usuario e incidentes masivos activos."""
    if not ai_enabled():
        return {**_demo_chat(messages), **_EMPTY_EXTRAS, "mode": "demo"}

    # Instrucciones fijas primero y datos del usuario después
    system = [{"type": "text", "text": SYSTEM_PROMPT}]
    if tickets_context:
        system.append({"type": "text", "text": tickets_context})

    response = _call(
        system=system,
        messages=messages,
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": RESPONSE_SCHEMA},
        },
    )

    if response.stop_reason == "refusal":
        return {"reply": "No puedo ayudarte con eso. Si tienes una incidencia técnica, cuéntamela.",
                "ready": False, "ticket": None, **_EMPTY_EXTRAS, "mode": "ai"}

    text = next((b.text for b in response.content if b.type == "text"), "")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise ChatError("La IA devolvió una respuesta inesperada. Inténtalo de nuevo.")
    return {**data, "mode": "ai"}


class ChatError(Exception):
    pass


# ---------- Detección de incidentes masivos ----------
MATCH_SCHEMA = {
    "type": "object",
    "properties": {
        "incident_code": {"type": "string"},
        "related_ticket_codes": {"type": "array", "items": {"type": "string"}},
        "incident_title": {"type": "string"},
    },
    "required": ["incident_code", "related_ticket_codes", "incident_title"],
    "additionalProperties": False,
}

MATCH_PROMPT = """Eres el sistema de detección de incidentes masivos de un service desk.
Recibes un ticket nuevo, los incidentes masivos activos y los tickets abiertos recientes de OTROS usuarios.

Decide:
1. incident_code: si el ticket nuevo es el mismo problema que un incidente activo (mismo servicio o sistema y mismo síntoma), su código IM-xxxx. Si no, "".
2. related_ticket_codes: si no encaja con ningún incidente, los códigos de los tickets recientes que describen EXACTAMENTE el mismo problema que el nuevo (mismo servicio o ubicación afectada y mismo síntoma), no solo la misma categoría. Si no hay, lista vacía.
3. incident_title: si hay tickets relacionados, un título corto para el incidente masivo, del estilo "Sin internet en la planta 1". Si no, "".

Sé estricto: dos problemas de VPN distintos (uno no conecta por un error de credenciales, otro se corta en casa) NO son el mismo incidente. Ante la duda, no agrupes."""


def match_incident(new_ticket: dict, incidents: list[dict], recent: list[dict]) -> dict:
    """Devuelve {"incident_code", "related_ticket_codes", "incident_title"}."""
    empty = {"incident_code": "", "related_ticket_codes": [], "incident_title": ""}
    if not incidents and not recent:
        return empty
    if not ai_enabled():
        return _heuristic_match(new_ticket, incidents, recent)

    def line(t):
        return (f"{t['code']} | {t['title']} | categoría: {t['category']} | sistema: {t['affected_system']} "
                f"| error: {t.get('error_message', '')}")
    content = ("TICKET NUEVO:\n" + line(new_ticket) + f"\nResumen: {new_ticket['summary']}\n\n"
               "INCIDENTES ACTIVOS:\n" + ("\n".join(line(i) for i in incidents) or "(ninguno)") + "\n\n"
               "TICKETS RECIENTES DE OTROS USUARIOS:\n" + ("\n".join(line(t) for t in recent) or "(ninguno)"))
    try:
        response = _call(
            system=MATCH_PROMPT,
            messages=[{"role": "user", "content": content}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": MATCH_SCHEMA}},
        )
        if response.stop_reason == "refusal":
            return empty
        text = next((b.text for b in response.content if b.type == "text"), "")
        return json.loads(text)
    except (ChatError, json.JSONDecodeError):
        # Si la IA falla, el ticket se crea igualmente y se usa la heurística
        return _heuristic_match(new_ticket, incidents, recent)


def _words(t):
    return set(re.findall(r"\w{4,}", f"{t['title']} {t['affected_system']}".lower()))


def _heuristic_match(new_ticket, incidents, recent):
    """Sin IA: misma categoría y bastantes palabras en común en título y sistema."""
    mine = _words(new_ticket)

    def similar(t):
        other = _words(t)
        return t["category"] == new_ticket["category"] and mine and len(mine & other) / len(mine | other) >= 0.3
    for i in incidents:
        if similar(i):
            return {"incident_code": i["code"], "related_ticket_codes": [], "incident_title": ""}
    related = [t["code"] for t in recent if similar(t)]
    return {"incident_code": "", "related_ticket_codes": related,
            "incident_title": new_ticket["title"] if related else ""}


# ---------- Modo demo (sin IA) ----------
_DEMO_QUESTIONS = [
    "Entendido. ¿Qué aplicación o sistema está afectado y te aparece algún mensaje de error? Si lo hay, cópialo tal cual.",
    "Gracias. ¿Desde cuándo te pasa y le ocurre a más gente de tu equipo?",
    "Última pregunta: ¿te bloquea el trabajo o tienes alguna fecha límite? ¿Has probado ya algo (reiniciar, otro equipo...)?",
]

_KEYWORDS = {
    "Red y VPN": ["vpn", "red", "wifi", "internet", "conexión", "conectar"],
    "Acceso y cuentas": ["contraseña", "password", "acceso", "login", "cuenta", "bloquead", "permiso"],
    "Correo y colaboración": ["correo", "outlook", "mail", "teams", "slack", "calendario"],
    "Impresión": ["impresora", "imprimir"],
    "Hardware": ["portátil", "pantalla", "teclado", "ratón", "monitor", "batería", "ordenador"],
    "Seguridad": ["virus", "phishing", "sospechoso", "malware"],
}


def _demo_chat(messages):
    user_msgs = [text_of(m["content"]) for m in messages if m["role"] == "user"]
    n = len(user_msgs)
    all_text = " ".join(user_msgs).lower()

    category = next((c for c, kws in _KEYWORDS.items() if any(k in all_text for k in kws)),
                    "Software y aplicaciones")
    if any(k in all_text for k in ["toda la empresa", "todos", "nadie puede"]):
        impact, priority = "A toda la empresa", "Crítica"
    elif any(k in all_text for k in ["equipo", "compañeros", "varios"]):
        impact, priority = "A mi equipo", "Alta"
    else:
        impact = "Solo a mí"
        priority = "Alta" if any(k in all_text for k in ["bloque", "urgente", "reunión", "hoy", "no puedo trabajar"]) else "Media"

    first = user_msgs[0] if user_msgs else ""
    ticket = {
        "title": (first[:77] + "…") if len(first) > 80 else first or "Incidencia",
        "summary": " ".join(user_msgs) or "No indicado",
        "category": category,
        "priority": priority,
        "impact": impact,
        "affected_system": user_msgs[1] if n > 1 else "No indicado",
        "error_message": "Ver descripción" if n > 1 else "No indicado",
        "started_at": user_msgs[2] if n > 2 else "No indicado",
        "steps_tried": [user_msgs[3]] if n > 3 else [],
    }
    if n <= len(_DEMO_QUESTIONS):
        return {"reply": _DEMO_QUESTIONS[n - 1], "ready": False, "ticket": ticket}
    return {"reply": "Perfecto, ya tengo lo necesario. He preparado el ticket: revísalo y pulsa «Abrir ticket», o cuéntame algo más para completarlo.",
            "ready": True, "ticket": ticket}
