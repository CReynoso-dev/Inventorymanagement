from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, inspect

from SRC.API import API_TEST as api
from SRC.Database.database import Database


@pytest.fixture
def api_database_path(tmp_path, monkeypatch):
    def database_for_test(*, sql, db_name):
        return Database(sql=sql, db_name=str(tmp_path / db_name))

    monkeypatch.setattr(api, "Database", database_for_test)
    return tmp_path / "store.db"


@pytest.fixture
def client(api_database_path):
    with TestClient(api.app) as test_client:
        yield test_client


def test_lifespan_creates_database_and_disposes_engine(api_database_path):
    assert not api_database_path.exists()
    disposed = []

    with TestClient(api.app) as client:
        engine = client.app.state.db.engine
        event.listen(engine, "engine_disposed", disposed.append)

        assert api_database_path.is_file()
        tables = set(inspect(engine).get_table_names())
        assert {"Customer_info", "Product", "Sales"} <= tables

    assert disposed == [engine]


def test_product_crud_over_http(client, product_data):
    response = client.post("/item/create", json=product_data)
    assert response.status_code == 200
    created = response.json()
    product_id = created["product_id"]
    assert UUID(product_id).version == 4
    assert created == product_data | {"product_id": product_id}

    response = client.get("/item/Green")
    assert response.status_code == 200
    assert response.json() == [created]

    response = client.put(
        f"/item/{product_id}/edit", json={"quantity": 0, "description": None}
    )
    assert response.status_code == 200
    updated = created | {"quantity": 0}
    assert response.json() == updated
    assert client.get("/item/Green").json() == [updated]

    response = client.delete(f"/item/{product_id}/delete")
    assert response.status_code == 200
    assert response.json() == [updated]
    assert client.get("/item/Green").status_code == 404


def test_customer_crud_over_http(client, customer_data):
    submitted = customer_data | {
        "number": "+1 202-555-0123",
        "email": "ada@EXAMPLE.COM",
    }
    response = client.post("/customer/create", json=submitted)
    assert response.status_code == 200
    created = response.json()
    customer_id = created["customer_id"]
    assert UUID(customer_id).version == 4
    assert created == customer_data | {"customer_id": customer_id}

    response = client.get("/customer/Ada")
    assert response.status_code == 200
    assert response.json() == [created]

    response = client.put(
        f"/customer/{customer_id}/edit",
        json={"email": "augusta@EXAMPLE.COM", "number": None},
    )
    assert response.status_code == 200
    updated = created | {"email": "augusta@example.com"}
    assert response.json() == updated
    assert client.get("/customer/Ada").json() == [updated]

    response = client.delete(f"/customer/{customer_id}/delete")
    assert response.status_code == 200
    assert response.json() == [updated]
    assert client.get("/customer/Ada").status_code == 404


@pytest.mark.parametrize("route", ["item", "customer"])
def test_missing_search_returns_404_with_searched_name(client, route):
    response = client.get(f"/{route}/Missing")

    assert response.status_code == 404
    assert "Missing" in response.json()["detail"]


@pytest.mark.parametrize("route", ["item", "customer"])
def test_unknown_uuid_returns_404_for_edit_and_delete(client, route):
    record_id = "b20fa2db-d588-46b4-8a87-74740c62a6fe"

    edit = client.put(f"/{route}/{record_id}/edit", json={"name": "Changed"})
    delete = client.delete(f"/{route}/{record_id}/delete")

    for response in (edit, delete):
        assert response.status_code == 404
        assert record_id in response.json()["detail"]


@pytest.mark.parametrize(
    ("route", "id_field"), [("item", "product_id"), ("customer", "customer_id")]
)
@pytest.mark.parametrize(
    "record_id",
    [
        pytest.param("bad-id", id="malformed"),
        pytest.param("b20fa2db-d588-16b4-8a87-74740c62a6fe", id="uuid1"),
    ],
)
def test_invalid_uuid_returns_422_for_edit_and_delete(
    client, route, id_field, record_id
):
    edit = client.put(f"/{route}/{record_id}/edit", json={"name": "Changed"})
    delete = client.delete(f"/{route}/{record_id}/delete")

    for response in (edit, delete):
        assert response.status_code == 422
        assert response.json()["detail"][0]["loc"] == ["path", id_field]


@pytest.mark.parametrize("route", ["item", "customer"])
@pytest.mark.parametrize("payload", [{}, {"name": None}], ids=["empty", "null-only"])
def test_empty_update_returns_422(client, route, payload):
    record_id = "b20fa2db-d588-46b4-8a87-74740c62a6fe"

    response = client.put(f"/{route}/{record_id}/edit", json=payload)

    assert response.status_code == 422
    assert "No edits were made" in response.json()["detail"]


@pytest.mark.parametrize(
    ("route", "payload_fixture", "field", "value"),
    [
        ("item", "product_data", "upc", "123"),
        ("customer", "customer_data", "email", "invalid"),
        ("customer", "customer_data", "number", "123"),
    ],
)
def test_invalid_create_returns_422_without_writing(
    client, request, route, payload_fixture, field, value
):
    payload = request.getfixturevalue(payload_fixture) | {field: value}
    response = client.post(f"/{route}/create", json=payload)

    assert response.status_code == 422
    assert ["body", field] in [error["loc"] for error in response.json()["detail"]]
    assert client.get(f"/{route}/{payload['name']}").status_code == 404


@pytest.mark.parametrize(
    ("route", "payload_fixture", "id_field", "field", "value"),
    [
        ("item", "product_data", "product_id", "price", -1),
        ("customer", "customer_data", "customer_id", "timewith", 101),
    ],
)
def test_invalid_update_returns_422_and_preserves_record(
    client, request, route, payload_fixture, id_field, field, value
):
    payload = request.getfixturevalue(payload_fixture)
    response = client.post(f"/{route}/create", json=payload)
    assert response.status_code == 200
    created = response.json()
    update = {"name": "Changed", field: value}

    response = client.put(f"/{route}/{created[id_field]}/edit", json=update)

    assert response.status_code == 422
    assert ["body", field] in [error["loc"] for error in response.json()["detail"]]
    assert client.get(f"/{route}/{payload['name']}").json() == [created]
