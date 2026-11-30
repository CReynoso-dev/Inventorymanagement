from fastapi import FastAPI, Depends
from SRC.Database.database import Database
from SRC.Repo.Repository import Repository
from SRC.Service.Service import Service
from fastapi import Request
from typing import Annotated
from SRC.Schema.response_models.response_models import CustomerResponse, ProductResponse
from SRC.Schema.request_models.request_models import CustomerCreate, ProductCreate, CustomerUpdate, ProductUpdate
from SRC.Transaction_manager.Transaction_manager import Transaction_manager
from SRC.Custom_Exceptions.Exception_handler import Registerexceptionhandlers
from pydantic import UUID4
from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespandb(app: FastAPI):
    db = Database(sql="sqlite", db_name="store.db")
    db.create_tables()
    app.state.db = db
    try:
        yield
    finally:
        db.engine.dispose()


app = FastAPI(lifespan=lifespandb)
Registerexceptionhandlers(app)


def get_db(request: Request):
    return request.app.state.db


def get_trans_manager(db=Depends(get_db)):
    return Transaction_manager(db=db)


def get_repo(db=Depends(get_db)):
    return Repository(db)


def get_service(repo = Depends(get_repo), trans=Depends(get_trans_manager)):
    return Service(repository=repo, trans_manager=trans)


@app.post("/customer/create", status_code=200)
def Add_customer(customer: CustomerCreate, service: Annotated[Service, Depends(get_service)]):
    new_customer = service.add_customer(name=customer.name, number=customer.number, email=customer.email, timewith=customer.timewith)
    return new_customer


@app.post("/item/create",status_code=200)
def Add_item(item: ProductCreate, service: Annotated[Service, Depends(get_service)]):
    new_item = service.add_item(upc=item.upc, name=item.name, quantity=item.quantity, price=item.price, description=item.description)
    return new_item


@app.get("/customer/{customer_name}", response_model=list[CustomerResponse])
def search_customer(customer_name: str, service: Annotated[Service, Depends(get_service)]):
    customers = service.lookup_customer(customer_name)
    result = [CustomerResponse.model_validate(customer, from_attributes=True) for customer in customers]
    return result


@app.put("/customer/{customer_id}/edit")
def customer_update(customer_id: UUID4, customer: CustomerUpdate, service: Annotated[Service, Depends(get_service)]):
    updated_info = service.edit_customer_info(customer_id, name=customer.name, number=customer.number, email=customer.email, timewith=customer.timewith)
    return updated_info


@app.delete("/customer/{customer_id}/delete")
def customer_delete(customer_id: UUID4, service: Annotated[Service, Depends(get_service)]):
    deletedrow = service.delete_customer(customer_id)
    return deletedrow


@app.get("/item/{item_name}", response_model=list[ProductResponse])
def item_data(item_name: str, service: Annotated[Service, Depends(get_service)]):
    items = service.lookup_product(item_name)
    result = [ProductResponse.model_validate(product, from_attributes=True) for product in items]
    return result


@app.put("/item/{product_id}/edit")
def item_update(product_id: UUID4, item: ProductUpdate, service: Annotated[Service, Depends(get_service)]):
    updated_info = service.edit_item_info(product_id, upc=item.upc, name=item.name, quantity=item.quantity, price=item.price, description=item.description)
    return updated_info

@app.delete("/item/{product_id}/delete")
def item_delete(product_id: UUID4, service: Annotated[Service, Depends(get_service)]):
    deletedrow = service.delete_item(product_id)
    return deletedrow
