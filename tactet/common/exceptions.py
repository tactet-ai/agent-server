# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from abc import ABC
from typing import Any

from tactet.config.config import Config


class InitializationError(Exception):
    ...

class ErrorFromCloudException(Exception):
    def __init__(self, status_code: int, em: str, error_data: dict[str, Any] | None = None) -> None:
        self.status_code = status_code
        self.detail = em
        self.errorData = error_data

    def __str__(self) -> str:
        return self.detail


class ErrorInAgent(Exception, ABC):
    def __init__(self, m: str, user_m: str | None = None, path: str = "") -> None:
        self.m = m
        self.user_m = user_m
        self.path = path

    def message(self) -> str:
        return self.m

    def user_message(self) -> str:
        return self.user_m if self.user_m else self.default_user_message()

    def default_user_message(self) -> str:
        return Config.user_message.agentProblem

    def __str__(self) -> str:
        return self.message()

class ShowMessage(ErrorInAgent):
    ...

class LlmError(ShowMessage):
    def default_user_message(self) -> str:
        return Config.user_message.serviceRetry

    def message(self) -> str:
        return f"Error in LLM call: {super().message()}"


class RetryableLlmError(LlmError):
    ...


def error_message(e: BaseException) -> str:
    return str(e) or type(e).__name__
