"""Small read-only probe of the new paged MCP interface; no model calls."""

import asyncio
import json

from aftercare.client import client
from aftercare.db import db


async def main():
    async with client("demo6", "mall") as sdk:
        names = [tool.name for tool in (await sdk.list_tools()).tools]
        assert "search_service_requests" in names
        result = (await sdk.call_tool("search_service_requests", {"limit": 2})).structured_content
        assert result["ok"] and len(result["data"]["items"]) == 2
        second = (await sdk.call_tool("search_service_requests", {"limit": 2, "cursor": result["data"]["next_cursor"]})).structured_content
        assert second["ok"]
        assert not ({r["id"] for r in result["data"]["items"]} & {r["id"] for r in second["data"]["items"]})
    with db() as c:
        schema = c.execute("SELECT version_num FROM alembic_version").fetchone()["version_num"]
        version = c.execute("SHOW server_version").fetchone()["server_version"]
    print(json.dumps({"status": "passed", "tools_discovered": len(names), "total": result["data"]["total"], "two_distinct_pages": True, "schema": schema, "postgresql": version}))


asyncio.run(main())

