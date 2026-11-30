from unittest.mock import create_autospec, sentinel
from uuid import UUID

import pytest
from email_validator import EmailNotValidError

from SRC.Repo.Repository import Repository
from SRC.Service.Service import Service


RECORD_ID = UUID("b20fa2db-d588-46b4-8a87-74740c62a6fe")


@pytest.fixture
def repo_stub():
    return create_autospec(Repository, instance=True, spec_set=True)


@pytest.fixture
def service(repo_stub):
    return Service(repository=repo_stub)


def test_add_item_forwards_all_fields(service, repo_stub, product_data):
    service.Add_item(**product_data)

    repo_stub.Add_product.assert_called_once_with(
        product_data["upc"],
        product_data["name"],
        product_data["quantity"],
        product_data["price"],
        product_data["description"],
    )


def test_add_customer_forwards_all_fields(service, repo_stub, customer_data):
    service.Add_customer(**customer_data)

    repo_stub.Add_customer_info.assert_called_once_with(
        customer_data["name"],
        customer_data["number"],
        customer_data["email"],
        customer_data["timewith"],
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("upc", 123),
        ("name", None),
        ("quantity", "4"),
        ("price", True),
        ("description", []),
    ],
)
def test_add_item_rejects_wrong_field_types(service, repo_stub, product_data, field, value):
    with pytest.raises(TypeError):
        service.Add_item(**(product_data | {field: value}))

    assert repo_stub.mock_calls == []


@pytest.mark.parametrize(
    ("field", "value"),
    [("name", []), ("number", 123), ("email", None), ("timewith", "2")],
)
def test_add_customer_rejects_wrong_field_types(
    service, repo_stub, customer_data, field, value
):
    with pytest.raises(TypeError):
        service.Add_customer(**(customer_data | {field: value}))

    assert repo_stub.mock_calls == []


@pytest.mark.xfail(
    strict=True,
    raises=pytest.fail.Exception,
    reason="Product creation collapses equal values like 1 and True before type validation",
)
def test_add_item_rejects_boolean_price_even_when_equal_to_quantity(
    service, repo_stub, product_data
):
    with pytest.raises(TypeError):
        service.Add_item(**(product_data | {"quantity": 1, "price": True}))

    assert repo_stub.mock_calls == []


@pytest.mark.parametrize(
    ("method", "repo_method"),
    [("Lookup_product", "Search_product"), ("Lookup_customer", "Search_customer")],
)
def test_lookup_returns_repository_result(service, repo_stub, method, repo_method):
    search = getattr(repo_stub, repo_method)
    search.return_value = [sentinel.record]

    assert getattr(service, method)("prefix") is search.return_value
    search.assert_called_once_with("prefix")


@pytest.mark.parametrize("method", ["Lookup_product", "Lookup_customer"])
def test_lookup_rejects_non_string_names(service, repo_stub, method):
    with pytest.raises(TypeError):
        getattr(service, method)(123)

    assert repo_stub.mock_calls == []


def test_edit_item_converts_id_and_forwards_non_null_fields(service, repo_stub):
    service.Edit_item_info(str(RECORD_ID), name=None, quantity=0, description="")

    repo_stub.Edit_product_info.assert_called_once_with(
        RECORD_ID, {"quantity": 0, "description": ""}
    )


def test_edit_customer_converts_id_and_forwards_non_null_fields(service, repo_stub):
    service.Edit_customer_info(
        str(RECORD_ID), number=None, email="updated@example.com", timewith=0
    )

    repo_stub.Edit_customer_info.assert_called_once_with(
        RECORD_ID, {"email": "updated@example.com", "timewith": 0}
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [("upc", 123), ("name", 456), ("quantity", "4"), ("price", True), ("description", {})],
)
def test_edit_item_rejects_wrong_field_types(service, repo_stub, field, value):
    with pytest.raises(TypeError):
        service.Edit_item_info(str(RECORD_ID), **{field: value})

    assert repo_stub.mock_calls == []


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("name", 123, TypeError),
        ("number", 456, TypeError),
        ("timewith", "2", TypeError),
        ("email", 123, TypeError),
        ("email", "invalid-email", EmailNotValidError),
    ],
    ids=["name", "number", "timewith", "email-type", "email-format"],
)
def test_edit_customer_rejects_invalid_fields(service, repo_stub, field, value, error):
    with pytest.raises(error):
        service.Edit_customer_info(str(RECORD_ID), **{field: value})

    assert repo_stub.mock_calls == []


def test_delete_item_passes_uuid_to_repository(service, repo_stub):
    service.Delete_item(str(RECORD_ID))

    repo_stub.Delete_product_info.assert_called_once_with(product_id=RECORD_ID)


def test_delete_customer_passes_uuid_to_repository(service, repo_stub):
    service.Delete_customer(str(RECORD_ID))

    repo_stub.Delete_customer_info.assert_called_once_with(customer_id=RECORD_ID)


@pytest.mark.parametrize(
    "method", ["Edit_item_info", "Edit_customer_info", "Delete_item", "Delete_customer"]
)
@pytest.mark.parametrize(
    ("record_id", "error"),
    [
        pytest.param(RECORD_ID, TypeError, id="uuid-object"),
        pytest.param("invalid-uuid", ValueError, id="malformed-string"),
    ],
)
def test_mutations_reject_invalid_ids(service, repo_stub, method, record_id, error):
    with pytest.raises(error):
        getattr(service, method)(record_id)

    assert repo_stub.mock_calls == []
