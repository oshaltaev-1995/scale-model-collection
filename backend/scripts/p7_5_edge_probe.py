"""Isolated P7.5 ASGI observation fixture; never registered in the product app."""

import json

from starlette.types import Receive, Scope, Send


async def app(scope: Scope, receive: Receive, send: Send) -> None:
    """Expose only safe request metadata for the offline proxy test."""

    if scope["type"] != "http":
        return
    request_body_size = 0
    while True:
        message = await receive()
        if message["type"] == "http.request":
            request_body_size += len(message.get("body", b""))
            if not message.get("more_body", False):
                break

    headers = {key.decode(): value.decode() for key, value in scope["headers"]}
    method = scope["method"]
    status = 405 if method == "HEAD" else 200
    payload = {
        "client": scope["client"][0] if scope.get("client") else None,
        "scheme": scope["scheme"],
        "host": headers.get("host"),
        "forwarded_for": headers.get("x-forwarded-for"),
        "forwarded_proto": headers.get("x-forwarded-proto"),
        "forwarded": headers.get("forwarded"),
        "body_bytes": request_body_size,
    }
    data = json.dumps(payload).encode()
    mime = b"application/json"
    if scope["path"].startswith("/api/v1/seo/"):
        if (
            any(headers.get(key) for key in ("cookie", "authorization", "referer"))
            or scope["query_string"]
        ):
            status = 400
        elif scope["path"] == "/api/v1/seo/sitemap.xml":
            mime = b"application/xml"
            data = (
                b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                b"<url><loc>https://omaverstas.com/en/contacts</loc></url></urlset>"
            )
        elif scope["path"] in ("/api/v1/seo/head/en/contacts", "/api/v1/seo/head/ru/contacts"):
            mime = b"text/html"
            data = b"<title>Public contact page</title>"
        else:
            status = 404
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", mime),
                (b"content-length", str(len(data)).encode()),
                (b"x-request-id", b"00000000-0000-4000-8000-000000000001"),
                (b"x-probe-method", method.encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": data})
