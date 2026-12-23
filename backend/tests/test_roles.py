"""Role-based access control tests (M1)."""


def test_unauthenticated_cannot_simulate(client):
    res = client.post("/api/matches/demo/simulate", json={})
    assert res.status_code == 401


def test_fan_forbidden_on_admin_endpoints(client, fan_headers):
    assert client.post("/api/matches/demo/simulate", json={}, headers=fan_headers).status_code == 403
    assert client.get("/api/admin/status", headers=fan_headers).status_code == 403
    assert client.post("/api/admin/simulator/demo/toggle", json={}, headers=fan_headers).status_code == 403


def test_admin_allowed_on_admin_endpoints(client, admin_headers):
    sim_res = client.post("/api/matches/demo/simulate", json={"batter_runs": 4}, headers=admin_headers)
    assert sim_res.status_code == 200
    assert sim_res.get_json()["ball"]["runs"] == 4

    status_res = client.get("/api/admin/status", headers=admin_headers)
    assert status_res.status_code == 200
    assert "simulators" in status_res.get_json()

    toggle_res = client.post("/api/admin/simulator/demo/toggle", json={"is_running": False}, headers=admin_headers)
    assert toggle_res.status_code == 200
    assert toggle_res.get_json()["simulator"]["is_running"] is False
