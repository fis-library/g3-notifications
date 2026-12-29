"""Los tokens se firman aquí con una clave de prueba: no hace falta levantar Auth."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.in_process.conftest import ANA, API, LUIS

pytestmark = pytest.mark.django_db

PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PUBLIC_PEM = (
    PRIVATE_KEY.public_key()
    .public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    .decode()
)


def make_token(key=PRIVATE_KEY, algorithm="RS256", without=None, **claims):
    now = datetime.now(UTC)
    payload = {
        "sub": ANA,
        "username": "ana",
        "roles": ["user"],
        "iss": "buks-auth",
        "aud": "buks",
        "iat": now,
        "exp": now + timedelta(minutes=15),
        **claims,
    }
    payload.pop(without, None)
    return jwt.encode(payload, key, algorithm=algorithm)


@pytest.fixture(autouse=True)
def public_key(settings):
    settings.JWT_PUBLIC_KEY = PUBLIC_PEM


def get(client, token):
    return client.get(API, HTTP_AUTHORIZATION=f"Bearer {token}")


def test_valid_token_identifies_the_user(anon, make_notification):
    make_notification(title="De Ana")
    make_notification(user_id=LUIS)
    response = get(anon, make_token())
    assert response.status_code == 200
    assert [item["title"] for item in response.json()["items"]] == ["De Ana"]


def test_missing_token(anon):
    response = anon.get(API)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(
            make_token(exp=datetime.now(UTC) - timedelta(minutes=1)), id="caducado"
        ),
        pytest.param(make_token(iss="otro"), id="otro-emisor"),
        pytest.param(make_token(aud="otra"), id="otra-audiencia"),
        pytest.param(make_token(key=OTHER_KEY), id="otra-clave"),
        pytest.param(make_token(key="x" * 32, algorithm="HS256"), id="otro-algoritmo"),
        pytest.param(make_token(without="sub"), id="sin-usuario"),
        pytest.param("no-es-un-jwt", id="basura"),
        pytest.param("dummy-", id="dummy-sin-usuario"),
    ],
)
def test_invalid_token(anon, token):
    response = get(anon, token)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_other_scheme_is_rejected(anon):
    assert anon.get(API, HTTP_AUTHORIZATION="Basic YTpi").status_code == 401


def test_dummy_token_is_rejected_in_production(anon, settings):
    settings.ALLOW_DUMMY_TOKEN = False
    assert get(anon, f"dummy-{ANA}").status_code == 401


def test_admin_can_create_for_another_user(anon, payload):
    token = make_token(roles=["admin"])
    response = anon.post(
        API,
        {**payload, "userId": LUIS},
        format="json",
        HTTP_AUTHORIZATION=f"Bearer {token}",
    )
    assert response.status_code == 201
    assert response.json()["userId"] == LUIS
