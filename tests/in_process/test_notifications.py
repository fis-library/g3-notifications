from datetime import timedelta

import pytest
from django.utils import timezone

from notifications.models import Notification
from tests.in_process.conftest import ANA, API, LUIS

pytestmark = pytest.mark.django_db
NOT_FOUND_ID = "000000000000000000000000"


# --- Listar ---
def test_list_uses_the_common_format(ana, make_notification):
    make_notification()
    body = ana.get(API).json()
    assert (body["total"], body["limit"], body["offset"]) == (1, 20, 0)
    assert set(body["items"][0]) == {
        "id",
        "userId",
        "type",
        "title",
        "message",
        "sourceService",
        "eventId",
        "readAt",
        "createdAt",
    }


def test_list_only_returns_own_notifications(ana, make_notification):
    make_notification(title="De Ana")
    make_notification(user_id=LUIS, title="De Luis")
    assert [item["title"] for item in ana.get(API).json()["items"]] == ["De Ana"]


def test_list_is_paginated_from_newest_to_oldest(ana, make_notification):
    now = timezone.now()
    for day in range(3):
        notification = make_notification(title=f"Día {day}")
        Notification.objects.filter(id=notification.id).update(
            created_at=now + timedelta(days=day)
        )
    body = ana.get(API, {"limit": 2, "offset": 1}).json()
    assert body["total"] == 3
    assert [item["title"] for item in body["items"]] == ["Día 1", "Día 0"]


@pytest.mark.parametrize(
    ("read", "expected"), [("true", "Leída"), ("false", "Pendiente")]
)
def test_list_filters_by_read(ana, make_notification, read, expected):
    make_notification(title="Leída", read_at=timezone.now())
    make_notification(title="Pendiente")
    items = ana.get(API, {"read": read}).json()["items"]
    assert [item["title"] for item in items] == [expected]


def test_list_filters_by_type(ana, make_notification):
    make_notification(type="book_completed")
    make_notification(type="loan_reminder")
    items = ana.get(API, {"type": "loan_reminder"}).json()["items"]
    assert [item["type"] for item in items] == ["loan_reminder"]


@pytest.mark.parametrize("query", [{"read": "quizás"}, {"type": "inventado"}])
def test_list_rejects_invalid_filters(ana, query):
    response = ana.get(API, query)
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


# --- Crear ---
def test_create_saves_and_returns_location(ana, payload):
    response = ana.post(API, payload, format="json")
    assert response.status_code == 201
    body = response.json()
    assert body["userId"] == ANA
    assert body["readAt"] is None
    assert response["Location"] == f"{API}/{body['id']}"
    assert ana.get(response["Location"]).json()["title"] == payload["title"]


def test_create_generates_event_id_if_missing(ana, payload):
    del payload["eventId"]
    assert ana.post(API, payload, format="json").json()["eventId"]


@pytest.mark.parametrize("field", ["type", "title", "message", "sourceService"])
def test_create_requires_field(ana, payload, field):
    del payload[field]
    response = ana.post(API, payload, format="json")
    assert response.status_code == 400
    assert field in response.json()["details"]
    assert Notification.objects.count() == 0


@pytest.mark.parametrize(
    ("field", "value"), [("type", "inventado"), ("title", "a" * 151), ("message", "")]
)
def test_create_rejects_invalid_value(ana, payload, field, value):
    response = ana.post(API, {**payload, field: value}, format="json")
    assert response.status_code == 400
    assert field in response.json()["details"]


def test_create_rejects_malformed_json(ana):
    response = ana.post(API, "{esto no es json", content_type="application/json")
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_create_same_event_twice_is_a_conflict(ana, payload):
    ana.post(API, payload, format="json")
    response = ana.post(API, payload, format="json")
    assert response.status_code == 409
    assert response.json()["code"] == "DUPLICATE_EVENT"
    assert Notification.objects.count() == 1


def test_create_same_event_for_two_users(ana, payload, make_notification):
    make_notification(user_id=LUIS, event_id=payload["eventId"])
    assert ana.post(API, payload, format="json").status_code == 201


def test_user_cannot_create_for_another_user(ana, payload):
    response = ana.post(API, {**payload, "userId": LUIS}, format="json")
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert Notification.objects.count() == 0


# --- Consultar, modificar y borrar una ---
def test_get_one(ana, make_notification):
    notification = make_notification(title="Hola")
    assert ana.get(f"{API}/{notification.id}").json()["title"] == "Hola"


def test_mark_as_read_and_unread(ana, make_notification):
    url = f"{API}/{make_notification().id}"
    response = ana.put(url, {"read": True}, format="json")
    assert response.status_code == 200
    assert response.json()["readAt"] is not None
    assert ana.put(url, {"read": False}, format="json").json()["readAt"] is None


def test_mark_as_read_twice_keeps_the_first_date(ana, make_notification):
    url = f"{API}/{make_notification().id}"
    ana.put(url, {"read": True}, format="json")
    first = ana.get(url).json()["readAt"]
    ana.put(url, {"read": True}, format="json")
    assert ana.get(url).json()["readAt"] == first


@pytest.mark.parametrize("body", [{}, {"read": "quizás"}])
def test_update_rejects_invalid_body(ana, make_notification, body):
    response = ana.put(f"{API}/{make_notification().id}", body, format="json")
    assert response.status_code == 400


def test_delete(ana, make_notification):
    url = f"{API}/{make_notification().id}"
    assert ana.delete(url).status_code == 204
    assert ana.get(url).status_code == 404


@pytest.mark.parametrize("method", ["get", "put", "delete"])
@pytest.mark.parametrize("notification_id", [NOT_FOUND_ID, "no-es-un-id"])
def test_unknown_notification_is_404(ana, method, notification_id):
    response = getattr(ana, method)(
        f"{API}/{notification_id}", {"read": True}, format="json"
    )
    assert response.status_code == 404
    assert response.json()["code"] == "NOTIFICATION_NOT_FOUND"


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_notification_of_another_user_is_404(ana, make_notification, method):
    notification = make_notification(user_id=LUIS)
    response = getattr(ana, method)(
        f"{API}/{notification.id}", {"read": True}, format="json"
    )
    assert response.status_code == 404
    notification.refresh_from_db()
    assert notification.read_at is None


def test_method_not_allowed(ana):
    response = ana.delete(API)
    assert response.status_code == 405
    assert response.json()["code"] == "METHOD_NOT_ALLOWED"
