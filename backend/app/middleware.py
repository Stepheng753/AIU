"""One ASGI layer for security headers, CORS, JSON body parsing and last-resort errors.

Request bodies are parsed here, before routing and authentication, and left in
`scope["aiu.body"]` (None when the request has no JSON body).
"""
import json
import logging

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse, Response

log = logging.getLogger("aiu")

BODY_LIMIT = 100 * 1024

SECURITY_HEADERS = {
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Origin-Agent-Cluster": "?1",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "X-DNS-Prefetch-Control": "off",
    "X-Download-Options": "noopen",
    "X-Frame-Options": "SAMEORIGIN",
    "X-Permitted-Cross-Domain-Policies": "none",
    "X-XSS-Protection": "0",
}

CSP = (
    "default-src 'self';base-uri 'self';font-src 'self' https: data:;form-action 'self';"
    "frame-ancestors 'self';img-src 'self' data:;object-src 'none';script-src 'self';"
    "script-src-attr 'none';style-src 'self' https: 'unsafe-inline';upgrade-insecure-requests"
)


class BodyError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message


def _clean(value):
    """Replace unpaired surrogates, which cannot be stored or sent as UTF-8."""
    if isinstance(value, str):
        return value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    if isinstance(value, list):
        return [_clean(item) for item in value]
    if isinstance(value, dict):
        return {_clean(key): _clean(item) for key, item in value.items()}
    return value


def _reject_constant(_):
    raise ValueError("not valid JSON")


async def _read_json(headers: Headers, receive):
    content_type = headers.get("content-type", "")
    if content_type.split(";")[0].strip().lower() != "application/json":
        return None
    if "content-length" not in headers and "transfer-encoding" not in headers:
        return None
    for param in content_type.lower().split(";")[1:]:
        name, _, value = param.partition("=")
        if name.strip() == "charset" and not value.strip().strip('"').startswith("utf-"):
            raise BodyError(415, "Unsupported charset")
    if headers.get("content-encoding", "identity").lower() != "identity":
        raise BodyError(415, "Unsupported content encoding")

    declared = headers.get("content-length", "")
    if declared.isdigit() and int(declared) > BODY_LIMIT:
        raise BodyError(413, "Request body too large")
    body = bytearray()
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            break
        body += message.get("body", b"")
        if len(body) > BODY_LIMIT:
            raise BodyError(413, "Request body too large")
        if not message.get("more_body"):
            break

    if not body:
        return {}
    try:
        text = body.decode("utf-8-sig", "replace")
        if not text.lstrip(" \t\r\n").startswith(("{", "[")):
            raise ValueError("not an object or array")
        return _clean(json.loads(text, parse_constant=_reject_constant))
    except (ValueError, RecursionError):
        raise BodyError(400, "Invalid JSON body") from None


class ApiMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        headers = Headers(scope=scope)
        path = scope["path"]
        started = False

        async def send_wrapper(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                response_headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    response_headers[name] = value
                # Swagger UI loads its assets from a CDN, so the docs page has no CSP
                if path.rstrip("/") != "/api/docs":
                    response_headers["Content-Security-Policy"] = CSP
                response_headers["Access-Control-Allow-Origin"] = "*"
            await send(message)

        if scope["method"] == "OPTIONS":
            preflight = Response(status_code=204)
            preflight.headers["Access-Control-Allow-Methods"] = "GET,HEAD,PUT,PATCH,POST,DELETE"
            requested = headers.get("access-control-request-headers")
            if requested:
                preflight.headers["Access-Control-Allow-Headers"] = requested
            preflight.headers["Vary"] = "Access-Control-Request-Headers"
            return await preflight(scope, receive, send_wrapper)

        # HEAD is served by the GET routes; the server drops the body
        if scope["method"] == "HEAD":
            scope = dict(scope, method="GET")

        # Trailing slashes are optional, without redirects
        if len(path) > 1 and path.endswith("/"):
            scope = dict(scope, path=path.rstrip("/") or "/")

        try:
            scope["aiu.body"] = await _read_json(headers, receive)
            await self.app(scope, receive, send_wrapper)
        except BodyError as err:
            await JSONResponse({"error": err.message}, err.status)(scope, receive, send_wrapper)
        except Exception:
            log.exception("Unhandled error")
            if started:
                raise
            await JSONResponse({"error": "Internal server error"}, 500)(scope, receive, send_wrapper)
