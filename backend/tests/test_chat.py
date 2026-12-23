"""Fan Chat, rate limiting, and moderation tests (M5)."""


def test_chat_accepts_clean_message_and_rejects_abusive_with_422(client, fan_headers):
    ok = client.post("/api/matches/demo/chat", json={"text": "What a fantastic six!"}, headers=fan_headers)
    assert ok.status_code == 201
    assert ok.get_json()["message"]["text"] == "What a fantastic six!"

    bad = client.post("/api/matches/demo/chat", json={"text": "You are an idiot loser!"}, headers=fan_headers)
    assert bad.status_code == 422
    assert bad.get_json()["moderation_status"] == "rejected"

    # Rejected message must NOT appear in persisted history
    hist = client.get("/api/matches/demo/chat").get_json()["messages"]
    texts = [m["text"] for m in hist]
    assert "What a fantastic six!" in texts
    assert "You are an idiot loser!" not in texts


def test_chat_rate_limit_blocks_sixth_message(client, fan_headers):
    for i in range(5):
        res = client.post("/api/matches/demo/chat", json={"text": f"Great shot number {i + 1}!"}, headers=fan_headers)
        assert res.status_code == 201

    sixth = client.post("/api/matches/demo/chat", json={"text": "Message number 6 should fail"}, headers=fan_headers)
    assert sixth.status_code == 429
