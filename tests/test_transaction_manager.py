from unittest.mock import call, create_autospec
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from SRC.Database.database import Customer, Database, Product, Sales
from SRC.Transaction_manager.Transaction_manager import Transaction_manager


def test_commits_both_writes_and_releases_connection(
    transaction_manager, database, repository, product_data, customer_data
):
    with transaction_manager.start_transaction() as session:
        product = repository.Add_product(**product_data, session=session)
        customer = repository.Add_customer_info(**customer_data, session=session)
        product_id = product.product_id
        customer_id = customer.customer_id
        connection = session.connection()

    assert connection.closed
    with transaction_manager.start_transaction() as next_session:
        assert next_session is not session
    with database.get_connection() as reader:
        assert reader.get(Product, product_id).name == product_data["name"]
        assert reader.get(Customer, customer_id).email == customer_data["email"]


def test_rolls_back_all_writes_and_propagates_body_error(
    transaction_manager, database, repository, product_data, customer_data
):
    error = RuntimeError("second step failed")
    with pytest.raises(RuntimeError) as caught:
        with transaction_manager.start_transaction() as session:
            repository.Add_product(**product_data, session=session)
            repository.Add_customer_info(**customer_data, session=session)
            connection = session.connection()
            raise error

    assert caught.value is error
    assert connection.closed
    with database.get_connection() as reader:
        assert reader.scalars(select(Product)).all() == []
        assert reader.scalars(select(Customer)).all() == []


def test_failed_commit_rolls_back_an_earlier_flush(
    transaction_manager, database, repository, product_data
):
    missing_customer_id = UUID("b20fa2db-d588-46b4-8a87-74740c62a6fe")
    with pytest.raises(IntegrityError, match="FOREIGN KEY"):
        with transaction_manager.start_transaction() as session:
            product = repository.Add_product(**product_data, session=session)
            product_id = product.product_id
            connection = session.connection()
            session.add(Sales(customer_id=missing_customer_id))

    assert connection.closed
    with transaction_manager.start_transaction() as session:
        assert session.get(Product, product_id) is None
        assert session.scalars(select(Sales)).all() == []
        repository.Add_product(**product_data, session=session)

    with database.get_connection() as reader:
        assert reader.scalars(select(Product)).one().name == product_data["name"]


def test_closes_session_after_commit_error():
    session = create_autospec(Session, instance=True)
    database = create_autospec(Database, instance=True)
    database.get_connection.return_value = session
    error = RuntimeError("commit failed")
    session.commit.side_effect = error

    with pytest.raises(RuntimeError) as caught:
        with Transaction_manager(db=database).start_transaction() as connection:
            assert connection is session

    assert caught.value is error
    assert session.mock_calls == [call.commit(), call.rollback(), call.close()]
