-- Esquema de ticketgy (SQLite)

CREATE TABLE IF NOT EXISTS users (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  first_name  TEXT    NOT NULL,
  last_name   TEXT    NOT NULL,
  email       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
  password    TEXT    NOT NULL,             -- hash scrypt, nunca texto plano
  created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS sessions (
  token       TEXT    PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS tickets (
  id               INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title            TEXT    NOT NULL,
  summary          TEXT    NOT NULL,
  category         TEXT    NOT NULL,
  priority         TEXT    NOT NULL,
  impact           TEXT    NOT NULL,
  affected_system  TEXT    NOT NULL,
  error_message    TEXT    NOT NULL,
  started_at       TEXT    NOT NULL,
  steps_tried      TEXT    NOT NULL,             -- JSON: lista de pasos ya probados
  status           TEXT    NOT NULL DEFAULT 'Abierto',
  transcript       TEXT    NOT NULL,             -- JSON: conversación que originó el ticket
  created_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_tickets_user ON tickets(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS technicians (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  first_name  TEXT    NOT NULL,
  last_name   TEXT    NOT NULL,
  email       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
  active      INTEGER NOT NULL DEFAULT 1,       -- 0 = no recibe tickets nuevos
  created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- Especialidades: qué categorías de ticket atiende cada técnico
CREATE TABLE IF NOT EXISTS technician_categories (
  technician_id  INTEGER NOT NULL REFERENCES technicians(id) ON DELETE CASCADE,
  category       TEXT    NOT NULL,
  PRIMARY KEY (technician_id, category)
);



-- Historial de cada ticket: alta, asignaciones, cambios de estado y notas del técnico.
-- "seen" indica si el usuario que abrió el ticket ya ha visto el evento (avisos).
CREATE TABLE IF NOT EXISTS ticket_events (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  ticket_id      INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  actor_user_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,   -- NULL = sistema
  kind           TEXT    NOT NULL,   -- created | assigned | reassigned | status | note
  detail         TEXT    NOT NULL DEFAULT '',
  seen           INTEGER NOT NULL DEFAULT 0,
  created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_events_ticket ON ticket_events(ticket_id, id);

-- Columnas añadidas por migración en server.init_db():
--   users.role            'user' | 'technician'
--   technicians.user_id   cuenta con la que entra el técnico
--   tickets.technician_id técnico asignado
--   tickets.updated_at    última actividad

-- Incidentes masivos: agrupan tickets parecidos de varios usuarios
CREATE TABLE IF NOT EXISTS incidents (
  id               INTEGER PRIMARY KEY AUTOINCREMENT,
  title            TEXT    NOT NULL,
  category         TEXT    NOT NULL,
  affected_system  TEXT    NOT NULL,
  priority         TEXT    NOT NULL,
  status           TEXT    NOT NULL DEFAULT 'Activo',   -- Activo | Resuelto
  technician_id    INTEGER REFERENCES technicians(id) ON DELETE SET NULL,
  created_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  resolved_at      TEXT
);

-- Capturas de pantalla adjuntas a un ticket
CREATE TABLE IF NOT EXISTS attachments (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  ticket_id   INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  media_type  TEXT    NOT NULL,
  data        BLOB    NOT NULL,
  created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_attachments_ticket ON attachments(ticket_id);
-- Más migraciones en server.init_db(): tickets.incident_id

-- Conversación del chat de cada usuario (se retoma al recargar la página)
CREATE TABLE IF NOT EXISTS conversations (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  messages       TEXT    NOT NULL DEFAULT '[]',    -- JSON: mensajes (con capturas en base64)
  draft          TEXT,                            -- JSON: último borrador de ticket listo
  incident_code  TEXT,                            -- incidente masivo que la IA ha relacionado
  status         TEXT    NOT NULL DEFAULT 'active', -- active | closed | abandoned
  ticket_id      INTEGER REFERENCES tickets(id) ON DELETE SET NULL,
  created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  updated_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id, status);
-- Más migraciones en server.init_db(): ticket_events.internal, tickets.rating, tickets.rating_comment
