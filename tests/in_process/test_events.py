"""Eventos de otros micros. Aquí no hace falta RabbitMQ: los mensajes están simulados."""

from unittest import mock
from uuid import uuid4

import pytest

from notifications.messaging import broker
from notifications.messaging.consumer import EventConsumer
from notifications.models import EmailDelivery, Notification, NotificationEvent
from notifications.services import event_service
from notifications.services.event_service import EventService, InvalidEvent
from tests.in_process.conftest import ANA, API

pytestmark = pytest.mark.django_db

QUEUE = "notifications.completed-books"


@pytest.fixture
def event():
    """Evento válido, como el que publica stats-progress."""
    return {
        "id": str(uuid4()),
        "type": "stats-progress.progress.completed",
        "source": "stats-progress",
        "occurredAt": "2027-01-01T10:00:00.123Z",
        "data": {
            "userId": ANA,
            "bookId": "libro-1",
            "completedAt": "2027-01-01T10:00:00.000Z",
        },
    }


@pytest.fixture
def consumer():
    consumer = EventConsumer(connection=None)
    consumer.publish_retry = mock.Mock()
    return consumer


def make_message(**headers):
    return mock.Mock(headers=headers)


# --- De evento a aviso ---


def test_book_completed(event, ana):
    EventService.process(event)
    [item] = ana.get(API).json()["items"]
    assert item["type"] == "book_completed"
    assert item["sourceService"] == "stats-progress"
    assert item["eventId"] == event["id"]
    saved = NotificationEvent.objects.get()
    assert (saved.event_id, saved.user_id) == (event["id"], ANA)
    assert saved.payload == event["data"]


def test_checkpoint_unlocked(event):
    event.update(
        type="buddy-reads.checkpoint.unlocked",
        source="buddy-reads",
        data={"userId": ANA, "title": "Capítulo 3"},
    )
    EventService.process(event)
    notification = Notification.objects.get()
    assert notification.type == "club_activity"
    assert "Capítulo 3" in notification.message


def test_every_queue_has_a_handler():
    assert set(broker.EVENT_BY_QUEUE.values()) == set(event_service.HANDLERS)


def test_unknown_fields_are_not_saved(event):
    event["data"]["password"] = "secreto"
    EventService.process(event)
    assert "password" not in NotificationEvent.objects.get().payload


def test_disabled_notification_counts_as_processed(event, ana):
    ana.put(f"{API}/preferences", {"bookCompleted": False}, format="json")
    EventService.process(event)
    assert Notification.objects.count() == 0
    assert NotificationEvent.objects.count() == 1


def test_event_sends_the_email_once(event, ana_with_email, fake_brevo):
    EventService.process(event)
    EventService.process(event)
    assert len(fake_brevo.calls) == 1
    assert EmailDelivery.objects.get().status == "sent"


# --- Repetidos ---


def test_repeated_event_is_ignored_even_if_the_notification_was_deleted(event):
    EventService.process(event)
    Notification.objects.all().delete()
    EventService.process(event)
    assert Notification.objects.count() == 0


def test_crash_before_saving_the_event(event):
    with (
        mock.patch.object(
            event_service.EventRepository, "create", side_effect=SystemExit
        ),
        pytest.raises(SystemExit),
    ):
        EventService.process(event)
    assert Notification.objects.count() == 1

    EventService.process(event)  # RabbitMQ lo vuelve a entregar.
    assert Notification.objects.count() == 1
    assert NotificationEvent.objects.count() == 1


def test_another_process_saves_the_event_first(event):
    EventService.process(event)
    with mock.patch.object(event_service.EventRepository, "exists", return_value=False):
        EventService.process(event)
    assert Notification.objects.count() == 1
    assert NotificationEvent.objects.count() == 1


# --- Mal formados ---


@pytest.mark.parametrize("field", ["id", "type", "source", "occurredAt", "data"])
def test_envelope_fields_are_required(event, field):
    del event[field]
    with pytest.raises(InvalidEvent, match=field):
        EventService.process(event)


@pytest.mark.parametrize(
    "change",
    [
        {"id": "no-es-uuid"},
        {"occurredAt": "ayer"},
        {"data": "texto"},
        {"data": {"bookId": "libro-1"}},
        {"type": "otro.evento"},
    ],
)
def test_invalid_event(event, change):
    with pytest.raises(InvalidEvent):
        EventService.process({**event, **change})
    assert Notification.objects.count() == 0


@pytest.mark.parametrize("body", [None, [], "texto", 1])
def test_body_must_be_an_object(body):
    with pytest.raises(InvalidEvent):
        EventService.process(body)


def test_error_does_not_show_user_data(event):
    event["data"]["completedAt"] = "ana@example.com"
    with pytest.raises(InvalidEvent) as error:
        EventService.process(event)
    assert "ana@example.com" not in str(error.value)


# --- Qué se responde a RabbitMQ ---


def test_ack_when_saved(consumer, event):
    message = make_message()
    consumer.process(QUEUE, event, message)
    message.ack.assert_called_once_with()
    message.reject.assert_not_called()
    assert Notification.objects.count() == 1


def test_invalid_event_goes_to_the_dead_letter_queue(consumer):
    message = make_message()
    consumer.process(QUEUE, {}, message)
    message.reject.assert_called_once_with()
    message.ack.assert_not_called()
    consumer.publish_retry.assert_not_called()


@pytest.fixture
def broken_service():
    with mock.patch.object(EventService, "process", side_effect=RuntimeError):
        yield


@pytest.mark.usefixtures("broken_service")
@pytest.mark.parametrize(("headers", "attempt"), [({}, 2), ({"x-attempt": 2}, 3)])
def test_failure_is_retried(consumer, event, headers, attempt):
    message = make_message(**headers)
    consumer.process(QUEUE, event, message)
    consumer.publish_retry.assert_called_once_with(QUEUE, event, {"x-attempt": attempt})
    message.ack.assert_called_once_with()


@pytest.mark.usefixtures("broken_service")
def test_third_failure_goes_to_the_dead_letter_queue(consumer, event):
    message = make_message(**{"x-attempt": 3})
    consumer.process(QUEUE, event, message)
    message.reject.assert_called_once_with()
    consumer.publish_retry.assert_not_called()


@pytest.mark.usefixtures("broken_service")
def test_no_ack_if_the_retry_cannot_be_saved(consumer, event):
    consumer.publish_retry.side_effect = ConnectionError
    message = make_message()
    with pytest.raises(ConnectionError):
        consumer.process(QUEUE, event, message)
    message.ack.assert_not_called()
    message.reject.assert_not_called()
