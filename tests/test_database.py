import uuid
from uuid import UUID

import pytest
from email_validator import EmailNotValidError
from sqlalchemy import inspect, select

from SRC.Database.database import Customer, Product, Sales, new_uuid


def test_initializes_database_and_can_create_tables_again(database, tmp_path):
    database.Create_Tables()

    assert (tmp_path / "inventory.db").is_file()
    assert {"Customer_info", "Product", "Sales"} <= set(
        inspect(database.engine).get_table_names()
    )


def test_assigns_distinct_uuid_primary_keys(database, product_data):
    first = Product(**product_data)
    second = Product(**product_data)
    with database.session.begin() as session:
        session.add_all([first, second])
        session.flush()

        assert isinstance(first.product_id, UUID)
        assert isinstance(second.product_id, UUID)
        assert first.product_id != second.product_id


def test_uuid_generator_retries_a_leading_zero(monkeypatch):
    leading_zero = UUID("020fa2db-d588-46b4-8a87-74740c62a6fe")
    usable = UUID("b20fa2db-d588-46b4-8a87-74740c62a6fe")
    generated = iter([leading_zero, usable])
    monkeypatch.setattr(uuid, "uuid4", lambda: next(generated))

    assert new_uuid() == usable


def test_persists_customer_sales_relationship(database, customer_data):
    with database.session.begin() as session:
        customer = Customer(**customer_data)
        sale = Sales(customer=customer)
        session.add(sale)
        session.flush()
        customer_id = customer.customer_id
        transaction_id = sale.transaction_id

    with database.session() as session:
        customer = session.get(Customer, customer_id)
        sale = session.get(Sales, transaction_id)

        assert isinstance(transaction_id, UUID)
        assert sale.customer_id == customer_id
        assert sale.customer is customer
        assert customer.sales == [sale]


def test_closing_session_rolls_back_uncommitted_changes(database, product_data):
    with database.Get_connection() as session:
        session.add(Product(**product_data))
        session.flush()
        assert session.scalars(select(Product)).one().name == product_data["name"]

    with database.Get_connection() as session:
        assert session.scalars(select(Product)).all() == []


def test_customer_normalizes_email_domain(customer_data):
    customer = Customer(**(customer_data | {"email": "ada@EXAMPLE.COM"}))

    assert customer.email == "ada@example.com"


@pytest.mark.parametrize(
    ("email", "error"),
    [
        pytest.param("", ValueError, id="blank"),
        pytest.param(None, ValueError, id="null"),
        pytest.param("missing-at.example.com", EmailNotValidError, id="malformed"),
    ],
)
def test_customer_rejects_invalid_email(customer_data, email, error):
    with pytest.raises(error):
        Customer(**(customer_data | {"email": email}))
