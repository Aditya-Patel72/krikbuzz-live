"""Predictions and Leaderboard tests (M4)."""
from backend.services.prediction_service import calculate_bucket_points


def test_bucket_index_scoring_rules():
    assert calculate_bucket_points("6-10", "6-10") == 10
    assert calculate_bucket_points("0-5", "6-10") == 3
    assert calculate_bucket_points("11+", "6-10") == 3
    assert calculate_bucket_points("0-5", "11+") == 0
    assert calculate_bucket_points("11+", "0-5") == 0


def test_prediction_lifecycle_locking_and_leaderboard(client, fan_headers, second_fan_headers, admin_headers):
    # Fan 1 predicts over 1 (index 1 = 2nd over) as "6-10"
    r1 = client.post("/api/matches/demo/predictions", json={
        "innings": 1, "over": 1, "bucket": "6-10"
    }, headers=fan_headers)
    assert r1.status_code == 201

    # Duplicate prediction rejected (409)
    dup = client.post("/api/matches/demo/predictions", json={
        "innings": 1, "over": 1, "bucket": "11+"
    }, headers=fan_headers)
    assert dup.status_code == 409

    # Fan 2 predicts over 1 as "0-5" (adjacent to 6-10)
    r2 = client.post("/api/matches/demo/predictions", json={
        "innings": 1, "over": 1, "bucket": "0-5"
    }, headers=second_fan_headers)
    assert r2.status_code == 201

    # Over 0 (already at start) is locked
    late0 = client.post("/api/matches/demo/predictions", json={
        "innings": 1, "over": 0, "bucket": "0-5"
    }, headers=fan_headers)
    assert late0.status_code == 409

    # Complete over 0 (6 legal dots)
    for _ in range(6):
        client.post("/api/matches/demo/simulate", json={"batter_runs": 0}, headers=admin_headers)

    # Late prediction for over 1 now rejected (over 1 has started!)
    late1 = client.post("/api/matches/demo/predictions", json={
        "innings": 1, "over": 1, "bucket": "6-10"
    }, headers=fan_headers)
    assert late1.status_code == 409

    # Complete over 1 scoring exactly 8 runs (bucket "6-10") -> 4, 2, 1, 1, 0, 0
    for runs in [4, 2, 1, 1, 0, 0]:
        client.post("/api/matches/demo/simulate", json={"batter_runs": runs}, headers=admin_headers)

    # Leaderboard should now show Fan 1 (+10 exact) and Fan 2 (+3 adjacent)
    lb = client.get("/api/matches/demo/leaderboard")
    assert lb.status_code == 200
    rows = lb.get_json()["leaderboard"]
    assert len(rows) == 2
    assert rows[0]["username"] == "Test Fan"
    assert rows[0]["points"] == 10
    assert rows[0]["correct_predictions"] == 1
    assert rows[0]["accuracy"] == 100.0
    assert rows[1]["username"] == "Second Fan"
    assert rows[1]["points"] == 3
    assert rows[1]["accuracy"] == 0.0
