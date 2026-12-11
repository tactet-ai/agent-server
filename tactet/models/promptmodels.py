# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from __future__ import annotations

from enum import StrEnum, auto
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .configtypes import PromptText


class PromptScope(StrEnum):
    conversation = auto()
    agent = auto()
    local = auto()


class AgentPromptModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    system: Annotated[PromptText | None, Field(default=None, title="System prompt", description="The system text. It must evaluate to text.")]
    user: Annotated[PromptText | None, Field(default=None, title="User prompt", description="The user text. Evaluated once per llm command, before its tool loop, at the same moment as the system text. It must evaluate to text, a content part ({contentType: text|image}), or a list of them.")]
    scope: Annotated[PromptScope, Field(default=PromptScope.conversation, title="Scope", description="Who shares the prompt's history and how long it is kept. conversation and agent are kept equally long and differ in who shares the history. local lasts one run.")]
    doc: Annotated[str | None, Field(default=None, title="Documentation", description="What the prompt is for. Shown to Draft with AI in place of the prompt's text.")]

    @model_validator(mode="after")
    def require_text(self) -> Self:
        if not self.system and not self.user:
            raise ValueError("A prompt needs a system prompt, a user prompt, or both.")
        return self
