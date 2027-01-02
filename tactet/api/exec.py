# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

import asyncio

from fastapi import APIRouter, Request
from pydantic import Field, JsonValue
from starlette.responses import StreamingResponse

from tactet.execution.conversationrun import ConversationRun, ExecStartResponseModel
from tactet.execution.hooks import Hooks
from tactet.common.rest_call import RestCall
from tactet.common.exceptions import ErrorFromCloudException, ErrorInAgent
from tactet.models.schemaobjects import AgentExecResult, AgentTitleModel
from tactet.execution.runtime import Runtime
from tactet.execution.streamiter import StreamIter, StreamAgentReturn
from tactet.execution.runref import RunRef
from tactet.models.apimodels import BaseResponseModel, ErrorResponseModel, ExecAgentResponseModel, \
    RequestModel, SearchText, ConvId, cloud_search_request
from tactet.common.exceptions import error_message
from tactet.config.config import Config
from tactet.common.mylogger import MyLogger
from tactet.models.configtypes import AgentName, TagFilter

exec_router = APIRouter(prefix="/api/exec", tags=["exec"])


class ExecuteAgentModel(RequestModel):
    agentName: AgentName
    convid: ConvId | None = None
    inputs: dict[str, JsonValue] = Field(default_factory=dict)
    stream: bool = False
    transient: bool | None = Field(default=None, title="Transient",
                                   description="Set to true for a conversation that is kept out of the user's conversation history "
                                               "and kept for a shorter time, or false for a normal one. When it is not sent, a new "
                                               "conversation is normal and an existing one keeps its current setting.")

class SearchModel(RequestModel):
    request: SearchText = Field(..., description="The user's request.")
    tag: TagFilter | None = Field(default=None, title="Filter tag",
                                  description="Search only agents with this tag. Leave it out, or set it to an empty string, to search every tag. A tag that is not one of the account's tags finds no agent.")

class SearchResponseModel(BaseResponseModel): # Sent straight to the UI
    agent: AgentTitleModel | None = Field(default=None,
                                          description="The agent that fits the request, or null when no agent fits.")

@exec_router.post("/search", response_model=SearchResponseModel, summary="Search for agents",
                  description="Finds the agent that fits the request, if one does.")
async def search(item: SearchModel, request: Request) -> SearchResponseModel:
    ret = await RestCall.passthrough_method(request, "search", {"request": cloud_search_request(item.request),
                                                                "tag": item.tag if item.tag is not None else ""})
    results = ret.get("searchResults") or []
    return SearchResponseModel(success=ret.get("success", True), agent=results[0] if results else None)


async def stop_when_client_leaves(stream_iter: StreamIter, run: asyncio.Task, run_ref: RunRef):
    try:
        async for chunk in stream_iter:
            yield chunk
    finally:
        if not run.done():
            run_ref.request_stop()


@exec_router.post("/execAgent", summary="Execute an agent",
                  description="Execute an agent. Agent responses can be streamed with stream=true.",
                  response_model=ExecAgentResponseModel,
                  responses={ 200: { "model": StreamAgentReturn } })
async def execAgent(item: ExecuteAgentModel, request: Request) -> StreamingResponse | ExecAgentResponseModel:
    if item.stream:
        iter1 = StreamIter()
        run_ref = RunRef()
        run = Runtime.track_task(asyncio.create_task(_exec_agent_internal(item, request, iter1, run_ref)))
        return StreamingResponse(
            stop_when_client_leaves(iter1, run, run_ref),
            media_type="application/x-ndjson",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
    else:
        iter1 = StreamIter(should_stream=False)
        return await _exec_agent_internal(item, request, iter1)


class HooksNotLoaded(Exception):
    pass


class UnknownConversation(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


async def _exec_agent_internal(item: ExecuteAgentModel, request: Request, iter1: StreamIter,
                            run_ref: RunRef | None = None) -> ExecAgentResponseModel:
    agent_name = item.agentName
    convid = item.convid
    runtime = None
    try:
        if Hooks.errors:
            raise HooksNotLoaded()
        if not convid and not ConversationRun.has_request(item.inputs):
            raise UnknownConversation(Config.user_message.noOpenQuestion)
        if convid:
            (state, generation), start_agent_response = await asyncio.gather(
                RestCall.get_state(request, convid),
                        RestCall.passthrough_method(request, "startAgentExec",
                                                    {"isNewConv": False, "agentName": agent_name}))
            if not state:
                raise UnknownConversation(Config.user_message.conversationExpired)
        else:
            state, generation = None, 0
            start_agent_response = await RestCall.passthrough_method(request, "startAgentExec",
                                                                {"isNewConv": True, "agentName": agent_name})
        srm = ExecStartResponseModel.model_validate(start_agent_response)
        if not srm.convid:
            srm.convid = convid
        runtime = await Runtime.start_agent_exec(request, srm.configUpdatedAt, srm.convid)

        agent_exec = await Runtime.get_agent(request, agent_name)
        run = await ConversationRun.create(request, srm, item.inputs, agent_exec, iter1, state, run_ref,
                                           item.transient, generation)
        if run.no_open_question:
            raise UnknownConversation(Config.user_message.noOpenQuestion)
        if run.paused_on_older_version:
            raise UnknownConversation(Config.user_message.agentUpdatedDuringAsk)
    except ErrorFromCloudException as e:
        rc = AgentExecResult.mustLogin.name if e.status_code == 401 else AgentExecResult.callFailed
        ret = ExecAgentResponseModel(success=False, resultCode=rc, error=ErrorResponseModel(message=e.detail))
        iter1.done_agent(ret)
        return ret
    except HooksNotLoaded:
        ret = ExecAgentResponseModel(success=False, resultCode=AgentExecResult.unexpected,
                                     error=ErrorResponseModel(message=Config.user_message.hooksNotLoaded))
        iter1.done_agent(ret)
        return ret
    except ErrorInAgent as e:
        MyLogger.error(f"Agent {agent_name!r} could not be loaded in conversation {convid or 'new'}: {e.message()}")
        ret = ExecAgentResponseModel(success=False, resultCode=AgentExecResult.errorInAgent,
                                     error=ErrorResponseModel(message=e.user_message()))
        iter1.done_agent(ret)
        return ret
    except UnknownConversation as e:
        ret = ExecAgentResponseModel(success=False, resultCode=AgentExecResult.unknownConversation, error=ErrorResponseModel(message=e.message))
        iter1.done_agent(ret)
        return ret
    except Exception as exc:
        MyLogger.error(f"Unexpected error executing the agent {agent_name!r} in conversation "
                       f"{convid or 'new'}: {type(exc).__name__}: {error_message(exc)}")
        ret = ExecAgentResponseModel(success=False, resultCode=AgentExecResult.unexpected, error=ErrorResponseModel(message=Config.user_message.systemIssue))
        iter1.done_agent(ret)
        return ret
    else:
        try:
            ret = await run.execute()
        except BaseException:
            iter1.done_agent(ExecAgentResponseModel(success=False, resultCode=AgentExecResult.unexpected,
                                                    error=ErrorResponseModel(message=Config.user_message.systemIssue)))
            raise
        iter1.done_agent(ret)
        return ret
    finally:
        if runtime:
            runtime.done(srm.convid)

