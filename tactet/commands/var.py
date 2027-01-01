# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from __future__ import annotations


from pydantic import JsonValue

from tactet.common.enums import TraceType
from tactet.common.sensitivestring import SensitiveString
from tactet.execution.agent_executor import AgentExecutor, CommandExec, CommandInvocation


class VarCommand(CommandExec):
    async def exec_command(self, inv: CommandInvocation, executor: AgentExecutor) -> JsonValue:
        function, command, path = inv.frame, inv.command, inv.path
        vallist = command.get_vars()
        assigned = []
        for aval in vallist:
            value = await executor.set_variable(function, aval, path)
            assigned.append((aval, value))
        executor.stream_iter.trace(lambda: "Set " + ", ".join(
            f"{aval.pn()} = {str(SensitiveString.safe_json({aval.name: value}, executor.secrets.known())[aval.name])[:200]}"
            for aval, value in assigned), TraceType.output, inv.path)

