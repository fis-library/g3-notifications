"""Entidades que aún no tienen endpoint: eventos recibidos y envíos de correo."""

from datetime import UTC, datetime

import pytest
from django.db import IntegrityError

from notifications.models import EmailDelivery, NotificationEvent
from notifications.repositories.email_delivery_repository import EmailDeliveryRepository
from notifications.repositories.event_repository import EventRepository
from tests.in_process.conftest import ANA, API

pytestmark = pytest.mark.django_db

OCCURRED_AT = datetime(2026, 12, 29, 10, 30, tzinfo=UTC)


def make_event(**fields):
    values = {
        "event_id": "evento-1",
        "event_type": "stats-progress.progress.finished",
        "source_service": "stats-progress",
        "occurred_at": OCCURRED_AT,
    }
    return EventRepository.create({**values, **fields})


def test_event_keeps_its_data():
    payload = {"bookId": "libro-1", "pages": [1, 2], "extra": {"nota": None}}
    event = make_event(user_id=ANA, payload=payload)
    event.refresh_from_db()
    assert event.user_id == ANA
    assert event.occurred_at == OCCURRED_AT
    assert event.payload == payload


def test_event_defaults():
    event = make_event()
    event.refresh_from_db()
    assert event.user_id == ""
    assert event.payload == {}


def test_same_event_from_same_service_is_rejected():
    make_event()
    with pytest.raises(IntegrityError):
        make_event()
    assert NotificationEvent.objects.count() == 1


def test_same_event_id_from_other_service_is_accepted():
    make_event()
    make_event(source_service="library")
    assert NotificationEvent.objects.count() == 2


def test_delivery_defaults(make_notification):
    delivery = EmailDeliveryRepository.get_or_create(make_notification())
    delivery.refresh_from_db()
    assert delivery.status == "pending"
    assert delivery.attempt_count == 0
    assert delivery.last_attempt_at is None
    assert delivery.error_message == ""


def test_delivery_keeps_the_result_of_an_attempt(make_notification):
    notification = make_notification()
    delivery = EmailDeliveryRepository.get_or_create(notification)
    delivery.status = "failed"
    delivery.attempt_count = 1
    delivery.last_attempt_at = OCCURRED_AT
    delivery.error_message = "Brevo no responde"
    EmailDeliveryRepository.save(delivery)

    saved = EmailDeliveryRepository.get_or_create(notification)
    assert saved.id == delivery.id
    assert (saved.status, saved.attempt_count) == ("failed", 1)
    assert saved.last_attempt_at == OCCURRED_AT
    assert saved.error_message == "Brevo no responde"


def test_only_one_delivery_per_notification(make_notification):
    notification = make_notification()
    EmailDelivery.objects.create(notification=notification)
    with pytest.raises(IntegrityError):
        EmailDelivery.objects.create(notification=notification)


def test_deleting_a_notification_deletes_its_delivery(ana, make_notification):
    notification = make_notification()
    EmailDeliveryRepository.get_or_create(notification)
    assert ana.delete(f"{API}/{notification.id}").status_code == 204
    assert EmailDelivery.objects.count() == 0
