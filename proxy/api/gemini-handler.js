// Gemini API proxy: vercel.json rewrites /api/gemini/* to this
// function with the rest of the path in the __path query parameter.
// It forwards the request to Google and returns Google's response
// untouched. It exists because the app host's egress location is
// rejected by Google with "User location is not supported for the
// API use" — this function runs in a supported region (see
// vercel.json).
//
// It is not an open proxy:
// - PROXY_TOKEN must be set on Vercel: without it the function
//   refuses every request with 500 (never an open proxy), and with
//   it, callers must send it in the x-proxy-token header or they
//   get 401;
// - only Gemini content calls are allowed through (generateContent,
//   embedContent, batchEmbedContents) — everything else is a 404;
// - no API key lives here: callers send their own key in the
//   x-goog-api-key header, exactly as they would to Google directly.
const GOOGLE = "https://generativelanguage.googleapis.com";
const ALLOWED_PATH =
  /^\/v1(beta)?\/models\/[^/]+:(generateContent|embedContent|batchEmbedContents)$/;
const FORWARD_HEADERS = ["content-type", "x-goog-api-key", "x-goog-api-client"];

export default async function handler(req, res) {
  try {
    const token = process.env.PROXY_TOKEN;
    if (!token) {
      console.error("PROXY_TOKEN is not set; refusing to proxy");
      res.statusCode = 500;
      res.setHeader("content-type", "application/json");
      res.end(JSON.stringify({ error: "proxy_not_configured" }));
      return;
    }
    if (req.headers["x-proxy-token"] !== token) {
      res.statusCode = 401;
      res.setHeader("content-type", "application/json");
      res.end(JSON.stringify({ error: "unauthorized" }));
      return;
    }
    const url = new URL(req.url, "http://localhost");
    const path = "/" + (url.searchParams.get("__path") || "");
    if (!ALLOWED_PATH.test(path)) {
      res.statusCode = 404;
      res.setHeader("content-type", "application/json");
      res.end(JSON.stringify({ error: "not_found" }));
      return;
    }
    url.searchParams.delete("__path");
    url.searchParams.delete("path");
    const query = url.searchParams.toString();
    const target = GOOGLE + path + (query ? "?" + query : "");
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const body = Buffer.concat(chunks);
    const headers = {};
    for (const name of FORWARD_HEADERS) {
      if (req.headers[name]) headers[name] = req.headers[name];
    }
    const upstream = await fetch(target, {
      method: req.method,
      headers,
      body:
        req.method === "GET" || req.method === "HEAD" ? undefined : body,
      signal: AbortSignal.timeout(25000),
    });
    const data = Buffer.from(await upstream.arrayBuffer());
    res.statusCode = upstream.status;
    upstream.headers.forEach((value, key) => {
      // fetch() has already decompressed the body, so the upstream
      // content-length (the compressed size) no longer matches it —
      // forwarding it would truncate the JSON at the client. Let the
      // runtime set the length from the actual body instead.
      if (
        key === "content-encoding" ||
        key === "transfer-encoding" ||
        key === "content-length"
      )
        return;
      res.setHeader(key, value);
    });
    res.end(data);
  } catch (err) {
    console.error(err.message);
    res.statusCode = 502;
    res.setHeader("content-type", "application/json");
    res.end(JSON.stringify({ error: "proxy_error" }));
  }
}
