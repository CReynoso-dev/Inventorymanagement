from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from SRC.Custom_Exceptions.Custom_Error import (
    Deleteunknowncustomererror,
    DeleteunknownproductError,
    Editunknowncustomererror,
    Editunknownproducterror,
)
from SRC.Database.database import Customer, Product


MISSING_ID = UUID("b20fa2db-d588-46b4-8a87-74740c62a6fe")

INSERTS = [
    pytest.param(Product, "Add_product", "product_data", "product_id", id="product"),
    pytest.param(
        Customer, "Add_customer_info", "customer_data", "customer_id", id="customer"
    ),
]


@pytest.mark.parametrize(("model", "method", "data_fixture", "id_field"), INSERTS)
def test_insert_flushes_a_complete_record_without_committing(
    repository, database, request, model, method, data_fixture, id_field
):
    payload = request.getfixturevalue(data_fixture)
    with database.get_connection() as writer:
        created = getattr(repository, method)(**payload, session=writer)
        record_id = getattr(created, id_field)

        assert isinstance(created, model)
        assert record_id.version == 4
        assert {field: getattr(created, field) for field in payload} == payload
        assert writer.get(model, record_id) is created

        with database.get_connection() as reader:
            assert reader.get(model, record_id) is None

        writer.commit()

    with database.get_connection() as reader:
        persisted = reader.get(model, record_id)
        assert {field: getattr(persisted, field) for field in payload} == payload


@pytest.mark.parametrize(("model", "method", "data_fixture", "id_field"), INSERTS)
def test_insert_propagates_constraint_failure(
    repository, database, request, model, method, data_fixture, id_field
):
    payload = request.getfixturevalue(data_fixture) | {"name": None}

    with pytest.raises(IntegrityError, match="NOT NULL"):
        with database.session.begin() as session:
            getattr(repository, method)(**payload, session=session)

    with database.get_connection() as session:
        assert session.scalars(select(getattr(model, id_field))).all() == []


@pytest.mark.parametrize(
    ("model", "method", "data_fixture", "prefix", "matching", "nonmatching"),
    [
        pytest.param(
            Product, "Search_product", "product_data", "Green",
            ("Green Mug", "Green Plate"), "Dark Green Bowl", id="product",
        ),
        pytest.param(
            Customer, "Search_customer", "customer_data", "Ada",
            ("Ada Lovelace", "Ada Byron"), "Countess Ada", id="customer",
        ),
    ],
)
def test_search_uses_name_prefix(
    repository, database, request, model, method, data_fixture, prefix, matching,
    nonmatching,
):
    payload = request.getfixturevalue(data_fixture)
    with database.session.begin() as session:
        for name in (*matching, nonmatching):
            session.add(model(**(payload | {"name": name})))

    search = getattr(repository, method)
    with database.get_connection() as session:
        assert {row.name for row in search(prefix, session)} == set(matching)
        assert search("Missing", session) == []


@pytest.mark.parametrize(
    ("model", "method", "data_fixture", "id_field", "changes"),
    [
        pytest.param(
            Product, "Edit_product_info", "product_data", "product_id",
            {"name": "Blue Mug", "quantity": 0}, id="product",
        ),
        pytest.param(
            Customer, "Edit_customer_info", "customer_data", "customer_id",
            {"email": "augusta@example.com", "timewith": 0}, id="customer",
        ),
    ],
)
def test_edit_returns_updated_record_and_respects_caller_rollback(
    repository, database, request, model, method, data_fixture, id_field, changes
):
    payload = request.getfixturevalue(data_fixture)
    with database.session.begin() as session:
        original = model(**payload)
        other = model(**payload)
        session.add_all([original, other])
        session.flush()
        target_id = getattr(original, id_field)
        other_id = getattr(other, id_field)

    expected = payload | changes
    with database.get_connection() as session:
        (edited,) = getattr(repository, method)(target_id, changes, session)
        assert getattr(edited, id_field) == target_id
        assert {field: getattr(edited, field) for field in payload} == expected
        session.rollback()

    with database.get_connection() as session:
        for record_id in (target_id, other_id):
            record = session.get(model, record_id)
            assert {field: getattr(record, field) for field in payload} == payload


@pytest.mark.parametrize(
    ("model", "method", "data_fixture", "id_field"),
    [
        pytest.param(
            Product, "Delete_product_info", "product_data", "product_id", id="product"
        ),
        pytest.param(
            Customer,
            "Delete_customer_info",
            "customer_data",
            "customer_id",
            id="customer",
        ),
    ],
)
def test_delete_returns_target_record_and_leaves_same_name_record(
    repository, database, request, model, method, data_fixture, id_field
):
    payload = request.getfixturevalue(data_fixture)
    with database.session.begin() as session:
        target = model(**payload)
        other = model(**payload)
        session.add_all([target, other])
        session.flush()
        target_id = getattr(target, id_field)
        other_id = getattr(other, id_field)

    with database.session.begin() as session:
        (deleted,) = getattr(repository, method)(target_id, session)
        assert getattr(deleted, id_field) == target_id
        assert {field: getattr(deleted, field) for field in payload} == payload

    with database.get_connection() as session:
        assert session.get(model, target_id) is None
        assert session.get(model, other_id).name == payload["name"]


@pytest.mark.parametrize(
    ("method", "error", "arguments"),
    [
        ("Edit_product_info", Editunknownproducterror, [{"name": "Changed"}]),
        ("Edit_customer_info", Editunknowncustomererror, [{"name": "Changed"}]),
        ("Delete_product_info", DeleteunknownproductError, []),
        ("Delete_customer_info", Deleteunknowncustomererror, []),
    ],
)
def test_write_with_unknown_uuid_raises_domain_error(
    repository, database, method, error, arguments
):
    with database.get_connection() as session:
        with pytest.raises(error) as caught:
            getattr(repository, method)(MISSING_ID, *arguments, session)

        assert caught.value.searched_input == MISSING_ID
