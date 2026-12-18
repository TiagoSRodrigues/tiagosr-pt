"""Builds a FastAPI app from routers: the same factory serves Lambda and local dev."""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import errors, logging
from .config import get_config


def create_app(routers: Sequence[APIRouter], *, title: str = "tiagosr.pt API") -> FastAPI:
    config = get_config()
    logging.configure()
    app = FastAPI(
        title=title,
        version="1",
        # Interactive docs locally only.
        docs_url="/docs" if config.is_local else None,
        redoc_url=None,
        openapi_url="/openapi.json" if config.is_local else None,
    )
    errors.install(app)
    logging.install(app)
    if config.is_local:
        # In AWS, API Gateway answers CORS for https://app.tiagosr.pt.
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(config.cors_origins),
            allow_methods=["*"],
            allow_headers=["authorization", "content-type"],
        )
    for router in routers:
        app.include_router(router)
    return app
