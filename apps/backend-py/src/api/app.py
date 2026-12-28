"""FastAPI application for the wiki-rag backend.

Exposes a health stub for local frontend integration. Wiki operations
remain on the Click CLI until a later task adds HTTP endpoints.
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8000
FRONTEND_ORIGIN = "http://localhost:3000"


def allowed_frontend_origins() -> list[str]:
    """Return CORS origins for the local Next.js shell.

    Always includes the documented default origin. When boot selects a
    fallback frontend port it sets ``FRONTEND_ORIGIN`` so the health
    page can call the API from that origin.

    Returns:
        Unique origin strings allowed by CORS.
    """
    origins = [FRONTEND_ORIGIN, "http://127.0.0.1:3000"]
    extra = os.environ.get("FRONTEND_ORIGIN", "").strip().rstrip("/")
    if extra and extra not in origins:
        origins.append(extra)
        if extra.startswith("http://localhost:"):
            twin = extra.replace("http://localhost:", "http://127.0.0.1:", 1)
            if twin not in origins:
                origins.append(twin)
        elif extra.startswith("http://127.0.0.1:"):
            twin = extra.replace("http://127.0.0.1:", "http://localhost:", 1)
            if twin not in origins:
                origins.append(twin)
    return origins


app = FastAPI(title="wiki-rag backend", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_frontend_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    """Return a liveness payload for process and frontend checks.

    Returns:
        JSON object with ``status`` set to ``ok``.
    """
    return {"status": "ok"}
