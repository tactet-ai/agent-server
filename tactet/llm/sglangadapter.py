# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from tactet.llm.openaiadapter import OpenaiAdapter


class SglangAdapter(OpenaiAdapter):
    def name(self) -> str:
        return "sglang"

    def description(self) -> str:
        return "Adapter for SGLang's OpenAI compatible responses API"
