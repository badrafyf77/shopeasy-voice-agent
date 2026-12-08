"""Shared MCP server plumbing: JWT bearer auth, the caller from the token, error mapping, HTTP app."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import date
from typing import Any

import httpx2
import jwt
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse

from shopeasy.config import Settings
from shopeasy.core.tokens import TokenService
from shopeasy.shop.db import connect, shift_dates, shop_today
from shopeasy.shop.service import Caller, Shop, ShopError


class JwtVerifier:
    """MCP TokenVerifier backed by our per-call JWTs (audience and issuer checked by TokenService)."""

    def __init__(self, tokens: TokenService):
        self.tokens = tokens

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            c = self.tokens.verify(token)
        except jwt.InvalidTokenError:
            return None
        return AccessToken(
            token=token,
            client_id=c.call_id,
            scopes=sorted(c.scopes),
            expires_at=c.expires_at,
            subject=c.customer_id or "anonymous",
            claims={"customer_id": c.customer_id, "write_orders": list(c.write_orders)},
        )


def current_caller() -> Caller:
    t = get_access_token()
    if t is None:  # the bearer middleware already refuses unauthenticated requests
        raise ToolError("unauthenticated")
    claims = t.claims or {}
    return Caller(
        t.client_id, claims.get("customer_id"), frozenset(t.scopes), tuple(claims.get("write_orders", ()))
    )


def call(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Run a Shop method for the caller in the token; refusals reach the model as readable tool errors."""
    try:
        return fn(current_caller(), *args, **kwargs)
    except ShopError as e:
        raise ToolError(f"{e.code}: {e.message}") from e


def tool_error(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Same error mapping for Shop methods that need no caller (catalog, FAQ)."""
    try:
        return fn(*args, **kwargs)
    except ShopError as e:
        raise ToolError(f"{e.code}: {e.message}") from e


def build_server(name: str, instructions: str, tokens: TokenService) -> MCPServer:
    server = MCPServer(
        name,
        instructions=instructions,
        token_verifier=JwtVerifier(tokens),
        auth=AuthSettings(
            issuer_url="http://backend:8000",  # metadata only: tokens are checked by JwtVerifier
            resource_server_url=None,
            required_scopes=["read"],
        ),
    )

    @server.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> JSONResponse:  # unauthenticated by design (healthchecks)
        return JSONResponse({"ok": True, "server": name})

    return server


def http_app(server: MCPServer, allowed_hosts: tuple[str, ...]) -> Starlette:
    return server.streamable_http_app(
        json_response=True,
        stateless_http=True,
        host="0.0.0.0",
        transport_security=TransportSecuritySettings(allowed_hosts=list(allowed_hosts), allowed_origins=[]),
    )


def open_shop(settings: Settings) -> Shop:
    conn = connect(settings.db_path)
    try:
        shop_today(conn)
    except Exception as e:
        raise SystemExit(f"{settings.db_path} is not seeded: run `python -m shopeasy.shop.seed`.") from e
    # shortcut: the shop moves to the real date at server start only; a call across midnight keeps yesterday
    shift_dates(conn, date.today())
    return Shop(conn)


def token_service(settings: Settings) -> TokenService:
    return TokenService(settings.jwt_secret, settings.limits["auth"]["jwt_ttl_min"])


@asynccontextmanager
async def asgi_client(app: Starlette, token: str | None, host: str) -> AsyncIterator[Client]:
    """An MCP client to an in-process server over ASGI, no network (tests and the text CLI).
    A Starlette lifespan runs once per app, so pass a fresh app per connection."""
    http = httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app),
        headers={"Authorization": f"Bearer {token}"} if token else {},
    )
    async with app.router.lifespan_context(app):
        async with Client(streamable_http_client(f"http://{host}:8000/mcp", http_client=http)) as client:
            yield client
