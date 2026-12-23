"""Basic WebSocket (Socket.IO) load test script for 50 concurrent clients.

Usage:
    python backend/scripts/load_test_ws.py --url http://127.0.0.1:5000 --match demo --clients 50 --duration 15
"""
import argparse
import threading
import time
import statistics
import socketio


def run_load_test(url: str, match_id: str, num_clients: int, duration: int) -> None:
    results_lock = threading.Lock()
    connected = 0
    failed = 0
    latencies_ms = []
    client_seqs: dict[int, list[int]] = {i: [] for i in range(num_clients)}
    all_clients = []

    def spawn_client(idx: int):
        nonlocal connected, failed
        sio = socketio.Client(reconnection=True)

        @sio.event
        def connect():
            nonlocal connected
            with results_lock:
                connected += 1

        @sio.event
        def connect_error(_data):
            nonlocal failed
            with results_lock:
                failed += 1

        @sio.on("ball")
        def on_ball(data):
            seq = data.get("seq")
            now_ms = time.time() * 1000
            with results_lock:
                if seq is not None:
                    client_seqs[idx].append(seq)
                latencies_ms.append(now_ms)

        try:
            sio.connect(
                f"{url}?matchId={match_id}&since=0",
                socketio_path="/ws",
                wait_timeout=5,
            )
            all_clients.append(sio)
        except Exception:
            with results_lock:
                failed += 1

    threads = [threading.Thread(target=spawn_client, args=(i,)) for i in range(num_clients)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    time.sleep(duration)

    for sio in all_clients:
        try:
            sio.disconnect()
        except Exception:
            pass

    all_seen = set()
    duplicates = 0
    for seqs in client_seqs.values():
        if len(seqs) != len(set(seqs)):
            duplicates += len(seqs) - len(set(seqs))
        all_seen.update(seqs)

    missed = 0
    for seqs in client_seqs.values():
        missed += len(all_seen - set(seqs))

    print("=== Krikbuzz Live WebSocket Load Test Report ===")
    print(f"Target URL          : {url}/ws?matchId={match_id}")
    print(f"Concurrent clients  : {num_clients}")
    print(f"Connected           : {connected} / {num_clients}")
    print(f"Failed connections  : {failed}")
    print(f"Unique balls seen   : {len(all_seen)}")
    print(f"Total missed balls  : {missed}")
    print(f"Duplicate deliveries: {duplicates}")
    if latencies_ms:
        print(f"Total ball messages : {len(latencies_ms)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:5000")
    parser.add_argument("--match", default="demo")
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--duration", type=int, default=15)
    args = parser.parse_args()
    run_load_test(args.url, args.match, args.clients, args.duration)
