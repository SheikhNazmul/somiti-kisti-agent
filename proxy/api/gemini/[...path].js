// Gemini API proxy: forwards every request under /api/gemini/* to
// Google unchanged (method, path, query, headers, body). It exists
// because the app host's egress location is rejected by Google with
// "User location is not supported for the API use" — this function
// runs in a supported region (see vercel.json), so Google accepts
// the call. No API key lives here: callers send their own key in the
// x-goog-api-key header, exactly as they would to Google directly.
const GOOGLE = "https://generativelanguage.googleapis.com";

export default async function handler(req, res) {
  try {
    const path = req.url.replace(/^\/api\/gemini/, "");
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const body = Buffer.concat(chunks);
    const headers = { ...req.headers };
    delete headers.host;
    delete headers["content-length"];
    const upstream = await fetch(GOOGLE + path, {
      method: req.method,
      headers,
      body:
        req.method === "GET" || req.method === "HEAD" ? undefined : body,
    });
    const data = Buffer.from(await upstream.arrayBuffer());
    res.statusCode = upstream.status;
    upstream.headers.forEach((value, key) => {
      if (key === "content-encoding" || key === "transfer-encoding") return;
      res.setHeader(key, value);
    });
    res.end(data);
  } catch (err) {
    res.statusCode = 502;
    res.setHeader("content-type", "application/json");
    res.end(JSON.stringify({ error: "proxy_error" }));
  }
}
