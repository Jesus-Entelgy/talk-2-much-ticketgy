"""
Incidencias de ejemplo para ticketgy (solo desarrollo).

Crea empleados ficticios y ~30 tickets realistas repartidos en la última semana,
en todos los estados, autoasignados con la misma lógica que la app
(especialidad + menor carga), con su historial y notas de los técnicos.

Uso:
  python seed.py            # primero: usuario demo y técnicos
  python seed_tickets.py    # crea las incidencias (no duplica si ya existen)
  python seed_tickets.py --reset   # borra las de ejemplo y las vuelve a crear
"""
import json
import random
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

from server import DB_PATH, OPEN_STATUSES, hash_password, init_db, pick_technician, technician_name

PASSWORD = "12345678"          # misma contraseña de pruebas que seed.py
MARK = "[ejemplo]"             # marca interna en el transcript para poder borrarlas

EMPLOYEES = [
    ("Laura", "Gómez", "laura.gomez@ticketgy.test"),
    ("Carlos", "Méndez", "carlos.mendez@ticketgy.test"),
    ("Ana", "Torres", "ana.torres@ticketgy.test"),
    ("Miguel", "Sanz", "miguel.sanz@ticketgy.test"),
    ("Elena", "Vidal", "elena.vidal@ticketgy.test"),
    ("Jorge", "Castro", "jorge.castro@ticketgy.test"),
    ("Patricia", "León", "patricia.leon@ticketgy.test"),
    ("Raúl", "Iglesias", "raul.iglesias@ticketgy.test"),
    ("Demo", "Ticketgy", "demo@ticketgy.test"),
]

