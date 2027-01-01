"""Configuración del micro de Notificaciones.

Todo entra por variables de entorno (docs/infrastructure/conventions.md, punto 6).
En local, `decouple` también las lee del fichero `.env`, que nunca se sube al repo.
"""

from decouple import Csv, config

# Si falta ENV se asume producción: así nunca se acepta el token de prueba por descuido.
ENV = config("ENV", default="prod")

SECRET_KEY = config("DJANGO_SECRET_KEY")
DEBUG = config("DJANGO_DEBUG", default="0") == "1"
ALLOWED_HOSTS = config(
    "DJANGO_ALLOWED_HOSTS", default="localhost,127.0.0.1", cast=Csv()
)

# Sin django.contrib.auth ni admin: los usuarios son de Auth y llegan en el token.
INSTALLED_APPS = [
    "rest_framework",
    "drf_spectacular",
    "notifications",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
APPEND_SLASH = False

# Swagger UI necesita las plantillas de Django.
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django_mongodb_backend",
        "HOST": config("MONGODB_URI"),
        "NAME": config("MONGODB_DB_NAME", default="buks_notifications"),
        "OPTIONS": {"serverSelectionTimeoutMS": 3000},
    }
}
DEFAULT_AUTO_FIELD = "django_mongodb_backend.fields.ObjectIdAutoField"

LANGUAGE_CODE = "es-es"
TIME_ZONE = "UTC"
USE_TZ = True

# --- JWT (docs/infrastructure/jwt-guide.md) ---
JWT_PUBLIC_KEY = config("JWT_PUBLIC_KEY", default="").replace("\\n", "\n").strip()
JWT_JWKS_URL = config("JWT_JWKS_URL", default="")
ALLOW_DUMMY_TOKEN = ENV in ("local", "ci")

# --- Eventos con RabbitMQ (docs/infrastructure/broker.md) ---
# Solo la usa el proceso `consume_events`; la API funciona sin ella.
BROKER_URL = config("BROKER_URL", default="")

# --- Correo con Brevo ---
# Si falta alguna de las dos, no se envían correos y el micro funciona igual.
NOTIFICATIONS_BREVO_API_KEY = config("NOTIFICATIONS_BREVO_API_KEY", default="")
NOTIFICATIONS_EMAIL_FROM = config("NOTIFICATIONS_EMAIL_FROM", default="")
# Rate limit: correos al día del plan gratuito.
NOTIFICATIONS_BREVO_DAILY_LIMIT = config(
    "NOTIFICATIONS_BREVO_DAILY_LIMIT", default=300, cast=int
)
# Circuit breaker: fallos seguidos que lo abren y segundos que pasa abierto.
NOTIFICATIONS_BREVO_MAX_FAILURES = config(
    "NOTIFICATIONS_BREVO_MAX_FAILURES", default=3, cast=int
)
NOTIFICATIONS_BREVO_OPEN_SECONDS = config(
    "NOTIFICATIONS_BREVO_OPEN_SECONDS", default=60, cast=int
)

# --- API ---
API_PREFIX = "api/v1/notifications"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "djangorestframework_camel_case.render.CamelCaseJSONRenderer"
    ],
    "DEFAULT_PARSER_CLASSES": [
        "djangorestframework_camel_case.parser.CamelCaseJSONParser"
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "notifications.authentication.BearerAuthentication"
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "UNAUTHENTICATED_USER": None,
    "UNAUTHENTICATED_TOKEN": None,
    "EXCEPTION_HANDLER": "notifications.errors.exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "bUkS · Notificaciones",
    "DESCRIPTION": "Avisos dentro de la aplicación y preferencias de cada lector.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_AUTHENTICATION": [],
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
    "SCHEMA_PATH_PREFIX": r"/api/v1/notifications",
    "COMPONENT_SPLIT_REQUEST": True,
    "CAMELIZE_NAMES": True,
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.contrib.djangorestframework_camel_case.camelize_serializer_fields",
        "drf_spectacular.hooks.postprocess_schema_enums",
    ],
}

# --- Logs ---
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": config("LOG_LEVEL", default="INFO")},
}
