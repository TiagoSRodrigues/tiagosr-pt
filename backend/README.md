# backend

The API behind `api.tiagosr.pt`: FastAPI apps, one Lambda each, plus the Cognito triggers.

```
portal/core/       shared: auth and roles, errors, logging, DynamoDB, users, settings,
                   lists + suggestions core, paging, limits and idempotency
portal/apps/<app>/ router.py (routes under /v1/<app>) and handler.py (Lambda entry)
portal/triggers/   Cognito pre sign-up and post confirmation
portal/local*.py   local only: mock sign-in and demo data (left out of Lambda)
tests/             pytest on moto; test_permissions.py is the role matrix
```

Run it: `make db api`, then open http://localhost:8000/docs and sign in with
`POST /local/login {"as": "admin" | "user" | "guest"}`.

## Adding a list app

```python
# portal/apps/movies/router.py
from pydantic import BaseModel, Field
from ...core.config import app_setting
from ...core.lists import ListStore
from ...core.lists_api import lists_router


class Movie(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    model_config = {"extra": "forbid"}


router = lists_router(
    "/v1/movies", store=lambda: ListStore(app_setting("MOVIES_TABLE")), entry_model=Movie
)
```

Then: `handler.py` like the other apps, a table (`DataStack.app_table`), a function and
routes in `ApiStack`, rows in the permission matrix, and `MOVIES_TABLE=movies` in the
`make api` environment. See [ADR 0008](../docs/adr/0008-shared-lists-core.md).