# (empleado, título, categoría, prioridad, impacto, sistema, error, desde, probado,
#  mensaje inicial, estado final, notas del técnico)
TICKETS = [
    (0, "No puedo iniciar sesión en el portátil: cuenta bloqueada", "Acceso y cuentas", "Alta", "Solo a mí",
     "Windows / Active Directory", "La cuenta a la que se hace referencia está bloqueada", "Esta mañana",
     ["Reiniciar el portátil"], "Me he equivocado varias veces con la contraseña y ahora no me deja entrar al portátil",
     "Resuelto", ["Cuenta desbloqueada. Te he enviado un enlace para cambiar la contraseña."]),
    (1, "VPN se desconecta cada 10 minutos", "Red y VPN", "Media", "Solo a mí",
     "Cisco AnyConnect", "Sin mensaje, se corta la conexión", "Desde el lunes",
     ["Reinstalar el cliente VPN"], "La VPN me funciona pero se cae cada poco rato cuando trabajo desde casa",
     "En curso", ["Estoy revisando los logs del concentrador VPN. ¿Puedes decirme qué router tienes en casa?"]),
    (2, "Outlook no recibe correos externos", "Correo y colaboración", "Alta", "A mi equipo",
     "Outlook / Exchange Online", "No indicado", "Desde ayer por la tarde",
     ["Comprobar la carpeta de correo no deseado"], "A mi equipo no nos llegan correos de clientes desde ayer",
     "En curso", ["Hay una regla de transporte que estaba filtrando un dominio. La estoy corrigiendo."]),
    (3, "Pantalla del portátil parpadea", "Hardware", "Media", "Solo a mí",
     "Portátil Dell Latitude 5440", "No indicado", "Hace tres días",
     ["Actualizar el driver de vídeo"], "La pantalla del portátil parpadea sobre todo cuando lo muevo",
     "Abierto", []),
    (4, "Teams no comparte pantalla", "Correo y colaboración", "Media", "Solo a mí",
     "Microsoft Teams", "No se pudo iniciar el uso compartido", "Desde la última actualización",
     ["Cerrar y abrir Teams"], "Cuando intento compartir pantalla en Teams me sale un error",
     "Resuelto", ["Faltaba el permiso de grabación de pantalla en macOS. Ya está activado."]),
    (5, "Sospecha de phishing: correo pidiendo credenciales", "Seguridad", "Crítica", "A toda la empresa",
     "Correo corporativo", "Correo con enlace falso de Microsoft 365", "Hoy a las 9:10",
     ["No he hecho clic en el enlace"], "Me ha llegado un correo que parece de Microsoft pidiendo la contraseña y a varios compañeros también",
     "En curso", ["Correo bloqueado en el filtro y eliminado de todos los buzones. Investigando si alguien hizo clic."]),
    (6, "La impresora de la planta 3 imprime en blanco", "Impresión", "Baja", "A mi equipo",
     "Impresora Ricoh planta 3", "No indicado", "Esta mañana",
     ["Cambiar de bandeja"], "La impresora de la planta 3 saca las hojas en blanco",
     "Cerrado", ["Tóner vacío, sustituido.", "Confirmado con el equipo, cierro el ticket."]),
    (7, "Excel se cierra al abrir archivos grandes", "Software y aplicaciones", "Media", "Solo a mí",
     "Microsoft Excel 365", "Excel dejó de funcionar", "Desde hace una semana",
     ["Reparar Office"], "Excel se me cierra cada vez que abro el informe mensual de ventas",
     "En curso", ["El archivo tiene 400.000 filas. Te instalo Excel de 64 bits esta tarde."]),
    (8, "No me llega el código de doble factor", "Acceso y cuentas", "Alta", "Solo a mí",
     "Microsoft Authenticator", "No indicado", "Desde que cambié de móvil",
     [], "He cambiado de móvil y ya no me llega el código para entrar",
     "Abierto", []),
    (0, "Sin acceso a la carpeta compartida de Finanzas", "Acceso y cuentas", "Media", "Solo a mí",
     "Servidor de ficheros \\\\fs01\\finanzas", "Acceso denegado", "Hoy",
     [], "Necesito acceso a la carpeta de Finanzas para el cierre trimestral",
     "Abierto", []),
    (1, "Wifi de la sala Neptuno muy lento", "Red y VPN", "Media", "A varios departamentos",
     "Wifi corporativo", "No indicado", "Desde esta semana",
     [], "En la sala de reuniones Neptuno el wifi va lentísimo y las videollamadas se cortan",
     "Abierto", []),
    (2, "Teclado del portátil con teclas que no responden", "Hardware", "Baja", "Solo a mí",
     "Portátil HP EliteBook", "No indicado", "Desde hace unos días",
     ["Limpiar el teclado"], "Algunas teclas del portátil no funcionan, la A y la S",
     "Resuelto", ["Te dejo un teclado USB mientras llega el repuesto.", "Teclado sustituido."]),
    (3, "SAP muestra error al contabilizar facturas", "Software y aplicaciones", "Crítica", "A varios departamentos",
     "SAP S/4HANA", "Error F5 702: periodo contable cerrado", "Hoy a primera hora",
     ["Cerrar sesión y volver a entrar"], "No podemos contabilizar facturas en SAP y hoy es cierre de mes",
     "En curso", ["El periodo estaba cerrado por error. Lo estoy reabriendo con Finanzas."]),
    (4, "Correo de un cliente marcado como spam", "Correo y colaboración", "Baja", "Solo a mí",
     "Outlook", "No indicado", "Desde ayer",
     [], "Los correos de un cliente importante me llegan siempre a correo no deseado",
     "Cerrado", ["Dominio del cliente añadido a remitentes seguros."]),
    (5, "Monitor externo no detectado", "Hardware", "Media", "Solo a mí",
     "Dock USB-C Lenovo", "No indicado", "Esta mañana",
     ["Cambiar el cable HDMI"], "El monitor de mi puesto no detecta el portátil cuando lo conecto al dock",
     "Abierto", []),
    (6, "Licencia de Adobe caducada", "Software y aplicaciones", "Media", "Solo a mí",
     "Adobe Acrobat Pro", "Tu licencia ha caducado", "Hoy",
     [], "Acrobat me dice que la licencia ha caducado y necesito firmar contratos",
     "Abierto", []),
    (7, "Antivirus detecta amenaza en un USB", "Seguridad", "Alta", "Solo a mí",
     "Microsoft Defender", "Trojan:Win32/Wacatac detectado", "Hace una hora",
     ["No he abierto los archivos"], "El antivirus me ha saltado al meter un USB de un proveedor",
     "Resuelto", ["Amenaza en cuarentena y equipo analizado completo: limpio. No uses ese USB."]),
    (8, "No puedo imprimir desde casa a la impresora de la oficina", "Impresión", "Baja", "Solo a mí",
     "Impresora HP planta 2", "Impresora sin conexión", "Desde siempre",
     [], "Quiero mandar a imprimir desde casa para recogerlo luego en la oficina",
     "Resuelto", ["He configurado la impresión remota con Universal Print. Ya puedes mandar a imprimir desde casa "
                  "y recogerlo en la impresora con tu tarjeta."]),
    (0, "Portátil muy lento al arrancar", "Hardware", "Media", "Solo a mí",
     "Portátil Dell Latitude 5440", "No indicado", "Desde hace un mes",
     ["Desactivar programas de inicio"], "El portátil tarda más de 10 minutos en arrancar",
     "En curso", ["El disco está al 98 %. Mañana te cambio a un SSD de 1 TB."]),
    (1, "Error de certificado al entrar en la intranet", "Red y VPN", "Media", "A toda la empresa",
     "Intranet", "NET::ERR_CERT_DATE_INVALID", "Desde esta mañana",
     [], "Al entrar en la intranet sale que la conexión no es segura",
     "Resuelto", ["El certificado había caducado. Renovado y desplegado."]),
    (2, "Necesito instalar Power BI", "Software y aplicaciones", "Baja", "Solo a mí",
     "Power BI Desktop", "No indicado", "No indicado",
     [], "Necesito tener Power BI instalado para unos informes",
     "Abierto", []),
    (3, "Calendario compartido no se sincroniza", "Correo y colaboración", "Media", "A mi equipo",
     "Outlook / Calendario", "No indicado", "Desde el viernes",
     ["Quitar y volver a añadir el calendario"], "El calendario compartido del equipo no muestra las citas nuevas",
     "Abierto", []),
    (4, "Me han pedido la contraseña por teléfono", "Seguridad", "Alta", "Solo a mí",
     "Llamada telefónica", "Llamada de supuesto soporte técnico", "Hace 20 minutos",
     ["No he dado ningún dato"], "Me ha llamado alguien diciendo que era de IT y me pedía mi contraseña",
     "Abierto", []),
    (5, "El ratón inalámbrico no funciona", "Hardware", "Baja", "Solo a mí",
     "Ratón Logitech", "No indicado", "Hoy",
     ["Cambiar las pilas"], "El ratón no responde aunque le he cambiado las pilas",
     "Cerrado", ["Receptor USB defectuoso, ratón nuevo entregado."]),
    (6, "Sin conexión a internet en toda la planta 1", "Red y VPN", "Crítica", "A varios departamentos",
     "Red cableada planta 1", "Sin acceso a internet", "Hace 15 minutos",
     ["Reiniciar el ordenador"], "Nadie en la planta 1 tiene internet desde hace un rato",
     "En curso", ["El switch de la planta 1 se ha caído. Voy a reiniciarlo ahora mismo."]),
    (7, "La aplicación de gastos no carga los tickets", "Software y aplicaciones", "Media", "Solo a mí",
     "App de gastos", "Error 500 al subir la imagen", "Desde ayer",
     ["Probar con otra foto"], "No puedo subir los tickets de comida a la aplicación de gastos",
     "Abierto", []),
    (8, "Escáner de la planta 2 no envía al correo", "Impresión", "Media", "A mi equipo",
     "Escáner multifunción planta 2", "Error de autenticación SMTP", "Desde esta semana",
     [], "El escáner no manda los documentos escaneados a mi correo",
     "En curso", ["Hay que actualizar la contraseña SMTP del escáner. ¿A qué hora te viene bien que pase por tu puesto para probarlo?"]),
    (0, "Quiero cambiar mi foto de perfil corporativa", "Otro", "Baja", "Solo a mí",
     "Microsoft 365", "No indicado", "No indicado",
     [], "¿Cómo puedo cambiar mi foto en Teams y en el correo?",
     "Resuelto", ["Te he enviado una guía paso a paso. Se cambia desde tu perfil de Microsoft 365."]),
    (3, "Solicitud de un segundo monitor", "Otro", "Baja", "Solo a mí",
     "Puesto de trabajo", "No indicado", "No indicado",
     [], "Me gustaría tener un segundo monitor en mi puesto",
     "Abierto", []),
    (5, "Acceso a GitHub de la empresa", "Acceso y cuentas", "Media", "Solo a mí",
     "GitHub Enterprise", "No indicado", "No indicado",
     [], "Me acabo de incorporar al equipo de desarrollo y necesito acceso al GitHub de la empresa",
     "En curso", ["Te he añadido a la organización. Falta que tu responsable apruebe el acceso a los repositorios."]),
]

