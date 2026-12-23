"""Realtime Socket.IO delivery, fan-out, and lossless replay tests (M3)."""
from backend.extensions import socketio


def test_balls_rest_replay_increasing_seq(client, admin_headers):
    for runs in [0, 1, 4, 6]:
        res = client.post("/api/matches/demo/simulate", json={"batter_runs": runs}, headers=admin_headers)
        assert res.status_code == 200

    all_balls = client.get("/api/matches/demo/balls?since=0").get_json()["balls"]
    assert len(all_balls) == 4
    seqs = [b["seq"] for b in all_balls]
    assert seqs == [1, 2, 3, 4]

    since_2 = client.get("/api/matches/demo/balls?since=2").get_json()["balls"]
    assert [b["seq"] for b in since_2] == [3, 4]


def test_socketio_multiple_clients_live_and_reconnect_replay(app, client, admin_headers):
    # Pre-seed 2 balls
    client.post("/api/matches/demo/simulate", json={"batter_runs": 1}, headers=admin_headers)
    client.post("/api/matches/demo/simulate", json={"batter_runs": 4}, headers=admin_headers)

    c1 = socketio.test_client(app, query_string="matchId=demo&since=0")
    c2 = socketio.test_client(app, query_string="matchId=demo&since=1")

    assert c1.is_connected()
    assert c2.is_connected()

    # Check initial replay received without gaps or duplicates
    c1_initial = [pkt["args"][0] for pkt in c1.get_received() if pkt["name"] == "ball"]
    c2_initial = [pkt["args"][0] for pkt in c2.get_received() if pkt["name"] == "ball"]
    assert [b["seq"] for b in c1_initial] == [1, 2]
    assert [b["seq"] for b in c2_initial] == [2]

    # Disconnect c2 while balls 3 and 4 happen
    c2.disconnect()
    client.post("/api/matches/demo/simulate", json={"batter_runs": 6}, headers=admin_headers)
    client.post("/api/matches/demo/simulate", json={"batter_runs": 2}, headers=admin_headers)

    # c1 receives balls 3 and 4 live
    c1_live = [pkt["args"][0] for pkt in c1.get_received() if pkt["name"] == "ball"]
    assert [b["seq"] for b in c1_live] == [3, 4]

    # c2 reconnects with since=2 and recovers balls 3 and 4 with zero duplicates
    c2_re = socketio.test_client(app, query_string="matchId=demo&since=2")
    c2_replayed = [pkt["args"][0] for pkt in c2_re.get_received() if pkt["name"] == "ball"]
    assert [b["seq"] for b in c2_replayed] == [3, 4]

    c1.disconnect()
    c2_re.disconnect()
