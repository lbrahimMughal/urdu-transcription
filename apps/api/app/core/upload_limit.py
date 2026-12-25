from starlette.formparsers import MultiPartException
from starlette.responses import JSONResponse


class UploadLimitMiddleware:
    """Bound multipart bodies before they can consume unbounded temporary disk space."""

    def __init__(self, app, max_bytes: int):
        self.app = app
        # Multipart framing is bounded separately from the exact file-size limit.
        self.max_bytes = max_bytes + 64 * 1024

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"].rstrip("/") != "/api/jobs":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        try:
            length = int(headers.get(b"content-length", b"0"))
        except ValueError:
            length = 0
        if length > self.max_bytes:
            return await JSONResponse({"detail": "File exceeds the configured upload size limit."}, status_code=413)(scope, receive, send)
        received = 0
        exceeded = False

        async def limited_receive():
            nonlocal received, exceeded
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.max_bytes:
                exceeded = True
                # Starlette closes multipart temporary files on MultiPartException.
                raise MultiPartException("File exceeds the configured upload size limit.")
            return message

        async def limited_send(message):
            if exceeded and message["type"] == "http.response.start":
                message["status"] = 413
            await send(message)

        await self.app(scope, limited_receive, limited_send)
