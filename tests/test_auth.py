from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core import password_reset
from app.core.settings import settings
from app.database.models import PasswordResetToken, RefreshToken, User
from tests.conftest import PASSWORD

NEW_PASSWORD = "second-password-456"


def refresh(client, token):
    return client.post("/api/auth/refresh", json={"refresh_token": token})


# REGISTRATION

def test_register_saves_user_with_argon2_hash(register, db):
    response = register("new@example.com")

    assert response.status_code == 201
    assert response.json()["role"] == "viewer"
    assert "password" not in response.text

    user = db.query(User).filter(User.email == "new@example.com").one()
    assert user.hashed_password.startswith("$argon2")
    assert PASSWORD not in user.hashed_password


def test_register_ignores_a_role_sent_by_the_client(register):
    response = register("sneaky@example.com", role="admin")

    assert response.status_code == 201
    assert response.json()["role"] == "viewer"


def test_duplicate_email_is_refused(register):
    register("same@example.com")

    assert register("SAME@example.com").status_code == 409


def test_short_password_is_refused(register):
    assert register("short@example.com", password="1234567").status_code == 422


# LOGIN AND ACCESS TOKENS

def test_login_works_and_returns_two_tokens(register, login):
    register("user@example.com")
    response = login("user@example.com")

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert response.json()["refresh_token"]


def test_wrong_password_and_unknown_email_look_the_same(register, login):
    register("user@example.com")
    wrong = login("user@example.com", "wrong-password")
    unknown = login("nobody@example.com")

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_me_returns_the_logged_in_user(client, make_user):
    user = make_user()
    response = client.get("/api/auth/me", headers=user["headers"])

    assert response.status_code == 200
    assert response.json()["email"] == user["email"]
    assert "hashed_password" not in response.json()


def test_me_without_a_token_is_refused(client):
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("key, minutes", [
    (None, -1),                                                # expired
    ("a-different-secret-key-that-is-long-enough-000", 30),    # forged
])
def test_expired_or_forged_token_is_refused(client, make_user, key, minutes):
    user = make_user()
    token = jwt.encode(
        {
            "sub": user["id"],
            "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes)
        },
        key or settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )
    response = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_inactive_user_is_refused(client, make_user, db):
    user = make_user()
    db.get(User, user["id"]).is_active = False
    db.commit()

    response = client.get("/api/auth/me", headers=user["headers"])
    assert response.status_code == 403


# REFRESH AND LOGOUT

def test_refresh_gives_a_new_working_token(client, make_user):
    user = make_user()
    response = refresh(client, user["refresh_token"])

    assert response.status_code == 200
    assert response.json()["refresh_token"] != user["refresh_token"]

    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200


def test_reusing_a_refresh_token_cancels_the_whole_login(client, make_user):
    old = make_user()["refresh_token"]
    new = refresh(client, old).json()["refresh_token"]

    assert refresh(client, old).status_code == 401
    assert refresh(client, new).status_code == 401


def test_expired_refresh_token_is_refused(client, make_user, db):
    token = make_user()["refresh_token"]
    db.query(RefreshToken).one().expires_at = datetime.now(timezone.utc)
    db.commit()

    assert refresh(client, token).status_code == 401


def test_real_refresh_token_is_not_stored(make_user, db):
    token = make_user()["refresh_token"]

    assert db.query(RefreshToken).one().token_hash != token


def test_logout_cancels_the_refresh_token(client, make_user):
    token = make_user()["refresh_token"]
    response = client.post("/api/auth/logout", json={"refresh_token": token})

    assert response.status_code == 200
    assert refresh(client, token).status_code == 401


# CHANGE PASSWORD

def test_change_password(client, make_user, login):
    user = make_user()
    response = client.post(
        "/api/auth/change-password",
        headers=user["headers"],
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 200
    assert login(user["email"]).status_code == 401
    assert login(user["email"], NEW_PASSWORD).status_code == 200
    assert refresh(client, user["refresh_token"]).status_code == 401


def test_change_password_needs_the_current_one(client, make_user):
    response = client.post(
        "/api/auth/change-password",
        headers=make_user()["headers"],
        json={"current_password": "wrong", "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 400


# FORGOT AND RESET PASSWORD

@pytest.fixture
def reset_tokens(monkeypatch):
    """Catch the tokens that would be printed in the terminal."""

    caught = []
    monkeypatch.setattr(
        password_reset, "deliver_token",
        lambda email, token: caught.append(token)
    )
    return caught


def forgot(client, email):
    return client.post("/api/auth/forgot-password", json={"email": email})


def reset(client, token):
    return client.post("/api/auth/reset-password", json={
        "token": token, "new_password": NEW_PASSWORD
    })


def test_forgot_password_does_not_reveal_accounts(
    client, make_user, reset_tokens
):
    known = forgot(client, make_user()["email"])
    unknown = forgot(client, "nobody@example.com")

    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert len(reset_tokens) == 1


def test_reset_password_works_only_once(
    client, make_user, login, reset_tokens
):
    user = make_user()
    forgot(client, user["email"])

    assert reset(client, reset_tokens[0]).status_code == 200
    assert login(user["email"], NEW_PASSWORD).status_code == 200
    assert refresh(client, user["refresh_token"]).status_code == 401
    assert reset(client, reset_tokens[0]).status_code == 400


def test_new_reset_request_cancels_the_older_token(
    client, make_user, reset_tokens
):
    email = make_user()["email"]
    forgot(client, email)
    forgot(client, email)

    assert reset(client, reset_tokens[0]).status_code == 400
    assert reset(client, reset_tokens[1]).status_code == 200


def test_expired_reset_token_is_refused(client, make_user, db, reset_tokens):
    forgot(client, make_user()["email"])
    db.query(PasswordResetToken).one().expires_at = datetime.now(timezone.utc)
    db.commit()

    assert reset(client, reset_tokens[0]).status_code == 400


def test_forgot_password_is_off_outside_development(client, monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    assert forgot(client, "user@example.com").status_code == 503
