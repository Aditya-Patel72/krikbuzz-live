/**
 * Krikbuzz Live — Frontend Runtime Config
 * Uses localhost automatically during local dev, and the live Render backend
 * when served from Vercel or any public HTTPS origin.
 */
(function () {
  const isLocal =
    window.location.hostname === "localhost" ||
    window.location.hostname === "127.0.0.1" ||
    !window.location.origin.startsWith("http");

  const PROD_BACKEND = "https://krikbuzz-live-api-lqg4.onrender.com";
  const baseUrl = isLocal ? "http://localhost:5000" : PROD_BACKEND;

  window.KRIKBUZZ_CONFIG = {
    API_BASE_URL: baseUrl,
    SOCKET_URL: baseUrl,
    SOCKET_PATH: "/ws",
    DEFAULT_MATCH_ID: "demo",
  };
})();
