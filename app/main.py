"""FastAPI application entry point for the Ask HR service.

Loads and caches all policy documents at startup.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routers.chat import router as chat_router
from app.services import policy as policy_svc

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Loading policy documents …")
    docs = policy_svc.load_all_policies()
    logger.info("Loaded %d policy documents", len(docs))
    yield
    logger.info("Ask HR shutting down.")


app = FastAPI(
    title="Ask HR — Corvane Industries",
    version="1.0.0",
    description="Conversational HR assistant for policy Q&A, leave management, and sensitive issue escalation.",
    lifespan=lifespan,
)

app.include_router(chat_router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "version": "1.0.0"}
