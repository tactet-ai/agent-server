# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

import asyncio
import os
import re
import time

from tactet.common.exceptions import ShowMessage, error_message
from tactet.common.mylogger import MyLogger
from tactet.execution.hooks import Hooks
from tactet.models.systemconfig import AgentSecretsModel, SecretSource, SecretConversionOptions


class SecretsManager:

    def __init__(self, model: AgentSecretsModel):
        self._model = model
        self._values: dict[str, str] = {}
        self._missing: dict[str, str] = {}
        self._expires: float | None = 0
        self._refresh_lock = asyncio.Lock()

    def __getitem__(self, name: str) -> str:
        if name in self._values:
            return self._values[name]
        if name in self._missing:
            raise ShowMessage(self._missing[name])
        raise ShowMessage(f"Secret {name!r} is not declared in the secrets settings.")

    def report_missing(self) -> None:
        if not self._missing:
            return
        message = (f"These declared secrets were not found on this agent server, so agents cannot read "
                   f"them here: {', '.join(repr(name) for name in self._missing)}")
        if not self._model.requireOnEveryServer:
            MyLogger.info(message)
            return
        MyLogger.error(message)
        from tactet.common.rest_call import RestCall
        RestCall.report_error_once("Some declared secrets were not found on this agent server.")

    def names(self) -> list[str]:
        return list(self._model.names)

    def has(self, name: str) -> bool:
        return name in self._values

    def known(self) -> dict[str, str]:
        return dict(self._values)

    def missing(self) -> list[str]:
        return list(self._missing)

    async def load(self) -> None:
        values: dict[str, str] = {}
        missing: dict[str, str] = {}
        for name in self._model.names:
            try:
                values[name] = await self.fetch(name)
            except ShowMessage as e:
                missing[name] = e.message()
            except Exception as e:
                missing[name] = f"Secret {name!r} could not be read: {error_message(e)}"
        self._values, self._missing = values, missing
        minutes = self._model.cacheMinutes
        self._expires = None if minutes < 0 else time.monotonic() + minutes * 60

    async def refresh(self) -> None:
        if self._expires is not None and self._expires <= time.monotonic():
            async with self._refresh_lock:
                if self._expires is not None and self._expires <= time.monotonic():
                    await self.load()

    async def fetch(self, name: str) -> str:
        if self._model.secretSource == SecretSource.vault:
            if not Hooks.has("vault"):
                raise ShowMessage("Secrets are set to come from a vault, but the vault hook is not set up.")
            value = await Hooks.call("vault", lambda: {"name": name})
            if value is None:
                raise ShowMessage(f"Secret {name!r} not found")
            return str(value)
        return self._read_local(name)

    def _transformed(self, name: str) -> str:
        transform = self._model.transform
        if transform:
            if transform.match:
                name = re.sub(transform.match, transform.replace, name)
            match transform.convertTo:
                case SecretConversionOptions.lower:
                    name = name.lower()
                case SecretConversionOptions.upper:
                    name = name.upper()
        return name

    def _read_local(self, name: str) -> str:
        value = None
        match self._model.secretSource:
            case SecretSource.env:
                value = os.getenv(self._transformed(name))
            case SecretSource.file:
                path = self._transformed(name)
                if os.path.isfile(path):
                    with open(path) as f:
                        value = f.read().strip()
            case _:
                raise ShowMessage("Unexpected Secrets configuration. Please report this.")
        if value is None:
            raise ShowMessage(f"Secret {name!r} not found")
        return value
