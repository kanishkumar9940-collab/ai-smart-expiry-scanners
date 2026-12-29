from uuid import uuid4

import pytest


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("get", "/api/v1/products", {}),
        ("get", "/api/v1/scans", {}),
        ("get", "/api/v1/dashboard/summary", {}),
        ("post", "/api/v1/chat", {"json": {"question": "List my products"}}),
        ("get", f"/api/v1/products/{uuid4()}/image", {}),
    ],
)
def test_user_data_endpoints_reject_unauthenticated_requests(
    client,
    method,
    path,
    kwargs,
):
    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
