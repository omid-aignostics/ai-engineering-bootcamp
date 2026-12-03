"""Breast cancer trial finder: the API server.

What the app does and why: PLAN.md. How it is built: IMPLEMENTATION.md.

Endpoints:
    GET  /health    Is the server up? Public, spends nothing.
    (Coming next: POST /search, /results, /pdf and /profiles/*. Build order in IMPLEMENTATION.md.)

    Every endpoint except /health, /docs and /openapi.json needs the X-API-Key header,
    which must equal API_ACCESS_KEY (same check as week 1).

What runs what (from my-work/clinical-trials, after `source .venv/bin/activate`):
    uvicorn main:app --port 8000 --reload   API server (this file)
                                            -> http://127.0.0.1:8000/docs  (try every endpoint)
    pytest                                  automatic checks in tests/
    On Render the server runs with: uvicorn main:app --host 0.0.0.0 --port $PORT
"""

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader

# ---------------------------------------------------------------------------
# 1. Setup: runs once, when the server starts.
# ---------------------------------------------------------------------------

# Load .env from this folder, so keys are found whatever folder the shell is in.
# On Render the keys come from the service's Environment settings instead.
load_dotenv(Path(__file__).resolve().parent / ".env")

app = FastAPI(
    title="Breast cancer trial finder",
    description="Finds recruiting breast cancer trials near the patient. See PLAN.md.",
)

# ---------------------------------------------------------------------------
# 2. Access key (copied from week 1)
# ---------------------------------------------------------------------------

# Declared as APIKeyHeader so /docs shows an "Authorize" button for entering it.
api_key_header = APIKeyHeader(
    name="X-API-Key", scheme_name="AccessKey", auto_error=False, description="Must equal API_ACCESS_KEY."
)


def check_key(given: str | None, env_name: str, header_name: str) -> None:
    """Allow the request only if the header matches the secret in the environment variable.

    The secret lives in .env locally and in Render's Environment settings; it is never returned
    or logged. Fail closed: if the variable isn't set, nobody gets in (503). compare_digest
    compares in constant time, so response times don't hint at how much of a guess was right.
    """

    expected = os.environ.get(env_name)
    if not expected:
        raise HTTPException(status_code=503, detail=f"This endpoint is disabled: {env_name} is not set on the server.")
    if not given or not secrets.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail=f"Missing or wrong {header_name} header.")


def require_api_key(key: str | None = Security(api_key_header)) -> None:
    """Gate for every endpoint except /health and /docs. Add it with dependencies=[Depends(require_api_key)]."""
    check_key(key, "API_ACCESS_KEY", "X-API-Key")


# ---------------------------------------------------------------------------
# 3. Endpoints
# ---------------------------------------------------------------------------


@app.get("/health")
def health() -> dict:
    """Public check that the server is running. Calls nothing outside and spends no tokens."""
    return {"ok": True}
