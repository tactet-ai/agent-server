# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from dataclasses import dataclass

from pydantic import JsonValue


@dataclass
class ToolResponse:
    success: bool = False
    recoverable: bool = False
    response: dict[str, JsonValue] | None = None
    error_message: str = ""

