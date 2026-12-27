import pytest

from app.core.roles import Role
from app.database.models import RefreshToken, User


def set_role(client, headers, user_id, role):
    return client.patch(
        f"/api/users/{user_id}/role", headers=headers, json={"role": role}
    )


def delete(client, headers, user_id):
    return client.delete(f"/api/auth/users/{user_id}", headers=headers)


@pytest.mark.parametrize("role", [Role.VIEWER, Role.EDITOR])
def test_only_admins_can_manage_users(client, make_user, role):
    user = make_user(role)

    assert client.get("/api/users/", headers=user["headers"]).status_code == 403
    assert set_role(client, user["headers"], user["id"], "admin").status_code == 403
    assert delete(client, user["headers"], user["id"]).status_code == 403


def test_admin_can_list_users_without_hashes(client, make_user):
    admin = make_user(Role.ADMIN)
    make_user(Role.VIEWER)
    response = client.get("/api/users/", headers=admin["headers"])

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert "hashed_password" not in response.text


def test_admin_can_change_a_role(client, make_user):
    admin, viewer = make_user(Role.ADMIN), make_user(Role.VIEWER)
    response = set_role(client, admin["headers"], viewer["id"], "editor")

    assert response.status_code == 200
    assert response.json()["role"] == "editor"


def test_unknown_role_is_refused(client, make_user):
    admin = make_user(Role.ADMIN)

    assert set_role(client, admin["headers"], admin["id"], "boss").status_code == 422


def test_last_admin_is_protected(client, make_user):
    admin = make_user(Role.ADMIN)

    assert set_role(client, admin["headers"], admin["id"], "viewer").status_code == 409
    assert delete(client, admin["headers"], admin["id"]).status_code == 409


def test_admin_can_step_down_when_another_admin_exists(client, make_user):
    admin = make_user(Role.ADMIN)
    make_user(Role.ADMIN, email="second@example.com")

    assert set_role(client, admin["headers"], admin["id"], "viewer").status_code == 200


def test_deleting_a_user_deletes_their_tokens(client, make_user, db):
    admin, viewer = make_user(Role.ADMIN), make_user(Role.VIEWER)

    assert delete(client, admin["headers"], viewer["id"]).status_code == 200
    assert db.get(User, viewer["id"]) is None
    assert db.query(RefreshToken).filter(
        RefreshToken.user_id == viewer["id"]
    ).count() == 0


def test_missing_user_returns_404(client, make_user):
    admin = make_user(Role.ADMIN)
    missing = "00000000-0000-4000-8000-000000000000"

    assert set_role(client, admin["headers"], missing, "editor").status_code == 404
    assert delete(client, admin["headers"], missing).status_code == 404
