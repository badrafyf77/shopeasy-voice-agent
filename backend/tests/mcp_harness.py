"""In-process MCP harness: both servers over HTTP (ASGI) with real JWTs. Free: fake embedder, no LLM."""

import httpx2
import pytest
from shopeasy.core.tokens import TokenService
from shopeasy.mcp_servers.common import asgi_client, http_app
from shopeasy.mcp_servers.readonly.server import create_server as create_readonly
from shopeasy.mcp_servers.readwrite.server import create_server as create_readwrite
from shopeasy.shop.db import connect
from shopeasy.shop.docs_rag import docs_index
from shopeasy.shop.search import build_indexes
from shopeasy.shop.service import Shop

SECRET = "mcp-test-secret-" + "z" * 32
HOSTS = ("mcp-readonly:*", "mcp-readwrite:*")


class Clock:
    t = 1_800_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def tokens(clock):
    return TokenService(SECRET, 15, now=clock)


@pytest.fixture
def apps(shop_db, tokens):
    """App factories: a Starlette lifespan runs once per app, so each connection gets a fresh app."""
    conn = connect(shop_db)
    shop = Shop(conn, *build_indexes(conn, "fake", None), docs_index("fake", None))
    return {
        "ro": lambda: http_app(create_readonly(shop, tokens), HOSTS),
        "rw": lambda: http_app(create_readwrite(shop, tokens), HOSTS),
        "shop": shop,
    }


def connected(make_app, token, host):
    return asgi_client(make_app(), token, host)


async def raw_status(make_app, token, host="mcp-readonly") -> int:
    """HTTP status of a bare tools/list request, to see auth and host checks directly."""
    app = make_app()
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    async with app.router.lifespan_context(app):
        http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url=f"http://{host}:8000")
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        return (await http.post("/mcp", json=body, headers=headers)).status_code


def harness_gateway(apps, tokens):
    """A ShopGateway whose MCP connections go to the in-process apps (URLs as in docker-compose)."""
    from shopeasy.core.gateway import ShopGateway

    def connect(url, token):
        host = url.split("/")[2].split(":")[0]
        return connected(apps["ro" if host == "mcp-readonly" else "rw"], token, host)

    return ShopGateway(
        "http://mcp-readonly:8000/mcp", "http://mcp-readwrite:8000/mcp", tokens, connect=connect
    )
