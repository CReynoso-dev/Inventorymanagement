import uuid
from typing import List
from sqlalchemy import create_engine, Integer, String, ForeignKey, event
from sqlalchemy.orm import sessionmaker, mapped_column, Mapped, relationship, DeclarativeBase
from pathlib import Path
from sqlalchemy.engine import Engine

def new_uuid() -> uuid.UUID:
    # Note: Work around UUIDs with leading zeros: https://github.com/tiangolo/sqlmodel/issues/25
    # by making sure uuid str does not start with a leading 0
    val = uuid.uuid4()
    while val.hex[0] == '0':
        val = uuid.uuid4()
    return val


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "Customer_info"
    customer_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(50))
    number: Mapped[str] = mapped_column(String(14))
    email: Mapped[str] = mapped_column(String(99))
    timewith: Mapped[int] = mapped_column(Integer)

    sales: Mapped[List["Sales"]] = relationship(back_populates="customer", cascade="all, delete-orphan")


class Product(Base):
    __tablename__ = "Product"
    product_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    upc: Mapped[str] = mapped_column(String(12))
    name: Mapped[str] = mapped_column(String(80))
    quantity: Mapped[int] = mapped_column(Integer)
    price: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(String(99))


class Sales(Base):
    __tablename__ = "Sales"
    transaction_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("Customer_info.customer_id", ondelete="CASCADE"),nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="sales")


class Database:
    def __init__(self, sql, db_name):
        self.sql = sql
        self.db_name = db_name
        base_dir = Path(__file__).resolve().parent
        db_path = base_dir / self.db_name
        self.db_url = f"{sql}:///{db_path}"

        @event.listens_for(Engine, "connect")
        def set_sqlite_pragma(dbapi_connection,connection_record):
            previoussetting = dbapi_connection.autocommit
            dbapi_connection.autocommit = True
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

            # restore previous autocommit setting
            dbapi_connection.autocommit = previoussetting

        self.engine = create_engine(self.db_url, connect_args={"check_same_thread": False})


        self.session = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)



    def create_tables(self):
        Base.metadata.create_all(self.engine)

    def get_connection(self):
        return self.session()
