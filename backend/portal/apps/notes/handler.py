"""Lambda entry point for /v1/notes."""

from mangum import Mangum

from ...core.app import create_app
from .router import router

app = create_app([router])
handler = Mangum(app, lifespan="off")
