/*
 * Converts the configured Colab HTTPS origin into WSS endpoints.
 * Firebase Hosting is the frontend only; browser traffic goes directly to Colab.
 */
(() => {
  "use strict";

  const raw = String(window.CLOUD_CHROME_CONFIG?.backendUrl || "").trim();
  let backendOrigin = "";
  let problem = "Colab backend URL is not configured. Set backendUrl in backend-config.js.";

  if (raw) {
    try {
      const parsed = new URL(raw);
      const safeOrigin =
        parsed.protocol === "https:" &&
        !parsed.username &&
        !parsed.password &&
        parsed.pathname === "/" &&
        !parsed.search &&
        !parsed.hash;
      if (!safeOrigin) {
        problem = "Backend URL must be an HTTPS origin only, for example https://your-tunnel.trycloudflare.com.";
      } else {
        backendOrigin = parsed.origin;
        problem = "";
      }
    } catch (_) {
      problem = "Backend URL is invalid. Check backend-config.js and use the current HTTPS tunnel URL.";
    }
  }

  function websocket(path) {
    if (!backendOrigin || typeof path !== "string" || !path.startsWith("/") || path.startsWith("//")) {
      return null;
    }
    const target = new URL(path, backendOrigin);
    return "wss://" + target.host + target.pathname + target.search;
  }

  window.CloudChromeNetwork = Object.freeze({
    isConfigured: () => Boolean(backendOrigin),
    websocket,
    configurationError: () => problem,
    backendOrigin: () => backendOrigin
  });
})();
