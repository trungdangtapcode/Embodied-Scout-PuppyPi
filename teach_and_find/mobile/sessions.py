"""Pairing and session authority shared by the operator and administration APIs."""

import hmac
import math
import secrets
import threading
import time
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from teach_and_find.config import Settings


class PairRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=256)


class Sessions:
    def __init__(self, settings: Settings):
        self.token = settings.mobile.pairing_token or secrets.token_urlsafe(24)
        self.lifetime = settings.mobile.session_lifetime_s
        if not math.isfinite(self.lifetime) or self.lifetime < 1:
            raise ValueError("Operator session lifetime must be at least one second.")
        self.sessions: dict[str, float] = {}
        self.attempts: dict[str, list[float]] = {}
        self.lock = threading.Lock()

    def pair(self, token: str, address: str) -> str:
        with self.lock:
            now = time.monotonic()
            attempts = [
                stamp for stamp in self.attempts.get(address, []) if now - stamp < 60
            ]
            if len(attempts) >= 10:
                raise HTTPException(
                    429, "Too many pairing attempts; try again in a minute."
                )
            attempts.append(now)
            self.attempts[address] = attempts
            if not hmac.compare_digest(token.encode("utf-8"), self.token.encode("utf-8")):
                raise HTTPException(401, "Pairing code is incorrect.")
            session = secrets.token_urlsafe(24)
            self.sessions = {
                key: expiry for key, expiry in self.sessions.items() if expiry > now
            }
            self.sessions[session] = now + self.lifetime
            return session

    def revoke(self, session: str) -> None:
        with self.lock:
            self.sessions.pop(session, None)

    def valid(self, session: str | None) -> bool:
        return self.active_deadline(session) is not None

    def active_deadline(self, session: str | None) -> float | None:
        if session is None:
            return None
        with self.lock:
            deadline = self.sessions.get(session)
            return deadline if deadline is not None and deadline > time.monotonic() else None

    def active_ids(self) -> set[str]:
        with self.lock:
            now = time.monotonic()
            return {key for key, expiry in self.sessions.items() if expiry > now}

    def authorized(self, request: Request) -> str:
        session = request.cookies.get("puppypi_session")
        if not self.valid(session):
            raise HTTPException(401, "Pair this device with the operator host.")
        return session


def session_router(sessions: Sessions, sign_out, *, after_pair=None):
    router = APIRouter(prefix="/api")

    @router.get("/session")
    def current(session=Depends(sessions.authorized)):
        return {"paired": True}

    @router.post("/session")
    def pair(body: PairRequest, request: Request, response: Response):
        session = sessions.pair(body.token, request.client.host if request.client else "local")
        if after_pair:
            after_pair()
        response.set_cookie("puppypi_session", session, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https", max_age=int(sessions.lifetime))
        return {"paired": True}

    @router.delete("/session")
    def logout(response: Response, session=Depends(sessions.authorized)):
        sessions.revoke(session)
        sign_out(session)
        response.delete_cookie("puppypi_session")
        return {"paired": False}

    return router


def same_origin(headers) -> bool:
    origin = headers.get("origin")
    return not origin or (
        urlsplit(origin).scheme in {"http", "https"}
        and urlsplit(origin).netloc == headers.get("host")
    )
