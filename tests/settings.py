"""Ajustes de los tests: la configuración real, con valores por defecto para no necesitar nada más.

En local usa el MongoDB del compose (`docker compose up -d db`). En la CI manda el workflow.
"""

import os

from decouple import config

user = config("MONGO_INITDB_ROOT_USERNAME", default="")
password = config("MONGO_INITDB_ROOT_PASSWORD", default="")
credentials = f"{user}:{password}@" if user else ""
auth = "?authSource=admin" if user else ""

os.environ.setdefault("ENV", "ci")
os.environ.setdefault("DJANGO_SECRET_KEY", "clave-solo-para-los-tests")
os.environ.setdefault("MONGODB_URI", f"mongodb://{credentials}localhost:27017/{auth}")
os.environ.setdefault("MONGODB_DB_NAME", "buks_notifications")

from config.settings import *

# Los tests nunca usan la clave real del .env.
NOTIFICATIONS_BREVO_API_KEY = ""
NOTIFICATIONS_EMAIL_FROM = ""
