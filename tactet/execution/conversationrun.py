# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from __future__ import annotations

import asyncio
import copy
import math
from itertools import islice
from typing import TYPE_CHECKING, Any, ClassVar

from fastapi import Request
from pydantic import BaseModel
from tactet.common.enums import TraceType
from tactet.common.epoch import Epoch
from tactet.common.exceptions import ErrorFromCloudException, ShowMessage, error_message
from tactet.config.config import Config
from tactet.common.flowcontrol import CostLimitExceeded, HookRefused
from tactet.common.mylogger import MyLogger
from tactet.common.rest_call import RestCall
from tactet.common.sensitivestring import JsonValue, SensitiveString
from tactet.execution.agent_state import AgentOutput, AgentRun, ConversationState
from tactet.execution.agentexec import AgentExec, dollars
from tactet.execution.encryptor import Encryptor
from tactet.execution.hooks import Hooks
from tactet.execution.llmresponse import LlmResult, LlmTokens
from tactet.execution.prompts import Prompts
from tactet.execution.runref import RunRef
from tactet.execution.runtime import RuntimeState, Runtime
from tactet.execution.savedstate import saved_state_text
from tactet.execution.statenodes import Node
from tactet.execution.streamiter import StreamIter
from tactet.models.apimodels import ErrorResponseModel, ExecAgentResponseModel
from tactet.models.prompt import LlmResponseModel, ToolCalls
from tactet.models.schemaobjects import AgentExecResult

if TYPE_CHECKING:
    from tactet.execution.agent_executor import ExecResponse

class ExecStartResponseModel(BaseModel):
    convid: str | None = None
    userEmail: str
    configUpdatedAt: int = 0
    isValidationRun: bool = False

_MEMORY_TEXT_MAX = 2000
_MEMORY_AGENTS_MAX = 10
_MEMORY_DELETES_MAX = 25
_ERROR_MESSAGE_MAX = 2048
_PATH_MAX = 2048


