from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class ApiKeyMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, api_keys: list):
        super().__init__(app)
        self.api_keys = api_keys
        self.public_paths = ["/livez", "/readyz", "/docs", "/openapi.json", "/redoc"]

    async def dispatch(self, request: Request, call_next):
        if request.url.path not in self.public_paths and request.headers.get("X-API-KEY") not in self.api_keys:
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
        response = await call_next(request)
        return response