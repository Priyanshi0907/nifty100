"""
main.py
========
Sprint 6, Day 38-40 — FastAPI application entrypoint.

16 endpoints across 8 routers, all mounted under /api/v1:

    health.py      GET /health                                          (1)
    companies.py   GET /companies                                       (2)
                   GET /companies/{ticker}                               (3)
                   GET /companies/{ticker}/pl                            (4)
                   GET /companies/{ticker}/bs                            (5)
                   GET /companies/{ticker}/cashflow                      (6)
                   GET /companies/{ticker}/ratios                        (7)
                   GET /companies/{ticker}/tearsheet                     (8)
    documents.py   GET /companies/{ticker}/documents                     (9)
    screener.py    GET /screener                                        (10)
    sectors.py     GET /sectors                                         (11)
                   GET /sectors/{sector}/companies                       (12)
    peers.py       GET /peers/{group_name}                               (13)
                   GET /companies/{ticker}/peers/compare                 (14)
    valuation.py   GET /market-cap/{ticker}                              (15)
    portfolio.py   GET /portfolio/stats                                  (16)

Run with: uvicorn src.api.main:app --port 8000  (from the project root)
      or: cd src/api && uvicorn main:app --port 8000
      or: make api
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, str(Path(__file__).resolve().parent))

from routers import companies, documents, health, peers, portfolio, screener, sectors, valuation

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("api.request")

app = FastAPI(
    title="Nifty 100 Financial Intelligence Platform API",
    description="REST API for the Nifty 100 Financial Intelligence Platform (Sprint 6).",
    version=health.API_VERSION,
)

# Internal use only — dashboard and analyst tooling run on the same
# machine/network, so all origins are allowed rather than maintaining
# an allow-list.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log requests."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.info("%s %s -> %d (%.1f ms)", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


API_PREFIX = "/api/v1"
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(companies.router, prefix=API_PREFIX)
app.include_router(documents.router, prefix=API_PREFIX)
app.include_router(screener.router, prefix=API_PREFIX)
app.include_router(sectors.router, prefix=API_PREFIX)
app.include_router(peers.router, prefix=API_PREFIX)
app.include_router(valuation.router, prefix=API_PREFIX)
app.include_router(portfolio.router, prefix=API_PREFIX)
