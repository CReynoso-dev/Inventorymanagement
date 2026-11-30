from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from SRC.API.API_TEST import app, get_db


@pytest.fixture
def client(database, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: database)
    with TestClient(app) as test_client:
        yield test_client


def test_database_dependency_uses_requested_sqlite_file(tmp_path):
    path = tmp_path / "api.db"
    database = get_db(name=str(path))
    try:
        assert database.engine.url.get_backend_name() == "sqlite"
        assert database.engine.url.database == str(path)
        assert path.is_file()
    finally:
        database.engine.dispose()


def test_product_crud_over_http(client, product_data):
    created = client.post("/item/", json=product_data)
    assert created.status_code == 201
    assert created.json() is True

    found = client.get("/item/Green")
    assert found.status_code == 200
    (product,) = found.json()
    product_id = str(UUID(product["product_id"]))
    assert product == product_data | {"product_id": product_id}

    edit_url = f"/item/{product_id}/edit"
    changes = {"name": "Blue Mug", "quantity": 0}
    update = dict.fromkeys(product_data) | changes
    edited = client.put(edit_url, json=update)
    assert edited.status_code == 200
    assert edited.json() == update
    assert client.get("/item/Green").json() == []
    assert client.get("/item/Blue").json() == [product | changes]

    deleted = client.delete(f"/item/{product_id}/delete")
    assert deleted.status_code == 200
    assert deleted.json() is True
    assert client.get("/item/Blue").json() == []


def test_customer_crud_over_http(client, customer_data):
    created = client.post("/customer/", json=customer_data)
    assert created.status_code == 200
    assert created.json() is True

    found = client.get("/customer/Ada")
    assert found.status_code == 200
    (customer,) = found.json()
    customer_id = str(UUID(customer["customer_id"]))
    assert customer == customer_data | {"customer_id": customer_id}

    edit_url = f"/customer/{customer_id}/edit"
    changes = {"name": "Augusta Lovelace", "email": "augusta@example.com"}
    update = dict.fromkeys(customer_data) | changes
    edited = client.put(edit_url, json=update)
    assert edited.status_code == 200
    assert edited.json() == update
    assert client.get("/customer/Ada").json() == []
    assert client.get("/customer/Augusta").json() == [customer | changes]

    deleted = client.delete(f"/customer/{customer_id}/delete")
    assert deleted.status_code == 200
    assert deleted.json() is True
    assert client.get("/customer/Augusta").json() == []


@pytest.mark.parametrize("route", ["item", "customer"])
def test_search_of_empty_database_returns_empty_list(client, route):
    response = client.get(f"/{route}/missing")

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    ("route", "data_fixture", "field"),
    [("item", "product_data", "upc"), ("customer", "customer_data", "number")],
)
def test_create_requires_fields(client, request, route, data_fixture, field):
    payload = request.getfixturevalue(data_fixture)
    del payload[field]

    response = client.post(f"/{route}/", json=payload)

    assert response.status_code == 422
    assert ["body", field] in [error["loc"] for error in response.json()["detail"]]
    assert client.get(f"/{route}/{payload['name']}").json() == []


@pytest.mark.parametrize(
    ("route", "data_fixture", "field", "invalid"),
    [
        ("item", "product_data", "quantity", "many"),
        ("customer", "customer_data", "number", 123),
    ],
)
def test_create_rejects_malformed_fields(
    client, request, route, data_fixture, field, invalid
):
    payload = request.getfixturevalue(data_fixture) | {field: invalid}

    response = client.post(f"/{route}/", json=payload)

    assert response.status_code == 422
    assert ["body", field] in [error["loc"] for error in response.json()["detail"]]
    assert client.get(f"/{route}/{payload['name']}").json() == []


@pytest.mark.parametrize("email", ["bad-email", ""])
def test_create_customer_maps_invalid_email_to_bad_request(client, customer_data, email):
    response = client.post("/customer/", json=customer_data | {"email": email})

    assert response.status_code == 400
    assert client.get("/customer/Ada").json() == []


def test_create_item_maps_sqlite_integer_overflow_to_bad_request(client, product_data):
    response = client.post("/item/", json=product_data | {"quantity": 2**63})

    assert response.status_code == 400
    assert client.get("/item/Green").json() == []
    assert client.post("/item/", json=product_data).status_code == 201


@pytest.mark.parametrize(
    ("route", "data_fixture", "record_fixture", "id_field", "field", "invalid"),
    [
        ("item", "product_data", "stored_product", "product_id", "price", "free"),
        (
            "customer",
            "customer_data",
            "stored_customer",
            "customer_id",
            "timewith",
            "recently",
        ),
    ],
)
def test_invalid_update_body_preserves_record(
    client, request, route, data_fixture, record_fixture, id_field, field, invalid
):
    original = request.getfixturevalue(data_fixture)
    record_id = str(request.getfixturevalue(record_fixture))
    update = dict.fromkeys(original) | {"name": "Changed", field: invalid}

    response = client.put(f"/{route}/{record_id}/edit", json=update)

    assert response.status_code == 422
    assert ["body", field] in [error["loc"] for error in response.json()["detail"]]
    assert client.get(f"/{route}/{original['name']}").json() == [
        original | {id_field: record_id}
    ]


@pytest.mark.xfail(
    strict=True,
    raises=KeyError,
    reason="Customer edit looks up the original email after indexing by the normalized value",
)
def test_edit_customer_normalizes_email_domain(client, stored_customer, customer_data):
    update = dict.fromkeys(customer_data) | {"email": "updated@EXAMPLE.COM"}

    response = client.put(f"/customer/{stored_customer}/edit", json=update)

    assert response.status_code == 200
    (customer,) = client.get("/customer/Ada").json()
    assert customer["email"] == "updated@example.com"


@pytest.mark.parametrize(
    ("route", "data_fixture"), [("item", "product_data"), ("customer", "customer_data")]
)
@pytest.mark.xfail(
    strict=True,
    raises=ValueError,
    reason="Update endpoints let malformed UUID exceptions escape to the server",
)
def test_edit_with_malformed_uuid_returns_client_error(client, request, route, data_fixture):
    update = dict.fromkeys(request.getfixturevalue(data_fixture))

    response = client.put(f"/{route}/not-a-uuid/edit", json=update)

    assert 400 <= response.status_code < 500


@pytest.mark.parametrize("route", ["item", "customer"])
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Delete endpoints report HTTP 200 for malformed UUIDs",
)
def test_delete_with_malformed_uuid_returns_client_error(client, route):
    response = client.delete(f"/{route}/not-a-uuid/delete")

    assert 400 <= response.status_code < 500
