from contextlib import asynccontextmanager
from contextvars import ContextVar

endpoint = ContextVar("mcp_endpoint", default="http://127.0.0.1:18781/mcp")
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from .auth import token


@asynccontextmanager
async def client(owner, shop, *, url=None, agent=False):
    async with httpx2.AsyncClient(
        headers={"Authorization": "Bearer " + token(owner, shop, agent=agent)},
        trust_env=False,
        timeout=30,
    ) as http:
        async with Client(
            streamable_http_client(url or endpoint.get(), http_client=http)
        ) as sdk:
            yield sdk


async def call(owner, shop, name, args):
    async with client(owner, shop) as sdk:
        result = await sdk.call_tool(name, args)
        if result.is_error:
            raise ValueError(result.content[0].text)
        return result.structured_content
