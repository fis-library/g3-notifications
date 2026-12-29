from unittest import mock

import pytest
from pymongo.errors import ServerSelectionTimeoutError

from tests.in_process.conftest import API

PING = "notifications.controllers.health_controller.ping_database"


def test_health_does_not_touch_the_database(anon):
    with mock.patch(PING, side_effect=AssertionError):
        response = anon.get(f"{API}/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.django_db
def test_ready_when_mongo_answers(anon):
    assert anon.get(f"{API}/ready").status_code == 200


def test_not_ready_when_mongo_is_down(anon):
    with mock.patch(PING, side_effect=ServerSelectionTimeoutError("caído")):
        response = anon.get(f"{API}/ready")
    assert response.status_code == 503
    assert response.json()["code"] == "NOT_READY"


def test_documentation_is_public_and_complete(anon):
    paths = anon.get(f"{API}/openapi.json").json()["paths"]
    assert set(paths[API]) == {"get", "post"}
    assert set(paths[f"{API}/{{notificationId}}"]) == {"get", "put", "delete"}
    assert set(paths[f"{API}/preferences"]) == {"get", "put"}
    assert anon.get(f"{API}/docs").status_code == 200


def test_unknown_route_uses_the_common_error(anon):
    response = anon.get("/api/v1/otra-cosa")
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


def test_unexpected_error_does_not_leak_details(ana):
    service = "notifications.controllers.notification_controller.NotificationService"
    with mock.patch(
        f"{service}.list_notifications", side_effect=RuntimeError("secreto")
    ):
        response = ana.get(API)
    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL_ERROR",
        "message": "Error interno del servidor.",
    }