# Reportes recientes de problemas compartidos (para los incidentes masivos)
TICKETS += [
    (0, "No llegan correos de fuera de la empresa", "Correo y colaboración", "Alta", "A mi equipo",
     "Outlook / Exchange Online", "No indicado", "Desde esta mañana",
     [], "No me están llegando correos de proveedores externos, solo los internos",
     "Abierto", []),
    (5, "Clientes dicen que no recibimos sus correos", "Correo y colaboración", "Alta", "A varios departamentos",
     "Exchange Online", "No indicado", "Desde ayer",
     ["Revisar correo no deseado"], "Varios clientes me han llamado porque sus correos no nos llegan",
     "Abierto", []),
    (7, "No tengo internet en la planta 1", "Red y VPN", "Alta", "A mi equipo",
     "Red cableada planta 1", "Sin acceso a internet", "Hace un rato",
     ["Desconectar y conectar el cable"], "En mi puesto de la planta 1 no hay internet, y a mis compañeros de al lado tampoco",
     "Abierto", []),
]

# Horas desde la apertura de algunos tickets (el resto se reparte al azar en la semana)
HOURS_AGO = {2: 2.5, 24: 0.75, 30: 1.5, 31: 1.0, 32: 0.3}

# Incidente masivo ya declarado: los tres reportes de correo externo
OUTLOOK_INCIDENT = {
    "tickets": [2, 30, 31],
    "title": "No llegan correos externos (Exchange Online)",
    "update": "Hemos localizado una regla de transporte que bloqueaba correos de dominios externos. "
              "La estamos corrigiendo y calculamos tenerlo resuelto en aproximadamente 1 hora.",
}

