"""Print the OpenAPI document of every app, for the typed client in
frontend/packages/api-client. Run by `make openapi`; CI fails if the committed copy differs."""

from __future__ import annotations

import json
import os
import sys


def document() -> dict[str, object]:
    # Building the apps needs configuration, but nothing here touches AWS.
    for key, value in {
        "STAGE": "aws",
        "USERS_TABLE": "users",
        "SETTINGS_TABLE": "settings",
    }.items():
        os.environ.setdefault(key, value)
    from fastapi import FastAPI
    from fastapi.openapi.utils import get_openapi

    from .apps.admin.router import router as admin
    from .apps.files.router import router as files
    from .apps.me.router import router as me
    from .apps.movies.router import router as movies
    from .apps.notes.router import router as notes
    from .apps.restaurants.router import router as restaurants
    from .core import errors

    app = FastAPI(title="tiagosr.pt API", version="1")
    errors.install(app)
    for router in (me, admin, files, movies, restaurants, notes):
        app.include_router(router)
    return get_openapi(title=app.title, version=app.version, routes=app.routes)


def main() -> None:
    json.dump(document(), sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
