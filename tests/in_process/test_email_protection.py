"""Rate limit y circuit breaker de Brevo, con Brevo simulado y el reloj controlado."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
import requests
from django.core.management import CommandError, call_command
from django.db import connection

from notifications.clients.brevo import BrevoError
from notifications.models import Circuit, EmailDelivery, EmailQuota
from notifications.repositories.circuit_repository import CircuitRepository
from notifications.repositories.email_quota_repository import EmailQuotaRepository
from notifications.services import brevo_service
from notifications.services.brevo_service import BrevoService, EmailNotAttempted
from tests.in_process.conftest import ADDRESS, API

pytestmark = pytest.mark.django_db


class Clock:
    """Reloj que solo avanza cuando se le dice."""

    def __init__(self):
        self.time = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)

    def now(self):
        return self.time

    def advance(self, **delta):
        self.time += timedelta(**delta)


@pytest.fixture(autouse=True)
def clock(fake_brevo, monkeypatch):
    clock = Clock()
    monkeypatch.setattr(brevo_service, "timezone", clock)
    return clock


def send():
    BrevoService.send(ADDRESS, "Asunto", "Texto")


def fail(fake_brevo, times, status=500):
    """Provoca fallos de Brevo y lo deja funcionando otra vez."""
    fake_brevo.status = status
    for _ in range(times):
        with pytest.raises(BrevoError):
            send()
    fake_brevo.status = 201


def assert_open(fake_brevo):
    calls = len(fake_brevo.calls)
    with pytest.raises(EmailNotAttempted, match="Brevo está fallando"):
        send()
    assert len(fake_brevo.calls) == calls


def at_the_same_time(action, times=8):
    def run(_):
        try:
            return action()
        finally:
            connection.close()

    with ThreadPoolExecutor(times) as pool:
        return list(pool.map(run, range(times)))


# --- Rate limit ---


def test_daily_limit(fake_brevo, settings, clock):
    settings.NOTIFICATIONS_BREVO_DAILY_LIMIT = 2
    send()
    send()
    with pytest.raises(EmailNotAttempted, match="límite"):
        send()
    assert len(fake_brevo.calls) == 2

    clock.advance(hours=12)  # Ya es el día siguiente en UTC.
    send()
    assert len(fake_brevo.calls) == 3


def test_daily_limit_keeps_the_notification(
    ana_with_email, payload, fake_brevo, settings
):
    settings.NOTIFICATIONS_BREVO_DAILY_LIMIT = 0
    assert ana_with_email.post(API, payload, format="json").status_code == 201
    assert fake_brevo.calls == []
    delivery = EmailDelivery.objects.get()
    assert (delivery.status, delivery.attempt_count) == ("failed", 0)
    assert delivery.last_attempt_at is None
    assert "límite" in delivery.error_message


def test_test_command_uses_the_daily_limit(settings):
    settings.NOTIFICATIONS_BREVO_DAILY_LIMIT = 1
    call_command("send_test_email", ADDRESS)
    with pytest.raises(CommandError, match="límite"):
        call_command("send_test_email", ADDRESS)


@pytest.mark.django_db(transaction=True)
def test_last_email_of_the_day_is_for_only_one(clock):
    day = clock.now().date()
    EmailQuota.objects.create(day=day, used=299)
    results = at_the_same_time(lambda: EmailQuotaRepository.reserve(day, 300))
    assert results.count(True) == 1
    assert EmailQuota.objects.get().used == 300


# --- Circuit breaker ---


@pytest.mark.parametrize("status", [429, 500, 503])
def test_opens_after_three_failures(fake_brevo, status):
    fail(fake_brevo, 3, status)
    assert_open(fake_brevo)


def test_network_failures_open_it(fake_brevo):
    fake_brevo.error = requests.Timeout()
    fail(fake_brevo, 2)
    fake_brevo.error = requests.ConnectionError()
    fail(fake_brevo, 1)
    assert_open(fake_brevo)


def test_success_resets_the_failures(fake_brevo):
    fail(fake_brevo, 2)
    send()
    fail(fake_brevo, 2)
    send()


def test_rejected_emails_do_not_open_it(fake_brevo):
    fail(fake_brevo, 5, status=400)
    send()


def test_rejected_email_does_not_reset_the_failures(fake_brevo):
    fail(fake_brevo, 2)
    fail(fake_brevo, 1, status=400)
    fail(fake_brevo, 1)
    assert_open(fake_brevo)


def test_open_circuit_keeps_the_notification_and_the_quota(
    ana_with_email, payload, fake_brevo
):
    fail(fake_brevo, 3)
    assert ana_with_email.post(API, payload, format="json").status_code == 201
    assert len(fake_brevo.calls) == 3
    assert EmailQuota.objects.get().used == 3
    delivery = EmailDelivery.objects.get()
    assert (delivery.status, delivery.attempt_count) == ("failed", 0)
    assert "Brevo está fallando" in delivery.error_message


def test_closes_when_the_trial_works(fake_brevo, clock):
    fail(fake_brevo, 3)
    clock.advance(seconds=59)
    assert_open(fake_brevo)
    clock.advance(seconds=1)
    send()
    fail(fake_brevo, 2)  # Vuelve a contar desde cero.
    send()


def test_opens_again_when_the_trial_fails(fake_brevo, clock):
    fail(fake_brevo, 3)
    clock.advance(seconds=60)
    fail(fake_brevo, 1)
    assert_open(fake_brevo)
    clock.advance(seconds=60)
    send()


def test_rejected_trial_closes_it(fake_brevo, clock):
    fail(fake_brevo, 3)
    clock.advance(seconds=60)
    fail(fake_brevo, 1, status=400)  # Brevo contesta: ya funciona.
    send()


def test_abandoned_trial_does_not_block_it_forever(fake_brevo, clock):
    fail(fake_brevo, 3)
    clock.advance(seconds=60)
    fake_brevo.error = SystemExit()  # El proceso muere durante la prueba.
    with pytest.raises(SystemExit):
        send()
    fake_brevo.error = None
    assert_open(fake_brevo)
    clock.advance(seconds=60)
    send()


@pytest.mark.django_db(transaction=True)
def test_only_one_trial_at_a_time(clock):
    now = clock.now()
    Circuit.objects.create(name="brevo", failures=3, retry_at=now)
    later = now + timedelta(seconds=60)
    results = at_the_same_time(lambda: CircuitRepository.allow("brevo", now, later))
    assert results.count(True) == 1


@pytest.mark.django_db(transaction=True)
def test_simultaneous_failures_are_all_counted(clock):
    Circuit.objects.create(name="brevo")
    later = clock.now() + timedelta(seconds=60)
    at_the_same_time(lambda: CircuitRepository.add_failure("brevo", 8, later))
    circuit = Circuit.objects.get()
    assert (circuit.failures, circuit.retry_at) == (8, later)
