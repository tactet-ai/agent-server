# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

import json

from pydantic import JsonValue

from tactet.common.enums import AgentWords


class ToolCallMethods:

    @classmethod
    def function_name(cls, name: str) -> str:
        return f"{AgentWords.function}_{name}"

    @classmethod
    def mcp_name(cls, name: str) -> str:
        return f"{AgentWords.mcp}_{name}"

    @classmethod
    def retrieve_name(cls, prefixed_name: str) -> tuple[str, str]:
        prefix, _, name = prefixed_name.partition("_")
        return prefix, name

    @classmethod
    def get_tool_args(cls, args: str | dict[str, JsonValue]) -> dict[str, JsonValue]:
        if isinstance(args, str):
            if args.strip():
                try:
                    parsed = json.loads(args)
                except json.JSONDecodeError:
                    parsed = None
                if isinstance(parsed, dict):
                    return parsed
            return {}
        return args if isinstance(args, dict) else {}

