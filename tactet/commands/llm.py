# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from pydantic import JsonValue

from tactet.common.enums import AgentWords, TraceType
from tactet.common.exceptions import ShowMessage, LlmError, error_message
from tactet.config.config import Config
from tactet.common.flowcontrol import AgentDone, FailCommandException, AgentStopped, CostLimitExceeded
from tactet.common.sensitivestring import SensitiveString
from tactet.common.toolcallmethods import ToolCallMethods
from tactet.common.toolresponse import ToolResponse
from tactet.common.typechecker import ExpectedType
from tactet.execution.agent_executor import AgentExecutor, AskException, CommandExec, FunctionFrame, CommandInvocation
from tactet.execution.llmcall import LlmCall
from tactet.execution.llmresponse import LlmResponse
from tactet.execution.prompts import PromptHelper, user_parts
from tactet.execution.statenodes import LlmCommandNode
from tactet.mcpclient.mcp import Mcp
from tactet.models.agentexecmodel import CommandExecModel
from tactet.models.prompt import LlmRequestModel, AgentFunctionModel, AssistantResponse, ToolCalls, ToolResults, ToolResult, \
    ContentOutput, ToolChoiceModel, UserEntry, PromptModel
from tactet.models.schemaobjects import CommandName
from tactet.models.systemconfig import LlmModel



