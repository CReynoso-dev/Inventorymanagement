import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from SRC.Custom_Exceptions.Custom_Error import (
    Incorrectcustomeremailformaterror,
    Incorrectcustomernumberlengtherror,
    Incorrectcustomernumbernxxformaterror,
    Invalididerror,
    OutofstockError,
)
from SRC.Custom_Exceptions.Exception_handler import Registerexceptionhandlers


@pytest.mark.parametrize(
    ("error", "status", "detail"),
    [
        pytest.param(
            Incorrectcustomeremailformaterror("Use a valid email", "bad-email"),
            422,
            "incorrect email format submitted: bad-email",
            id="email-format",
        ),
        pytest.param(
            Incorrectcustomernumberlengtherror("Use a ten-digit number", "123"),
            422,
            "incorrect number format submitted: 123",
            id="phone-length",
        ),
        pytest.param(
            Incorrectcustomernumbernxxformaterror("Check the area code", "1235550123"),
            422,
            "incorrect number format submitted: 1235550123",
            id="phone-area-code",
        ),
        pytest.param(
            Invalididerror("Use a UUID", "bad-id", "product"),
            400,
            "bad-id entered for product ID",
            id="invalid-id",
        ),
        pytest.param(
            OutofstockError("Insufficient stock", "Mug", 4, 2),
            422,
            "requested 4 of Mug only 2",
            id="out-of-stock",
        ),
    ],
)
def test_registered_error_handlers_return_status_and_detail(error, status, detail):
    app = FastAPI()
    Registerexceptionhandlers(app)

    @app.get("/resource")
    def resource():
        raise error

    with TestClient(app) as client:
        response = client.get("/resource")

    assert response.status_code == status
    assert detail in response.json()["detail"]
