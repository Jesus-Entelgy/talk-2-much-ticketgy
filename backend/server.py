"""
ticketgy - servidor local
  - Sirve los estáticos de ./public
  - API con SQLite (./data/ticketgy.db)

Autenticación
  POST /api/register  {first_name, last_name, email, password}
  POST /api/login     {email, password}
  POST /api/logout
  GET  /api/me

Usuario
  GET  /api/conversation         conversación activa (para retomarla al recargar)
  POST /api/conversation/reset   empieza una conversación nueva
  POST /api/chat                 {message: texto | [texto + captura]}  -> respuesta IA + borrador
  GET  /api/tickets              tickets del usuario con su historial
  POST /api/tickets              {ticket, messages}  -> abre y autoasigna el ticket
  POST /api/integrations/foundry/tickets
                                  {ticket, messages}  -> integración Foundry (Bearer token)
  GET  /api/notifications        novedades no vistas (estado, notas, reasignaciones)
  POST /api/notifications/seen   {ids: [...]}
  POST /api/tickets/<id>/reply   {body}  responde al técnico
  POST /api/tickets/<id>/confirm {solved, comment}  confirma o rechaza la resolución
  POST /api/tickets/<id>/rate    {rating 1-5, comment}

  GET  /api/attachments/<id>     captura de pantalla (dueño del ticket o personal técnico)

Técnico (rol "technician")
  GET  /api/tech/tickets?scope=mine|all&status=active|overdue|<estado>|all
  GET  /api/tech/tickets/<id>                detalle + conversación + historial
  POST /api/tech/tickets/<id>/status         {status}
  POST /api/tech/tickets/<id>/notes          {body, internal}  internal = solo técnicos
  POST /api/tech/tickets/<id>/assign         {technician_id}
  GET  /api/tech/technicians                 equipo con su carga
  GET  /api/tech/incidents                   incidentes masivos con sus tickets
  POST /api/tech/incidents/<id>/update       {body}  nota a todos los afectados
  POST /api/tech/incidents/<id>/resolve      {body}  resuelve todos los tickets del incidente

Técnicos y responsables (rol "manager")
  GET  /api/stats                            métricas para el panel del responsable

Uso:  python server.py [puerto]   (por defecto 5173)
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import ai

ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(ROOT, "data", "ticketgy.db")
SCHEMA = os.path.join(ROOT, "schema.sql")
SESSION_DAYS = 7
COOKIE = "tg_session"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
FRONTEND_ORIGINS = {
    "http://127.0.0.1:3000",
    "http://localhost:3000",
}

STATUSES = ["Abierto", "En curso", "Resuelto", "Cerrado"]
OPEN_STATUSES = ("Abierto", "En curso")
# Plazos (horas): (primera respuesta del técnico, resolución)
SLA_HOURS = {"Crítica": (1, 4), "Alta": (4, 8), "Media": (8, 24), "Baja": (24, 72)}
INCIDENT_WINDOW_HOURS = 4          # tickets parecidos en este margen pueden agruparse
INCIDENT_MIN_USERS = 3             # personas distintas para declarar un incidente masivo
MAX_BODY = 12_000_000              # el chat puede llevar capturas de pantalla
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
PRIORITY_RANK = {"Crítica": 0, "Alta": 1, "Media": 2, "Baja": 3}
PRIORITY_ORDER = "CASE k.priority WHEN 'Crítica' THEN 0 WHEN 'Alta' THEN 1 WHEN 'Media' THEN 2 ELSE 3 END"


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- Base de datos ----------
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _add_column(conn, table, column, ddl):
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with db() as conn, open(SCHEMA, encoding="utf-8") as f:
        conn.executescript(f.read())
        # Migraciones para bases de datos ya creadas
        _add_column(conn, "users", "role", "TEXT NOT NULL DEFAULT 'user'")
        _add_column(conn, "technicians", "user_id", "INTEGER REFERENCES users(id) ON DELETE SET NULL")
        _add_column(conn, "tickets", "technician_id", "INTEGER REFERENCES technicians(id) ON DELETE SET NULL")
        _add_column(conn, "tickets", "updated_at", "TEXT")
        _add_column(conn, "tickets", "incident_id", "INTEGER REFERENCES incidents(id) ON DELETE SET NULL")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_incident ON tickets(incident_id)")
        _add_column(conn, "ticket_events", "internal", "INTEGER NOT NULL DEFAULT 0")
        _add_column(conn, "tickets", "rating", "INTEGER")
        _add_column(conn, "tickets", "rating_comment", "TEXT")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_technician ON tickets(technician_id, status)")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_technicians_user ON technicians(user_id)")


def add_event(conn, ticket_id, kind, detail="", actor_user_id=None, seen=0, internal=False):
    """Eventos del historial. Los internos (notas entre técnicos) nunca llegan al usuario."""
    conn.execute(
        "INSERT INTO ticket_events (ticket_id, actor_user_id, kind, detail, seen, internal) VALUES (?, ?, ?, ?, ?, ?)",
        (ticket_id, actor_user_id, kind, detail, 1 if internal else seen, 1 if internal else 0),
    )
    conn.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (now_iso(), ticket_id))


# ---------- Asignación automática ----------
def _load_sql():
    return ("(SELECT COUNT(*) FROM tickets k WHERE k.technician_id = t.id "
            f"AND k.status IN ({','.join('?' * len(OPEN_STATUSES))}))")


def pick_technician(conn, category):
    """Técnico activo especialista en la categoría con menos tickets abiertos.
    Si nadie cubre la categoría, el técnico activo con menos carga."""
    row = conn.execute(
        f"SELECT t.id FROM technicians t "
        f"JOIN technician_categories c ON c.technician_id = t.id AND c.category = ? "
        f"WHERE t.active = 1 ORDER BY {_load_sql()}, t.id LIMIT 1",
        (category, *OPEN_STATUSES),
    ).fetchone()
    if not row:
        row = conn.execute(
            f"SELECT t.id FROM technicians t WHERE t.active = 1 ORDER BY {_load_sql()}, t.id LIMIT 1",
            OPEN_STATUSES,
        ).fetchone()
    return row["id"] if row else None


def technician_name(conn, technician_id):
    r = conn.execute("SELECT first_name, last_name FROM technicians WHERE id = ?", (technician_id,)).fetchone()
    return f"{r['first_name']} {r['last_name']}" if r else ""


def assign_unassigned(conn):
    """Asigna los tickets abiertos que aún no tienen técnico. Devuelve cuántos."""
    rows = conn.execute(
        f"SELECT id, category FROM tickets WHERE technician_id IS NULL "
        f"AND status IN ({','.join('?' * len(OPEN_STATUSES))}) ORDER BY id",
        OPEN_STATUSES,
    ).fetchall()
    n = 0
    for r in rows:
        tech = pick_technician(conn, r["category"])
        if tech:
            conn.execute("UPDATE tickets SET technician_id = ? WHERE id = ?", (tech, r["id"]))
            add_event(conn, r["id"], "assigned", technician_name(conn, tech), seen=1)
            n += 1
    return n


TICKET_SELECT = (
    "SELECT k.*, t.first_name AS tech_first, t.last_name AS tech_last, t.email AS tech_email, "
    "u.first_name AS req_first, u.last_name AS req_last, u.email AS req_email, "
    "i.title AS incident_title, i.status AS incident_status, "
    # Primera acción de un técnico (respuesta) y primera resolución, para los plazos
    "(SELECT MIN(e.created_at) FROM ticket_events e JOIN users a ON a.id = e.actor_user_id "
    " WHERE e.ticket_id = k.id AND a.role = 'technician' AND e.internal = 0 "
    " AND e.kind IN ('status','note','reassigned')) AS first_response_at, "
    # Último evento visible: si es del usuario (respuesta, reapertura), el técnico tiene algo pendiente
    "(SELECT e.kind FROM ticket_events e WHERE e.ticket_id = k.id AND e.internal = 0 "
    " ORDER BY e.id DESC LIMIT 1) AS last_kind, "
    "(SELECT MIN(e.created_at) FROM ticket_events e WHERE e.ticket_id = k.id AND e.kind = 'status' "
    " AND e.detail IN ('Resuelto','Cerrado')) AS resolved_at, "
    "(SELECT GROUP_CONCAT(id) FROM attachments x WHERE x.ticket_id = k.id) AS attachment_ids "
    "FROM tickets k LEFT JOIN technicians t ON t.id = k.technician_id "
    "JOIN users u ON u.id = k.user_id "
    "LEFT JOIN incidents i ON i.id = k.incident_id "
)


def parse_ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def compute_sla(priority, status, created_at, first_response_at, resolved_at, now=None):
    """Fase del plazo en curso y si se ha cumplido o vencido."""
    now = now or datetime.now(timezone.utc)
    resp_h, res_h = SLA_HOURS.get(priority, (24, 72))
    created = parse_ts(created_at)
    resp_due = created + timedelta(hours=resp_h)
    res_due = created + timedelta(hours=res_h)
    first, resolved = parse_ts(first_response_at), parse_ts(resolved_at)
    if status in ("Resuelto", "Cerrado"):
        done = resolved or now
        return {"phase": "done", "due_at": res_due.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "met": done <= res_due, "breached": done > res_due}
    phase, due = ("response", resp_due) if not first else ("resolution", res_due)
    return {"phase": phase, "due_at": due.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "met": None, "breached": now > due}

EVENT_SELECT = (
    "SELECT e.*, a.first_name AS actor_first, a.last_name AS actor_last, a.role AS actor_role "
    "FROM ticket_events e LEFT JOIN users a ON a.id = e.actor_user_id "
)


def events_for(conn, ticket_ids, include_internal=False):
    """{ticket_id: [eventos]} en orden cronológico. Las notas internas solo para técnicos."""
    if not ticket_ids:
        return {}
    marks = ",".join("?" * len(ticket_ids))
    out = {i: [] for i in ticket_ids}
    only_public = "" if include_internal else "AND e.internal = 0 "
    for e in conn.execute(EVENT_SELECT + f"WHERE e.ticket_id IN ({marks}) {only_public}ORDER BY e.id", ticket_ids):
        out[e["ticket_id"]].append(public_event(e))
    return out


def incident_code(incident_id):
    return f"IM-{incident_id:04d}" if incident_id else None


def active_incidents(conn):
    rows = conn.execute(
        "SELECT i.*, t.first_name || ' ' || t.last_name AS tech, "
        "(SELECT COUNT(DISTINCT k.user_id) FROM tickets k WHERE k.incident_id = i.id) AS affected "
        "FROM incidents i LEFT JOIN technicians t ON t.id = i.technician_id "
        "WHERE i.status = 'Activo' ORDER BY i.id").fetchall()
    out = []
    for r in rows:
        last = conn.execute(
            "SELECT e.detail, e.created_at FROM ticket_events e JOIN tickets k ON k.id = e.ticket_id "
            "WHERE k.incident_id = ? AND e.kind = 'note' AND e.internal = 0 ORDER BY e.id DESC LIMIT 1",
            (r["id"],)).fetchone()
        out.append({
            "id": r["id"], "code": incident_code(r["id"]), "title": r["title"], "category": r["category"],
            "affected_system": r["affected_system"], "priority": r["priority"], "status": r["status"],
            "technician": r["tech"], "technician_id": r["technician_id"], "affected": r["affected"],
            "created_at": r["created_at"],
            "last_update": {"detail": last["detail"], "created_at": last["created_at"]} if last else None,
        })
    return out


def incidents_context(conn):
    incs = active_incidents(conn)
    if not incs:
        return "Incidentes masivos activos: ninguno."
    lines = [f"- {i['code']} | {i['title']} | categoría: {i['category']} | sistema: {i['affected_system']} "
             f"| desde: {i['created_at']} | personas afectadas: {i['affected']} | lo lleva: {i['technician'] or 'sin asignar'}"
             + (f" | última novedad: {i['last_update']['detail']}" if i["last_update"] else "")
             for i in incs]
    return "Incidentes masivos activos:\n" + "\n".join(lines)


def link_to_incident(conn, ticket_id, incident, notify=True):
    """Vincula un ticket a un incidente y lo pasa al técnico que lo lleva."""
    conn.execute("UPDATE tickets SET incident_id = ?, technician_id = COALESCE(?, technician_id) WHERE id = ?",
                 (incident["id"], incident["technician_id"], ticket_id))
    add_event(conn, ticket_id, "incident", f"{incident_code(incident['id'])} · {incident['title']}",
              seen=0 if notify else 1)


def detect_incident(ticket_id):
    """Tras abrir un ticket: lo une a un incidente activo parecido o, si varias personas
    han reportado lo mismo en las últimas horas, crea un incidente masivo nuevo."""
    with db() as conn:
        row = conn.execute(TICKET_SELECT + "WHERE k.id = ?", (ticket_id,)).fetchone()
        if not row or row["incident_id"]:
            return None
        new = public_ticket(row)
        since = (datetime.now(timezone.utc) - timedelta(hours=INCIDENT_WINDOW_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        recent = [public_ticket(r) for r in conn.execute(
            TICKET_SELECT + "WHERE k.id != ? AND k.user_id != ? AND k.incident_id IS NULL "
            f"AND k.status IN ({','.join('?' * len(OPEN_STATUSES))}) AND k.created_at >= ? ORDER BY k.id",
            (ticket_id, row["user_id"], *OPEN_STATUSES, since))]
        incidents = active_incidents(conn)
    match = ai.match_incident(new, incidents, recent)

    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        by_code = {i["code"]: i for i in active_incidents(conn)}
        if match["incident_code"] in by_code:
            link_to_incident(conn, ticket_id, by_code[match["incident_code"]], notify=False)
            return match["incident_code"]
        related = [t for t in recent if t["code"] in set(match["related_ticket_codes"])]
        users = {t["requester"]["email"] for t in related} | {new["requester"]["email"]}
        if len(users) < INCIDENT_MIN_USERS:
            return None
        group = sorted(related + [new], key=lambda t: t["id"])
        priority = min((t["priority"] for t in group), key=lambda p: PRIORITY_RANK[p])
        owner = group[0]["technician"]["id"] if group[0]["technician"] else pick_technician(conn, new["category"])
        title = (match["incident_title"] or new["title"])[:120]
        cur = conn.execute(
            "INSERT INTO incidents (title, category, affected_system, priority, technician_id) VALUES (?, ?, ?, ?, ?)",
            (title, new["category"], new["affected_system"], priority, owner))
        incident = {"id": cur.lastrowid, "title": title, "technician_id": owner}
        for t in group:
            link_to_incident(conn, t["id"], incident, notify=t["id"] != ticket_id)
            if PRIORITY_RANK[t["priority"]] > PRIORITY_RANK[priority]:
                conn.execute("UPDATE tickets SET priority = ? WHERE id = ?", (priority, t["id"]))
        return incident_code(incident["id"])


def active_conversation(conn, user_id):
    return conn.execute("SELECT * FROM conversations WHERE user_id = ? AND status = 'active' "
                        "ORDER BY id DESC LIMIT 1", (user_id,)).fetchone()


def user_ticket_by_code(conn, user_id, code):
    m = re.fullmatch(r"INC-(\d+)", str(code or "").strip().upper())
    if not m:
        return None
    return conn.execute("SELECT * FROM tickets WHERE id = ? AND user_id = ?", (int(m.group(1)), user_id)).fetchone()


def tickets_context(conn, user_id):
    """Resumen de los tickets del usuario para que la IA pueda responder sobre ellos."""
    rows = conn.execute(TICKET_SELECT + "WHERE k.user_id = ? ORDER BY k.id DESC LIMIT 10",
                        (user_id,)).fetchall()
    if not rows:
        return "El usuario todavía no tiene ningún ticket."
    evs = events_for(conn, [r["id"] for r in rows])
    lines = []
    for r in rows:
        t = public_ticket(r)
        tech = t["technician"]["name"] if t["technician"] else "sin asignar"
        status = t["status"] + (" (pendiente de que el usuario confirme si está solucionado)"
                                if t["awaiting_confirmation"] else "")
        lines.append(f"- {t['code']} | {t['title']} | estado: {status} | prioridad: {t['priority']} "
                     f"| técnico: {tech} | abierto: {t['created_at']} | última actividad: {t['updated_at']}")
        labels = {"note": "nota del técnico", "status": "cambio de estado a", "reassigned": "reasignado a",
                  "reply": "respuesta del usuario", "reopened": "el usuario dijo que sigue fallando",
                  "confirmed": "el usuario confirmó que está solucionado"}
        for e in evs[r["id"]][-8:]:          # events_for ya excluye las notas internas
            if e["kind"] in labels:
                who = e["actor"] or "Sistema"
                lines.append(f"    · {e['created_at']} {who}, {labels[e['kind']]}: {e['detail']}")
    return "Tickets del usuario (del más reciente al más antiguo):\n" + "\n".join(lines)


# ---------- Contraseñas (scrypt) ----------
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, hash_hex = stored.split("$")
        h = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
        return hmac.compare_digest(h.hex(), hash_hex)
    except ValueError:
        return False


# Hash ficticio para que el login tarde lo mismo exista o no el email
_DUMMY_HASH = hash_password(secrets.token_hex(8))


# ---------- Serialización ----------
def public_user(row):
    return {
        "id": row["id"],
        "first_name": row["first_name"],
        "last_name": row["last_name"],
        "email": row["email"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def public_ticket(row, with_transcript=False):
    t = {
        "id": row["id"],
        "code": f"INC-{row['id']:04d}",
        "title": row["title"],
        "summary": row["summary"],
        "category": row["category"],
        "priority": row["priority"],
        "impact": row["impact"],
        "affected_system": row["affected_system"],
        "error_message": row["error_message"],
        "started_at": row["started_at"],
        "steps_tried": json.loads(row["steps_tried"]),
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"] or row["created_at"],
        "technician": {
            "id": row["technician_id"],
            "name": f"{row['tech_first']} {row['tech_last']}",
            "email": row["tech_email"],
        } if row["tech_first"] else None,
        "requester": {
            "name": f"{row['req_first']} {row['req_last']}",
            "email": row["req_email"],
        },
        "sla": compute_sla(row["priority"], row["status"], row["created_at"],
                           row["first_response_at"], row["resolved_at"]),
        "incident": {
            "id": row["incident_id"], "code": incident_code(row["incident_id"]),
            "title": row["incident_title"], "status": row["incident_status"],
        } if row["incident_id"] else None,
        "attachments": [int(x) for x in row["attachment_ids"].split(",")] if row["attachment_ids"] else [],
        "awaiting_confirmation": row["status"] == "Resuelto",
        "user_replied": row["last_kind"] in ("reply", "reopened"),
        "rating": row["rating"],
        "rating_comment": row["rating_comment"],
    }
    if with_transcript:
        t["transcript"] = json.loads(row["transcript"])
    return t


def public_event(e):
    return {
        "id": e["id"],
        "ticket_id": e["ticket_id"],
        "kind": e["kind"],
        "detail": e["detail"],
        "actor": f"{e['actor_first']} {e['actor_last']}" if e["actor_first"] else None,
        "actor_role": e["actor_role"],
        "seen": bool(e["seen"]),
        "internal": bool(e["internal"]),
        "created_at": e["created_at"],
    }


# ---------- Servidor ----------
class Handler(BaseHTTPRequestHandler):
    def end_headers(self):
        origin = self.headers.get("Origin")
        if origin in FRONTEND_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        super().end_headers()

    # Utilidades
    def send_json(self, status, data, extra_headers=None):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra_headers or []):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(length) or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

    def session_token(self):
        jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        return jar[COOKIE].value if COOKIE in jar else None

    def session_cookie(self, token, days):
        attrs = f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={days * 86400}"
        return ("Set-Cookie", attrs)

    def current_user(self):
        token = self.session_token()
        if not token:
            return None
        with db() as conn:
            return conn.execute(
                "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
                "WHERE s.token = ? AND s.expires_at > ?",
                (token, datetime.now(timezone.utc).isoformat()),
            ).fetchone()

    def start_session(self, user_id):
        token = secrets.token_urlsafe(32)
        expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()
        with db() as conn:
            conn.execute("INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
                         (token, user_id, expires))
        return self.session_cookie(token, SESSION_DAYS)

    def require_user(self):
        user = self.current_user()
        if not user:
            self.send_json(401, {"error": "No has iniciado sesión"})
        return user

    def require_technician(self):
        """Devuelve (usuario, fila de técnico) o (None, None) tras responder el error."""
        user = self.require_user()
        if not user:
            return None, None
        if user["role"] != "technician":
            self.send_json(403, {"error": "Solo para técnicos"})
            return None, None
        with db() as conn:
            tech = conn.execute("SELECT * FROM technicians WHERE user_id = ?", (user["id"],)).fetchone()
        if not tech:
            self.send_json(403, {"error": "Tu cuenta no está vinculada a ningún técnico"})
            return None, None
        return user, tech

    def require_staff(self):
        """Técnicos y responsables."""
        user = self.require_user()
        if user and user["role"] not in ("technician", "manager"):
            self.send_json(403, {"error": "Solo para el equipo técnico"})
            return None
        return user

    def require_foundry_webhook(self):
        expected = os.environ.get("FOUNDRY_WEBHOOK_TOKEN", "")
        if len(expected) < 32:
            print("FOUNDRY_WEBHOOK_TOKEN debe configurarse con al menos 32 caracteres.",
                  file=sys.stderr)
            self.send_json(503, {"error": "Integración Foundry no configurada"})
            return False

        scheme, separator, supplied = self.headers.get("Authorization", "").partition(" ")
        if (not separator or scheme.lower() != "bearer"
                or not hmac.compare_digest(supplied, expected)):
            self.send_json(401, {"error": "Credencial de integración no válida"})
            return False
        return True

    # Enrutado
    GET_ROUTES = [
        (r"/api/me", "me"),
        (r"/api/tickets", "list_tickets"),
        (r"/api/conversation", "get_conversation"),
        (r"/api/notifications", "notifications"),
        (r"/api/tech/tickets", "tech_list"),
        (r"/api/tech/tickets/(\d+)", "tech_detail"),
        (r"/api/tech/technicians", "tech_team"),
        (r"/api/tech/incidents", "tech_incidents"),
        (r"/api/attachments/(\d+)", "attachment"),
        (r"/api/stats", "stats"),
    ]
    POST_ROUTES = [
        (r"/api/register", "register"),
        (r"/api/login", "login"),
        (r"/api/logout", "logout"),
        (r"/api/chat", "chat"),
        (r"/api/tickets", "create_ticket"),
        (r"/api/integrations/foundry/tickets", "foundry_create_ticket"),
        (r"/api/notifications/seen", "notifications_seen"),
        (r"/api/conversation/reset", "reset_conversation"),
        (r"/api/tickets/(\d+)/reply", "user_reply"),
        (r"/api/tickets/(\d+)/confirm", "confirm_resolution"),
        (r"/api/tickets/(\d+)/rate", "rate_ticket"),
        (r"/api/tech/tickets/(\d+)/status", "tech_status"),
        (r"/api/tech/tickets/(\d+)/notes", "tech_note"),
        (r"/api/tech/tickets/(\d+)/assign", "tech_assign"),
        (r"/api/tech/incidents/(\d+)/update", "incident_update"),
        (r"/api/tech/incidents/(\d+)/resolve", "incident_resolve"),
    ]

    def dispatch(self, routes):
        parts = urlsplit(self.path)
        self.query = parse_qs(parts.query)
        for pattern, name in routes:
            m = re.fullmatch(pattern, parts.path)
            if m:
                return getattr(self, name)(*[int(g) for g in m.groups()])
        return False

    def do_GET(self):
        if self.dispatch(self.GET_ROUTES) is not False:
            return
        return self.send_json(404, {"error": "No encontrado"})

    def do_POST(self):
        if self.dispatch(self.POST_ROUTES) is False:
            self.send_json(404, {"error": "No encontrado"})

    def do_OPTIONS(self):
        origin = self.headers.get("Origin")
        if origin not in FRONTEND_ORIGINS:
            self.send_response(403)
            self.end_headers()
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    # ---------- Autenticación ----------
    def me(self):
        user = self.require_user()
        if not user:
            return
        data = {"user": public_user(user), "ai": ai.ai_enabled(), "sla_hours": SLA_HOURS}
        if user["role"] == "technician":
            with db() as conn:
                t = conn.execute("SELECT id, first_name, last_name FROM technicians WHERE user_id = ?",
                                 (user["id"],)).fetchone()
            data["technician"] = {"id": t["id"], "name": f"{t['first_name']} {t['last_name']}"} if t else None
        return self.send_json(200, data)

    def register(self):
        data = self.read_json()
        if data is None:
            return self.send_json(400, {"error": "Petición no válida"})
        first = str(data.get("first_name", "")).strip()
        last = str(data.get("last_name", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))

        if not first or not last:
            return self.send_json(400, {"error": "Nombre y apellido son obligatorios"})
        if not EMAIL_RE.match(email):
            return self.send_json(400, {"error": "Email no válido"})
        if len(password) < 8:
            return self.send_json(400, {"error": "La contraseña debe tener al menos 8 caracteres"})

        try:
            with db() as conn:
                cur = conn.execute(
                    "INSERT INTO users (first_name, last_name, email, password) VALUES (?, ?, ?, ?)",
                    (first, last, email, hash_password(password)),
                )
                user = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        except sqlite3.IntegrityError:
            return self.send_json(409, {"error": "Ya existe una cuenta con ese email"})

        return self.send_json(201, {"user": public_user(user)}, [self.start_session(user["id"])])

    def login(self):
        data = self.read_json()
        if data is None:
            return self.send_json(400, {"error": "Petición no válida"})
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))

        with db() as conn:
            user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        ok = verify_password(password, user["password"] if user else _DUMMY_HASH)
        if not user or not ok:
            return self.send_json(401, {"error": "Email o contraseña incorrectos"})

        return self.send_json(200, {"user": public_user(user)}, [self.start_session(user["id"])])

    def logout(self):
        token = self.session_token()
        if token:
            with db() as conn:
                conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        return self.send_json(200, {"ok": True}, [self.session_cookie("", 0)])

    # ---------- Usuario: chat e incidencias ----------
    def _incident_for_user(self, conn, user_id, code):
        inc = next((i for i in active_incidents(conn) if i["code"] == code), None) if code else None
        if not inc:
            return None
        joined = conn.execute("SELECT 1 FROM tickets WHERE user_id = ? AND incident_id = ?",
                              (user_id, inc["id"])).fetchone()
        return {**inc, "joined": bool(joined)}

    def get_conversation(self):
        user = self.require_user()
        if not user:
            return
        with db() as conn:
            conv = active_conversation(conn, user["id"])
            if not conv:
                return self.send_json(200, {"conversation": None})
            return self.send_json(200, {"conversation": {
                "id": conv["id"],
                "messages": json.loads(conv["messages"]),
                "draft": json.loads(conv["draft"]) if conv["draft"] else None,
                "incident": self._incident_for_user(conn, user["id"], conv["incident_code"]),
                "created_at": conv["created_at"],
            }})

    def reset_conversation(self):
        user = self.require_user()
        if not user:
            return
        with db() as conn:
            conn.execute("UPDATE conversations SET status = 'abandoned', updated_at = ? "
                         "WHERE user_id = ? AND status = 'active'", (now_iso(), user["id"]))
        return self.send_json(200, {"ok": True})

    def chat(self):
        user = self.require_user()
        if not user:
            return
        data = self.read_json() or {}
        with db() as conn:
            conv = active_conversation(conn, user["id"])
            history = json.loads(conv["messages"]) if conv else []
        messages = clean_messages(history + [{"role": "user", "content": data.get("message", "")}])
        if not messages:
            too_long = len(history) >= 39
            return self.send_json(400, {"error": "La conversación es muy larga. Pulsa «Empezar de nuevo» para seguir."
                                        if too_long else "Mensaje no válido"})
        with db() as conn:
            context = tickets_context(conn, user["id"]) + "\n\n" + incidents_context(conn)
        try:
            result = ai.chat(messages, context)
        except ai.ChatError as e:
            return self.send_json(502, {"error": str(e)})

        with db() as conn:
            result["incident"] = self._incident_for_user(conn, user["id"], result.get("incident_code"))
            result["forwarded"] = None
            result["confirm"] = None
            # La IA ha detectado que el usuario responde a una pregunta del técnico: se añade al ticket
            fwd = result.get("reply_to_ticket") or {}
            target = user_ticket_by_code(conn, user["id"], fwd.get("ticket_code"))
            if target and fwd.get("message", "").strip() and target["status"] != "Cerrado":
                add_event(conn, target["id"], "reply", fwd["message"].strip()[:2000],
                          actor_user_id=user["id"], seen=1)
                result["forwarded"] = {"code": f"INC-{target['id']:04d}", "technician": technician_name(
                    conn, target["technician_id"]) if target["technician_id"] else None}
            # El usuario habla de si un ticket resuelto funciona: se le piden confirmación con botones
            fb = result.get("resolution_feedback") or {}
            target = user_ticket_by_code(conn, user["id"], fb.get("ticket_code"))
            if target and target["status"] == "Resuelto" and fb.get("solved") in ("yes", "no"):
                result["confirm"] = {"id": target["id"], "code": f"INC-{target['id']:04d}",
                                     "title": target["title"], "solved": fb["solved"] == "yes"}
            # Se guarda la conversación (solo si la IA ha respondido bien)
            messages.append({"role": "assistant", "content": result["reply"]})
            draft = json.dumps(result["ticket"], ensure_ascii=False) if result.get("ready") and result.get("ticket") else None
            if conv:
                conn.execute("UPDATE conversations SET messages = ?, draft = ?, incident_code = ?, updated_at = ? "
                             "WHERE id = ?", (json.dumps(messages, ensure_ascii=False), draft,
                                              result.get("incident_code") or None, now_iso(), conv["id"]))
            else:
                conn.execute("INSERT INTO conversations (user_id, messages, draft, incident_code) VALUES (?, ?, ?, ?)",
                             (user["id"], json.dumps(messages, ensure_ascii=False), draft,
                              result.get("incident_code") or None))
        for k in ("reply_to_ticket", "resolution_feedback"):
            result.pop(k, None)
        return self.send_json(200, result)

    # ---------- Usuario: responder, confirmar y valorar ----------
    def _own_ticket(self, conn, user, ticket_id):
        row = conn.execute("SELECT * FROM tickets WHERE id = ? AND user_id = ?", (ticket_id, user["id"])).fetchone()
        if not row:
            self.send_json(404, {"error": "Ticket no encontrado"})
        return row

    def _send_own_ticket(self, conn, ticket_id):
        row = conn.execute(TICKET_SELECT + "WHERE k.id = ?", (ticket_id,)).fetchone()
        return self.send_json(200, {"ticket": {**public_ticket(row), "events": events_for(conn, [ticket_id])[ticket_id]}})

    def user_reply(self, ticket_id):
        user = self.require_user()
        if not user:
            return
        body = str((self.read_json() or {}).get("body", "")).strip()[:2000]
        if not body:
            return self.send_json(400, {"error": "La respuesta está vacía"})
        with db() as conn:
            row = self._own_ticket(conn, user, ticket_id)
            if not row:
                return
            if row["status"] == "Cerrado":
                return self.send_json(400, {"error": "El ticket está cerrado. Cuéntamelo en el chat y abrimos otro."})
            add_event(conn, ticket_id, "reply", body, actor_user_id=user["id"], seen=1)
            return self._send_own_ticket(conn, ticket_id)

    def confirm_resolution(self, ticket_id):
        user = self.require_user()
        if not user:
            return
        data = self.read_json() or {}
        if not isinstance(data.get("solved"), bool):
            return self.send_json(400, {"error": "Falta indicar si está solucionado"})
        comment = str(data.get("comment", "")).strip()[:1000]
        with db() as conn:
            row = self._own_ticket(conn, user, ticket_id)
            if not row:
                return
            if row["status"] != "Resuelto":
                return self.send_json(400, {"error": "Este ticket no está pendiente de confirmación"})
            new_status = "Cerrado" if data["solved"] else "Abierto"
            conn.execute("UPDATE tickets SET status = ? WHERE id = ?", (new_status, ticket_id))
            add_event(conn, ticket_id, "status", new_status, actor_user_id=user["id"], seen=1)
            # Va después del cambio de estado para que sea lo último: el técnico ve "Responde el usuario"
            if data["solved"]:
                add_event(conn, ticket_id, "confirmed", comment, actor_user_id=user["id"], seen=1)
            else:
                add_event(conn, ticket_id, "reopened", comment or "Sigue sin funcionar",
                          actor_user_id=user["id"], seen=1)
            return self._send_own_ticket(conn, ticket_id)

    def rate_ticket(self, ticket_id):
        user = self.require_user()
        if not user:
            return
        data = self.read_json() or {}
        rating = data.get("rating")
        if not isinstance(rating, int) or not 1 <= rating <= 5:
            return self.send_json(400, {"error": "La valoración va de 1 a 5"})
        comment = str(data.get("comment", "")).strip()[:1000]
        with db() as conn:
            row = self._own_ticket(conn, user, ticket_id)
            if not row:
                return
            if row["status"] != "Cerrado":
                return self.send_json(400, {"error": "Solo se pueden valorar tickets cerrados"})
            conn.execute("UPDATE tickets SET rating = ?, rating_comment = ? WHERE id = ?",
                         (rating, comment or None, ticket_id))
            add_event(conn, ticket_id, "rated", f"{rating}/5" + (f" · {comment}" if comment else ""),
                      actor_user_id=user["id"], seen=1)
            return self._send_own_ticket(conn, ticket_id)

    def create_ticket(self):
        user = self.require_user()
        if not user:
            return
        data = self.read_json() or {}
        ticket = clean_ticket(data.get("ticket"))
        if not ticket:
            return self.send_json(400, {"error": "Ticket incompleto"})
        with db() as conn:
            conv = active_conversation(conn, user["id"])
        messages = (json.loads(conv["messages"]) if conv else clean_messages(data.get("messages"))) or []
        incident_id = data.get("incident_id") if isinstance(data.get("incident_id"), int) else None
        return self._persist_ticket(user["id"], ticket, messages, incident_id, conv)

    def foundry_create_ticket(self):
        if not self.require_foundry_webhook():
            return

        data = self.read_json()
        if not isinstance(data, dict):
            return self.send_json(400, {"error": "Petición no válida"})
        if os.environ.get("FOUNDRY_WEBHOOK_DEBUG", "").strip().lower() in (
                "1", "true", "yes", "on"):
            print("Webhook Foundry recibido:\n{}".format(
                json.dumps(data, ensure_ascii=False, indent=2)),
                file=sys.stderr, flush=True)
            print("Webhook Foundry recibido (plano): {}".format(
                json.dumps(data, ensure_ascii=False, separators=(",", ":"))),
                file=sys.stderr, flush=True)
            print("Webhook Foundry ticket recibido: {}".format(
                data.get("ticket")),
                file=sys.stderr, flush=True)
        validation_errors = []
        ticket = clean_ticket(data.get("ticket"), validation_errors)
        if not ticket:
            print("Webhook Foundry rechazado (400): {}".format(
                "; ".join(validation_errors)), file=sys.stderr, flush=True)
            return self.send_json(400, {"error": "Ticket incompleto"})

        owner_email = os.environ.get("FOUNDRY_TICKET_USER_EMAIL", "").strip().lower()
        if not owner_email:
            print("FOUNDRY_TICKET_USER_EMAIL debe apuntar a una cuenta de servicio existente.",
                  file=sys.stderr)
            return self.send_json(503, {"error": "Solicitante de integración no configurado"})
        with db() as conn:
            owner = conn.execute(
                "SELECT id FROM users WHERE email = ? AND role = 'user'", (owner_email,)
            ).fetchone()
        if not owner:
            print("FOUNDRY_TICKET_USER_EMAIL no coincide con una cuenta de usuario existente.",
                  file=sys.stderr)
            return self.send_json(503, {"error": "Solicitante de integración no configurado"})

        raw_messages = data.get("messages")
        if raw_messages in (None, []):
            messages = []
        else:
            messages = clean_messages(raw_messages)
            if messages is None:
                return self.send_json(400, {"error": "Historial de mensajes no válido"})
        incident_id = data.get("incident_id") if isinstance(data.get("incident_id"), int) else None
        return self._persist_ticket(owner["id"], ticket, messages, incident_id)

    def _persist_ticket(self, user_id, ticket, messages, incident_id, conversation=None):
        transcript, images = split_images(messages)
        with db() as conn:
            # Bloqueo de escritura: dos tickets simultáneos no ven la misma carga de trabajo
            conn.execute("BEGIN IMMEDIATE")
            incident = next((i for i in active_incidents(conn) if i["id"] == incident_id), None)
            technician_id = (incident and incident["technician_id"]) or pick_technician(conn, ticket["category"])
            cur = conn.execute(
                "INSERT INTO tickets (user_id, title, summary, category, priority, impact, "
                "affected_system, error_message, started_at, steps_tried, transcript, technician_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, ticket["title"], ticket["summary"], ticket["category"],
                 ticket["priority"], ticket["impact"], ticket["affected_system"],
                 ticket["error_message"], ticket["started_at"],
                 json.dumps(ticket["steps_tried"], ensure_ascii=False),
                 json.dumps(transcript, ensure_ascii=False), technician_id),
            )
            tid = cur.lastrowid
            add_event(conn, tid, "created", actor_user_id=user_id, seen=1)
            if technician_id:
                add_event(conn, tid, "assigned", technician_name(conn, technician_id), seen=1)
            for media_type, blob in images:
                conn.execute("INSERT INTO attachments (ticket_id, media_type, data) VALUES (?, ?, ?)",
                             (tid, media_type, blob))
            if incident:
                link_to_incident(conn, tid, incident, notify=False)
            if conversation:
                conn.execute("UPDATE conversations SET status = 'closed', ticket_id = ?, updated_at = ? WHERE id = ?",
                             (tid, now_iso(), conversation["id"]))
        if not incident:
            detect_incident(tid)       # puede unirlo a un incidente o crear uno nuevo
        with db() as conn:
            row = conn.execute(TICKET_SELECT + "WHERE k.id = ?", (tid,)).fetchone()
            evs = events_for(conn, [tid])
        return self.send_json(201, {"ticket": {**public_ticket(row), "events": evs[tid], "unseen": 0}})

    def attachment(self, attachment_id):
        user = self.require_user()
        if not user:
            return
        with db() as conn:
            a = conn.execute("SELECT a.media_type, a.data, k.user_id FROM attachments a "
                             "JOIN tickets k ON k.id = a.ticket_id WHERE a.id = ?", (attachment_id,)).fetchone()
        if not a or (a["user_id"] != user["id"] and user["role"] not in ("technician", "manager")):
            return self.send_json(404, {"error": "No encontrado"})
        self.send_response(200)
        self.send_header("Content-Type", a["media_type"])
        self.send_header("Content-Length", str(len(a["data"])))
        self.send_header("Cache-Control", "private, max-age=3600")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(a["data"])

    def list_tickets(self):
        user = self.require_user()
        if not user:
            return
        with db() as conn:
            rows = conn.execute(TICKET_SELECT + "WHERE k.user_id = ? ORDER BY k.id DESC",
                                (user["id"],)).fetchall()
            evs = events_for(conn, [r["id"] for r in rows])
        out = []
        for r in rows:
            e = evs[r["id"]]
            unseen = sum(1 for x in e if not x["seen"])
            out.append({**public_ticket(r), "events": e, "unseen": unseen})
        return self.send_json(200, {"tickets": out})

    def notifications(self):
        user = self.require_user()
        if not user:
            return
        with db() as conn:
            rows = conn.execute(
                EVENT_SELECT + ", tickets k WHERE k.id = e.ticket_id AND k.user_id = ? AND e.seen = 0 "
                "AND e.internal = 0 "
                "ORDER BY e.id", (user["id"],)
            ).fetchall()
            titles = {r["id"]: r["title"] for r in conn.execute(
                "SELECT id, title FROM tickets WHERE user_id = ?", (user["id"],))}
        items = [{**public_event(r), "code": f"INC-{r['ticket_id']:04d}", "title": titles[r["ticket_id"]]}
                 for r in rows]
        return self.send_json(200, {"notifications": items})

    def notifications_seen(self):
        user = self.require_user()
        if not user:
            return
        data = self.read_json() or {}
        ids = [i for i in data.get("ids", []) if isinstance(i, int)][:500]
        if ids:
            with db() as conn:
                conn.execute(
                    f"UPDATE ticket_events SET seen = 1 WHERE id IN ({','.join('?' * len(ids))}) "
                    "AND ticket_id IN (SELECT id FROM tickets WHERE user_id = ?)", (*ids, user["id"]))
        return self.send_json(200, {"ok": True})

    # ---------- Técnicos ----------
    def tech_list(self):
        user, tech = self.require_technician()
        if not user:
            return
        scope = self.query.get("scope", ["mine"])[0]
        status = self.query.get("status", ["active"])[0]
        where, args = [], []
        if scope == "mine":
            where.append("k.technician_id = ?"); args.append(tech["id"])
        if status == "active":
            where.append(f"k.status IN ({','.join('?' * len(OPEN_STATUSES))})"); args += OPEN_STATUSES
        elif status in STATUSES:
            where.append("k.status = ?"); args.append(status)
        sql = TICKET_SELECT + ("WHERE " + " AND ".join(where) if where else "") + \
            f" ORDER BY {PRIORITY_ORDER}, k.id"
        if status == "overdue":
            where.append(f"k.status IN ({','.join('?' * len(OPEN_STATUSES))})"); args += OPEN_STATUSES
            sql = TICKET_SELECT + "WHERE " + " AND ".join(where) + f" ORDER BY {PRIORITY_ORDER}, k.id"
        with db() as conn:
            rows = conn.execute(sql, args).fetchall()
            mine = [public_ticket(r) for r in conn.execute(
                TICKET_SELECT + f"WHERE k.technician_id = ? AND k.status IN ({','.join('?' * len(OPEN_STATUSES))})",
                (tech["id"], *OPEN_STATUSES))]
        tickets = [public_ticket(r) for r in rows]
        if status == "overdue":
            tickets = [t for t in tickets if t["sla"]["breached"]]
        counts = {"Abierto": sum(t["status"] == "Abierto" for t in mine),
                  "En curso": sum(t["status"] == "En curso" for t in mine),
                  "overdue": sum(t["sla"]["breached"] for t in mine)}
        return self.send_json(200, {"tickets": tickets, "my_counts": counts})

    def tech_detail(self, ticket_id):
        user, tech = self.require_technician()
        if not user:
            return
        with db() as conn:
            row = conn.execute(TICKET_SELECT + "WHERE k.id = ?", (ticket_id,)).fetchone()
            if not row:
                return self.send_json(404, {"error": "Ticket no encontrado"})
            evs = events_for(conn, [ticket_id], include_internal=True)[ticket_id]
        return self.send_json(200, {"ticket": {**public_ticket(row, with_transcript=True), "events": evs}})

    def tech_team(self):
        user, tech = self.require_technician()
        if not user:
            return
        with db() as conn:
            rows = conn.execute(
                f"SELECT t.id, t.first_name, t.last_name, t.active, {_load_sql()} AS load, "
                "(SELECT GROUP_CONCAT(category, ', ') FROM technician_categories c WHERE c.technician_id = t.id) AS cats "
                "FROM technicians t ORDER BY t.first_name", OPEN_STATUSES).fetchall()
        return self.send_json(200, {"technicians": [
            {"id": r["id"], "name": f"{r['first_name']} {r['last_name']}", "active": bool(r["active"]),
             "open": r["load"], "categories": r["cats"] or ""} for r in rows]})

    def _ticket_or_404(self, conn, ticket_id):
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if not row:
            self.send_json(404, {"error": "Ticket no encontrado"})
        return row

    def _send_ticket(self, conn, ticket_id):
        row = conn.execute(TICKET_SELECT + "WHERE k.id = ?", (ticket_id,)).fetchone()
        evs = events_for(conn, [ticket_id], include_internal=True)[ticket_id]
        return self.send_json(200, {"ticket": {**public_ticket(row, with_transcript=True), "events": evs}})

    def tech_status(self, ticket_id):
        user, tech = self.require_technician()
        if not user:
            return
        status = (self.read_json() or {}).get("status")
        if status not in STATUSES:
            return self.send_json(400, {"error": "Estado no válido"})
        with db() as conn:
            row = self._ticket_or_404(conn, ticket_id)
            if not row:
                return
            if row["status"] != status:
                conn.execute("UPDATE tickets SET status = ? WHERE id = ?", (status, ticket_id))
                add_event(conn, ticket_id, "status", status, actor_user_id=user["id"])
            return self._send_ticket(conn, ticket_id)

    def tech_note(self, ticket_id):
        user, tech = self.require_technician()
        if not user:
            return
        data = self.read_json() or {}
        body = str(data.get("body", "")).strip()
        if not body:
            return self.send_json(400, {"error": "La nota está vacía"})
        with db() as conn:
            if not self._ticket_or_404(conn, ticket_id):
                return
            add_event(conn, ticket_id, "note", body[:2000], actor_user_id=user["id"],
                      internal=data.get("internal") is True)
            return self._send_ticket(conn, ticket_id)

    def tech_assign(self, ticket_id):
        user, tech = self.require_technician()
        if not user:
            return
        new_id = (self.read_json() or {}).get("technician_id")
        with db() as conn:
            row = self._ticket_or_404(conn, ticket_id)
            if not row:
                return
            target = conn.execute("SELECT id FROM technicians WHERE id = ? AND active = 1",
                                  (new_id if isinstance(new_id, int) else -1,)).fetchone()
            if not target:
                return self.send_json(400, {"error": "Técnico no válido"})
            if row["technician_id"] != new_id:
                conn.execute("UPDATE tickets SET technician_id = ? WHERE id = ?", (new_id, ticket_id))
                add_event(conn, ticket_id, "reassigned", technician_name(conn, new_id), actor_user_id=user["id"])
            return self._send_ticket(conn, ticket_id)


    # ---------- Incidentes masivos ----------
    def tech_incidents(self):
        user, tech = self.require_technician()
        if not user:
            return
        with db() as conn:
            incs = active_incidents(conn)
            for i in incs:
                i["tickets"] = [public_ticket(r) for r in conn.execute(
                    TICKET_SELECT + "WHERE k.incident_id = ? ORDER BY k.id", (i["id"],))]
        return self.send_json(200, {"incidents": incs})

    def _incident_or_404(self, conn, incident_id):
        inc = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not inc:
            self.send_json(404, {"error": "Incidente no encontrado"})
        elif inc["status"] != "Activo":
            self.send_json(400, {"error": "El incidente ya está resuelto"})
            return None
        return inc

    def incident_update(self, incident_id):
        user, tech = self.require_technician()
        if not user:
            return
        body = str((self.read_json() or {}).get("body", "")).strip()[:2000]
        if not body:
            return self.send_json(400, {"error": "La actualización está vacía"})
        with db() as conn:
            if not self._incident_or_404(conn, incident_id):
                return
            ids = [r["id"] for r in conn.execute(
                f"SELECT id FROM tickets WHERE incident_id = ? AND status IN ({','.join('?' * len(OPEN_STATUSES))})",
                (incident_id, *OPEN_STATUSES))]
            for tid in ids:
                add_event(conn, tid, "note", body, actor_user_id=user["id"])
        return self.send_json(200, {"ok": True, "notified": len(ids)})

    def incident_resolve(self, incident_id):
        user, tech = self.require_technician()
        if not user:
            return
        body = str((self.read_json() or {}).get("body", "")).strip()[:2000]
        with db() as conn:
            if not self._incident_or_404(conn, incident_id):
                return
            ids = [r["id"] for r in conn.execute(
                f"SELECT id FROM tickets WHERE incident_id = ? AND status IN ({','.join('?' * len(OPEN_STATUSES))})",
                (incident_id, *OPEN_STATUSES))]
            for tid in ids:
                if body:
                    add_event(conn, tid, "note", body, actor_user_id=user["id"])
                conn.execute("UPDATE tickets SET status = 'Resuelto' WHERE id = ?", (tid,))
                add_event(conn, tid, "status", "Resuelto", actor_user_id=user["id"])
            conn.execute("UPDATE incidents SET status = 'Resuelto', resolved_at = ? WHERE id = ?",
                         (now_iso(), incident_id))
        return self.send_json(200, {"ok": True, "resolved": len(ids)})

    # ---------- Panel del responsable ----------
    def stats(self):
        if not self.require_staff():
            return
        now = datetime.now(timezone.utc)
        with db() as conn:
            tickets = [public_ticket(r) for r in conn.execute(TICKET_SELECT + "ORDER BY k.id")]
            team = conn.execute("SELECT id, first_name || ' ' || last_name AS name FROM technicians "
                                "WHERE active = 1 ORDER BY first_name").fetchall()
            incidents = active_incidents(conn)
        open_t = [t for t in tickets if t["status"] in OPEN_STATUSES]
        done = [t for t in tickets if t["status"] in ("Resuelto", "Cerrado")]

        def hours(a, b):
            return (parse_ts(b) - parse_ts(a)).total_seconds() / 3600

        with db() as conn:
            resolved_at = {r["id"]: r["resolved_at"] for r in conn.execute(
                "SELECT k.id, (SELECT MIN(e.created_at) FROM ticket_events e WHERE e.ticket_id = k.id "
                "AND e.kind = 'status' AND e.detail IN ('Resuelto','Cerrado')) AS resolved_at FROM tickets k")}
        res_hours = [hours(t["created_at"], resolved_at[t["id"]]) for t in done if resolved_at.get(t["id"])]
        by_prio_hours = {}
        for t in done:
            if resolved_at.get(t["id"]):
                by_prio_hours.setdefault(t["priority"], []).append(hours(t["created_at"], resolved_at[t["id"]]))

        days = [(now - timedelta(days=d)).date() for d in range(6, -1, -1)]
        per_day = [{"day": d.isoformat(),
                    "created": sum(parse_ts(t["created_at"]).date() == d for t in tickets),
                    "resolved": sum(bool(resolved_at.get(t["id"])) and parse_ts(resolved_at[t["id"]]).date() == d
                                    for t in tickets)} for d in days]
        stale_limit = now - timedelta(hours=24)
        stale = sorted([t for t in open_t if parse_ts(t["updated_at"]) < stale_limit],
                       key=lambda t: t["updated_at"])
        week_ago = now - timedelta(days=7)
        load = []
        for m in team:
            mine = [t for t in tickets if t["technician"] and t["technician"]["id"] == m["id"]]
            load.append({
                "name": m["name"],
                "open": sum(t["status"] == "Abierto" for t in mine),
                "in_progress": sum(t["status"] == "En curso" for t in mine),
                "overdue": sum(t["status"] in OPEN_STATUSES and t["sla"]["breached"] for t in mine),
                "resolved_7d": sum(bool(resolved_at.get(t["id"])) and parse_ts(resolved_at[t["id"]]) >= week_ago
                                   for t in mine),
            })
        sla_done = [t for t in done if t["sla"]["met"] is not None]
        rated = [t for t in tickets if t["rating"]]
        with db() as conn:
            reopened = conn.execute("SELECT COUNT(DISTINCT ticket_id) FROM ticket_events WHERE kind = 'reopened'").fetchone()[0]
        return self.send_json(200, {
            "generated_at": now_iso(),
            "totals": {
                "open": len(open_t),
                "overdue": sum(t["sla"]["breached"] for t in open_t),
                "resolved_7d": sum(1 for t in done if resolved_at.get(t["id"])
                                   and parse_ts(resolved_at[t["id"]]) >= week_ago),
                "avg_resolution_hours": round(sum(res_hours) / len(res_hours), 1) if res_hours else None,
                "sla_met_pct": round(100 * sum(t["sla"]["met"] for t in sla_done) / len(sla_done)) if sla_done else None,
                "active_incidents": len(incidents),
                "avg_rating": round(sum(t["rating"] for t in rated) / len(rated), 1) if rated else None,
                "ratings": len(rated),
                "reopened": reopened,
            },
            "by_category": [{"category": c, "open": sum(t["category"] == c for t in open_t),
                             "total": sum(t["category"] == c for t in tickets)} for c in ai.CATEGORIES],
            "by_priority": [{"priority": p, "open": sum(t["priority"] == p for t in open_t),
                             "overdue": sum(t["priority"] == p and t["sla"]["breached"] for t in open_t)}
                            for p in ai.PRIORITIES[::-1]],
            "avg_hours_by_priority": {p: round(sum(v) / len(v), 1) for p, v in by_prio_hours.items()},
            "sla_hours": SLA_HOURS,
            "per_day": per_day,
            "load": load,
            "stale": stale[:15],
            "incidents": incidents,
        })


# ---------- Validación ----------
def clean_messages(raw, max_messages=40, max_len=4000, max_images=3, max_image_b64=5_000_000):
    """Valida el historial que manda el navegador antes de pasarlo a la IA.
    El contenido de un mensaje del usuario puede ser texto o [texto + capturas]."""
    if not isinstance(raw, list) or not raw or len(raw) > max_messages:
        return None
    out, images = [], 0
    for m in raw:
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
            return None
        content = m.get("content", "")
        if isinstance(content, list) and m["role"] == "user":
            blocks = []
            for b in content[:4]:
                if not isinstance(b, dict):
                    return None
                if b.get("type") == "text" and str(b.get("text", "")).strip():
                    blocks.append({"type": "text", "text": str(b["text"]).strip()[:max_len]})
                elif b.get("type") == "image":
                    src = b.get("source") or {}
                    data = src.get("data")
                    if (src.get("type") != "base64" or src.get("media_type") not in IMAGE_TYPES
                            or not isinstance(data, str) or len(data) > max_image_b64):
                        return None
                    try:
                        base64.b64decode(data, validate=True)
                    except ValueError:
                        return None
                    images += 1
                    blocks.append({"type": "image", "source": {"type": "base64",
                                   "media_type": src["media_type"], "data": data}})
            if not blocks or images > max_images:
                return None
            out.append({"role": "user", "content": blocks})
        else:
            text = str(content).strip()[:max_len]
            if not text:
                return None
            out.append({"role": m["role"], "content": text})
    if out[0]["role"] != "user":
        return None
    return out


def split_images(messages):
    """Separa las capturas del transcript: devuelve (transcript de texto, [(media_type, bytes)])."""
    transcript, images = [], []
    for m in messages:
        if isinstance(m["content"], list):
            text = " ".join(b["text"] for b in m["content"] if b["type"] == "text")
            for b in m["content"]:
                if b["type"] == "image":
                    images.append((b["source"]["media_type"], base64.b64decode(b["source"]["data"])))
                    text = (text + " [captura de pantalla adjunta]").strip()
            transcript.append({"role": m["role"], "content": text})
        else:
            transcript.append(m)
    return transcript, images


def clean_ticket(raw, errors=None):
    if not isinstance(raw, dict):
        if errors is not None:
            errors.append("ticket debe ser un objeto JSON")
        return None
    t = {}
    invalid = False
    for k in ("title", "summary", "affected_system", "error_message", "started_at"):
        v = str(raw.get(k, "")).strip()
        if not v:
            invalid = True
            if errors is not None:
                errors.append("{} es obligatorio".format(k))
            continue
        t[k] = v[:4000]
    for k, allowed in (("category", ai.CATEGORIES), ("priority", ai.PRIORITIES), ("impact", ai.IMPACTS)):
        if raw.get(k) not in allowed:
            invalid = True
            if errors is not None:
                errors.append("{} debe ser uno de: {}".format(k, ", ".join(allowed)))
            continue
        t[k] = raw[k]
    if invalid:
        return None
    t["title"] = t["title"][:120]
    steps = raw.get("steps_tried", [])
    t["steps_tried"] = [str(s)[:500] for s in steps][:20] if isinstance(steps, list) else []
    return t


def lan_ip():
    """IP de este equipo en la red local (sin enviar nada: UDP no conecta)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.0.1", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    # Uso: python server.py [puerto] [--lan]
    #   --lan  acepta conexiones de otros equipos de la misma red (por defecto, solo este equipo)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    lan = "--lan" in sys.argv[1:]
    port = int(args[0]) if args else 5173
    init_db()
    print(f"API ticketgy en http://127.0.0.1:{port}", flush=True)
    if lan:
        print(f"API en red local: http://{lan_ip()}:{port}", flush=True)
    print("IA: Claude activada" if ai.ai_enabled()
          else "IA: modo demo (define ANTHROPIC_API_KEY en .env para usar Claude)", flush=True)
    ThreadingHTTPServer(("0.0.0.0" if lan else "127.0.0.1", port), Handler).serve_forever()
