"""Pruebas contra el micro levantado de verdad (servidor y MongoDB), por HTTP.

La dirección se puede cambiar con NOTIFICATIONS_TEST_URL.
"""

import os
from uuid import uuid4

import pytest
import requests

API = os.environ.get(
    "NOTIFICATIONS_TEST_URL", "http://localhost:8000/api/v1/notifications"
)


@pytest.fixture
def session():
    """Sesión de un usuario nuevo en cada test."""
    with requests.Session() as session:
        session.headers["Authorization"] = f"Bearer dummy-{uuid4().hex[:24]}"
        yield session


@pytest.fixture
def payload():
    return {
        "type": "book_completed",
        "title": "Has terminado «Dune»",
        "message": "¡Enhorabuena!",
        "sourceService": "stats-progress",
        "eventId": str(uuid4()),
    }


def test_health_and_ready():
    assert requests.get(f"{API}/health", timeout=5).json() == {"status": "ok"}
    assert requests.get(f"{API}/ready", timeout=5).json() == {"status": "ok"}


def test_life_of_a_notification(session, payload):
    created = session.post(API, json=payload, timeout=5)
    assert created.status_code == 201
    url = f"{API}/{created.json()['id']}"

    assert session.get(API, params={"read": "false"}, timeout=5).json()["total"] == 1
    assert session.put(url, json={"read": True}, timeout=5).json()["readAt"]
    assert session.get(API, params={"read": "false"}, timeout=5).json()["total"] == 0

    assert session.delete(url, timeout=5).status_code == 204
    assert session.get(url, timeout=5).status_code == 404


def test_duplicate_event(session, payload):
    assert session.post(API, json=payload, timeout=5).status_code == 201
    assert session.post(API, json=payload, timeout=5).status_code == 409


def test_preferences_stop_notifications(session, payload):
    session.put(f"{API}/preferences", json={"bookCompleted": False}, timeout=5)
    assert session.post(API, json=payload, timeout=5).status_code == 204
    assert session.get(API, timeout=5).json()["total"] == 0


def test_requests_without_token_are_rejected():
    response = requests.get(API, timeout=5)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_invalid_data_is_rejected(session, payload):
    response = session.post(API, json={**payload, "type": "inventado"}, timeout=5)
    assert response.status_code == 400
    assert "type" in response.json()["details"]
