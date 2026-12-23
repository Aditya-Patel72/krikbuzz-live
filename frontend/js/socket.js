/**
 * Reliable Socket.IO Client with Sequence Deduplication & Auto-Reconnect Replay.
 * Connects to /ws?matchId=<id>&since=<lastSeq>
 */
window.KrikbuzzSocket = (function () {
  let socket = null;
  let lastSeq = 0;
  const seenSeqs = new Set();

  function getLastSeqKey(matchId) {
    return `kb_last_seq_${matchId}`;
  }

  function loadLastSeq(matchId) {
    try {
      const saved = parseInt(localStorage.getItem(getLastSeqKey(matchId)) || "0", 10);
      return Number.isFinite(saved) && saved > 0 ? saved : 0;
    } catch (_) {
      return 0;
    }
  }

  function saveLastSeq(matchId, seq) {
    if (seq > lastSeq) {
      lastSeq = seq;
      try {
        localStorage.setItem(getLastSeqKey(matchId), String(seq));
      } catch (_) {}
    }
  }

  function connect(matchId, handlers = {}) {
    lastSeq = loadLastSeq(matchId);

    const setStatus = (state, label) => {
      if (typeof handlers.onStatus === "function") handlers.onStatus(state, label);
    };

    if (typeof io === "undefined") {
      setStatus("offline", "Socket.IO unavailable");
      return null;
    }

    setStatus("connecting", "Connecting...");

    socket = io(window.KRIKBUZZ_CONFIG.SOCKET_URL, {
      path: window.KRIKBUZZ_CONFIG.SOCKET_PATH,
      query: { matchId, since: String(lastSeq) },
      transports: ["websocket", "polling"],
      reconnection: true,
      reconnectionAttempts: Infinity,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
    });

    socket.on("connect", () => {
      setStatus("live", "Live Connected");
      // Always re-subscribe with latest known seq on reconnect to recover missed balls
      socket.emit("subscribe", { matchId, since: lastSeq });
    });

    socket.on("disconnect", (reason) => {
      setStatus("reconnecting", `Reconnecting (${reason})...`);
    });

    socket.on("connect_error", () => {
      setStatus("reconnecting", "Connection lost — retrying...");
    });

    socket.on("synced", (data) => {
      if (data && typeof data.highWater === "number" && data.highWater > lastSeq) {
        saveLastSeq(matchId, data.highWater);
      }
      if (typeof handlers.onSynced === "function") handlers.onSynced(data);
    });

    socket.on("ball", (ball) => {
      if (!ball || typeof ball.seq !== "number") return;
      if (seenSeqs.has(ball.seq)) return; // Strict deduplication by sequence number
      seenSeqs.add(ball.seq);
      saveLastSeq(matchId, ball.seq);
      if (typeof handlers.onBall === "function") handlers.onBall(ball);
    });

    socket.on("commentary", (evt) => {
      if (typeof handlers.onCommentary === "function") handlers.onCommentary(evt);
    });

    socket.on("chat_message", (msg) => {
      if (typeof handlers.onChat === "function") handlers.onChat(msg);
    });

    socket.on("leaderboard_update", (data) => {
      if (typeof handlers.onLeaderboard === "function") handlers.onLeaderboard(data);
    });

    socket.on("innings_summary", (data) => {
      if (typeof handlers.onSummary === "function") handlers.onSummary(data);
    });

    window.addEventListener("offline", () => setStatus("offline", "Offline"));
    window.addEventListener("online", () => {
      setStatus("reconnecting", "Back online — syncing...");
      if (socket && !socket.connected) socket.connect();
    });

    return socket;
  }

  function resetSeen() {
    seenSeqs.clear();
  }

  function getLastSeq() {
    return lastSeq;
  }

  return { connect, getLastSeq, saveLastSeq, resetSeen };
})();
