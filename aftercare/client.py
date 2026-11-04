from contextlib import asynccontextmanager
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from .auth import token


@asynccontextmanager
async def client(owner, shop):
    async with httpx2.AsyncClient(
        headers={"Authorization": "Bearer " + token(owner, shop)},
        trust_env=False,
        timeout=30,
    ) as http:
        async with Client(
            streamable_http_client("http://127.0.0.1:18781/mcp", http_client=http)
        ) as sdk:
            yield sdk


async def call(owner, shop, name, args):
    async with client(owner, shop) as sdk:
        result = await sdk.call_tool(name, args)
        if result.is_error:
            raise ValueError(result.content[0].text)
        return result.structured_content
