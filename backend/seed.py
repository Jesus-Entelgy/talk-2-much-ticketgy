"""
Datos de desarrollo de ticketgy: usuario demo + equipo de técnicos (con su cuenta de acceso).

Uso:  python seed.py
Es idempotente: se puede ejecutar varias veces.
  - Usuario demo: si ya existe, actualiza su contraseña.
  - Técnicos: si ya existen (por email), actualiza nombre y especialidades.
  - Asigna técnico a los tickets abiertos que no tengan.
"""
import sqlite3

from server import DB_PATH, assign_unassigned, hash_password, init_db

DEMO_USER = {
    "first_name": "Demo",
    "last_name": "Ticketgy",
    "email": "demo@ticketgy.test",
    "password": "12345678",
}

# Técnicos ficticios. Cada uno entra con su email y esta contraseña (solo desarrollo).
# Las especialidades deben ser categorías de ai.CATEGORIES.
TECH_PASSWORD = "12345678"
TECHNICIANS = [
    ("Marta",  "López",     "marta.lopez@ticketgy.test",     ["Red y VPN", "Seguridad"]),
    ("Javier", "Ruiz",      "javier.ruiz@ticketgy.test",     ["Acceso y cuentas", "Seguridad"]),
    ("Lucía",  "Fernández", "lucia.fernandez@ticketgy.test", ["Software y aplicaciones", "Correo y colaboración"]),
    ("Daniel", "Ortega",    "daniel.ortega@ticketgy.test",   ["Hardware", "Impresión"]),
    ("Sara",   "Molina",    "sara.molina@ticketgy.test",     ["Correo y colaboración", "Software y aplicaciones"]),
    ("Pablo",  "Navarro",   "pablo.navarro@ticketgy.test",   ["Red y VPN", "Hardware", "Otro"]),
]


def seed_user(conn):
    try:
        conn.execute(
            "INSERT INTO users (first_name, last_name, email, password) VALUES (?, ?, ?, ?)",
            (DEMO_USER["first_name"], DEMO_USER["last_name"], DEMO_USER["email"],
             hash_password(DEMO_USER["password"])),
        )
        print(f"Usuario demo creado: {DEMO_USER['email']}")
    except sqlite3.IntegrityError:
        conn.execute("UPDATE users SET password = ? WHERE email = ?",
                     (hash_password(DEMO_USER["password"]), DEMO_USER["email"]))
        print(f"Usuario demo actualizado: {DEMO_USER['email']}")


MANAGER = ("Isabel", "Moreno", "isabel.moreno@ticketgy.test")   # responsable del service desk


def seed_manager(conn):
    first, last, email = MANAGER
    conn.execute(
        "INSERT INTO users (first_name, last_name, email, password, role) VALUES (?, ?, ?, ?, 'manager') "
        "ON CONFLICT(email) DO UPDATE SET role = 'manager', password = excluded.password",
        (first, last, email, hash_password(TECH_PASSWORD)))
    print(f"Responsable: {email}")


def seed_technicians(conn):
    for first, last, email, categories in TECHNICIANS:
        # Cuenta de acceso del técnico (rol technician, misma contraseña de pruebas)
        conn.execute(
            "INSERT INTO users (first_name, last_name, email, password, role) "
            "VALUES (?, ?, ?, ?, 'technician') "
            "ON CONFLICT(email) DO UPDATE SET role = 'technician', password = excluded.password",
            (first, last, email, hash_password(TECH_PASSWORD)),
        )
        user_id = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()[0]
        conn.execute(
            "INSERT INTO technicians (first_name, last_name, email, user_id) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(email) DO UPDATE SET first_name = excluded.first_name, "
            "last_name = excluded.last_name, user_id = excluded.user_id",
            (first, last, email, user_id),
        )
        tech_id = conn.execute("SELECT id FROM technicians WHERE email = ?", (email,)).fetchone()[0]
        conn.execute("DELETE FROM technician_categories WHERE technician_id = ?", (tech_id,))
        conn.executemany(
            "INSERT INTO technician_categories (technician_id, category) VALUES (?, ?)",
            [(tech_id, c) for c in categories],
        )
    print(f"Técnicos: {len(TECHNICIANS)}")


def backfill_events(conn):
    """Da historial a los tickets creados antes de existir ticket_events."""
    rows = conn.execute(
        "SELECT k.id, k.user_id, k.created_at, t.first_name || ' ' || t.last_name AS tech "
        "FROM tickets k LEFT JOIN technicians t ON t.id = k.technician_id "
        "WHERE NOT EXISTS (SELECT 1 FROM ticket_events e WHERE e.ticket_id = k.id)"
    ).fetchall()
    for r in rows:
        conn.execute("INSERT INTO ticket_events (ticket_id, actor_user_id, kind, seen, created_at) "
                     "VALUES (?, ?, 'created', 1, ?)", (r["id"], r["user_id"], r["created_at"]))
        if r["tech"]:
            conn.execute("INSERT INTO ticket_events (ticket_id, kind, detail, seen, created_at) "
                         "VALUES (?, 'assigned', ?, 1, ?)", (r["id"], r["tech"], r["created_at"]))
    print(f"Tickets con historial reconstruido: {len(rows)}")


if __name__ == "__main__":
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            seed_user(conn)
            seed_technicians(conn)
            seed_manager(conn)
            n = assign_unassigned(conn)
            print(f"Tickets sin técnico asignados ahora: {n}")
            backfill_events(conn)
    finally:
        conn.close()
