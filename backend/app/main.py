from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.api_v1 import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.modules.accounts.constants import HOME_HEADER

API_PREFIX = "/api/v1"
CORS_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]
# X-Colivo-Home names the home a request acts in (Phase 1b).
CORS_HEADERS = ["Accept", "Content-Type", HOME_HEADER]
# Answers over about 1 KB go compressed to a client that accepts gzip (B85):
# the meal grid of a month drops from about 41 KB to under 2 KB.
GZIP_MINIMUM_SIZE = 1000


def create_app() -> FastAPI:
    """Build the Colivo API app.

    Returns:
        The app, with error handlers, CORS, gzip and every module router.
    """
    app = FastAPI(
        title=settings.project_name,
        description=(
            "Colivo REST API: meals, groceries, rent and bills for shared homes."
        ),
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url=None,
    )
    register_exception_handlers(app)
    # Only the listed origins (the web app) may call the API from a browser,
    # with its session cookie. With credentials, methods and headers are
    # listed, never "*" (FastAPI docs → CORS).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.backend_cors_origins,
        allow_credentials=True,
        allow_methods=CORS_METHODS,
        allow_headers=CORS_HEADERS,
    )
    # Added last, so it runs outermost and wraps every answer.
    app.add_middleware(GZipMiddleware, minimum_size=GZIP_MINIMUM_SIZE)
    app.include_router(api_router, prefix=API_PREFIX)
    return app


app = create_app()
