from uuid import UUID

import pytest
from email_validator import EmailNotValidError
from sqlalchemy import select
from sqlalchemy.exc import NoResultFound

from SRC.Database.database import Customer, Product


MISSING_ID = UUID("b20fa2db-d588-46b4-8a87-74740c62a6fe")


def test_add_product_persists_all_fields(repository, database, product_data):
    repository.Add_product(**product_data)

    with database.session() as session:
        product = session.scalars(select(Product)).one()
        assert isinstance(product.product_id, UUID)
        assert {field: getattr(product, field) for field in product_data} == product_data


def test_add_customer_persists_all_fields(repository, database, customer_data):
    repository.Add_customer_info(**customer_data)

    with database.session() as session:
        customer = session.scalars(select(Customer)).one()
        assert isinstance(customer.customer_id, UUID)
        assert {field: getattr(customer, field) for field in customer_data} == customer_data


def test_invalid_customer_create_leaves_database_empty(repository, customer_data):
    with pytest.raises(EmailNotValidError):
        repository.Add_customer_info(**(customer_data | {"email": "invalid-email"}))

    assert repository.Search_customer(customer_data["name"]) == []


def test_product_search_returns_only_prefix_matches(repository, product_data):
    for name in ("Green Mug", "Green Plate", "Dark Green Bowl"):
        repository.Add_product(**(product_data | {"name": name}))

    assert {product.name for product in repository.Search_product("Green")} == {
        "Green Mug",
        "Green Plate",
    }
    assert repository.Search_product("Missing") == []


def test_customer_search_returns_only_prefix_matches(repository, customer_data):
    for name in ("Ada Lovelace", "Ada Byron", "Countess Ada"):
        repository.Add_customer_info(**(customer_data | {"name": name}))

    assert {customer.name for customer in repository.Search_customer("Ada")} == {
        "Ada Lovelace",
        "Ada Byron",
    }
    assert repository.Search_customer("Missing") == []


def test_get_product_by_uuid(repository, database, stored_product, product_data):
    with database.session() as session:
        product = repository.Get_product(stored_product, session)

        assert product.product_id == stored_product
        assert product.name == product_data["name"]
        with pytest.raises(NoResultFound):
            repository.Get_product(MISSING_ID, session)


def test_get_customer_by_uuid(repository, database, stored_customer, customer_data):
    with database.session() as session:
        customer = repository.Get_Customer(stored_customer, session)

        assert customer.customer_id == stored_customer
        assert customer.email == customer_data["email"]
        with pytest.raises(NoResultFound):
            repository.Get_Customer(MISSING_ID, session)


def test_product_edit_persists_only_changed_fields(
    repository, database, stored_product, product_data
):
    updates = {"name": "Blue Mug", "quantity": 0}

    repository.Edit_product_info(stored_product, updates)

    with database.session() as session:
        product = session.get(Product, stored_product)
        assert {field: getattr(product, field) for field in product_data} == (
            product_data | updates
        )


def test_customer_edit_persists_only_changed_fields(
    repository, database, stored_customer, customer_data
):
    updates = {"number": "0987654321", "timewith": 0}

    repository.Edit_customer_info(stored_customer, updates)

    with database.session() as session:
        customer = session.get(Customer, stored_customer)
        assert {field: getattr(customer, field) for field in customer_data} == (
            customer_data | updates
        )


def test_invalid_customer_edit_preserves_persisted_fields(
    repository, database, stored_customer, customer_data
):
    with pytest.raises(EmailNotValidError):
        repository.Edit_customer_info(
            stored_customer, {"name": "Changed", "email": "invalid-email"}
        )

    with database.session() as session:
        customer = session.get(Customer, stored_customer)
        assert customer.name == customer_data["name"]
        assert customer.email == customer_data["email"]


@pytest.mark.parametrize("method", ["Edit_product_info", "Edit_customer_info"])
def test_edit_unknown_uuid_raises(repository, method):
    with pytest.raises(NoResultFound):
        getattr(repository, method)(MISSING_ID, {"name": "Changed"})


def test_delete_product_targets_only_the_requested_uuid(
    repository, stored_product, product_data
):
    repository.Add_product(**product_data)
    before = {
        product.product_id for product in repository.Search_product(product_data["name"])
    }
    assert len(before) == 2

    repository.Delete_product_info(stored_product)
    repository.Delete_product_info(stored_product)

    remaining = repository.Search_product(product_data["name"])
    assert {product.product_id for product in remaining} == before - {stored_product}


def test_delete_customer_targets_only_the_requested_uuid(
    repository, stored_customer, customer_data
):
    repository.Add_customer_info(**customer_data)
    before = {
        customer.customer_id for customer in repository.Search_customer(customer_data["name"])
    }
    assert len(before) == 2

    repository.Delete_customer_info(stored_customer)
    repository.Delete_customer_info(stored_customer)

    remaining = repository.Search_customer(customer_data["name"])
    assert {customer.customer_id for customer in remaining} == before - {stored_customer}