class ConversationRun:
    def __init__(self, request: Request,
                 convid: str,
                 user_email: str,
                 stream_iter: StreamIter,
                 run_ref: RunRef | None,
                 runtime: RuntimeState,
                 agent_exec: AgentExec,
                 inputs: dict[str, Any],
                 conversation_state: ConversationState | None = None,
                 is_validation_run: bool = False,
                 transient: bool | None = None,
                 state_generation: int = 0) -> None:
        self.request = request
        self.convid = convid
        self.user_email = user_email
        self.stream_iter = stream_iter
        self.run_ref = run_ref
        self.runtime = runtime
        self.is_validation_run = is_validation_run
        self.transient = transient
        self.state_generation = state_generation
        self.conversation_state = conversation_state if conversation_state else ConversationState()

        runs = self.conversation_state.runs
        self.is_new_request = self.has_request(inputs)
        if runs and runs[-1].callstack and self.is_new_request:
            runs[-1].callstack = []
            runs[-1].localPrompts = None
            runs[-1].askInput = None
        if runs and runs[-1].callstack:
            last_run = runs[-1]
            last_run.askInput = None
            self.paused_agent_name: str | None = last_run.agentName
            self.paused_agent_version: int = last_run.agentVersion
            self.prev_state: list[Node] = last_run.callstack
            self.local_prompts: Prompts = last_run.localPrompts or Prompts()
            self.ask_answers: dict[str, Any] | None = inputs
            self.inputs: dict[str, Any] = last_run.inputs
        else:
            self.paused_agent_name = None
            self.paused_agent_version = 0
            self.prev_state = []
            self.local_prompts = Prompts()
            self.ask_answers = None
            self.inputs = inputs
        self.user_request: str = self.inputs.get("request", "")

        self.agent_exec = agent_exec
        self.agent_name = agent_exec.agent_name
        self.agent_version = agent_exec.agent_version
        self.output = AgentOutput(agentName=agent_exec.agent_name, agentTitle=agent_exec.agent_title)
        self.callstack: list[Node] = []
        self.state_text: str | None = None
        self.exec_start_time = 0

        self.llm_calls: list[LlmResult] = []
        self.llmCost: float = 0.0
        self.llmDuration: float = 0.0
        self.memories_add: dict[str, dict[str, str]] = {}
        self.memories_remove: dict[str, list[str]] = {}

    @classmethod
    async def create(cls, request: Request, item: ExecStartResponseModel, inputs: dict[str, JsonValue],
                     agent_exec: AgentExec, stream_iter: StreamIter, state: str | None = None,
                     run_ref: RunRef | None = None,
                     transient: bool | None = None, state_generation: int = 0) -> ConversationRun:
        runtime = Runtime.current()
        stream_iter.trace(lambda: f"Executing agent: {agent_exec.agent_title} ({agent_exec.agent_name})", TraceType.flow)
        conversation_state = None
        if state:
            plain = await Encryptor.decrypt(request, runtime, state)
            conversation_state = ConversationState.model_validate_json(plain)
        run = cls(request=request, convid=item.convid, user_email=item.userEmail,
                  stream_iter=stream_iter, run_ref=run_ref, runtime=runtime, agent_exec=agent_exec,
                  inputs=inputs, conversation_state=conversation_state,
                  is_validation_run=item.isValidationRun, transient=transient, state_generation=state_generation)
        return run

    @staticmethod
    def has_request(inputs: dict[str, Any]) -> bool:
        request = inputs.get("request")
        return isinstance(request, str) and bool(request.strip())

    @property
    def no_open_question(self) -> bool:
        return not self.is_new_request and (not self.prev_state or self.paused_agent_name != self.agent_name)

    @property
    def paused_on_older_version(self) -> bool:
        return (bool(self.prev_state) and not self.is_validation_run and self.paused_agent_name == self.agent_name
                and self.paused_agent_version != self.agent_version)

    def hook_args(self, **more: Any) -> dict[str, Any]:
        return {"convid": self.convid, "agentName": self.agent_name, "agentVersion": self.agent_version,
                "userEmail": self.user_email, "request": self.user_request, "inputs": copy.deepcopy(self.inputs),
                "isValidation": self.is_validation_run, **more}

    @staticmethod
    def hook_failure(e: Exception, output: AgentOutput) -> ExecResponse:
        from tactet.execution.agent_executor import ExecResponse
        message = e.message if isinstance(e, HookRefused) else error_message(e)
        return ExecResponse(result_code=AgentExecResult.errorInAgent, output=output,
                            error_message=message, user_message=message)

    async def execute(self) -> ExecAgentResponseModel:
        from tactet.execution.agent_executor import AgentExecutor, ExecResponse

        self.exec_start_time = Epoch.ms()
        try:
            await Hooks.call("onAgentStart", lambda: self.hook_args(
                isNewConversation=not self.conversation_state.runs, startFromAsk=bool(self.prev_state)))
        except Exception as e:
            return self.response(await self.record(await self.after_hooks(self.prepare_state(self.hook_failure(e, self.output)))))

        ae = AgentExecutor(run=self, agent_exec=self.agent_exec, inputs=self.inputs)
        try:
            async with asyncio.timeout(self.agent_exec.max_time):
                er = await ae.exec_agent()
        except HookRefused as e:
            er = self.hook_failure(e, self.output)
        except asyncio.TimeoutError:
            er = ExecResponse(result_code=AgentExecResult.timedOut,
                              error_message=f"Agent execution timed out after {self.agent_exec.max_time} "
                                            f"seconds, the time limit set for this agent.",
                              user_message=Config.user_message.timeLimit)

        self.callstack = ae.callstack
        return self.response(await self.record(await self.after_hooks(self.prepare_state(er))))

    def prepare_state(self, er: ExecResponse) -> ExecResponse:
        from tactet.execution.agent_executor import ExecResponse

        if er.result_code not in (AgentExecResult.success, AgentExecResult.ask):
            return er
        self.conversation_state.runs.append(AgentRun(inputs=self.inputs, agentName=self.agent_name,
                                                     agentVersion=self.agent_version, output=self.output,
                                                     execAt=Epoch.ms(), callstack=self.callstack,
                                                     localPrompts=self.local_prompts if self.callstack else None,
                                                     askInput=er.ask_input if self.callstack else None))
        try:
            self.state_text = saved_state_text(self.conversation_state)
        except ShowMessage as e:
            return ExecResponse(result_code=AgentExecResult.errorInAgent, output=self.output,
                                error_message=e.message(), user_message=e.user_message())
        return er

    async def after_hooks(self, er: ExecResponse) -> ExecResponse:
        if er.result_code in (AgentExecResult.success, AgentExecResult.ask):
            try:
                await Hooks.call("onAgentEnd", lambda: self.hook_args(
                    resultCode=str(er.result_code), endWithAsk=er.result_code == AgentExecResult.ask,
                    output=self.output.model_dump(mode="json")))
                return er
            except Exception as e:
                self.callstack = []
                return self.hook_failure(e, self.output)
        try:
            await Hooks.call("onAgentError", lambda: self.hook_args(
                resultCode=str(er.result_code), errorMessage=er.error_message, path=er.path))
        except Exception as e:
            er.error_message = er.user_message = error_message(e)
        return er

    async def record(self, er: ExecResponse) -> ExecResponse:
        from tactet.execution.agent_executor import ExecResponse

        try:
            await self.agent_executed(er)
        except ErrorFromCloudException as e:
            if e.status_code != 409:
                return self.not_recorded(er, e)
            MyLogger.warning(f"Agent {self.agent_name!r} ran in conversation {self.convid} while another run saved it, "
                             f"so its result was not saved")
            return ExecResponse(result_code=AgentExecResult.conversationChanged, error_message=e.detail, user_message=e.detail)
        except Exception as e:
            return self.not_recorded(er, e)
        return er

    def not_recorded(self, er: ExecResponse, e: Exception) -> ExecResponse:
        from tactet.execution.agent_executor import ExecResponse

        MyLogger.error(f"Could not record the execution of agent {self.agent_name!r} in conversation "
                       f"{self.convid}: {error_message(e)}")
        if er.result_code in (AgentExecResult.success, AgentExecResult.ask):
            return ExecResponse(result_code=AgentExecResult.callFailed, output=self.output,
                                error_message=f"The conversation could not be saved: {error_message(e)}",
                                user_message=Config.user_message.conversationNotSaved)
        return er

    def add_llm_result(self, profile: str, model: str, res: LlmResponseModel, start_time: int):
        llm_duration = Epoch.ms() - start_time
        self.llm_calls.append(LlmResult(
            profile=profile,
            model=model,
            tool_call=res.assistant is not None and isinstance(res.assistant.response, ToolCalls),
            input_tokens=LlmTokens(text=res.inputTextTokens, image=res.inputImageTokens),
            output_tokens=LlmTokens(text=res.outputTextTokens, image=res.outputImageTokens),
            duration=llm_duration
        ))
        llm_model = self.runtime.llm_options.get(profile).pricing
        # Configured prices are per million tokens (see ModelDetails in systemconfig.py).
        cost = math.sumprod((res.inputTextTokens, res.inputImageTokens, res.outputTextTokens, res.outputImageTokens),
                            (llm_model.inputText, llm_model.inputImage, llm_model.outputText, llm_model.outputImage)) / 1_000_000
        self.llmDuration += llm_duration
        self.llmCost += cost
        if self.llmCost > self.agent_exec.max_cost:
            raise CostLimitExceeded(f"Agent LLM cost exceeded the limit set per run for this agent: {dollars(self.agent_exec.max_cost)}",
                                    Config.user_message.costLimit)

    ENCRYPTED_TITLE_MAX: ClassVar[int] = 200

    @classmethod
    def conversation_title(cls, text: str) -> str:
        if len(text) <= cls.ENCRYPTED_TITLE_MAX:
            return text
        head = text[:cls.ENCRYPTED_TITLE_MAX]
        cut = head.rfind(" ")
        return head[:cut] if cut > 0 else head

    def remember(self, agent_name: str, label: str, text: str) -> None:
        if len(text) > _MEMORY_TEXT_MAX:
            MyLogger.warning(f"Memory {label!r} stored by agent {agent_name!r} is {len(text)} characters and was "
                             f"truncated to {_MEMORY_TEXT_MAX}.")
            text = text[:_MEMORY_TEXT_MAX]
        self.memories_add.setdefault(agent_name, {})[label] = text

    def forget(self, agent_name: str, labels: list[str]) -> None:
        remembered = self.memories_remove.setdefault(agent_name, [])
        remembered.extend(label for label in labels if label not in remembered)
        if len(remembered) > _MEMORY_DELETES_MAX:
            MyLogger.warning(f"Agent {agent_name!r} deleted {len(remembered)} memory labels in this run; only the first "
                             f"{_MEMORY_DELETES_MAX} are deleted: {', '.join(remembered[_MEMORY_DELETES_MAX:])} kept.")
            del remembered[_MEMORY_DELETES_MAX:]

    async def encrypted_memories(self, add: dict[str, dict[str, str]]) -> dict[str, dict[str, dict[str, str]]]:
        """The cloud embeds `text` and stores only `encrypted`, so each memory carries both."""
        return {agent: {label: {"text": text,
                                "encrypted": await Encryptor.encrypt(self.request, self.runtime, text)}
                        for label, text in labels.items()}
                for agent, labels in add.items()}

    @staticmethod
    def capped_memories(memories: dict[str, Any], what: str) -> dict[str, Any]:
        if len(memories) <= _MEMORY_AGENTS_MAX:
            return memories
        kept = dict(islice(memories.items(), _MEMORY_AGENTS_MAX))
        MyLogger.warning(f"{len(memories)} agents {what} memories in this run; only the first "
                         f"{_MEMORY_AGENTS_MAX} are kept: {', '.join(sorted(set(memories) - set(kept)))} dropped.")
        return kept

    async def agent_executed(self, res: ExecResponse):
        duration = Epoch.ms() - self.exec_start_time if self.exec_start_time else 0
        request_en = await Encryptor.encrypt(self.request, self.runtime, self.conversation_title(self.user_request))
        d = {
            "agentName": self.agent_name,
            "agentVersion": self.agent_version, # zero for validation runs
            "convid": self.convid,
            "request": request_en,
            "duration": duration,
            "resultCode": res.result_code,
            "errorMessage": SensitiveString.safe_text(res.error_message[:4 * _ERROR_MESSAGE_MAX], self.runtime.secrets.known())[:_ERROR_MESSAGE_MAX],
            "path": res.path[-_PATH_MAX:],
            "llmCost": self.llmCost,
            "llmDuration": self.llmDuration,
            "memories": {"add": await self.encrypted_memories(self.capped_memories(self.memories_add, "stored")),
                         "remove": self.capped_memories(self.memories_remove, "deleted")}
        }
        if self.transient is not None:
            d["transient"] = self.transient
        if self.state_text is not None and res.result_code in (AgentExecResult.success, AgentExecResult.ask):
            d["state"] = await Encryptor.encrypt(self.request, self.runtime, self.state_text)
            d["stateGeneration"] = self.state_generation
        await RestCall.call_method(self.request, "agentExecuted", d)

    def response(self, er: ExecResponse) -> ExecAgentResponseModel:
        title = f"{self.agent_exec.agent_title} ({self.agent_name})"
        if er.result_code == AgentExecResult.success:
            self.stream_iter.trace(lambda: f"Executed agent: {title} successfully", TraceType.flow)
            return ExecAgentResponseModel(convid=self.convid, agentName=self.agent_name, agentTitle=self.agent_exec.agent_title,
                                          resultCode=er.result_code, output=self.output)
        if er.result_code == AgentExecResult.ask:
            self.stream_iter.trace(lambda: f"Agent waiting for additional input: {title}", TraceType.flow)
            return ExecAgentResponseModel(convid=self.convid, agentName=self.agent_name, agentTitle=self.agent_exec.agent_title,
                                          resultCode=er.result_code, output=self.output, askInput=er.ask_input)
        if er.result_code == AgentExecResult.stopped:
            self.stream_iter.trace(lambda: f"Stopped agent: {title}", TraceType.flow)
            return ExecAgentResponseModel(success=False, convid=self.convid, agentName=self.agent_name, agentTitle=self.agent_exec.agent_title,
                                          resultCode=er.result_code, output=self.output,
                                          error=ErrorResponseModel(message=er.error_message) if er.error_message else None)
        if er.result_code == AgentExecResult.timedOut:
            self.stream_iter.progress(Config.user_message.agentTimedOut)
        else:
            self.stream_iter.progress(Config.user_message.agentFailed)
        user_facing = er.user_message if er.user_message and not self.is_validation_run else er.error_message
        convid = self.convid if er.result_code == AgentExecResult.conversationChanged else None
        return ExecAgentResponseModel(success=False, convid=convid, agentName=self.agent_name, agentTitle=self.agent_exec.agent_title, resultCode=er.result_code,
                                      error=ErrorResponseModel(message=user_facing, path=er.path) if user_facing else None)
