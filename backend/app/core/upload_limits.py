import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send

UPLOAD_PATHS = {
    "/api/v1/scans/analyze",
    "/api/v1/scans/document/process",
}


class UploadBodyLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope.get("method") != "POST"
            or scope.get("path") not in UPLOAD_PATHS
        ):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                if int(content_length) > self.max_bytes:
                    await self._reject(send)
                    return
            except ValueError:
                await self._reject(send, status_code=400, code="INVALID_CONTENT_LENGTH")
                return

        body = bytearray()
        more_body = True
        while more_body:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_bytes:
                await self._reject(send)
                return
            body.extend(chunk)
            more_body = message.get("more_body", False)

        replayed = False

        async def replay_body() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay_body, send)

    async def _reject(
        self,
        send: Send,
        *,
        status_code: int = 413,
        code: str = "UPLOAD_TOO_LARGE",
    ) -> None:
        content = json.dumps(
            {
                "error": {
                    "code": code,
                    "message": (
                        f"Upload request exceeds {self.max_bytes // (1024 * 1024)} MiB"
                        if status_code == 413
                        else "Invalid Content-Length header"
                    ),
                }
            }
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(content)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": content})
