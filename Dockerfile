
FROM python:3.13-slim

# Evitar archivos .pyc y activar salida inmediata de logs
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Instalar dependencias
COPY pyproject.toml .
COPY config/ ./config/
COPY notifications/ ./notifications/
COPY mongo_migrations/ ./mongo_migrations/

RUN pip install --no-cache-dir .

# Copiar el resto del proyecto
COPY manage.py .

# Puerto de Django
EXPOSE 8000

# Arrancar Django con Gunicorn
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