# Notas internas (solo técnicos), por índice de ticket
INTERNAL_NOTES = {
    1: "Puede ser el MTU del router doméstico. Si es Movistar, probar con MTU 1400 en el perfil VPN.",
    5: "Avisado a Seguridad. Revisar en el SIEM si alguien introdujo credenciales en el dominio falso.",
    12: "Finanzas pide no reabrir el periodo sin su visto bueno: confirmado por email con su responsable.",
    24: "El switch SW-P1 tiene la fuente de alimentación al límite. Pedir repuesto aunque vuelva a funcionar.",
}

# Respuestas de usuarios a preguntas del técnico, por índice de ticket
USER_REPLIES = {
    1: "Tengo un router de Movistar, el que vino con la fibra. Lo he reiniciado y sigue igual.",
}

QUESTIONS = {
    "Acceso y cuentas": "¿Te aparece algún mensaje concreto al intentar entrar?",
    "Red y VPN": "¿Te pasa solo a ti o también a compañeros cercanos?",
    "Correo y colaboración": "¿Desde cuándo ocurre y afecta a más personas de tu equipo?",
    "Hardware": "¿Qué modelo de equipo es y desde cuándo pasa?",
    "Impresión": "¿Qué impresora es y qué ocurre exactamente al imprimir?",
    "Software y aplicaciones": "¿Qué aplicación es y te aparece algún mensaje de error?",
    "Seguridad": "¿Has hecho clic en algún enlace o has dado algún dato?",
    "Otro": "¿Para cuándo lo necesitas?",
}


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def ensure_employees(conn):
    ids = []
    for first, last, email in EMPLOYEES:
        row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if not row:
            conn.execute("INSERT INTO users (first_name, last_name, email, password) VALUES (?, ?, ?, ?)",
                         (first, last, email, hash_password(PASSWORD)))
            row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        ids.append(row[0])
    return ids


def tech_user_id(conn, technician_id):
    r = conn.execute("SELECT user_id FROM technicians WHERE id = ?", (technician_id,)).fetchone()
    return r[0] if r else None


