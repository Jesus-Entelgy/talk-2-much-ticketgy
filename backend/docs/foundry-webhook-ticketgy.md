# Webhook de Foundry para crear tickets en Ticketgy

## Exponer el API con Dev Tunnels

Dev Tunnels, integrado en Visual Studio Code, crea un túnel HTTPS desde una
dirección pública hasta un servicio que se está ejecutando en un puerto local.
No hace falta abrir puertos en el router. En VS Code, la visibilidad del puerto
es **Private** de forma predeterminada: quien lo abra debe autenticarse con la
misma cuenta de GitHub o Microsoft que creó el túnel. Foundry no puede completar
esa autenticación interactiva, así que para esta integración el puerto debe
configurarse como **Public**.

1. Inicia el API desde `backend` en el puerto `5173`:

   ```powershell
   python server.py 5173
   ```

   El puerto `5173` es el del API; la web de desarrollo usa otro puerto
   (`3000`) y no es el que se debe exponer para este webhook.
2. En VS Code abre la vista **Ports** (o ejecuta **Ports: Focus on Ports
   View**) y selecciona **Forward a Port**.
3. Introduce `5173`. Si VS Code solicita iniciar sesión, autentícate con GitHub
   o Microsoft. El puerto aparecerá en la vista con su **Forwarded Address**.
4. Haz clic derecho en el puerto y selecciona **Port Visibility > Public**.
   Comprueba que la visibilidad indicada para el puerto sea **Public**.
5. Copia el **Forwarded Address** que muestra VS Code y añade la ruta del
   webhook que aparece abajo. Usa la dirección que muestra tu propia sesión:
   puede ser distinta de la de este ejemplo si cambia el túnel.

Un puerto público no pide iniciar sesión para acceder al túnel: cualquier
persona que conozca la dirección puede llegar al API. La visibilidad pública
solo elimina la autenticación de Dev Tunnels; el endpoint sigue validando el
Bearer token de Ticketgy descrito en la siguiente sección. No compartas la URL
junto con el token ni expongas datos o servicios que no deban ser accesibles.

## Ruta

La integración utiliza una ruta independiente de las sesiones de la web:

```text
POST /api/integrations/foundry/tickets
```

La URL del webhook expuesta por Dev Tunnels tiene el formato siguiente (la
dirección base es el **Forwarded Address** del puerto `5173`):

```text
https://dt0rj0tx-5173.uks1.devtunnels.ms/api/integrations/foundry/tickets
```

Si el Forwarded Address cambia, actualiza en Foundry la URL completa del
webhook. No añadas el puerto `3000` ni el puerto local a esa URL: VS Code ya
incluye el puerto reenviado en la dirección.

## Configuración de autenticación

La ruta usa una credencial de servicio opaca (no es un JWT). Configura en
`backend/.env`, que está excluido de Git:

```dotenv
FOUNDRY_WEBHOOK_TOKEN=<secreto aleatorio de al menos 32 caracteres>
FOUNDRY_TICKET_USER_EMAIL=<email de una cuenta Ticketgy existente con rol user>
```

Genera un token aleatorio y guárdalo tanto en `backend/.env` como en el
almacén de secretos de Foundry. No lo incluyas en el repositorio, documentos
compartidos, capturas ni mensajes. Reinicia `server.py` después de cambiar
`.env`.

### Depuración del body recibido

Para registrar en la consola el JSON recibido por el webhook, configura
temporalmente en `backend/.env`:

```dotenv
FOUNDRY_WEBHOOK_DEBUG=1
```

Reinicia `server.py` y vuelve a enviar la petición. Se muestra el body como JSON
indentado y compacto, además del objeto `ticket` tal como lo recibe Python. Solo
se registra después de validar el Bearer token y no incluye el header de
autorización. Puede
contener datos personales o información de incidencias; desactiva la opción
(`FOUNDRY_WEBHOOK_DEBUG=0`) cuando termines de depurar y evita compartir esos
logs.

En Foundry configura:

- Método: `POST`
- Header: `Content-Type: application/json`
- Header: `Authorization: Bearer <FOUNDRY_WEBHOOK_TOKEN>`
- Query parameters: ninguno

El ticket aparecerá asociado a la cuenta indicada por
`FOUNDRY_TICKET_USER_EMAIL`. En desarrollo puede apuntar a una cuenta de
prueba existente; en un entorno real conviene usar una cuenta de servicio
dedicada.

## Body

```json
{
  "ticket": {
    "title": "No puedo acceder a la VPN",
    "summary": "Falla el inicio de sesión desde esta mañana",
    "category": "Red y VPN",
    "priority": "Media",
    "impact": "Solo a mí",
    "affected_system": "VPN",
    "error_message": "Error al iniciar sesión",
    "started_at": "2026-12-22T09:00:00",
    "steps_tried": []
  }
}
```

Los campos `title`, `summary`, `category`, `priority`, `impact`,
`affected_system`, `error_message` y `started_at` son obligatorios. Los valores
de `category`, `priority` e `impact` deben coincidir con las opciones
admitidas por Ticketgy. `messages` e `incident_id` son opcionales.

## Respuesta y Output parameters

Una creación correcta devuelve HTTP `201` con el objeto del ticket:

```json
{
  "ticket": {
    "id": 123,
    "code": "INC-0123"
  }
}
```

Para capturar el ID en Foundry, configura un output parameter con **Extract by
key**, clave `ticket` y una nested key `id`. Usa un tipo numérico si está
disponible; el ID se devuelve como entero. `ticket.code` puede capturarse como
texto.

## Respuestas de error

- `401`: falta el Bearer token o no coincide.
- `400`: body inválido o ticket incompleto.
- `503`: falta configurar el token o la cuenta de servicio.
- `201`: ticket creado.

La ruta existente `POST /api/tickets` sigue usando la cookie de sesión de la
web; no se ha cambiado su autenticación.
