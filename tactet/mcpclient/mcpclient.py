# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

import httpx
from fastmcp import Client
from fastmcp.client.client import CallToolResult
from fastmcp.client.transports import StreamableHttpTransport
from mcp.shared._httpx_utils import MCP_DEFAULT_SSE_READ_TIMEOUT, MCP_DEFAULT_TIMEOUT
from pydantic import JsonValue

from tactet.mcpclient.mcptools import ATool


def _http_client(headers: dict[str, str] | None = None, timeout: httpx.Timeout | None = None,
                 auth: httpx.Auth | None = None, **kwargs) -> httpx.AsyncClient:
    kwargs.setdefault("follow_redirects", True)
    return httpx.AsyncClient(http2=True, headers=headers, auth=auth,
                             timeout=timeout or httpx.Timeout(MCP_DEFAULT_TIMEOUT, read=MCP_DEFAULT_SSE_READ_TIMEOUT),
                             **kwargs)


class McpClient:
    def __init__(self, url: str, headers: dict[str, JsonValue]) -> None:
        self.url = url
        self.headers = headers
        self.client: Client | None = None

    async def create(self) -> None:
        self.client = Client(StreamableHttpTransport(url=self.url, headers=self.headers,
                                                     httpx_client_factory=_http_client))
        await self.client.__aenter__()

    async def close(self):
        if self.client:
            try:
                await self.client.__aexit__(None, None, None)
            except Exception:
                pass
            finally:
                self.client = None

    async def call_tool(self, tool_name: str, args: dict[str, JsonValue]) -> CallToolResult:
        return await self.client.call_tool(tool_name, args, raise_on_error=False)

    async def list_tools(self) -> list[ATool]:
        tools = await self.client.list_tools()
        return [ATool(name=t.name, description=t.description, parameters=t.inputSchema) for t in tools]
