from unittest.mock import create_autospec
from uuid import UUID

import pytest
from pydantic import ValidationError

from SRC.Custom_Exceptions.Custom_Error import (
    CustomernotfoundError,
    Deleteunknowncustomererror,
    DeleteunknownproductError,
    EmptyEditerror,
    ProductnotfoundError,
)
from SRC.Repo.Repository import Repository
from SRC.Schema.DTO_models.dto_models import CustomerDTO, ProductDTO
from SRC.Service.Service import Service
from SRC.Transaction_manager.Transaction_manager import Transaction_manager


@pytest.fixture
def service_without_database():
    repo = create_autospec(Repository, instance=True)
    transactions = create_autospec(Transaction_manager, instance=True)
    return Service(repository=repo, trans_manager=transactions), transactions


def test_product_service_returns_dtos_and_commits_crud(service, product_data):
    created = service.add_item(**product_data)

    assert isinstance(created, ProductDTO)
    assert created.product_id.version == 4
    assert created.model_dump(exclude={"product_id"}) == product_data
    assert service.lookup_product("Green") == [created]

    edited = service.edit_item_info(str(created.product_id), quantity=0, name=None)
    assert edited.model_dump() == created.model_dump() | {"quantity": 0}
    assert service.lookup_product("Green") == [edited]
    assert service.delete_item(created.product_id) == [edited]
    with pytest.raises(ProductnotfoundError):
        service.lookup_product("Green")


def test_customer_service_normalizes_contact_data_and_commits_crud(
    service, customer_data
):
    submitted = customer_data | {
        "number": "+1 202-555-0123",
        "email": "ada@EXAMPLE.COM",
    }
    created = service.add_customer(**submitted)

    assert isinstance(created, CustomerDTO)
    assert created.customer_id.version == 4
    assert created.model_dump(exclude={"customer_id"}) == customer_data
    assert service.lookup_customer("Ada") == [created]

    edited = service.edit_customer_info(
        created.customer_id, email="augusta@EXAMPLE.COM", timewith=0, name=None
    )
    assert edited.model_dump() == created.model_dump() | {
        "email": "augusta@example.com",
        "timewith": 0,
    }
    assert service.lookup_customer("Ada") == [edited]
    assert service.delete_customer(str(created.customer_id)) == [edited]
    with pytest.raises(CustomernotfoundError):
        service.lookup_customer("Ada")


@pytest.mark.parametrize(
    ("method", "payload_fixture", "invalid_fields"),
    [
        ("add_item", "product_data", {"upc": "01234"}),
        ("add_customer", "customer_data", {"email": "bad-email"}),
    ],
)
def test_invalid_create_fails_before_opening_transaction(
    service_without_database, request, method, payload_fixture, invalid_fields
):
    service, transactions = service_without_database
    payload = request.getfixturevalue(payload_fixture)

    with pytest.raises(ValidationError) as caught:
        getattr(service, method)(**(payload | invalid_fields))

    assert {error["loc"][0] for error in caught.value.errors()} == set(invalid_fields)
    transactions.start_transaction.assert_not_called()


@pytest.mark.parametrize("method", ["lookup_product", "lookup_customer"])
def test_lookup_rejects_non_string_before_opening_transaction(
    service_without_database, method
):
    service, transactions = service_without_database
    with pytest.raises(TypeError):
        getattr(service, method)(123)

    transactions.start_transaction.assert_not_called()


@pytest.mark.parametrize(
    ("method", "field"),
    [
        ("edit_item_info", "product_id"),
        ("edit_customer_info", "customer_id"),
        ("delete_item", "product_id"),
        ("delete_customer", "customer_id"),
    ],
)
@pytest.mark.parametrize(
    "record_id",
    [
        pytest.param("bad-id", id="malformed"),
        pytest.param(UUID("b20fa2db-d588-16b4-8a87-74740c62a6fe"), id="uuid1"),
    ],
)
def test_edit_and_delete_reject_invalid_uuid_before_opening_transaction(
    service_without_database, method, field, record_id
):
    service, transactions = service_without_database
    with pytest.raises(ValidationError) as caught:
        getattr(service, method)(record_id)

    assert caught.value.errors()[0]["loc"] == (field,)
    transactions.start_transaction.assert_not_called()


@pytest.mark.parametrize("method", ["edit_item_info", "edit_customer_info"])
def test_empty_edit_fails_before_opening_transaction(service_without_database, method):
    service, transactions = service_without_database
    record_id = UUID("b20fa2db-d588-46b4-8a87-74740c62a6fe")

    with pytest.raises(EmptyEditerror):
        getattr(service, method)(record_id, name=None)

    transactions.start_transaction.assert_not_called()


def test_service_rolls_back_when_repository_raises_after_flush(
    service, repository, product_data, monkeypatch
):
    add_product = repository.Add_product
    error = RuntimeError("write failed after flush")

    def fail_after_flush(*args, **kwargs):
        add_product(*args, **kwargs)
        raise error

    with monkeypatch.context() as patch:
        patch.setattr(repository, "Add_product", fail_after_flush)
        with pytest.raises(RuntimeError) as caught:
            service.add_item(**product_data)

    assert caught.value is error
    with pytest.raises(ProductnotfoundError):
        service.lookup_product("Green")
    assert service.add_item(**product_data).quantity == product_data["quantity"]


@pytest.mark.parametrize(
    ("service_method", "repository_method", "error"),
    [
        ("delete_item", "Delete_product_info", DeleteunknownproductError),
        ("delete_customer", "Delete_customer_info", Deleteunknowncustomererror),
    ],
)
def test_service_rejects_empty_delete_result(
    transaction_manager, service_method, repository_method, error
):
    repository = create_autospec(Repository, instance=True)
    getattr(repository, repository_method).return_value = []
    service = Service(repository=repository, trans_manager=transaction_manager)
    record_id = UUID("b20fa2db-d588-46b4-8a87-74740c62a6fe")

    with pytest.raises(error) as caught:
        getattr(service, service_method)(record_id)

    assert caught.value.searched_input == record_id
