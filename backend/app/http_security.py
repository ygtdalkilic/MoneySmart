"""Security headers on every API response.

MS-047 set three headers on the static frontend through render.yaml. The API
is a separate service, reachable on its own address, and had none: it serves
JSON and, through the CSV export, a file the browser downloads. These are the
headers that matter for an API, and setting them here means they hold wherever
it is hosted rather than depending on one host's configuration.
"""

from starlette.middleware.base import BaseHTTPMiddleware

# Sent on every response.
HEADERS = {
    # Browsers must use the type we state, never guess from the bytes. Without
    # it a downloaded CSV whose contents look like HTML can be treated as a
    # page and run in the site's origin.
    "X-Content-Type-Options": "nosniff",
    # The API has no pages worth framing, so refuse all framing.
    "X-Frame-Options": "DENY",
    # Don't leak the path a request came from to other sites.
    "Referrer-Policy": "strict-origin-when-cross-origin",
    # An API returns data, never a document that should load anything. This
    # locks down the one case that matters: a response rendered directly in a
    # browser tab.
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    # The browser has no reason to ask this API for a camera or a location.
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

# Only meaningful over HTTPS, and actively unhelpful on http://localhost,
# where it would pin the developer's browser to HTTPS for the whole of
# localhost. Added only for requests that arrived over TLS.
HSTS = "max-age=31536000; includeSubDomains"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        for name, value in HEADERS.items():
            response.headers.setdefault(name, value)

        # Render and most hosts terminate TLS and forward the original scheme.
        forwarded = request.headers.get("x-forwarded-proto", "")
        if request.url.scheme == "https" or forwarded.split(",")[0].strip() == "https":
            response.headers.setdefault("Strict-Transport-Security", HSTS)

        return response
