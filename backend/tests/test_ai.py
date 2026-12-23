"""Ask the Match AI & Commentary tests (M6a / M6b)."""
from backend.services.commentary_service import generate_ball_commentary
from backend.models import Ball


def test_ask_the_match_grounded_answers_and_refusal(client, admin_headers):
    # Simulate 3 deliveries (4, 6, 1 = 11 runs in 0.3 overs)
    client.post("/api/matches/demo/simulate", json={"batter_runs": 4}, headers=admin_headers)
    client.post("/api/matches/demo/simulate", json={"batter_runs": 6}, headers=admin_headers)
    client.post("/api/matches/demo/simulate", json={"batter_runs": 1}, headers=admin_headers)

    score = client.post("/api/matches/demo/ask", json={"question": "What is the current score?"})
    assert score.status_code == 200
    assert "11/0" in score.get_json()["answer"]

    top = client.post("/api/matches/demo/ask", json={"question": "Who is the top scorer?"})
    assert top.status_code == 200
    assert "11 runs" in top.get_json()["answer"]

    rr = client.post("/api/matches/demo/ask", json={"question": "What is the run rate?"})
    assert rr.status_code == 200
    assert "22.00" in rr.get_json()["answer"]

    bowler = client.post("/api/matches/demo/ask", json={"question": "Who is the current bowler?"})
    assert bowler.status_code == 200
    assert "current bowler" in bowler.get_json()["answer"].lower()

    unsupported = client.post("/api/matches/demo/ask", json={"question": "What will the weather be tomorrow in Tokyo?"})
    assert unsupported.status_code == 200
    assert unsupported.get_json()["source"] == "unsupported"
    assert "cannot answer" in unsupported.get_json()["answer"].lower()


def test_ask_the_match_missing_match(client):
    res = client.post("/api/matches/nonexistent-match/ask", json={"question": "What is the score?"})
    assert res.status_code == 404


def test_commentary_fallback_when_gemini_unavailable(app, client, admin_headers):
    client.post("/api/matches/demo/simulate", json={"batter_runs": 6}, headers=admin_headers)
    with app.app_context():
        ball = Ball.query.filter_by(match_id="demo").first()
        payload = generate_ball_commentary(ball.id)
        assert payload is not None
        assert payload["source"] == "fallback"
        assert "SIX" in payload["commentary"]
