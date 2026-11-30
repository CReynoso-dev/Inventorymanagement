import pytest
from pydantic import ValidationError

from SRC.Schema.request_models.request_models import (
    CustomerCreate,
    CustomerUpdate,
    ProductCreate,
    ProductUpdate,
)


@pytest.mark.parametrize(
    ("schema", "required_fields"),
    [
        (ProductCreate, {"upc", "name", "quantity", "price", "description"}),
        (CustomerCreate, {"name", "number", "email", "timewith"}),
    ],
)
def test_create_schema_requires_all_fields(schema, required_fields):
    with pytest.raises(ValidationError) as caught:
        schema.model_validate({})

    assert {error["loc"][0] for error in caught.value.errors()} == required_fields
    assert all(error["type"] == "missing" for error in caught.value.errors())


@pytest.mark.parametrize("schema", [ProductCreate, ProductUpdate])
@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("upc", "01234567890", id="short-upc"),
        pytest.param("upc", "0123456789012", id="long-upc"),
        pytest.param("upc", "01234567890A", id="nonnumeric-upc"),
        pytest.param("upc", "٠١٢٣٤٥٦٧٨٩٠١", id="non-ascii-upc"),
        pytest.param("name", "", id="empty-name"),
        pytest.param("name", "a" * 81, id="long-name"),
        pytest.param("quantity", -1, id="negative-quantity"),
        pytest.param("quantity", 10_001, id="large-quantity"),
        pytest.param("quantity", 1.5, id="fractional-quantity"),
        pytest.param("price", -1, id="negative-price"),
        pytest.param("price", 10_001, id="large-price"),
        pytest.param("description", "a" * 100, id="long-description"),
    ],
)
def test_product_schema_rejects_invalid_fields(schema, product_data, field, value):
    with pytest.raises(ValidationError) as caught:
        schema.model_validate(product_data | {field: value})

    assert [error["loc"] for error in caught.value.errors()] == [(field,)]


@pytest.mark.parametrize("schema", [ProductCreate, ProductUpdate])
@pytest.mark.parametrize("amount", [0, 10_000])
def test_product_schema_accepts_boundaries_and_preserves_upc_zeros(
    schema, product_data, amount
):
    payload = product_data | {
        "name": "a" * 80,
        "quantity": amount,
        "price": amount,
        "description": "a" * 99,
    }

    assert schema.model_validate(payload).model_dump() == payload


@pytest.mark.parametrize("schema", [CustomerCreate, CustomerUpdate])
@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("name", "", id="empty-name"),
        pytest.param("name", "a" * 51, id="long-name"),
        pytest.param("number", "555", id="short-phone"),
        pytest.param("number", "+44 20 7946 0958", id="non-us-phone"),
        pytest.param("email", "invalid", id="bad-email"),
        pytest.param("timewith", -1, id="negative-timewith"),
        pytest.param("timewith", 101, id="large-timewith"),
    ],
)
def test_customer_schema_rejects_invalid_fields(schema, customer_data, field, value):
    with pytest.raises(ValidationError) as caught:
        schema.model_validate(customer_data | {field: value})

    assert [error["loc"] for error in caught.value.errors()] == [(field,)]


@pytest.mark.parametrize("schema", [CustomerCreate, CustomerUpdate])
@pytest.mark.parametrize("years", [0, 100])
def test_customer_schema_accepts_boundaries_and_normalizes_contact_data(
    schema, customer_data, years
):
    payload = customer_data | {"name": "a" * 50, "timewith": years}
    submitted = payload | {"number": "+1 202-555-0123", "email": "ada@EXAMPLE.COM"}

    assert schema.model_validate(submitted).model_dump() == payload
