import pytest

from notifications.models import Notification, NotificationPreference
from tests.in_process.conftest import ANA, API, LUIS

pytestmark = pytest.mark.django_db
URL = f"{API}/preferences"


def test_default_preferences(ana):
    body = ana.get(URL).json()
    del body["updatedAt"]
    assert body == {
        "userId": ANA,
        "inApp": True,
        "email": False,
        "bookCompleted": True,
        "clubActivity": True,
        "recommendations": True,
        "loanReminder": True,
    }


def test_update_changes_only_what_is_sent(ana):
    response = ana.put(URL, {"email": True}, format="json")
    assert response.status_code == 200
    body = ana.get(URL).json()
    assert body["email"] is True
    assert body["inApp"] is True


def test_update_cannot_change_the_owner(ana):
    ana.put(URL, {"userId": LUIS, "email": True}, format="json")
    assert ana.get(URL).json()["userId"] == ANA
    assert not NotificationPreference.objects.filter(user_id=LUIS).exists()


def test_update_rejects_invalid_value(ana):
    response = ana.put(URL, {"email": "quizás"}, format="json")
    assert response.status_code == 400
    assert "email" in response.json()["details"]


@pytest.mark.parametrize("disabled", ["loanReminder", "inApp"])
def test_disabled_notifications_are_not_created(ana, payload, disabled):
    ana.put(URL, {disabled: False}, format="json")
    assert ana.post(API, payload, format="json").status_code == 204
    assert Notification.objects.count() == 0


def test_disabling_one_type_does_not_affect_others(ana, payload):
    ana.put(URL, {"clubActivity": False}, format="json")
    assert ana.post(API, payload, format="json").status_code == 201
