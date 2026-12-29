from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1 import auth, chat, dashboard, health, products, scans
from app.core.config import settings
from app.core.database import Base, engine
from app.core.errors import AppError, app_error_handler, rate_limit_handler
from app.core.logging import RequestLoggingMiddleware, configure_logging
from app.core.rate_limit import limiter
from app.core.upload_limits import UploadBodyLimitMiddleware
from app.models import InvoiceImport, ProductRecord, Scan, User
from app.services.upload_service import MAX_REQUEST_BYTES

_ = InvoiceImport, ProductRecord, Scan, User


def create_app() -> FastAPI:
    configure_logging()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        Base.metadata.create_all(bind=engine)
        yield

    application = FastAPI(title="AI Smart Expiry Date Scanner", lifespan=lifespan)
    application.state.limiter = limiter
    application.add_middleware(
        UploadBodyLimitMiddleware,
        max_bytes=MAX_REQUEST_BYTES,
    )
    application.add_middleware(SlowAPIMiddleware)
    application.add_middleware(RequestLoggingMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.cors_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Document-Detected"],
    )
    trusted_hosts = ["localhost", "127.0.0.1"]
    if settings.app_env == "test":
        trusted_hosts.append("testserver")
    application.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=trusted_hosts,
    )
    application.add_exception_handler(AppError, app_error_handler)
    application.add_exception_handler(RateLimitExceeded, rate_limit_handler)

    application.include_router(auth.router, prefix="/api/v1")
    application.include_router(chat.router, prefix="/api/v1")
    application.include_router(scans.router, prefix="/api/v1")
    application.include_router(products.router, prefix="/api/v1")
    application.include_router(dashboard.router, prefix="/api/v1")
    application.include_router(health.router, prefix="/api/v1")
    return application


app = create_app()
