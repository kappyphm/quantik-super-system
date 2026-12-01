from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def demo_token() -> str:
    response = client.post("/api/v1/auth/demo/exchange", json={"code": "demo"})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_portfolio_requires_auth():
    assert client.get("/api/v1/portfolio").status_code == 401


def test_portfolio_put_get_delete_roundtrip():
    token = demo_token()
    response = client.put(
        "/api/v1/portfolio",
        json={"positions": [
            {"symbol": "fpt", "quantity": 100, "avg_cost_vnd": 120000},
            {"symbol": "VNM", "quantity": 50, "avg_cost_vnd": 60000, "note": "dài hạn"},
        ]},
        headers=auth(token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert [p["symbol"] for p in body["positions"]] == ["FPT", "VNM"]
    assert body["total_cost_basis_vnd"] == 100 * 120000 + 50 * 60000

    response = client.get("/api/v1/portfolio", headers=auth(token))
    assert response.status_code == 200
    assert len(response.json()["positions"]) == 2

    # PUT replaces the whole set.
    response = client.put(
        "/api/v1/portfolio",
        json={"positions": [{"symbol": "FPT", "quantity": 200, "avg_cost_vnd": 110000}]},
        headers=auth(token),
    )
    assert response.status_code == 200
    positions = response.json()["positions"]
    assert len(positions) == 1 and positions[0]["quantity"] == 200

    response = client.delete("/api/v1/portfolio/FPT", headers=auth(token))
    assert response.status_code == 200
    assert response.json()["positions"] == []

    assert client.delete("/api/v1/portfolio/FPT", headers=auth(token)).status_code == 404


def test_portfolio_rejects_duplicates_and_bad_values():
    token = demo_token()
    dup = client.put(
        "/api/v1/portfolio",
        json={"positions": [
            {"symbol": "FPT", "quantity": 1},
            {"symbol": "fpt", "quantity": 2},
        ]},
        headers=auth(token),
    )
    assert dup.status_code == 422
    bad_qty = client.put(
        "/api/v1/portfolio",
        json={"positions": [{"symbol": "FPT", "quantity": 0}]},
        headers=auth(token),
    )
    assert bad_qty.status_code == 422
    bad_symbol = client.put(
        "/api/v1/portfolio",
        json={"positions": [{"symbol": "FPT!", "quantity": 1}]},
        headers=auth(token),
    )
    assert bad_symbol.status_code == 422
