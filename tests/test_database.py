import uuid
from uuid import UUID

import pytest
from sqlalchemy import delete, inspect, select
from sqlalchemy.exc import IntegrityError

from SRC.Database.database import Customer, Database, Product, Sales, new_uuid


def test_tables_are_created_explicitly_and_idempotently(tmp_path):
    path = tmp_path / "schema.db"
    database = Database(sql="sqlite", db_name=str(path))
    try:
        assert not path.exists()

        database.create_tables()
        database.create_tables()

        assert path.is_file()
        assert {"Customer_info", "Product", "Sales"} <= set(
            inspect(database.engine).get_table_names()
        )
    finally:
        database.engine.dispose()


def test_assigns_distinct_uuid4_primary_keys(database, product_data):
    first = Product(**product_data)
    second = Product(**product_data)
    with database.session.begin() as session:
        session.add_all([first, second])
        session.flush()

        assert first.product_id.version == second.product_id.version == 4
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

    with database.get_connection() as session:
        customer = session.get(Customer, customer_id)
        sale = session.get(Sales, transaction_id)

        assert transaction_id.version == 4
        assert sale.customer_id == customer_id
        assert sale.customer is customer
        assert customer.sales == [sale]


def test_sqlite_enforces_sale_customer_foreign_key(database):
    missing_customer_id = UUID("b20fa2db-d588-46b4-8a87-74740c62a6fe")
    with pytest.raises(IntegrityError, match="FOREIGN KEY"):
        with database.session.begin() as session:
            session.add(Sales(customer_id=missing_customer_id))

    with database.get_connection() as session:
        assert session.scalars(select(Sales)).all() == []


def test_sqlite_cascades_customer_deletion_to_sales(database, stored_customer):
    with database.session.begin() as session:
        session.add(Sales(customer_id=stored_customer))
        session.flush()
        sale_id = session.scalars(select(Sales.transaction_id)).one()

    with database.session.begin() as session:
        # A bulk SQL delete exercises the SQLite cascade.
        session.execute(delete(Customer).where(Customer.customer_id == stored_customer))

    with database.get_connection() as session:
        assert session.get(Customer, stored_customer) is None
        assert session.get(Sales, sale_id) is None
