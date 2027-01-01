# Notificaciones (G3)

Micro de bUkS que guarda los avisos de cada lector y sus preferencias.
Está hecho con Django, Django REST Framework y MongoDB.

## Arrancar en local

1. Copia `.env.example` como `.env` y cambia los valores `CAMBIAME`.
2. Levanta el micro, su MongoDB y su RabbitMQ:

   ```
   docker compose up --build
   ```

3. Abre la documentación en <http://localhost:8000/api/v1/notifications/docs>.
   Pulsa **Authorize** y escribe `dummy-ana` para entrar como la usuaria `ana`.

El token `dummy-<userId>` solo vale con `ENV=local` o `ENV=ci`. En producción hace falta el JWT de Auth.

## Endpoints

Todos cuelgan de `/api/v1/notifications` y, salvo los cuatro últimos, piden `Authorization: Bearer <token>`.

| Método | Ruta | Qué hace |
|---|---|---|
| GET | (raíz) | Lista tus avisos. Admite `read`, `type`, `limit` y `offset` |
| POST | (raíz) | Crea un aviso. 409 si el evento ya avisó a ese usuario; 204 si lo tiene desactivado |
| GET | `/{id}` | Consulta un aviso |
| PUT | `/{id}` | Lo marca como leído o no leído: `{"read": true}` |
| DELETE | `/{id}` | Lo borra |
| GET, PUT | `/preferences` | Consulta o cambia tus preferencias |
| GET | `/health` | El micro está vivo |
| GET | `/ready` | El micro conecta con MongoDB; si no, 503 |
| GET | `/docs`, `/openapi.json` | Documentación OpenAPI |

Los errores siempre tienen la forma `{"code", "message", "details"?}`.

## Eventos

El proceso `worker` del compose (`python manage.py consume_events`) escucha los eventos que otros micros publican en
RabbitMQ y los convierte en avisos. Sigue el contrato de
[broker.md](https://github.com/fis-library/docs/blob/main/infrastructure/broker.md), con el exchange `buks.events`.

| Evento | Publica | Cola | Aviso |
|---|---|---|---|
| `stats-progress.progress.completed` | `stats-progress` | `notifications.completed-books` | `book_completed` |
| `buddy-reads.checkpoint.unlocked` | `buddy-reads` | `notifications.buddy-read-checkpoints` | `club_activity` |

- **Repetidos:** cada evento se apunta en `NotificationEvent`. Si vuelve a llegar, se ignora.
- **Fallos:** se reintenta cada 10 segundos, hasta 3 intentos. Después, el mensaje va a `<cola>.dlq`.
- **Mal formados:** van directos a `<cola>.dlq`.

Para probarlo, publica un evento de ejemplo y mira los avisos de `dummy-ana` en Swagger:

```
docker compose exec worker python manage.py publish_example_event
```

El panel de RabbitMQ está en <http://localhost:15672> (usuario y contraseña `guest`).

Para añadir un evento, declara sus datos y su aviso en `notifications/services/event_service.py`, y su cola en
`notifications/messaging/broker.py`. Faltan los de préstamos (`library.loan.*`): G5 aún no ha definido sus datos.

## Correo

Si el usuario tiene activada la preferencia `email`, cada aviso nuevo se envía también por correo con
[Brevo](https://developers.brevo.com). El resultado se guarda en `EmailDelivery`. Si el correo falla, el aviso se
crea igual.

| Variable | Qué es |
|---|---|
| `NOTIFICATIONS_BREVO_API_KEY` | Clave de API de Brevo. Es secreta: solo va en el `.env` |
| `NOTIFICATIONS_EMAIL_FROM` | Remitente, verificado en Brevo |

Si falta alguna, no se envían correos. Para comprobar las dos con un correo de verdad:

```
docker compose exec app python manage.py send_test_email tu-correo@ejemplo.com
```

Dos protecciones cuidan las llamadas a Brevo. Están en `notifications/services/brevo_service.py`, y su estado, en
MongoDB, para que lo compartan todos los procesos:

- **Rate limit:** cuenta los correos de cada día (UTC). Al llegar al máximo, no se llama a Brevo hasta el día siguiente.
- **Circuit breaker:** tras varios fallos seguidos (sin respuesta, `429` o `5xx`), se deja de llamar a Brevo un rato.
  Después pasa una sola llamada de prueba: si va bien, todo vuelve a la normalidad; si falla, se espera otro rato.

| Variable | Por defecto | Qué es |
|---|---|---|
| `NOTIFICATIONS_BREVO_DAILY_LIMIT` | 300 | Máximo de correos al día |
| `NOTIFICATIONS_BREVO_MAX_FAILURES` | 3 | Fallos seguidos para dejar de llamar |
| `NOTIFICATIONS_BREVO_OPEN_SECONDS` | 60 | Segundos sin llamar antes de probar otra vez |

El correo que no sale queda como `failed`, con el motivo, y no se reintenta.

Pendiente: Auth (G1) todavía no da el correo del usuario, así que los envíos quedan como `failed`. Cuando lo dé, solo
hay que cambiar `notifications/clients/auth.py`.

## Cómo está organizado

Una petición pasa por estas capas, de fuera adentro:

| Carpeta o fichero | Responsabilidad |
|---|---|
| `notifications/authentication.py` | Comprueba el token y dice quién es el usuario |
| `notifications/controllers/` | Recibe la petición, valida los datos y elige el código HTTP |
| `notifications/services/` | Reglas: preferencias, duplicados, marcar como leída |
| `notifications/repositories/` | Consultas a MongoDB |
| `notifications/messaging/` | Colas de RabbitMQ y el proceso que las escucha |
| `notifications/clients/` | Llamadas a otros servicios: Brevo y Auth |
| `notifications/models.py` | Qué se guarda: avisos, preferencias, eventos recibidos, envíos de correo y estado de Brevo |

## Tests

Necesitan MongoDB (`docker compose up -d db`) y las dependencias de desarrollo:

```
pip install -r requirements-dev.txt
python -m pytest tests/in_process
```

Los de `tests/out_of_process` llaman por HTTP al micro ya levantado con `docker compose up`:

```
python -m pytest tests/out_of_process
```

La CI ejecuta los dos en cada pull request.
