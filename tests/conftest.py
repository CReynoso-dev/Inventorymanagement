import pytest

from SRC.Database.database import Customer, Database
from SRC.Repo.Repository import Repository
from SRC.Service.Service import Service
from SRC.Transaction_manager.Transaction_manager import Transaction_manager


@pytest.fixture
def database(tmp_path):
    db = Database(sql="sqlite", db_name=str(tmp_path / "inventory.db"))
    try:
        db.create_tables()
        yield db
    finally:
        db.engine.dispose()


@pytest.fixture
def repository(database):
    return Repository(database)


@pytest.fixture
def transaction_manager(database):
    return Transaction_manager(db=database)


@pytest.fixture
def service(repository, transaction_manager):
    return Service(repository=repository, trans_manager=transaction_manager)


@pytest.fixture
def product_data():
    return {
        "upc": "012345678901",
        "name": "Green Mug",
        "quantity": 4,
        "price": 15,
        "description": "Ceramic mug",
    }


@pytest.fixture
def customer_data():
    return {
        "name": "Ada Lovelace",
        "number": "(202) 555-0123",
        "email": "ada@example.com",
        "timewith": 2,
    }


@pytest.fixture
def stored_customer(database, customer_data):
    with database.session.begin() as session:
        customer = Customer(**customer_data)
        session.add(customer)
        session.flush()
        return customer.customer_id
