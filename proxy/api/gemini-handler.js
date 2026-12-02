// Gemini API proxy: vercel.json rewrites /api/gemini/* to this
// function with the rest of the path in the __path query parameter.
// It forwards the request to Google unchanged (method, headers,
// body) and returns Google's response untouched. It exists because
// the app host's egress location is rejected by Google with "User
// location is not supported for the API use" — this function runs
// in a supported region (see vercel.json). No API key lives here:
// callers send their own key in the x-goog-api-key header, exactly
// as they would to Google directly.
const GOOGLE = "https://generativelanguage.googleapis.com";

export default async function handler(req, res) {
  try {
    const url = new URL(req.url, "http://localhost");
    const path = "/" + (url.searchParams.get("__path") || "");
    url.searchParams.delete("__path");
    url.searchParams.delete("path");
    const query = url.searchParams.toString();
    const target = GOOGLE + path + (query ? "?" + query : "");
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const body = Buffer.concat(chunks);
    const headers = { ...req.headers };
    delete headers.host;
    delete headers["content-length"];
    const upstream = await fetch(target, {
      method: req.method,
      headers,
      body:
        req.method === "GET" || req.method === "HEAD" ? undefined : body,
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
    res.statusCode = 502;
    res.setHeader("content-type", "application/json");
    res.end(JSON.stringify({ error: "proxy_error" }));
  }
}
