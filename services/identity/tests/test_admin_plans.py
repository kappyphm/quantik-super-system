"""FR-ID-04: admin plan management (internal-token guarded CRUD)."""
from fastapi.testclient import TestClient

import app.main as main_module

client = TestClient(main_module.app)
INTERNAL = {"X-Internal-Token": "test-internal-token"}


def demo_auth() -> dict:
    response = client.post("/api/v1/auth/demo/exchange", json={"code": "demo"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def new_plan_body(code: str, **overrides) -> dict:
    body = {
        "code": code,
        "name": "Test Plan",
        "price_vnd": 99000,
        "duration_days": 30,
        "analysis_quota": 50,
        "screening_quota": 20,
        "active_limit": 2,
        "features": {"screening": True, "analysis": False},
    }
    body.update(overrides)
    return body


def test_admin_plans_require_internal_token():
    assert client.get("/internal/plans").status_code == 401
    assert client.post("/internal/plans", json=new_plan_body("noauth1")).status_code == 401
    bad = {"X-Internal-Token": "wrong"}
    assert client.get("/internal/plans", headers=bad).status_code == 401


def test_admin_create_and_read_plan():
    created = client.post("/internal/plans", json=new_plan_body("team-test"), headers=INTERNAL)
    assert created.status_code == 201, created.text
    plan = created.json()
    assert plan["code"] == "team-test"
    assert plan["daily_request_limit"] == 50
    assert plan["features"] == {"screening": True, "analysis": False}
    fetched = client.get(f"/internal/plans/{plan['id']}", headers=INTERNAL)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == plan["id"]
    listed = client.get("/internal/plans", headers=INTERNAL)
    assert any(p["code"] == "team-test" for p in listed.json()["plans"])
    public = client.get("/api/v1/plans")
    assert any(p["code"] == "team-test" for p in public.json()["plans"])


def test_admin_create_duplicate_code_conflict():
    first = client.post("/internal/plans", json=new_plan_body("dup-test"), headers=INTERNAL)
    assert first.status_code == 201, first.text
    again = client.post("/internal/plans", json=new_plan_body("dup-test"), headers=INTERNAL)
    assert again.status_code == 409
    assert again.json()["detail"]["code"] == "PLAN_CODE_EXISTS"


def test_admin_create_validation():
    cases = [
        new_plan_body("Bad Code!"),
        new_plan_body("ok-code", price_vnd=-1),
        new_plan_body("ok-code", duration_days=0),
        new_plan_body("ok-code", analysis_quota=0),
        new_plan_body("ok-code", analysis_quota=100001),
        new_plan_body("ok-code", screening_quota=-1),
        new_plan_body("ok-code", active_limit=0),
        new_plan_body("ok-code", name="   "),
        new_plan_body("ok-code", features={"screening": "yes"}),
        new_plan_body("ok-code", features={"unknown": True}),
        new_plan_body("ok-code", replaces_plan_id="missing-plan-id"),
    ]
    for body in cases:
        response = client.post("/internal/plans", json=body, headers=INTERNAL)
        assert response.status_code in (409, 422), (body, response.text)


def test_admin_update_and_patch_plan():
    created = client.post("/internal/plans", json=new_plan_body("upd-test"), headers=INTERNAL)
    plan = created.json()
    body = new_plan_body("upd-test", name="Updated", price_vnd=149000, analysis_quota=80)
    updated = client.put(f"/internal/plans/{plan['id']}", json=body, headers=INTERNAL)
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Updated"
    assert updated.json()["price_vnd"] == 149000
    assert updated.json()["analysis_quota"] == 80
    # Code is immutable.
    renamed = client.put(
        f"/internal/plans/{plan['id']}",
        json=new_plan_body("other-code"),
        headers=INTERNAL,
    )
    assert renamed.status_code == 422
    assert renamed.json()["detail"]["code"] == "PLAN_CODE_IMMUTABLE"
    patched = client.patch(
        f"/internal/plans/{plan['id']}", json={"screening_quota": 33}, headers=INTERNAL
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["screening_quota"] == 33
    assert patched.json()["price_vnd"] == 149000  # untouched fields stay
    # Self-replacement rejected.
    selfref = client.patch(
        f"/internal/plans/{plan['id']}",
        json={"replaces_plan_id": plan["id"]},
        headers=INTERNAL,
    )
    assert selfref.status_code == 422
    missing = client.get("/internal/plans/nope", headers=INTERNAL)
    assert missing.status_code == 404


def test_admin_deactivate_blocks_orders_and_public_list():
    created = client.post("/internal/plans", json=new_plan_body("deact-test"), headers=INTERNAL)
    plan = created.json()
    auth = demo_auth()
    order = client.post("/api/v1/orders", json={"plan_code": "deact-test"}, headers=auth)
    assert order.status_code == 201, order.text
    deactivated = client.post(f"/internal/plans/{plan['id']}/deactivate", headers=INTERNAL)
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["available"] is False
    public = client.get("/api/v1/plans")
    assert not any(p["code"] == "deact-test" for p in public.json()["plans"])
    blocked = client.post("/api/v1/orders", json={"plan_code": "deact-test"}, headers=auth)
    assert blocked.status_code == 404
    admin_list = client.get("/internal/plans?available=false", headers=INTERNAL)
    assert any(p["code"] == "deact-test" for p in admin_list.json()["plans"])
    activated = client.post(f"/internal/plans/{plan['id']}/activate", headers=INTERNAL)
    assert activated.json()["available"] is True
    order2 = client.post("/api/v1/orders", json={"plan_code": "deact-test"}, headers=auth)
    assert order2.status_code == 201, order2.text


def test_free_plan_cannot_be_deactivated():
    listed = client.get("/internal/plans", headers=INTERNAL).json()["plans"]
    free = next(p for p in listed if p["code"] == "free")
    response = client.post(f"/internal/plans/{free['id']}/deactivate", headers=INTERNAL)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "FREE_PLAN_PROTECTED"
    patched = client.patch(f"/internal/plans/{free['id']}", json={"available": False}, headers=INTERNAL)
    assert patched.status_code == 409