class LlmCommand(CommandExec):
    @staticmethod
    async def get_prompt_name(task: FunctionFrame, command: CommandExecModel, executor: AgentExecutor, command_ns: SimpleNamespace) -> str:
        name = executor.param(task, command, command_ns, AgentWords.prompt, ExpectedType.strt)
        if not name:
            raise ShowMessage(f"The {CommandName.llm} command must name a prompt.")
        if name not in executor.agent_prompts:
            raise ShowMessage(f"The prompt {name!r} does not exist. Add it to the agent's prompts.")
        return name

    @staticmethod
    async def get_mcp(task: FunctionFrame, executor: AgentExecutor, mcp_name: str, path: str) -> Mcp:
        async with executor.mcp_lock:
            mcp = executor.mcps.get(mcp_name)
            if not mcp:
                model = executor.runtime.mcp_servers.get(mcp_name)
                if not model:
                    raise ShowMessage(f"Unknown MCP server {mcp_name}")
                url = await executor.eval_expr(task, f"{path}.mcp.{mcp_name}.url", model.url, ExpectedType.strt)
                headers = await executor.eval_expr(task, f"{path}.mcp.{mcp_name}.headers", model.headers, ExpectedType.dictstrt)
                mcp = await Mcp.create(model, headers, executor.stream_iter, url, executor.secrets.known())
                executor.mcps[mcp_name] = mcp
            return mcp


    async def set_tools_and_tasks(self, function_exec: FunctionFrame, command: CommandExecModel, executor: AgentExecutor,
                                  llmreq: LlmRequestModel, profile: LlmModel, command_ns: SimpleNamespace, path: str)-> None:
        functions = executor.param(function_exec, command, command_ns, AgentWords.functions, ExpectedType.liststrt)
        mcp = executor.param(function_exec, command, command_ns, AgentWords.mcp, ExpectedType.liststrt)
        vendor_tools = executor.param(function_exec, command, command_ns, AgentWords.vendorTools, ExpectedType.listt)
        if functions or mcp or vendor_tools:
            if functions:
                for func in functions:
                    function = executor.agent.functions.get(func)
                    if not function:
                        raise LlmError(f"{func} is not a function in this agent.", Config.user_message.agentProblem)
                    if not function.description:
                        raise LlmError(f"Function {function.name} must provide a description to be included in the LLM tools list",
                           Config.user_message.agentProblem)
                    fpath = f"{path}.functions.{func}"
                    description = await executor.eval_expr(function_exec, f"{fpath}.description", function.description, ExpectedType.strt)
                    parameters = {}
                    for arg_name, arg in (function.args or {}).items():
                        arg_description = await executor.eval_expr(function_exec, f"{fpath}.args.{arg_name}.description",
                                                                   arg.description, ExpectedType.strt)
                        parameters[arg_name] = arg.model_copy(update={"description": arg_description or ""})
                    task_model = AgentFunctionModel(name=ToolCallMethods.function_name(function.name),
                                                    description=description,
                                                    parameters=parameters)
                    llmreq.agentFunctions.append(task_model)

            if mcp:
                for m in mcp:
                    prefix, _, suffix = m.partition(".")
                    if prefix:
                        mcp = await self.get_mcp(function_exec, executor, prefix, path)
                        if suffix:
                            tool = mcp.get_tool(suffix)
                            if tool:
                                llmreq.mcpTools.append(tool)
                            else:
                                raise ShowMessage(f"Unknown MCP tool {m}")
                        else:
                            tools = mcp.get_all_tools()
                            for tool in tools:
                                llmreq.mcpTools.append(tool)
                            executor.stream_iter.trace(lambda: f"Added all the tools from MCP {prefix}", TraceType.tool, path)

            if vendor_tools:
                for vendor_tool in vendor_tools:
                    llmreq.vendorTools.append(vendor_tool)

            if len(llmreq.mcpTools) + len(llmreq.agentFunctions) > profile.maxTools:
                raise ShowMessage(f"Too many tools used in agent {executor.agent_name}. Max allowed is {profile.maxTools} in the LLM profile.")

    @staticmethod
    async def execute_task(executor: AgentExecutor, task_name: str, arg_values: dict[str, JsonValue],
                           replay_index: int = -1) -> ToolResponse:
        try:
            resp = await executor.exec_function(task_name, arg_values, replay_index)
            if isinstance(resp, ToolResponse):
                return resp
            elif isinstance(resp, dict):
                try:
                    json.dumps(resp)
                    return ToolResponse(success=True, response=resp)
                except (TypeError, ValueError):
                    executor.stream_iter.trace(lambda: f"Tool {task_name!r} returned a value that is not JSON. "
                                                       f"It is sent to the LLM as text, so its structure is lost.", TraceType.error)
            return ToolResponse(success=True, response={ "result": str(resp) })
        except (AgentStopped, CostLimitExceeded, AskException, FailCommandException):
            raise
        except AgentDone:
            raise ShowMessage(f"{CommandName.end} command is not allowed inside tool calls.")
        except Exception as e:
            return ToolResponse(success=False, recoverable=False, error_message=error_message(e))


    def params_kept_for_resume(self, command: CommandExecModel) -> list[str]:
        return list(command.params)

    async def exec_command(self, inv: CommandInvocation, executor: AgentExecutor) -> Any:
        function, command, command_ns, path, replay_index = inv.frame, inv.command, inv.command_ns, inv.path, inv.replay_index
        node = executor.get_node(replay_index, LlmCommandNode)
        if node:
            replay_index += 1
        prompt_name = await self.get_prompt_name(function, command, executor, command_ns)
        stream_output = executor.param(function, command, command_ns, AgentWords.streamOutput, ExpectedType.boolt)
        llm_name = executor.param(function, command, command_ns, AgentWords.profile, ExpectedType.strt)
        timeout = executor.param(function, command, command_ns,AgentWords.timeout, ExpectedType.intt)
        max_tool_call_loops = executor.param(function, command, command_ns, AgentWords.maxToolCallLoops, ExpectedType.intt)
        output_format = executor.param(function, command, command_ns, AgentWords.outputFormat, ExpectedType.strt)

        meta = executor.agent_prompts[prompt_name]
        with PromptHelper(executor.prompt_store(meta.scope), prompt_name) as prompt_helper:
            prompt = prompt_helper.prompt

            tool_call_count = node.toolCallCount if node else 0
            got_asst_response = False
            if node:
                prompt.system = node.systemPrompt
                prompt.elements[:] = node.elements
                nof_prompt_elements = node.elementCount
            else:
                nof_prompt_elements = len(prompt.elements)
            user_empty = False
            try:
                if not node:
                    meta_path = f"{AgentWords.prompts}.{prompt_name}"
                    system = await executor.eval_expr(function, path, meta.system, ExpectedType.strt, f"{meta_path}.{AgentWords.system}")
                    user = await executor.eval_expr(function, path, meta.user, ExpectedType.anyt, f"{meta_path}.{AgentWords.user}")
                    parts = user_parts(user, f"{meta_path}.{AgentWords.user}") if user is not None else []
                    user_empty = not parts
                    if meta.system is not None:
                        prompt_helper.set_system(system)
                    prompt_helper.add_user(parts)
                    executor.stream_iter.trace(lambda: f"Prompt {prompt_name!r} ({meta.scope})"
                                                       + (f", system = {SensitiveString.safe_text(system, executor.secrets.known())[:500]!r}" if meta.system is not None else "")
                                                       + (f", user = {SensitiveString.safe_text(user, executor.secrets.known())[:500]!r}" if user else ""), TraceType.input, path)
                llmreq: LlmRequestModel = LlmRequestModel(prompt=prompt)
                context = LlmCall.get_context(executor, llm_name)
                model_config = context.llm
                await self.set_tools_and_tasks(function, command, executor, llmreq, model_config, command_ns, path)
                if user_empty and (not prompt.elements or not (llmreq.agentFunctions or llmreq.mcpTools or llmreq.vendorTools)):
                    raise ShowMessage(f"The user value of the prompt {prompt_name!r} is empty.")
                if output_format == AgentWords.structured and (llmreq.agentFunctions or llmreq.mcpTools):
                    llmreq.toolChoice = ToolChoiceModel(type="any")
                await LlmCall.configure(function, executor, llmreq, context, llm_name, path)

                while tool_call_count < max_tool_call_loops:
                    if node:
                        asst = node.elements[-1]
                        if not isinstance(asst, AssistantResponse) or not isinstance(asst.response, ToolCalls):
                            raise ShowMessage("Unexpected type error in accepting user's responses.")
                        executor.stream_iter.trace(lambda: "Continuing the tool calls the LLM had already returned", TraceType.flow, inv.path)
                        tool_replay_index = replay_index
                    else:
                        llmres = await LlmCall.send(executor, llmreq, context, llm_name, timeout, inv.path)
                        asst = llmres.assistant
                        prompt_helper.add_assistant(asst)
                        tool_replay_index = -1

                    if isinstance(asst.response, ToolCalls):
                        if not node and output_format == AgentWords.structured:
                            return LlmResponse(llmres).get_tool_calls()
                        trs = ToolResults(responses=[])
                        tool_succeeded = True
                        tool_names = []
                        for tool in asst.response.tools:
                            prefix, tool_name = ToolCallMethods.retrieve_name(tool.name) # LLM will be given "_" and not a "."
                            parsed_args = ToolCallMethods.get_tool_args(tool.args)
                            if not parsed_args:
                                executor.stream_iter.trace(lambda: f"LLM returned invalid or empty JSON arguments for tool {tool_name!r}", TraceType.error, inv.path)

                            if prefix == AgentWords.function:
                                executor.stream_iter.trace(lambda: f"Function {tool_name} with args {json.dumps(SensitiveString.safe_json(parsed_args, executor.secrets.known()), indent=2)}", TraceType.tool, inv.path)
                                if tool_name not in executor.agent.functions:
                                    raise ShowMessage(f"LLM returned an unknown function in the agent for tool call: {tool_name}")
                                tool_names.append((prefix, tool_name, parsed_args, None))
                            elif prefix == AgentWords.mcp:
                                prefix, tool_name = Mcp.get_split_name(tool_name)
                                executor.stream_iter.trace(lambda: f"MCP tool {prefix}.{tool_name} with args {json.dumps(SensitiveString.safe_json(parsed_args, executor.secrets.known()), indent=2)}", TraceType.tool, inv.path)
                                mcp = executor.mcps.get(prefix)
                                if not mcp:
                                    raise ShowMessage(f"Unexpected MCP call from LLM: {prefix}")
                                tool_names.append((prefix, tool_name, parsed_args, mcp))
                            else:
                                raise ShowMessage(f"Unexpected tool call type returned from LLM: {prefix}")

                        responses: list[ToolResponse] = list(node.responses) if node else []
                        node = None
                        for i in range(len(responses), len(tool_names)):
                            prefix, tool_name, parsed_args, mcp = tool_names[i]
                            if mcp:
                                response = await mcp.call_tool(tool_name, parsed_args, executor.stream_iter, executor.secrets.known())
                            else:
                                try:
                                    response = await self.execute_task(executor, tool_name, parsed_args, tool_replay_index)
                                except AskException as e:
                                    e.append(LlmCommandNode(elements=list(prompt.elements), systemPrompt=prompt.system,
                                                            elementCount=nof_prompt_elements,
                                                            toolCallCount=tool_call_count, responses=responses))
                                    raise
                            tool_replay_index = -1
                            if not response.success and not response.recoverable:
                                raise ShowMessage(response.error_message)
                            responses.append(response) # For now, tool calling is serial

                        for i, tool_response in enumerate(responses):
                            tool = asst.response.tools[i]
                            prefix, tool_name, _args, _mcp = tool_names[i]

                            executor.stream_iter.trace(lambda: f"Call to {prefix} {tool_name} {"succeeded" if tool_response.success else "failed"} with the "
                                                               f"response: {json.dumps(SensitiveString.safe_json(tool_response.response, executor.secrets.known()), indent=2) if tool_response.success else SensitiveString.safe_text(tool_response.error_message, executor.secrets.known())}", TraceType.tool, inv.path)
                            tool_succeeded &= tool_response.success
                            if tool_response.success:
                                trs.responses.append(ToolResult(id=tool.id, name=tool.name, result=tool_response.response or {}))
                            else:
                                trs.responses.append(ToolResult(id=tool.id, name=tool.name, result={ "error": tool_response.error_message }, isError=True))
                        prompt_helper.add_tools(trs)
                        if not tool_succeeded:
                            prompt_helper.add_user(context.llm.toolErrorPrompt)
                        tool_call_count += 1
                    elif isinstance(asst.response, ContentOutput):
                        got_asst_response = True
                        self.drop_tool_calls(prompt, nof_prompt_elements)
                        executor.stream_iter.trace(lambda: f"LLM returned content: {SensitiveString.safe_text(asst.response.model_dump_json(indent=2, exclude_none=True), executor.secrets.known())}", TraceType.output, inv.path)
                        if stream_output:
                            executor.add_output_part(LlmResponse(llmres))
                        return LlmResponse(llmres).get_text()

                raise ShowMessage(f"The LLM was still calling tools after {max_tool_call_loops} rounds, the limit set by maxToolCallLoops.")
            finally:
                if not got_asst_response:
                    while nof_prompt_elements and isinstance(prompt.elements[nof_prompt_elements - 1], UserEntry):
                        nof_prompt_elements -= 1
                    del prompt.elements[nof_prompt_elements:]

    @staticmethod
    def drop_tool_calls(prompt: PromptModel, start: int) -> None:
        added = prompt.elements[start:]
        first = next((i for i, e in enumerate(added)
                      if isinstance(e, AssistantResponse) and isinstance(e.response, ToolCalls)), None)
        if first is not None:
            del prompt.elements[start + first:-1]
