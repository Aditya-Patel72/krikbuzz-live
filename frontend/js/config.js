/**
 * Krikbuzz Live — Frontend Runtime Config
 * For split deployment (Vercel + Render), update API_BASE_URL and SOCKET_URL
 * to your public backend URL (e.g. "https://krikbuzz-api.onrender.com").
 */
window.KRIKBUZZ_CONFIG = {
  API_BASE_URL: window.location.origin.startsWith("http")
    ? window.location.origin
    : "http://localhost:5000",
  SOCKET_URL: window.location.origin.startsWith("http")
    ? window.location.origin
    : "http://localhost:5000",
  SOCKET_PATH: "/ws",
  DEFAULT_MATCH_ID: "demo",
};
