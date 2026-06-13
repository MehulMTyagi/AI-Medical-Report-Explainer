from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from lablens_api.api.router import api_router
from lablens_api.core.config import settings
from lablens_api.core.logging import configure_logging
from lablens_api.middleware.request_context import RequestContextMiddleware
from lablens_api.middleware.security_headers import SecurityHeadersMiddleware


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "Educational medical report explainer API. "
            "Not for diagnosis, prescribing, or emergency use."
        ),
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
