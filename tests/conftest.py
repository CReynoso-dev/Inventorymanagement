import pytest

from SRC.Database.database import Customer, Database, Product
from SRC.Repo.Repository import Repository


@pytest.fixture
def database(tmp_path, monkeypatch):
    db = Database(sql="sqlite", db_name=str(tmp_path / "inventory.db"))
    sessions = []
    get_connection = db.Get_connection

    def open_session():
        session = get_connection()
        sessions.append(session)
        return session

    # Some repository error paths leave their sessions open.
    monkeypatch.setattr(db, "Get_connection", open_session)
    try:
        yield db
    finally:
        for session in sessions:
            session.close()
        db.engine.dispose()


@pytest.fixture
def repository(database):
    return Repository(database)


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
        "number": "0123456789",
        "email": "ada@example.com",
        "timewith": 2,
    }


@pytest.fixture
def stored_product(database, product_data):
    with database.session() as session:
        product = Product(**product_data)
        session.add(product)
        session.commit()
        return product.product_id


@pytest.fixture
def stored_customer(database, customer_data):
    with database.session() as session:
        customer = Customer(**customer_data)
        session.add(customer)
        session.commit()
        return customer.customer_id
