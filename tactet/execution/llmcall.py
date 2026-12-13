# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

from fastapi import Request
from httpx import AsyncClient, Response

from tactet.execution.hooks import Hooks
from tactet.common.enums import TraceType
from tactet.common.epoch import Epoch
from tactet.common.exceptions import ShowMessage, LlmError, RetryableLlmError, error_message
from tactet.common.mtimeout import m_timeout
from tactet.common.mylogger import MyLogger
from tactet.common.sensitivestring import SensitiveString
from tactet.common.toolcallmethods import ToolCallMethods
from tactet.common.typechecker import ExpectedType
from tactet.common.urlquery import split_query
from tactet.execution.agent_executor import AgentExecutor, FunctionFrame
from tactet.llm.llmcontext import LlmContext
from tactet.llm.schemabuilder import SchemaBuilder
from tactet.models.prompt import LlmRequestModel, ToolCalls, LlmResponseModel
from tactet.models.systemconfig import LlmModel


_RETRY_BACKOFF_SECONDS = 1


class LlmCall:
    @staticmethod
    async def set_dynamic_config(task: FunctionFrame, executor: AgentExecutor, llmreq: LlmRequestModel,
                                 model_config: LlmModel, llm_name: str, path: str):
        llmreq.model = model_config.model
        llmreq.retries = model_config.retries
        llmreq.maxTokens = model_config.maxTokens

        await executor.secrets.prefetch(model_config.secretsUsed)
        url = await executor.eval_expr(task, f"{path}.profile.{llm_name}.url", model_config.url, ExpectedType.strt)
        llmreq.url, url_params = split_query(url)
        llmreq.headers = await executor.eval_expr(task, f"{path}.profile.{llm_name}.headers", model_config.headers, ExpectedType.dictstrt)
        query_params = await executor.eval_expr(task, f"{path}.profile.{llm_name}.queryParams", model_config.queryParams, ExpectedType.dictstrt)
        llmreq.queryParams = {**url_params, **query_params}
        llmreq.additionalParams = await executor.eval_expr(task, f"{path}.profile.{llm_name}.additionalParams", model_config.additionalParams, ExpectedType.dictstrt)


    @staticmethod
    def get_context(executor: AgentExecutor, llm_name: str) -> LlmContext:
        context = executor.runtime.llm_connections.contexts.get(llm_name)
        if not context:
            raise ShowMessage(f"Could not find LLM profile {llm_name}")
        return context

    @classmethod
    async def configure(cls, task: FunctionFrame, executor: AgentExecutor, llmreq: LlmRequestModel, context: LlmContext,
                        llm_name: str, path: str) -> None:
        await cls.set_dynamic_config(task, executor, llmreq, context.llm, llm_name, path)
        if llmreq.toolChoice and llmreq.toolChoice.type == "any":
            problem = context.adapter.forced_tool_choice_problem(llmreq)
            if problem:
                raise ShowMessage(f"Structured output cannot be used with the profile {llm_name!r}: {problem}")

    @classmethod
    async def send(cls, executor: AgentExecutor, llmreq: LlmRequestModel, context: LlmContext, llm_name: str,
                   timeout: float | None, path: str) -> LlmResponseModel:
        executor.stream_iter.trace(lambda: f"Calling LLM, request = {json.dumps(SensitiveString.safe_dict(llmreq.model_dump(), executor.secrets.known()), indent=2)}", TraceType.input, path)
        def hook_args(**more: Any) -> dict[str, Any]:
            return {"convid": executor.convid, "agentName": executor.agent_name,
                    "userEmail": executor.user_email, "profile": llm_name,
                    "isValidation": executor.run.is_validation_run, **more}
        await Hooks.guard("beforeLlmCall", lambda: hook_args(request=llmreq.model_dump(mode="json")))
        llmres = await cls.call_llm(executor.request, llmreq, context,
                                    executor.runtime.network.get_pool(context.llm.connectionPoolName),
                                    executor.agent_name, executor.agent_version,
                                    executor.convid, timeout,
                                    lambda res, start: executor.add_llm_result(llm_name, llmreq.model, res, start))
        await Hooks.guard("afterLlmCall", lambda: hook_args(response=llmres.model_dump(mode="json")))
        executor.stream_iter.trace(lambda: f"LLM call completed. LLM tokens: "
                                   f"input text tokens = {llmres.inputTextTokens}, "
                                   f"input image tokens = {llmres.inputImageTokens}, "
                                   f"output text tokens = {llmres.outputTextTokens}, "
                                   f"output image tokens = {llmres.outputImageTokens}", TraceType.output, path)
        return llmres

    @classmethod
    async def call_llm(
            cls,
            request: Request,
            req: LlmRequestModel,
            context: LlmContext,
            client: AsyncClient,
            agent_name: str,
            agent_version: int,
            convid: str,
            timeout: float | None,
            charge: Callable[[LlmResponseModel, int], None],
    ) -> LlmResponseModel:
        attempts = max(1, req.retries + 1)

        llm_response: LlmResponseModel | None = None
        js = context.adapter.process_request(req)

        for attempt in range(attempts):
            is_last_attempt = attempt == attempts - 1

            try:
                start_time = Epoch.ms()
                response = await cls._send_llm_request(context, client, req, js, timeout)
                llm_response = cls._read_llm_response(context, req, response)
                charge(llm_response, start_time)
                problem = cls._structured_args_problem(req, llm_response)
                if problem:
                    llm_response.did_succeed = False
                    llm_response.should_retry = True
                    llm_response.failure_reason = problem

                if llm_response.did_succeed:
                    return llm_response

                if not llm_response.should_retry:
                    break

            except RetryableLlmError:
                if is_last_attempt:
                    raise
                await asyncio.sleep(_RETRY_BACKOFF_SECONDS * (attempt + 1))

            if is_last_attempt:
                break

        failure_reason = llm_response.failure_reason if llm_response else "No response received."
        raise LlmError(
            f"LLM call to {context.llm.name} ({req.model}) failed. "
            f"LLM gave this failure reason: {failure_reason}"
        )


    @staticmethod
    def _structured_args_problem(req: LlmRequestModel, llm_response: LlmResponseModel) -> str:
        asst = llm_response.assistant
        if not req.toolChoice or req.toolChoice.type not in ("any", "tool") or not asst or not isinstance(asst.response, ToolCalls):
            return ""
        schemas: dict[str, Any] = {tool.name: tool.parameters for tool in req.mcpTools}
        schemas.update({task.name: SchemaBuilder.build(task.name, task.parameters) for task in req.agentFunctions})
        for call in asst.response.tools:
            schema = schemas.get(call.name)
            args = ToolCallMethods.get_tool_args(call.args)
            if not isinstance(schema, dict) or not isinstance(schema.get("required"), list):
                continue
            missing = [arg for arg in schema["required"] if not isinstance(args, dict) or arg not in args]
            if missing:
                _, name = ToolCallMethods.retrieve_name(call.name)
                return f"Required arguments missing in the call to {name}: {', '.join(map(str, missing))}"
        return ""


    @classmethod
    async def _send_llm_request(
            cls,
            context: LlmContext,
            client: AsyncClient,
            req: LlmRequestModel,
            js: dict[str, Any],
            timeout: float | None,
    ):
        try:
            async with m_timeout(timeout):
                return await client.post(req.url, headers=req.headers, params=req.queryParams, json=js)

        except TimeoutError:
            raise RetryableLlmError(
                f"LLM call to {context.llm.name} ({req.model}) failed. "
                f"Timed out after {timeout} seconds."
            )

        except Exception as ex:
            message = f"LLM call to {context.llm.name} ({req.model}) failed. Transport error - {error_message(ex)}"
            MyLogger.error(message)
            from tactet.common.rest_call import RestCall
            RestCall.report_error_once("An LLM call could not connect.")
            raise RetryableLlmError(message)


    @classmethod
    def _read_llm_response(
            cls,
            context: LlmContext,
            req: LlmRequestModel,
            response: Response,
    ) -> LlmResponseModel:
        if response.status_code != 200:
            error_class = RetryableLlmError if response.status_code == 429 or response.status_code >= 500 else LlmError
            raise error_class(
                f"LLM call to {context.llm.name} ({req.model}) failed. "
                f"Error message from the LLM: {cls._read_llm_error(context, req, response)}"
            )

        try:
            return context.adapter.process_response(req, response.json())
        except LlmError:
            raise  # preserve the adapter's specific failure reason
        except Exception:
            raise LlmError(
                f"LLM call to {context.llm.name} ({req.model}) failed. "
                f"Unexpected message from the LLM: {response.text}"
            )


    @classmethod
    def _read_llm_error(cls, context: LlmContext, req: LlmRequestModel, response: Response) -> str:
        try:
            body = response.json()
            if not isinstance(body, dict):
                raise ValueError("not a JSON object")
            return context.adapter.get_error(req, body)
        except ValueError:
            return f"HTTP {response.status_code}: {response.text[:500]}"
