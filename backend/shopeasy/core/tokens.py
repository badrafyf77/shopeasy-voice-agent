"""Per-call JWTs: the backend signs them, the MCP servers verify them (ARCHITECTURE §4).

The token is the only source of `customer_id` for the MCP tools, never a tool argument.
Scopes: `read` (every token), `write` (only for orders that passed the second factor), `system`.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass

import jwt

ISSUER = "shopeasy-backend"
AUDIENCE = "shopeasy-mcp"
ALGORITHM = "HS256"


@dataclass(frozen=True)
class CallClaims:
    call_id: str
    customer_id: str | None
    scopes: frozenset[str]
    write_orders: tuple[str, ...]
    expires_at: int


class TokenService:
    def __init__(self, secret: str, ttl_min: int = 15, now: Callable[[], float] = time.time):
        if len(secret.encode()) < 32:
            raise ValueError("SHOPEASY_JWT_SECRET must be at least 32 bytes (try `openssl rand -hex 32`).")
        self._secret, self._ttl_s, self._now = secret, ttl_min * 60, now

    def issue(
        self,
        call_id: str,
        customer_id: str | None = None,
        write_orders: Iterable[str] = (),
        system: bool = False,
    ) -> str:
        write_orders = list(write_orders)
        if write_orders and customer_id is None:
            raise ValueError("write access needs a verified customer")
        scopes = ["read"] + (["write"] if write_orders else []) + (["system"] if system else [])
        iat = int(self._now())
        claims = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": call_id,
            "jti": uuid.uuid4().hex,
            "iat": iat,
            "exp": iat + self._ttl_s,
            "customer_id": customer_id,
            "scope": " ".join(scopes),
            "write_orders": write_orders,
        }
        return jwt.encode(claims, self._secret, algorithm=ALGORITHM)

    def verify(self, token: str) -> CallClaims:
        """Raises `jwt.InvalidTokenError` (or a subclass) on any problem."""
        c = jwt.decode(
            token,
            self._secret,
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=ISSUER,
            # Time claims are required, then checked below with our clock (injectable in tests).
            options={"require": ["exp", "iat", "sub", "scope"], "verify_exp": False, "verify_iat": False},
        )
        now = self._now()
        if c["exp"] <= now:
            raise jwt.ExpiredSignatureError("Signature has expired")
        if c["iat"] > now:
            raise jwt.ImmatureSignatureError("The token is not yet valid (iat)")
        return CallClaims(
            call_id=c["sub"],
            customer_id=c.get("customer_id"),
            scopes=frozenset(c["scope"].split()),
            write_orders=tuple(c.get("write_orders") or ()),
            expires_at=c["exp"],
        )
