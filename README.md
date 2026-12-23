# Ticketgy

Ticketgy es una aplicación web de mesa de ayuda para registrar y seguir incidencias internas. El empleado describe el problema en un chat; el sistema recopila la información y prepara un ticket que el empleado revisa antes de crearlo. El equipo técnico gestiona los tickets y los responsables consultan métricas.

Este repositorio reúne tres componentes distintos: la aplicación web y su API, una composición de vídeo promocional con Remotion, y los materiales para una presentación PowerPoint.

## Contenido

- [Arquitectura](#arquitectura)
- [Requisitos](#requisitos)
- [Inicio rápido del entorno](#inicio-rápido-del-entorno)
- [Configuración y arranque local](#configuración-y-arranque-local)
- [Cómo funciona la aplicación](#cómo-funciona-la-aplicación)
- [API](#api)
- [Base de datos](#base-de-datos)
- [IA](#ia)
- [Datos de desarrollo](#datos-de-desarrollo)
- [Vídeo promocional](#vídeo-promocional)
- [Presentación PowerPoint](#presentación-powerpoint)
- [Seguridad y limitaciones](#seguridad-y-limitaciones)
- [Solución de problemas](#solución-de-problemas)

## Arquitectura

```text
proyeentelgy/
├── backend/
│   ├── server.py             # API HTTP, autenticación y lógica de negocio
│   ├── ai.py                 # Integración con Anthropic y modo demo
│   ├── schema.sql            # Esquema SQLite
│   ├── requirements.txt      # Dependencias Python
│   ├── seed.py               # Usuario demo, responsable y técnicos de desarrollo
│   ├── seed_tickets.py       # Incidencias de ejemplo
│   ├── set-key.ps1           # Ayuda a guardar la clave de Anthropic en .env
│   ├── .env.example          # Plantilla de configuración, sin claves
│   ├── data/                 # Base SQLite local; se crea si no existe
│   └── docs/
│       └── mapa-flujo.html   # Mapa visual del flujo
│
├── frontend/
│   ├── public/               # Aplicación operativa: HTML, CSS y JavaScript vanilla
│   │   ├── index.html        # Landing
│   │   ├── login.html        # Inicio de sesión y registro
│   │   ├── app.html          # Chat y vista del empleado
│   │   ├── tech.html         # Panel del técnico
│   │   ├── dashboard.html    # Panel de métricas
│   │   ├── theme.css
│   │   └── beach.js
│   ├── src/                  # Proyecto React/Remotion del vídeo promocional
│   ├── package.json          # Dependencias y comandos de Remotion
│   └── out/                  # Vídeo renderizado; generado
│
└── presentacion/
    ├── build.js              # Generador de la presentación
    ├── package.json
    └── ticketgy-flujo.pptx   # Presentación PowerPoint generada
```

La aplicación de Ticketgy que se usa en el navegador está en `frontend/public/`; **no está implementada en React**. Los archivos TSX de `frontend/src/` pertenecen al vídeo Remotion, no a las pantallas de la aplicación.

El backend es una API independiente: ya no sirve el frontend. Para usar la aplicación hay que ejecutar tanto la API como un servidor estático para `frontend/public/`.

## Requisitos

- Python 3.9 o posterior.
- Node.js y npm para el vídeo promocional y la presentación.
- Una clave de Anthropic solo si se quiere usar Claude. Sin ella, la aplicación puede funcionar en modo demo.

## Inicio rápido del entorno

Esta sección reúne los comandos necesarios para arrancar la aplicación web completa en Windows con PowerShell.

### 1. Preparar las dependencias de Python

Desde la raíz del proyecto:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cd ..
```

Solo necesitas repetir este proceso la primera vez o después de cambiar `backend/requirements.txt`.

### 2. Iniciar el API

En una primera terminal de PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python server.py 5173
```

El API queda activo en `http://127.0.0.1:5173`.

### 3. Iniciar el frontend

En una segunda terminal de PowerShell:

```powershell
python -m http.server 3000 --bind 127.0.0.1 --directory public
```

Abre `http://127.0.0.1:3000/` en el navegador. Las páginas principales son:

- Landing: `http://127.0.0.1:3000/`
- Acceso y registro: `http://127.0.0.1:3000/login.html`
- Aplicación: `http://127.0.0.1:3000/app.html`
- Panel técnico: `http://127.0.0.1:3000/tech.html`
- Dashboard: `http://127.0.0.1:3000/dashboard.html`

Mantén abiertas las dos terminales. Para detener un proceso, pulsa `Ctrl+C`.

### 4. Comprobar que todo responde

Con el API iniciado, ejecuta en otra terminal:

```powershell
curl.exe -i http://127.0.0.1:5173/api/me
```

Una respuesta `401` es esperada antes de iniciar sesión e indica que el API está activo.

### 5. Inicializar datos de demostración

Antes del primer acceso o cuando falte el contenido de demostración, abre otra terminal y crea las cuentas y los tickets ficticios desde `backend/`:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python seed.py
python seed_tickets.py
cd ..
```

`seed.py` genera la cuenta demo `demo@ticketgy.test`, técnicos y responsable. `seed_tickets.py` genera los tickets de ejemplo. Ambos scripts son solo para desarrollo y pueden modificar cuentas locales de demostración.

### 6. Activar Claude

La aplicación arranca igualmente en modo demo si no hay una clave de Anthropic.

```powershell
cd "C:\Users\Alejandro Gimeno\Documents\Programming\proyeentelgy\backend"
.\.venv\Scripts\Activate.ps1
.\set-key.ps1
```

Reinicia el proceso de `server.py` después de guardar la clave en `backend/.env`.

### Componentes opcionales

El vídeo promocional no necesita el API ni el servidor estático:

```powershell
cd "C:\Users\Alejandro Gimeno\Documents\Programming\proyeentelgy\frontend"
npm ci
npm run studio
```

Para generar el vídeo:

```powershell
npm run render
```

La presentación PowerPoint ya está disponible en `presentacion/ticketgy-flujo.pptx`. Su regeneración requiere configurar el helper externo indicado en [Presentación PowerPoint](#presentación-powerpoint).

## Configuración y arranque local

### 1. Preparar el backend

En PowerShell, desde la raíz del repositorio:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

La única dependencia Python declarada es el SDK de Anthropic. Para arrancar sin IA no hace falta configurar una clave.

### 2. Iniciar la API

En la misma terminal, desde `backend/`:

```powershell
python server.py 5173
```

La API queda disponible en `http://127.0.0.1:5173`. En el arranque, el servidor crea `data/` si hace falta, inicializa el esquema y aplica las migraciones incluidas en `init_db()`.

### 3. Servir el frontend

Abre otra terminal y ejecuta:

```powershell
cd frontend
python -m http.server 3000 --bind 127.0.0.1 --directory public
```

Abre **http://127.0.0.1:3000** en el navegador. También se admite `http://localhost:3000`. Usa uno de esos orígenes y no abras el HTML mediante `file://`: el navegador necesita HTTP para que funcione la comunicación con la API y las cookies.

Mantén abiertas ambas terminales. La primera sirve el API en el puerto `5173`; la segunda sirve la web en el puerto `3000`.

### 4. Comprobar la API

Sin iniciar sesión, esta petición debe responder `401` (es normal: el endpoint exige autenticación):

```powershell
curl.exe -i http://127.0.0.1:5173/api/me
```

La landing está en `http://127.0.0.1:3000/` y el formulario de acceso en `http://127.0.0.1:3000/login.html`.

## Cómo funciona la aplicación

### Empleado

1. Se registra o inicia sesión.
2. Describe la incidencia en el chat, opcionalmente adjuntando una captura.
3. La IA o el modo demo recopila y clasifica la información.
4. Se prepara un borrador de ticket. El empleado lo revisa y pulsa **Abrir ticket** para crearlo.
5. El ticket se asigna a un técnico y el empleado puede consultar novedades, responder, confirmar una resolución o valorar el servicio.
6. La conversación activa se guarda en SQLite y se puede retomar tras recargar la página.

El chat puede además detectar que una respuesta corresponde a una pregunta del técnico, pedir confirmación sobre un ticket resuelto y asociar un problema a un incidente masivo.

### Técnico

El panel técnico permite filtrar tickets, consultar el detalle e historial, cambiar el estado, reasignar, añadir notas públicas o internas y gestionar incidentes masivos. Las notas internas no se exponen al empleado.

### Responsable

El dashboard muestra volumen de tickets, prioridades, carga del equipo, cumplimiento de SLA, antigüedad de tickets, tiempos de resolución, valoraciones e incidentes activos.

### Estados, asignación y SLA

- Estados: `Abierto`, `En curso`, `Resuelto` y `Cerrado`.
- La asignación automática prefiere técnicos activos con especialidad en la categoría y menor carga abierta; si no hay especialistas, usa el técnico activo con menos carga.
- SLA por prioridad (primera respuesta / resolución):

| Prioridad | Primera respuesta | Resolución |
| --------- | ----------------: | ---------: |
| Crítica   |               1 h |        4 h |
| Alta      |               4 h |        8 h |
| Media     |               8 h |       24 h |
| Baja      |              24 h |       72 h |

El detector de incidentes considera tickets recientes dentro de una ventana de cuatro horas y usa un mínimo de tres usuarios distintos para declarar un incidente masivo.

## API

Las rutas están implementadas en `backend/server.py`. Las rutas protegidas requieren la cookie de sesión `tg_session`.

### Cuenta y empleado

| Método | Ruta                        | Uso                                           |
| ------ | --------------------------- | --------------------------------------------- |
| `POST` | `/api/register`             | Crear cuenta                                  |
| `POST` | `/api/login`                | Iniciar sesión                                |
| `POST` | `/api/logout`               | Cerrar sesión                                 |
| `GET`  | `/api/me`                   | Consultar usuario autenticado y configuración |
| `GET`  | `/api/conversation`         | Recuperar conversación activa                 |
| `POST` | `/api/conversation/reset`   | Abandonar conversación activa                 |
| `POST` | `/api/chat`                 | Enviar mensaje al chat                        |
| `GET`  | `/api/tickets`              | Listar tickets del empleado                   |
| `POST` | `/api/tickets`              | Crear ticket a partir de un borrador          |
| `POST` | `/api/integrations/foundry/tickets` | Crear ticket desde Foundry (token Bearer de integración) |
| `GET`  | `/api/notifications`        | Consultar novedades no vistas                 |
| `POST` | `/api/notifications/seen`   | Marcar novedades como vistas                  |
| `POST` | `/api/tickets/{id}/reply`   | Responder al técnico                          |
| `POST` | `/api/tickets/{id}/confirm` | Confirmar o rechazar resolución               |
| `POST` | `/api/tickets/{id}/rate`    | Valorar ticket cerrado                        |
| `GET`  | `/api/attachments/{id}`     | Obtener adjunto autorizado                    |

### Técnico

| Método | Ruta                               | Uso                                                |
| ------ | ---------------------------------- | -------------------------------------------------- |
| `GET`  | `/api/tech/tickets`                | Listar tickets; admite filtros de alcance y estado |
| `GET`  | `/api/tech/tickets/{id}`           | Ver detalle, historial y transcripción             |
| `POST` | `/api/tech/tickets/{id}/status`    | Cambiar estado                                     |
| `POST` | `/api/tech/tickets/{id}/notes`     | Añadir nota pública o interna                      |
| `POST` | `/api/tech/tickets/{id}/assign`    | Reasignar ticket                                   |
| `GET`  | `/api/tech/technicians`            | Consultar equipo y carga                           |
| `GET`  | `/api/tech/incidents`              | Consultar incidentes activos                       |
| `POST` | `/api/tech/incidents/{id}/update`  | Publicar actualización del incidente               |
| `POST` | `/api/tech/incidents/{id}/resolve` | Resolver el incidente y tickets abiertos asociados |

### Responsable y equipo

| Método | Ruta         | Uso                                |
| ------ | ------------ | ---------------------------------- |
| `GET`  | `/api/stats` | Obtener las métricas del dashboard |

Las rutas técnicas exigen rol de técnico. `/api/stats` está restringida al personal (`technician` o `manager`). Las respuestas y errores de API se devuelven en JSON.

## Base de datos

SQLite se configura en `backend/data/ticketgy.db`; su esquema base está en `backend/schema.sql`. Entre las tablas principales:

- `users`, `sessions`: cuentas, roles y sesiones.
- `technicians`, `technician_categories`: perfiles técnicos y especialidades.
- `tickets`, `ticket_events`, `attachments`: tickets, historial y capturas.
- `incidents`: incidentes masivos.
- `conversations`: chat persistido y borrador de ticket.

`server.init_db()` crea las tablas si no existen y aplica migraciones incrementales para columnas añadidas posteriormente. Las contraseñas de la base se guardan como hashes Scrypt con salt, no como texto plano.

La base de datos local contiene estado de la aplicación y puede incluir información personal. No la publiques en el repositorio salvo que explícitamente quieras distribuir esos datos. Al excluirla, la aplicación puede crear una base vacía al iniciarse.

## IA

La integración está en `backend/ai.py` y usa el SDK de Anthropic. El modelo configurado en el código es `claude-haiku-5-5`. La salida de chat usa un esquema JSON para producir una respuesta y, cuando hay información suficiente, un borrador estructurado del ticket.

### Activar Claude

Desde PowerShell, en `backend/`:

```powershell
.\set-key.ps1
```

El script solicita la clave sin mostrarla y la guarda en `backend/.env`. Alternativamente, copia `.env.example` a `.env` y completa `ANTHROPIC_API_KEY`. Reinicia el backend después de cambiar la clave.

**No añadas `.env` ni claves reales al repositorio.** `backend/.gitignore` ignora `.env`.

### Modo demo

Si no hay clave de Anthropic o el SDK no está disponible, el servidor informa que está en modo demo. En este modo el chat utiliza preguntas y clasificación heurística, por lo que la experiencia no equivale a la generación de Claude.

## Datos de desarrollo

Los scripts de desarrollo se ejecutan desde `backend/`:

```powershell
python seed.py
python seed_tickets.py
```

`seed.py` crea o actualiza usuarios ficticios de demo, técnicos y responsable, configura especialidades, asigna tickets abiertos sin asignar y completa historiales que falten. `seed_tickets.py` crea incidencias ficticias; su opción `--reset` elimina y vuelve a crear los registros de ejemplo marcados por el script.

**Solo para desarrollo:** los scripts contienen contraseñas de prueba compartidas y pueden restablecer las credenciales de las cuentas de prueba. No los ejecutes en una base con cuentas reales ni uses esas cuentas/contraseñas en producción. No se incluyen aquí sus valores.

## Vídeo promocional

El proyecto Remotion está actualmente dentro de `frontend/src/` y utiliza el `frontend/package.json`. No es la aplicación web ni necesita el backend.

Desde `frontend/`:

```powershell
npm ci
npm run studio
```

`studio` abre la previsualización de la composición `Promo`. Para renderizar el MP4:

```powershell
npm run render
```

El resultado se escribe en `frontend/out/ticketgy-promo.mp4`. El vídeo consta de siete escenas y está configurado a 1920 × 1080, 30 fps. El contenido es una representación promocional; no ejecuta conversaciones ni consulta tickets reales.

## Presentación PowerPoint

`presentacion/ticketgy-flujo.pptx` es el archivo PowerPoint generado. `presentacion/build.js` contiene el generador y utiliza dependencias Node declaradas en `presentacion/package.json`.

La generación no está configurada como un comando npm y `build.js` importa además un helper externo mediante la variable de entorno `PPTX_SKILL`. Por ello, no se puede asumir que `node build.js` funcione en una instalación limpia solo con `npm install`; hace falta disponer y configurar ese helper.

## Seguridad y limitaciones

Este proyecto está preparado para desarrollo local y demostración, no es un despliegue de producción listo:

- Usa `http.server` de la biblioteca estándar de Python, no un servidor de producción.
- Las sesiones duran siete días y se transportan en una cookie `HttpOnly`, `SameSite=Lax`; en el estado actual la cookie no configura `Secure`.
- No hay HTTPS en el arranque local. No envíes credenciales ni datos reales por una red no confiable.
- CORS permite los orígenes locales `http://127.0.0.1:3000` y `http://localhost:3000`. Cambia la configuración si el frontend se sirve desde otro origen.
- `python server.py --lan` expone el API a la red local; úsalo solo en redes controladas. No proporciona HTTPS.
- SQLite es apropiado para el prototipo, pero la concurrencia, copias de seguridad y operación deben revisarse antes de una implantación real.
- Las cuentas y datos generados por `seed.py` y `seed_tickets.py` son exclusivamente ficticios/de desarrollo.

Antes de publicar el repositorio, verifica que no se incluyan `.env`, claves de API, `node_modules/`, entornos virtuales, cachés ni bases de datos con información real. Los archivos `.gitignore` específicos de `backend/` y `frontend/` cubren parte de esos artefactos; revisa también las reglas de exclusión del repositorio raíz.

## Solución de problemas

### La página carga, pero muestra “Failed to fetch”

1. Comprueba que el API sigue ejecutándose en `http://127.0.0.1:5173`.
2. Comprueba que el frontend se sirve en el puerto `3000`.
3. Abre la página como `http://127.0.0.1:3000` o `http://localhost:3000`, no con `file://` ni con un puerto alternativo.
4. Si acabas de modificar `backend/server.py`, reinicia el proceso del backend.
5. Consulta la consola del navegador y la terminal del servidor para ver el error concreto.

Una respuesta `401` en `GET /api/me` sin sesión significa que el API está accesible, pero el usuario todavía no ha iniciado sesión.

### Remotion falla al arrancar

Desde `frontend/`, restaura las dependencias con `npm ci` y vuelve a ejecutar `npm run studio`. Este comando afecta al vídeo promocional, no a la web de Ticketgy.

### Claude no responde

Verifica que `backend/.env` contiene una clave válida, que la terminal puede conectarse a Anthropic y que reiniciaste el backend tras guardar la clave. Sin clave, se utiliza el modo demo.

## Estado de pruebas

No hay una suite de pruebas automatizadas del backend declarada en la estructura actual. El script `test` de `presentacion/package.json` es un marcador de posición, no una prueba funcional del proyecto.
