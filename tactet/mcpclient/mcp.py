# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from __future__ import annotations

import asyncio
from typing import Any

from mcp import McpError
from mcp.types import ContentBlock
from pydantic import JsonValue

from tactet.common.enums import AgentWords, TraceType
from tactet.common.exceptions import ShowMessage
from tactet.config.config import Config
from tactet.common.sensitivestring import SensitiveString
from tactet.common.toolresponse import ToolResponse
from tactet.execution.streamiter import StreamIter
from tactet.mcpclient.mcpclient import McpClient
from tactet.models.prompt import McpToolModel, AMcpToolResult, McpToolResult
from tactet.models.systemconfig import McpServerModel


def error_text(e: BaseException) -> str:
    if isinstance(e, BaseExceptionGroup):
        return "; ".join(error_text(sub) for sub in e.exceptions)
    return f"{type(e).__name__}: {e}"


class Mcp:

    def __init__(self, mcp_server: McpServerModel, headers: dict[str, JsonValue], url: str | None = None) -> None:
        super().__init__()
        self.mcp_server = mcp_server
        self.mcp_name = mcp_server.name
        self.url = mcp_server.url if url is None else url
        self.client = McpClient(url=self.url, headers=headers)
        self.mcp_tools: dict[str, McpToolModel] = {}  # mcp_server.tool_name -> tool

    async def _init(self, stream_iter: StreamIter, secrets: dict[str, str] | None = None):
        stream_iter.trace(lambda: f"Creating connection to MCP server {self.mcp_name}: {SensitiveString.safe_url(self.url, secrets)}", TraceType.tool)
        try:
            await self.client.create()
        except asyncio.CancelledError:
            await self.close()
            raise
        except (Exception, BaseExceptionGroup) as e:
            await self.client.close()
            self.client = None
            stream_iter.trace(lambda e=e: f"Exception while creating connection to MCP server: {error_text(e)}", TraceType.error)
            raise ShowMessage(f"Could not establish a connection to MCP server {self.mcp_name}", Config.user_message.serviceRetry)

        try:
            resp = await self.client.list_tools()
        except asyncio.CancelledError:
            await self.close()
            raise
        except (Exception, BaseExceptionGroup) as e:
            await self.client.close()
            self.client = None
            stream_iter.trace(lambda e=e: f"Exception while listing tools from MCP server: {error_text(e)}", TraceType.error)
            raise ShowMessage(f"Error listing tools from MCP server {self.mcp_name}", Config.user_message.serviceRetry)
        if resp:
            for atool in resp:
                full_name = self._full_name(self.mcp_name, atool.name)
                toolm = McpToolModel(name=full_name, description=atool.description or "", parameters=atool.parameters)
                self.mcp_tools[full_name] = toolm
            if stream_iter.should_trace:
                stream_iter.trace(lambda: f"MCP {self.mcp_name} returned the following tools: {', '.join([atool.name for atool in resp])}", TraceType.tool)
        else:
            await self.client.close()
            self.client = None
            raise ShowMessage(f"MCP server {self.mcp_name} returned an empty tool list", Config.user_message.serviceRetry)

    @staticmethod
    async def create(mcp_server: McpServerModel, headers: dict[str, JsonValue], stream_iter: StreamIter,
                     url: str | None = None, secrets: dict[str, str] | None = None) -> Mcp:
        registry = Mcp(mcp_server, headers, url)
        await registry._init(stream_iter, secrets)
        return registry

    async def close(self):
        if self.client:
            await self.client.close()
            self.client = None

    @staticmethod
    def _full_name(mcp_name: str, tool_name: str) -> str:
        return f"{AgentWords.mcp}_{mcp_name}_{tool_name}"

    @staticmethod
    def get_split_name(full_name: str) -> tuple[str, str]:
        prefix, _, tool_name = full_name.partition("_")
        return prefix, tool_name

    def get_tool(self, tool_name: str) -> McpToolModel | None:
        tool_name = self._full_name(self.mcp_name, tool_name)
        return self.mcp_tools.get(tool_name)

    def get_all_tools(self):
        return self.mcp_tools.values()

    @staticmethod
    def _flatten_for_llm(content: list[ContentBlock]) -> dict[str, Any]:
        out: list[AMcpToolResult] = []
        for b in content:
            t = b.type
            if t == "text":
                out.append(AMcpToolResult(contentType="text", content=b.text).model_dump())
            elif t == "image":
                out.append(AMcpToolResult(contentType="image", content=b.data, mimeType=b.mimeType).model_dump())
            elif t == "audio":
                out.append(AMcpToolResult(contentType="audio", content="This embedded resource has been omitted", mimeType=b.mimeType).model_dump())
            elif t == "resource_link":
                if b.uri:
                    out.append(AMcpToolResult(contentType="URI", content=f"Resource available at {b.uri}. {b.description or 'No description available'}. The resource content has been omitted.").model_dump())
            elif t == "resource":
                out.append(AMcpToolResult(contentType="resource", content="This embedded resource has been omitted").model_dump())
        return McpToolResult(content=out).model_dump()

    @staticmethod
    def _get_error_message(content: list[ContentBlock]) -> str:
        if content and content[0].type == "text" and content[0].text:
            return content[0].text
        else:
            return "Unknown error"


    async def call_tool(self, tool_name: str, args: dict[str, JsonValue], stream_iter: StreamIter,
                        secrets: dict[str, str] | None = None) -> ToolResponse:
        try:
            result = await self.client.call_tool(tool_name, args)
            if result.is_error:
                error_message = self._get_error_message(result.content)
                stream_iter.trace(lambda: f"MCP server returned an error message when calling MCP tool {self.mcp_name}.{tool_name} with args {SensitiveString.safe_json(args, secrets)}: {SensitiveString.safe_text(error_message, secrets)}", TraceType.error)
                return ToolResponse(recoverable=True, error_message=error_message)
            elif result.structured_content:
                stream_iter.trace(lambda: f"MCP server returned a tool response: {SensitiveString.safe_json(result.structured_content, secrets)}", TraceType.tool)
                return ToolResponse(success=True, response=result.structured_content)
            else:
                stream_iter.trace(lambda: f"MCP server returned content: {SensitiveString.safe_text(result.content, secrets)}", TraceType.tool)
                return ToolResponse(success=True, response=self._flatten_for_llm(result.content))
        except McpError as e:
            if e.error.message:
                recoverable = e.error.code in self.mcp_server.retryableErrorCodes
                stream_iter.trace(lambda e=e: f"MCP server responded with error when calling MCP tool {self.mcp_name}.{tool_name} with args {SensitiveString.safe_json(args, secrets)}: Error Code - {e.error.code}, Error Message - {SensitiveString.safe_text(e.error.message, secrets)}", TraceType.error)
                return ToolResponse(recoverable=recoverable, error_message=f"Error calling MCP tool {self.mcp_name}.{tool_name}: {e.error.message}")
            else:
                stream_iter.trace(lambda: f"Irrecoverable error when calling MCP tool {self.mcp_name}.{tool_name} with args {SensitiveString.safe_json(args, secrets)}", TraceType.error)
                return ToolResponse(recoverable=False, error_message=f"Irrecoverable error when calling MCP tool {self.mcp_name}.{tool_name}.")
        except (Exception, BaseExceptionGroup) as e:
            stream_iter.trace(lambda e=e: f"Exception calling MCP tool {self.mcp_name}.{tool_name} with args {SensitiveString.safe_json(args, secrets)}: {SensitiveString.safe_text(error_text(e), secrets)}", TraceType.error)
            return ToolResponse(recoverable=False, error_message=f"Exception calling MCP tool {self.mcp_name}.{tool_name}: {SensitiveString.safe_text(error_text(e), secrets)}")