def event(conn, ticket_id, kind, when, detail="", actor=None, seen=1):
    conn.execute("INSERT INTO ticket_events (ticket_id, actor_user_id, kind, detail, seen, created_at) "
                 "VALUES (?, ?, ?, ?, ?, ?)", (ticket_id, actor, kind, detail, seen, iso(when)))


def main(reset):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    with conn:
        existing = conn.execute("SELECT COUNT(*) FROM tickets WHERE transcript LIKE ?", (f"%{MARK}%",)).fetchone()[0]
        if existing and not reset:
            print(f"Ya hay {existing} incidencias de ejemplo. Usa --reset para regenerarlas.")
            return
        if existing:
            conn.execute("DELETE FROM tickets WHERE transcript LIKE ?", (f"%{MARK}%",))
            conn.execute("DELETE FROM incidents WHERE id NOT IN "
                         "(SELECT incident_id FROM tickets WHERE incident_id IS NOT NULL)")
            # Que la numeración siga desde el último ticket real (sin huecos)
            for table in ("tickets", "incidents"):
                conn.execute("UPDATE sqlite_sequence SET seq = (SELECT COALESCE(MAX(id), 0) FROM "
                             f"{table}) WHERE name = ?", (table,))
            print(f"Borradas {existing} incidencias de ejemplo.")
        if not conn.execute("SELECT COUNT(*) FROM technicians WHERE active = 1").fetchone()[0]:
            print("No hay técnicos. Ejecuta antes: python seed.py")
            return

        users = ensure_employees(conn)
        rnd = random.Random(42)                     # mismo resultado en cada ejecución
        now = datetime.now(timezone.utc).replace(microsecond=0)
        # Fechas de creación repartidas en los últimos 7 días; los tickets abiertos, más recientes
        plan = []
        for i, t in enumerate(TICKETS):
            final = t[10]
            hours_ago = rnd.uniform(1, 30) if final in OPEN_STATUSES else rnd.uniform(30, 168)
            hours_ago = HOURS_AGO.get(i, hours_ago)
            plan.append((now - timedelta(hours=hours_ago), i))
        plan.sort()

        demo_id = users[-1]
        ids = {}
        for created, i in plan:
            (emp, title, cat, prio, impact, system, error, since, tried,
             first_msg, final, notes) = TICKETS[i]
            uid = users[emp]
            transcript = [
                {"role": "user", "content": first_msg},
                {"role": "assistant", "content": QUESTIONS[cat]},
                {"role": "user", "content": f"Sistema: {system}. Desde: {since.lower()}."},
                {"role": "assistant", "content": f"Gracias, he preparado el ticket. {MARK}"},
            ]
            summary = (f"{first_msg}. Sistema afectado: {system}. Error: {error}. "
                       f"Ocurre desde: {since.lower()}. Impacto: {impact.lower()}.")
            tech = pick_technician(conn, cat)
            cur = conn.execute(
                "INSERT INTO tickets (user_id, title, summary, category, priority, impact, affected_system, "
                "error_message, started_at, steps_tried, transcript, technician_id, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Abierto', ?)",
                (uid, title, summary, cat, prio, impact, system, error, since,
                 json.dumps(tried, ensure_ascii=False), json.dumps(transcript, ensure_ascii=False),
                 tech, iso(created)))
            tid = cur.lastrowid
            ids[i] = tid
            event(conn, tid, "created", created, actor=uid)
            event(conn, tid, "assigned", created, technician_name(conn, tech))
            actor = tech_user_id(conn, tech)

            # Recorrido de estados hasta el estado final, con las notas del técnico
            steps = {"Abierto": [], "En curso": ["En curso"], "Resuelto": ["En curso", "Resuelto"],
                     "Cerrado": ["En curso", "Resuelto", "Cerrado"]}[final]
            t = created
            limit = now - timedelta(minutes=5)
            notes_left = list(notes)
            for st in steps:
                t = min(t + timedelta(minutes=rnd.randint(10, 240)), limit)
                event(conn, tid, "status", t, st, actor=actor)
                if notes_left and st in ("En curso", "Resuelto"):
                    t = min(t + timedelta(minutes=rnd.randint(2, 40)), limit)
                    event(conn, tid, "note", t, notes_left.pop(0), actor=actor)
            for n in notes_left:
                t = min(t + timedelta(minutes=rnd.randint(2, 30)), limit)
                event(conn, tid, "note", t, n, actor=actor)
            if i in INTERNAL_NOTES:
                t = min(t + timedelta(minutes=rnd.randint(2, 20)), limit)
                conn.execute("INSERT INTO ticket_events (ticket_id, actor_user_id, kind, detail, seen, internal, "
                             "created_at) VALUES (?, ?, 'note', ?, 1, 1, ?)", (tid, actor, INTERNAL_NOTES[i], iso(t)))
            if i in USER_REPLIES:
                t = min(t + timedelta(minutes=rnd.randint(5, 60)), limit)
                event(conn, tid, "reply", t, USER_REPLIES[i], actor=uid)
            if final == "Cerrado":
                # El usuario confirmó que estaba solucionado y valoró la atención
                rating = rnd.choice([5, 5, 4, 4, 3])
                event(conn, tid, "confirmed", t, actor=uid)
                event(conn, tid, "rated", t, f"{rating}/5", actor=uid)
                conn.execute("UPDATE tickets SET rating = ? WHERE id = ?", (rating, tid))
            conn.execute("UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?", (final, iso(t), tid))

            # El usuario demo ve como novedad lo último que haya hecho el técnico en sus tickets
            if uid == demo_id and steps:
                conn.execute("UPDATE ticket_events SET seen = 0 WHERE id = (SELECT MAX(id) FROM ticket_events "
                             "WHERE ticket_id = ? AND kind IN ('status', 'note'))", (tid,))

        # Incidente masivo de correo: el técnico del primer reporte lo lleva y avisa a todos
        group = [ids[i] for i in OUTLOOK_INCIDENT["tickets"]]
        first = conn.execute("SELECT * FROM tickets WHERE id = ?", (group[0],)).fetchone()
        opened = min(conn.execute("SELECT created_at FROM tickets WHERE id = ?", (g,)).fetchone()[0] for g in group)
        cur = conn.execute(
            "INSERT INTO incidents (title, category, affected_system, priority, technician_id, created_at) "
            "VALUES (?, ?, ?, 'Alta', ?, ?)",
            (OUTLOOK_INCIDENT["title"], first["category"], first["affected_system"], first["technician_id"], opened))
        inc_id = cur.lastrowid
        owner_user = tech_user_id(conn, first["technician_id"])
        update_at = now - timedelta(minutes=40)
        for g in group:
            conn.execute("UPDATE tickets SET incident_id = ?, technician_id = ?, priority = 'Alta' WHERE id = ?",
                         (inc_id, first["technician_id"], g))
            event(conn, g, "incident", now - timedelta(minutes=55), f"IM-{inc_id:04d} · {OUTLOOK_INCIDENT['title']}")
            event(conn, g, "note", update_at, OUTLOOK_INCIDENT["update"], actor=owner_user)
            conn.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (iso(update_at), g))
        print(f"Incidente masivo IM-{inc_id:04d} creado con {len(group)} tickets.")

        # Tickets reales que se unieron a un incidente de correo de una ejecución anterior:
        # pasan al nuevo para no dejar dos incidentes activos del mismo problema
        for old in conn.execute("SELECT id FROM incidents WHERE id != ? AND status = 'Activo' AND title = ?",
                                (inc_id, OUTLOOK_INCIDENT["title"])).fetchall():
            conn.execute("UPDATE tickets SET incident_id = ?, technician_id = ? WHERE incident_id = ?",
                         (inc_id, first["technician_id"], old["id"]))
            conn.execute("DELETE FROM incidents WHERE id = ?", (old["id"],))

        print(f"Creadas {len(TICKETS)} incidencias de ejemplo.")
        print("\nReparto por técnico (abiertos + en curso / total):")
        for r in conn.execute(
            "SELECT t.first_name || ' ' || t.last_name AS name, "
            "SUM(k.status IN ('Abierto', 'En curso')) AS open, COUNT(k.id) AS total "
            "FROM technicians t LEFT JOIN tickets k ON k.technician_id = t.id "
            "GROUP BY t.id ORDER BY t.first_name"):
            print(f"  {r['name']:<18} {r['open']} / {r['total']}")


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
