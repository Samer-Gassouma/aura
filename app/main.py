"""FastAPI entrypoint for the Horizon average calculator."""

from __future__ import annotations

import time
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from app import __version__
from app.grades import GradeError, Module, weighted_average

app = FastAPI(
    title="aura. Horizon average calculator",
    description=(
        "A small ECTS-weighted average API. This is the app the aura. "
        "Jenkins pipeline is built to grade and ship."
    ),
    version=__version__,
)

# Tiny in-process counters for /metrics — enough for a course Prometheus scrape.
_STARTED = time.time()
_REQUESTS = 0
_AVERAGES = 0


@app.middleware("http")
async def _count_requests(request: Request, call_next):
    global _REQUESTS
    _REQUESTS += 1
    return await call_next(request)


class ModuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    grade: float = Field(ge=0, le=20)
    credits: float = Field(gt=0, le=60)


class AverageIn(BaseModel):
    modules: list[ModuleIn] = Field(min_length=1, max_length=40)


class AverageOut(BaseModel):
    average: float
    credits: float
    passed: bool
    mention: str
    modules: int


@app.get("/")
def root():
    return {
        "name": "aura.",
        "tagline": "Don't lose the aura.",
        "app": "Horizon average calculator",
        "version": __version__,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    up = time.time() - _STARTED
    body = (
        "# HELP aura_up 1 if the process is running\n"
        "# TYPE aura_up gauge\n"
        "aura_up 1\n"
        "# HELP aura_uptime_seconds Process uptime in seconds\n"
        "# TYPE aura_uptime_seconds gauge\n"
        f"aura_uptime_seconds {up:.1f}\n"
        "# HELP aura_http_requests_total Requests handled by this process\n"
        "# TYPE aura_http_requests_total counter\n"
        f"aura_http_requests_total {_REQUESTS}\n"
        "# HELP aura_averages_computed_total Successful /v1/average calls\n"
        "# TYPE aura_averages_computed_total counter\n"
        f"aura_averages_computed_total {_AVERAGES}\n"
    )
    return body


@app.get("/v1/scale")
def scale():
    return {
        "min": 0,
        "max": 20,
        "pass_mark": 10,
        "mentions": {
            "ajourné": "< 10",
            "passable": "10–11.99",
            "assez bien": "12–13.99",
            "bien": "14–15.99",
            "très bien": "16–20",
        },
        "note": "A simple 0–20 ECTS-weighted average. Not an official Horizon transcript.",
    }


@app.post("/v1/average", response_model=AverageOut)
def average(payload: AverageIn):
    global _AVERAGES
    modules = [Module(name=m.name.strip(), grade=m.grade, credits=m.credits) for m in payload.modules]
    try:
        result = weighted_average(modules)
    except GradeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _AVERAGES += 1
    return result
