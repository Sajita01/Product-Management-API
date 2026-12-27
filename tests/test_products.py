import pytest

from app.core.roles import Role

PEN = {"name": "Pen", "price": 20, "quantity": 5}


@pytest.fixture
def admin(make_user):
    return make_user(Role.ADMIN)["headers"]


def create(client, headers, **changes):
    return client.post("/api/products/", headers=headers, json={**PEN, **changes})


# The permission table shown to the teacher
@pytest.mark.parametrize("role, read, add, change, remove", [
    (Role.VIEWER, 200, 403, 403, 403),
    (Role.EDITOR, 200, 201, 200, 403),
    (Role.ADMIN, 200, 201, 200, 200),
])
def test_role_permissions(client, make_user, role, read, add, change, remove):
    owner = make_user(Role.ADMIN, email="owner@example.com")["headers"]
    address = f"/api/products/{create(client, owner).json()['id']}"
    headers = make_user(role)["headers"]

    assert client.get("/api/products/", headers=headers).status_code == read
    assert client.get(address, headers=headers).status_code == read
    assert create(client, headers).status_code == add
    assert client.patch(
        address, headers=headers, json={"price": 25}
    ).status_code == change
    assert client.delete(address, headers=headers).status_code == remove


def test_products_need_a_login(client):
    assert client.get("/api/products/").status_code == 401
    assert client.post("/api/products/", json=PEN).status_code == 401
    assert client.patch("/api/products/1", json={"price": 1}).status_code == 401
    assert client.delete("/api/products/1").status_code == 401


def test_role_change_applies_without_a_new_login(client, make_user, admin):
    user = make_user(Role.VIEWER)
    assert create(client, user["headers"]).status_code == 403

    client.patch(
        f"/api/users/{user['id']}/role", headers=admin, json={"role": "editor"}
    )
    assert create(client, user["headers"]).status_code == 201


def test_create_read_update_delete(client, admin):
    created = create(client, admin)
    assert created.status_code == 201
    product_id = created.json()["id"]
    assert isinstance(product_id, int)

    address = f"/api/products/{product_id}"
    assert client.get(address, headers=admin).json()["name"] == "Pen"

    updated = client.patch(address, headers=admin, json={"quantity": 9}).json()
    assert updated["quantity"] == 9
    assert updated["name"] == "Pen"

    assert client.delete(address, headers=admin).status_code == 200
    assert client.get(address, headers=admin).status_code == 404


@pytest.mark.parametrize("bad", [
    {"price": 0}, {"price": -5}, {"price": 1.999},
    {"quantity": -1}, {"name": "A"}, {"name": None},
])
def test_bad_product_values_are_refused(client, admin, bad):
    assert create(client, admin, **bad).status_code == 422


def test_update_refuses_null_name(client, admin):
    product_id = create(client, admin).json()["id"]
    response = client.patch(
        f"/api/products/{product_id}", headers=admin, json={"name": None}
    )

    assert response.status_code == 422


def test_missing_product_returns_404(client, admin):
    assert client.get("/api/products/999", headers=admin).status_code == 404
    assert client.patch(
        "/api/products/999", headers=admin, json={"price": 5}
    ).status_code == 404
    assert client.delete("/api/products/999", headers=admin).status_code == 404
