# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

import asyncio
from typing import Annotated, Any, Self

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, JsonValue, model_validator
from starlette.responses import StreamingResponse

from tactet.api.admin import api_connection_pool_names
from tactet.api.exec import stop_when_client_leaves
from tactet.config.config import Config
from tactet.common.enums import TraceType
from tactet.common.rest_call import RestCall
from tactet.common.exceptions import ErrorFromCloudException, ShowMessage, error_message
from tactet.common.sensitivestring import SensitiveString
from tactet.execution.agentexec import AgentExec
from tactet.execution.encryptor import Encryptor
from tactet.execution.hooks import Hooks
from tactet.execution.conversationrun import ConversationRun, ExecStartResponseModel
from tactet.execution.runref import RunRef
from tactet.execution.runtime import Runtime, RuntimeState
from tactet.execution.streamiter import StreamIter, StreamDraftReturn
from tactet.models.configtypes import AgentName, AgentTag, AgentMaxTime, AgentMaxCost, SafeName, GroupName
from tactet.models.promptmodels import AgentPromptModel
from tactet.models.apimodels import AgentTitle, BaseResponseModel, \
    DraftResponseModel, EmptyRequestModel, ErrorResponseModel, PagedRequestModel, ReportWindow, RequestModel, DocsQuestion, \
    ValidateDraftResponseModel
from tactet.models.schemaobjects import AgentExecResult, AgentType, DescriptorModel, UpdateDescriptorModel, \
    AuditEntryType, ValidationResult, ValidationResults, ValidationResultType

dev_router = APIRouter(prefix="/api/dev", tags=["dev"])


def _check_code_length(code: AgentType | None) -> None:
    if code and len(code) > Runtime.current().compile_options.agentMaxLength:
        raise ShowMessage(f"Agent code can be at most {Runtime.current().compile_options.agentMaxLength} characters, including comments.")


_MAX_ENCRYPTED_CONST = 50_000


async def _encrypt_const(request: Request, dump: dict) -> dict:
    if dump.get("const"):
        encrypted = await Encryptor.encrypt_str(request, dump["const"])
        if len(encrypted) > _MAX_ENCRYPTED_CONST:
            raise ShowMessage(f"The const is too long. Encrypted, it is {len(encrypted):,} characters, over the "
                              f"{_MAX_ENCRYPTED_CONST:,} that can be stored. Encryption adds about a third, more "
                              f"for characters outside ASCII.")
        dump["const"] = encrypted
    return dump


async def _decrypt_const(request: Request, ret: dict[str, Any]) -> None:
    const = ret.get("const")
    ret["const"] = ""
    if isinstance(const, str) and const:
        try:
            ret["const"] = await Encryptor.decrypt_str(request, const)
        except Exception as e:
            ret["constError"] = f"The stored const could not be decrypted: {error_message(e)}"


# ----- request models shared by several endpoints -----

_AgentCode = Annotated[AgentType, Field(min_length=24, max_length=20480)]


class AgentNameModel(RequestModel):
    agentName: AgentName


class DraftidModel(RequestModel):
    draftid: str


# ----- item / response models owned by this router -----

class DraftItemModel(BaseModel):
    draftid: str = Field(..., title="Draft ID", description="Unique identifier of the draft within this account, for this user. For a draft of an existing agent this is the agent name.")
    draftName: str = Field(default="", title="Name", description="Name the agent will take when this draft is published.")
    agentTitle: str = Field(default="", title="Title", description="Title of the agent (draft)")
    agentTag: str = Field(default="", title="Agent tag", description="Agent tag used to filter searches.")
    draftUpdatedAt: int = Field(default=0, title="Last modified", description="Last time the draft was updated in epoch milliseconds.", json_schema_extra={"format": "int64"})
    isNewDraft: bool = Field(default=False, description="Whether the draft is for a new agent or existing one.")
    draftCompilationValidated: bool = Field(default=False, description="Whether the draft definition compiles and passed the security checks.")
    draftExecutionValidated: bool = Field(default=False, description="Whether the draft ran successfully against its validation request.")


class GetAllDraftsResponseModel(BaseResponseModel):
    drafts: list[DraftItemModel] = Field(..., description="List of agent drafts by this user. Drafts cannot be seen by other users.")
    nextCursor: str | None = Field(default=None, description="Opaque cursor to fetch the next page; pass it back as nextCursor. Null when there are no more results.")


class AgentItemModel(BaseModel):
    agentName: str = Field(..., title="Name", description="Name of the agent.")
    agentTitle: str = Field(..., title="Title", description="Title of the agent.")
    agentTag: str = Field(..., title="Agent tag", description="Agent tag used to filter searches.")
    groups: list[GroupName] = Field(default_factory=list, title="Groups", description="The groups whose end users can find and run this agent. ['*'] means it is open to everyone. Developers and above are not limited by groups.")
    agentVersion: int = Field(..., title="Last updated at", description="Last time the agent code was updated in epoch milliseconds.", json_schema_extra={"format": "int64"})
    lastUpdatedByEmail: str = Field(..., title="Email", description="Email of the user who last published the agent.")
    lastUpdatedByName: str = Field(..., title="Last updated by", description="Name of the user who last published the agent.")
    isIndexed: bool = Field(False, title="Is Indexed", description="Whether the agent has been indexed in the search engine.")


class GetAllAgentsResponseModel(BaseResponseModel):
    agents: list[AgentItemModel] = Field(..., description="List of agents in the system.")
    nextCursor: str | None = Field(default=None, description="Opaque cursor to fetch the next page; pass it back as nextCursor. Null when there are no more results.")


class AgentResponseModel(BaseResponseModel):
    agentName: str = Field(..., description="Name of the agent")
    agentTitle: str = Field(..., description="Title of the agent.")
    agentTag: str = Field(..., title="Agent tag", description="Agent tag used to filter searches.")
    groups: list[GroupName] = Field(default_factory=list, title="Groups", description="The groups whose end users can find and run this agent. ['*'] means it is open to everyone. Developers and above are not limited by groups.")
    agentCode: AgentType = Field(..., description="The agent code as written, including comments.")
    agentPrompts: dict[str, AgentPromptModel] = Field(default_factory=dict, title="Prompts", description="The agent's prompts, by name. They are not versioned: a past version is returned without them.")
    hasPastVersions: bool = Field(..., description="Whether this agent has past versions that are still kept. How long a past version is kept depends on the account's plan.")
    lastUpdatedByName: str = Field(..., description="Name of the user who last published the agent.")
    lastUpdatedByEmail: str = Field(..., description="Email of the user who last published the agent.")
    agentVersion: int = Field(..., description="Agent version in epoch milliseconds.", json_schema_extra={"format": "int64"})
    isIndexed: bool = Field(False, title="Is Indexed", description="Whether the agent has been indexed in the search engine.")
    isLocked: bool = Field(False, title="Is Locked", description="Whether the agent is locked because a change to it is in progress: indexing, a publish, a delete, or an update to its title, tag, groups or run limits.")
    memoryLabels: list[str] = Field(default_factory=list, title="Memory labels",
                                    description="The labels this agent stores memories under. Deleting the agent deletes every user's memories under these labels.")
    descriptor: DescriptorModel = Field(default_factory=DescriptorModel, title="Descriptor", description="What the agent does, which is what a search matches a user's request against. Empty when the agent has no descriptor.")
    maxTime: int | None = Field(default=None, title="Max run time (seconds)", description="Seconds a run of this agent may take before it is stopped.")
    maxCost: float | None = Field(default=None, title="Max LLM cost per run (US dollars)", description="US dollars of LLM spend a run of this agent may reach before it is stopped.")
    const: str = Field(default="", title="Const", description="The agent's const as a plaintext JSON object string, decrypted for the editor. Empty when unset. Exposed to the agent as the read-only 'const' namespace.")
    constError: str = Field(default="", exclude_if=lambda value: not value, title="Const error", description="Set when the stored const could not be decrypted, with the reason. const is then empty, and saving a const replaces the stored one.")
    lastChanged: int | None = Field(default=None, title="Last changed", description="When anything an agent server uses about this agent last changed - its definition, title, groups, run limits, prompts or const - in epoch milliseconds. A tag change does not move it.", json_schema_extra={"format": "int64"})
    descriptorVersion: int = Field(default=0, title="Descriptor version", description="Version of the descriptor, in epoch milliseconds. Send it back with publishDescriptor. It is 0 when the agent has no descriptor.", json_schema_extra={"format": "int64"})
    lastDescriptorUpdatedByName: str | None = Field(default=None, title="Descriptor last updated by", description="Name of the user who last updated the descriptor.")
    lastDescriptorUpdatedByEmail: str | None = Field(default=None, title="Descriptor last updated by email", description="Email of the user who last updated the descriptor.")


class PastVersionModel(BaseModel):
    lastUpdatedByName: str = Field(..., description="Name of the user who updated this version.")
    lastUpdatedByEmail: str = Field(..., description="Email of the user who updated this version.")
    pastVersion: int = Field(..., description="Version in epoch milliseconds.", json_schema_extra={"format": "int64"})


class PastVersionsResponseModel(BaseResponseModel):
    pastVersions: list[PastVersionModel] = Field(..., description="The past versions that are still kept. How long a past version is kept depends on the account's plan.")


# ----- drafts -----

class CreateNewDraftResponseModel(BaseResponseModel):
    draftid: str = Field(default="", description="Identifier of the draft just created. Pass it to every other draft call.")
    draft: DraftItemModel


@dev_router.post("/createNewDraft", response_model=CreateNewDraftResponseModel, summary="Create a draft for a new agent", description="Creates a draft for a new agent with a placeholder definition and returns its draftid. The agent's name is chosen later through saveDraftNew.")
async def createNewDraft(item: EmptyRequestModel, request: Request) -> CreateNewDraftResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return CreateNewDraftResponseModel.model_validate(ret)


class CreateDraftFromAgentResponseModel(BaseResponseModel):
    draftid: str = Field(default="", description="Identifier of the draft, which for a draft of an existing agent is the agent name.")


@dev_router.post("/createDraftFromAgent", response_model=CreateDraftFromAgentResponseModel, summary="Create a draft for an existing agent", description="Creates a draft to make changes to an existing agent, and returns its draftid (the agent name). Succeeds whether the draft was created or already existed.")
async def createDraftFromAgent(item: AgentNameModel, request: Request) -> CreateDraftFromAgentResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return CreateDraftFromAgentResponseModel.model_validate(ret)


class SaveDraftNewModel(RequestModel):
    draftid: str = Field(..., description="Draft to update.")
    draftName: AgentName | None = Field(default=None, description="Name the agent will take when published. Omit to leave unchanged.")
    agentTitle: AgentTitle | None = Field(default=None, description="Omit to leave unchanged.")
    agentTag: AgentTag | None = Field(default=None, description="Omit to leave unchanged.")
    groups: list[GroupName] | None = Field(default=None, description="The groups the published agent will be open to. '*' means everyone. Omit to leave unchanged; an empty list lets validation fill it with the groups the draft's profiles share.")
    agentCode: _AgentCode | None = Field(default=None, description="Omit to leave unchanged.")
    validationRequest: str | None = Field(default=None, max_length=2000, description="Omit to leave unchanged.")
    usedProfiles: dict[str, list[str]] | None = Field(default=None, description="The configuration profiles this draft would use, as profile type to names. It is a hint for writing the agent, and can go out of date as the draft is edited. Omit to leave unchanged.")
    maxTime: AgentMaxTime | None = Field(default=None, description="Seconds a run of this agent may take before it is stopped. Omit to leave unchanged.")
    maxCost: AgentMaxCost | None = Field(default=None, description="US dollars of LLM spend a run of this agent may reach before it is stopped. Omit to leave unchanged.")
    agentPrompts: dict[SafeName, AgentPromptModel] | None = Field(default=None, description="The agent's prompts, by name. Each llm command names one of them. This replaces all of the draft's prompts. Omit to leave unchanged.")
    const: str | None = Field(default=None, max_length=_MAX_ENCRYPTED_CONST, description="The agent's const, as a plaintext JSON object string. The agent server encrypts it before storing. It is decrypted to a JSON object and exposed to the agent as the read-only 'const' namespace. Omit to leave unchanged; '' to clear.")


@dev_router.post("/saveDraftNew", response_model=BaseResponseModel, summary="Update a draft for a new agent",
                 description="Updates a draft that is not yet a published agent, where the name and tag are still the developer's to choose. Only draftid is required: any field left out keeps its current value.")
async def saveDraftNew(item: SaveDraftNewModel, request: Request) -> BaseResponseModel:
    _check_code_length(item.agentCode)
    ret = await RestCall.passthrough(request, await _encrypt_const(request, item.model_dump()))
    return BaseResponseModel.model_validate(ret)


class SaveDraftAgentModel(RequestModel):
    draftid: str = Field(..., description="Draft to update. For a draft of an existing agent this is the agent name.")
    agentTitle: AgentTitle | None = Field(default=None, description="Omit to leave unchanged.")
    groups: list[GroupName] | None = Field(default=None, description="The groups the published agent will be open to. '*' means everyone. Omit to leave unchanged; an empty list lets validation fill it with the groups the draft's profiles share.")
    agentCode: _AgentCode | None = Field(default=None, description="Omit to leave unchanged.")
    validationRequest: str | None = Field(default=None, max_length=2000, description="Omit to leave unchanged.")
    usedProfiles: dict[str, list[str]] | None = Field(default=None, description="The configuration profiles this draft would use, as profile type to names. It is a hint for writing the agent, and can go out of date as the draft is edited. Omit to leave unchanged.")
    maxTime: AgentMaxTime | None = Field(default=None, description="Seconds a run of this agent may take before it is stopped. Omit to leave unchanged.")
    maxCost: AgentMaxCost | None = Field(default=None, description="US dollars of LLM spend a run of this agent may reach before it is stopped. Omit to leave unchanged.")
    agentPrompts: dict[SafeName, AgentPromptModel] | None = Field(default=None, description="The agent's prompts, by name. Each llm command names one of them. This replaces all of the draft's prompts. Omit to leave unchanged.")
    const: str | None = Field(default=None, max_length=_MAX_ENCRYPTED_CONST, description="The agent's const, as a plaintext JSON object string. The agent server encrypts it before storing. It is decrypted to a JSON object and exposed to the agent as the read-only 'const' namespace. Omit to leave unchanged; '' to clear.")


@dev_router.post("/saveDraftAgent", response_model=BaseResponseModel, summary="Update a draft of an existing agent",
                 description="Updates a draft taken from a published agent. The name and tag belong to the agent and cannot be changed here. Only draftid is required: any field left out keeps its current value.")
async def saveDraftAgent(item: SaveDraftAgentModel, request: Request) -> BaseResponseModel:
    _check_code_length(item.agentCode)
    ret = await RestCall.passthrough(request, await _encrypt_const(request, item.model_dump()))
    return BaseResponseModel.model_validate(ret)


class MergeDraftResponseModel(BaseResponseModel):
    agentCode: AgentType = Field(default="", description="The merged agent code, which has been saved to the draft.", title="Agent code")
    agentVersion: int = Field(default=0, description="Version of the published agent the draft was merged with, in epoch milliseconds.", json_schema_extra={"format": "int64"}, title="Agent version")


@dev_router.post("/mergeDraft", response_model=MergeDraftResponseModel, summary="Merge a draft with its published agent",
                 description="Reconciles a draft of an existing agent with the version of that agent published since the draft was created, and saves the result. The merged definition is produced for you and returned, so nothing about it is sent in. Use this when getDraft reports draftAgentHasChanged.")
async def mergeDraft(item: DraftidModel, request: Request) -> MergeDraftResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return MergeDraftResponseModel.model_validate(ret)


class DraftHelpModel(RequestModel):
    draftid: str = Field(..., title="Draft ID", description="The draft ID.")
    userPrompt: str = Field(..., min_length=8, max_length=10000, description="What the developer wants the agent to do.")


class DraftHelpResponseModel(BaseResponseModel):
    agentCode: AgentType = Field(default="", description="An agent outline for the developer to finish. Nothing is saved: keep it by sending it to saveDraftNew or saveDraftAgent.")
    agentPrompts: dict[str, AgentPromptModel] = Field(default_factory=dict, title="New prompts", description="The prompts the outline's llm commands name that the draft does not have yet, by name. It never holds a name the draft already has, and is empty when every llm command names an existing prompt. Nothing is saved: to keep them, send them with the outline, merged with the draft's current prompts, since agentPrompts in a save replaces the whole set.")


@dev_router.post("/draftHelp", response_model=DraftHelpResponseModel, summary="Write an agent outline",
                 description="Writes an agent outline from a description of what it should do, with any new prompts its llm commands need. Both are returned, not saved, and a developer completes it: anything specific to your own systems, such as SQL or an API path, is left for you to fill in.")
async def draftHelp(item: DraftHelpModel, request: Request) -> DraftHelpResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return DraftHelpResponseModel.model_validate(ret)


@dev_router.post("/getDraft", response_model=DraftResponseModel, summary="Get a draft agent", description="Get a draft agent.")
async def getDraft(item: DraftidModel, request: Request) -> DraftResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    await _decrypt_const(request, ret)
    return DraftResponseModel.model_validate(ret)


class PublishDraftModel(DraftidModel):
    overwrite: bool = Field(default=False, description="Replace the agent's title, groups, run limits, prompts and const with the draft's even if they were changed on the agent after the draft was made from it.")


class PublishDraftResponseModel(BaseResponseModel):
    isIndexed: bool = Field(default=False, description="Whether the published agent is currently in the search index.")
    didMetaChange: bool = Field(default=False, description="True when the publish was refused because the agent's title, groups, run limits, prompts or const were changed, or the agent was published again, after the draft was made from it. Publish again with overwrite to replace them with the draft's.")
    metaFieldsChanged: list[str] = Field(default_factory=list, description="With didMetaChange, the fields that differ between the draft and the agent: agentTitle, maxTime, maxCost, groups, const, and agentPrompts.<name> for each prompt. It can be empty when the values were changed and now match again.")
    validationErrors: list[ValidationResult] = Field(default_factory=list, description="Set when the publish was refused because another agent took a new draft's name after the draft was validated.")


@dev_router.post("/publishDraft", response_model=PublishDraftResponseModel, summary="Publish a draft agent", description="This publishes the draft agent to the system. It returns success false with didMetaChange when the agent's title, groups, run limits, prompts or const were changed after the draft was made and overwrite is off. It also returns success false when another agent took a new draft's name after it was validated.")
async def publishDraft(item: PublishDraftModel, request: Request) -> PublishDraftResponseModel:
    name = ""
    if Hooks.has("onAgentPublish"):
        draft = await RestCall.passthrough_method(request, "getDraft", {"draftid": item.draftid})
        name = draft.get("draftName") or ""
    ret = await RestCall.passthrough(request, item.model_dump())
    response = PublishDraftResponseModel.model_validate(ret)
    if name and response.success:
        try:
            agent = await RestCall.passthrough_method(request, "getAgent", {"agentName": name})
            await Hooks.call("onAgentPublish", lambda: {
                "agentName": agent.get("agentName"), "agentVersion": agent.get("agentVersion"),
                "agentCode": agent.get("agentCode"), "agentTitle": agent.get("agentTitle"),
                "agentTag": agent.get("agentTag"), "userEmail": agent.get("lastUpdatedByEmail")})
        except Exception as e:
            raise ShowMessage(f"The agent was published, but the onAgentPublish hook failed: {error_message(e)}")
    return response


class DeleteDraftModel(RequestModel):
    draftids: list[str] = Field(..., min_length=1, max_length=25, description="Drafts to delete, up to 25 at a time.")


@dev_router.post("/deleteDraft", response_model=BaseResponseModel, summary="Delete drafts", description="Deletes one or more draft agents. This has no effect on the system, as drafts exist purely in a developer's personal space.")
async def deleteDraft(item: DeleteDraftModel, request: Request) -> BaseResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return BaseResponseModel.model_validate(ret)


class GetDraftListModel(PagedRequestModel):
    limit: int = Field(default=10, ge=1, le=1000, description="The maximum number of results to return.")


@dev_router.post("/getDraftList", response_model=GetAllDraftsResponseModel, summary="Get draft list",
                 description="Get all the drafts that have been created by this user.")
async def getDraftList(item: GetDraftListModel, request: Request) -> GetAllDraftsResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return GetAllDraftsResponseModel.model_validate(ret)


# ----- agents -----

class GetAgentListModel(PagedRequestModel):
    limit: int = Field(default=10, ge=1, le=1000, description="The maximum number of results to return.")


@dev_router.post("/getAgentList", response_model=GetAllAgentsResponseModel, summary="Get agent list",
                 description="Get all the agents in the system.")
async def getAgentList(item: GetAgentListModel, request: Request) -> GetAllAgentsResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return GetAllAgentsResponseModel.model_validate(ret)


@dev_router.post("/getAgent", response_model=AgentResponseModel, summary="Get an agent", description="Gets an agent's definition and its descriptor.")
async def getAgent(item: AgentNameModel, request: Request) -> AgentResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    await _decrypt_const(request, ret)
    return AgentResponseModel.model_validate(ret)


class GetPastAgentVersionsModel(RequestModel):
    agentName: AgentName = Field(..., title="Agent name", description="The agent whose past versions are wanted.")


@dev_router.post("/getPastAgentVersions", response_model=PastVersionsResponseModel, summary="Gets past agent versions", description="Gets a list of past versions of an agent.")
async def getPastAgentVersions(item: GetPastAgentVersionsModel, request: Request) -> PastVersionsResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return PastVersionsResponseModel.model_validate(ret)


class GetPastAgentModel(RequestModel):
    agentName: AgentName = Field(..., title="Agent name", description="The agent the past version belongs to.")
    pastVersion: int


@dev_router.post("/getPastAgent", response_model=AgentResponseModel, summary="Get a past version of an agent", description="Gets a past version of an agent. Only its name, title, tag, definition, version and last publisher are returned; the other fields come back as defaults. How long a past version is kept depends on the account's plan.")
async def getPastAgent(item: GetPastAgentModel, request: Request) -> AgentResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return AgentResponseModel.model_validate(ret)


class UpdateAgentBudgetModel(RequestModel):
    agentName: AgentName = Field(..., description="Agent whose run limits are being changed.")
    maxTime: AgentMaxTime = Field(..., description="Seconds a run of this agent may take before it is stopped.")
    maxCost: AgentMaxCost = Field(..., description="US dollars of LLM spend a run of this agent may reach before it is stopped.")


@dev_router.post("/updateAgentBudget", response_model=BaseResponseModel, summary="Update an agent's run limits",
                 description="Changes how long a run of a published agent may take and how much LLM spend it may reach. Both are required: an agent is never unlimited. This does not make a new version of the agent.")
async def updateAgentBudget(item: UpdateAgentBudgetModel, request: Request) -> BaseResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return BaseResponseModel.model_validate(ret)


class UpdateTitleModel(RequestModel):
    agentName: AgentName = Field(..., description="Agent whose title is being changed.")
    agentTitle: AgentTitle = Field(..., min_length=1, description="New title for the agent.")


@dev_router.post("/updateTitle", response_model=BaseResponseModel, summary="Update an agent's title", description="Changes the title of one agent. The title is what users see when the agent is shown to them.")
async def updateTitle(item: UpdateTitleModel, request: Request) -> BaseResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return BaseResponseModel.model_validate(ret)


class UpdateAgentTagModel(RequestModel):
    agentName: AgentName = Field(..., description="Agent whose tag is being changed.")
    agentTag: AgentTag = Field(..., description="New tag for the agent. It must be one of the account's tags.")


@dev_router.post("/updateAgentTag", response_model=BaseResponseModel, summary="Update an agent's tag", description="Changes the tag of one agent. The tag decides which searches can find the agent. A tag that is not one of the account's tags is refused.")
async def updateAgentTag(item: UpdateAgentTagModel, request: Request) -> BaseResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return BaseResponseModel.model_validate(ret)


class UpdateAgentGroupsModel(RequestModel):
    agentName: AgentName = Field(..., description="Agent whose groups are being changed.")
    groups: list[GroupName] = Field(..., min_length=1, description="The groups whose end users can find and run the agent, replacing the ones it has. ['*'] opens it to everyone. Each must be a group that every profile the agent uses is open to.")


@dev_router.post("/updateAgentGroups", response_model=BaseResponseModel, summary="Update an agent's groups", description="Changes the groups of one published agent, without publishing it again. The groups decide which end users can find and run the agent; developers and above are not limited by them.")
async def updateAgentGroups(item: UpdateAgentGroupsModel, request: Request) -> BaseResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return BaseResponseModel.model_validate(ret)


@dev_router.post("/deleteAgent", response_model=BaseResponseModel, summary="Delete an agent", description="Deletes an agent from the system. This can be done only after removing the agent from the search index.")
async def deleteAgent(item: AgentNameModel, request: Request) -> BaseResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    response = BaseResponseModel.model_validate(ret)
    if response.success:
        try:
            await Hooks.call("onAgentDelete", lambda: {"agentName": item.agentName})
        except Exception as e:
            raise ShowMessage(f"The agent was deleted, but the onAgentDelete hook failed: {error_message(e)}")
    return response


# ----- descriptors and indexing -----

class PublishDescriptorModel(RequestModel):
    agentName: AgentName
    descriptor: UpdateDescriptorModel
    descriptorVersion: int = 0


class PublishDescriptorResponseModel(BaseResponseModel):
    validationError: str = Field(default="", description="Set when the description was rejected because there is not enough in it to index. Nothing is indexed in that case.")


@dev_router.post("/publishDescriptor", response_model=PublishDescriptorResponseModel, summary="Publish an agent descriptor",
                 description="Publish an agent descriptor and index it for search. The description must be 100 to 5000 characters after spaces at either end are removed; this is checked only here, never when a description is read. The call returns when indexing is done. Indexing usually takes about 15 seconds and can take a minute or more. A second call for the same agent while one is running is refused.")
async def publishDescriptor(item: PublishDescriptorModel, request: Request) -> PublishDescriptorResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return PublishDescriptorResponseModel.model_validate(ret)


@dev_router.post("/deleteDescriptor", response_model=BaseResponseModel, summary="Delete a descriptor", description="Removes the agent from the search index so it can no longer be found by a search.")
async def deleteDescriptor(item: AgentNameModel, request: Request) -> BaseResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return BaseResponseModel.model_validate(ret)


# ----- audit log and docs -----

class AuditLogModel(BaseModel):
    data: dict[str, JsonValue] = Field(..., description="What happened, as structured values rather than a sentence. Keys come from a fixed vocabulary: agent, agentVersion, part, name, action, old, new, fields, added, removed, count, reason, email, event, node, configName, version, message. A configuration change reports field names only, except the allowlist and the secrets settings, which also report the entries or secret names added and removed. Render the text to show the user from the entry type and these values.")
    entryType: AuditEntryType | str | None = Field(default=None, description="What the entry is about. An entry of a type that is no longer written is returned with its old type name.")
    userEmail: str = Field(default="", description="Email of the user whose action created the entry. Empty if that user no longer exists or the entry came from an agent server.")
    userName: str = Field(default="", description="Name of the user whose action created the entry, or the name of the agent server for an agentServer entry.")
    createdAt: int = Field(..., description="Time the entry was created, in epoch milliseconds.", json_schema_extra={"format": "int64"})


class GetAuditLogModel(ReportWindow):
    nextCursor: str | None = Field(default=None, description="Opaque cursor from a prior response's nextCursor. Omit or null to fetch the first page.")
    limit: int = Field(default=10, ge=1, le=25, description="The maximum number of results to return.")
    entryType: AuditEntryType | None = Field(default=None, description="Only return entries of this type. Cannot be combined with userEmail.")
    userEmail: str | None = Field(default=None, min_length=1, max_length=320, description="Only return entries created by this user or service account. A service account's address is '<name>@service'. Cannot be combined with entryType.")

    @model_validator(mode="after")
    def _one_filter_only(self) -> Self:
        if self.userEmail is not None and self.entryType is not None:
            raise ShowMessage("Filter by either userEmail or entryType, not both.")
        return self


class GetAuditLogResponseModel(BaseResponseModel):
    auditLog: list[AuditLogModel] = Field(default_factory=list)
    nextCursor: str | None = None


@dev_router.post("/getAuditLog", response_model=GetAuditLogResponseModel, summary="Get the audit log", description="Gets the audit log for a time window, newest first: for example agents published, indexed or removed from the index, and configuration changes. Can be filtered by entry type or by user, not both. Entries above the caller's role are not returned.")
async def getAuditLog(item: GetAuditLogModel, request: Request) -> GetAuditLogResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return GetAuditLogResponseModel.model_validate(ret)


class DocsQuestionRequestModel(RequestModel):
    question: DocsQuestion


class DocsQuestionResponseModel(BaseResponseModel):
    answer: str


@dev_router.post("/docsQuestion", response_model=DocsQuestionResponseModel, summary="Answer to a docs question", description="Answer a question on Tactet documentation.")
async def docsQuestion(item: DocsQuestionRequestModel, request: Request) -> DocsQuestionResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return DocsQuestionResponseModel.model_validate(ret)


class SendHelpMessageRequestModel(RequestModel):
    subject: str = Field(default="Help", min_length=1, max_length=80, description="Subject of the help message.")
    message: str = Field(..., min_length=80, max_length=2000, description="The help message to send to Tactet support.")


class SendHelpMessageResponseModel(BaseResponseModel):
    email: str = Field(..., description="Email address support will reply to.")


@dev_router.post("/sendHelpMessage", response_model=SendHelpMessageResponseModel, summary="Send a help message", description="Sends a message to Tactet support. The reply goes to the email address of the user who sent it.")
async def sendHelpMessage(item: SendHelpMessageRequestModel, request: Request) -> SendHelpMessageResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    return SendHelpMessageResponseModel.model_validate(ret)


class ApiConnectionPoolNamesResponseModel(BaseResponseModel):
    apiConnectionPoolNames: list[str] = Field(..., description="Names of the API connection pools defined in the system.")


@dev_router.post("/getApiConnectionPoolNames", response_model=ApiConnectionPoolNamesResponseModel, summary="Get the API connection pool names", description="Gets the names of the API connection pools defined in the system. LLM profiles and API profiles must use one of the pools named here.")
async def getApiConnectionPoolNames(item: EmptyRequestModel, request: Request) -> ApiConnectionPoolNamesResponseModel:
    return ApiConnectionPoolNamesResponseModel(success=True,
                                               apiConnectionPoolNames=await api_connection_pool_names(request))


class ProfileInfoModel(BaseModel):
    name: str = Field(..., description="The name the profile is referred to by in agents and other configuration.")
    doc: str = Field(..., description="Free-text notes describing what the profile is for.")
    groups: list[GroupName] = Field(default_factory=list, title="Groups", description="The groups this profile is open to. ['*'] means it is open to everyone.")


class ProfilesResponseModel(BaseResponseModel):
    profiles: dict[str, list[ProfileInfoModel]] = Field(default_factory=dict, description="The configured profiles, grouped by type: llm, api, mcp and db. Each entry carries the profile's name, its documentation and the groups it is open to.")


@dev_router.post("/getProfiles", response_model=ProfilesResponseModel, summary="Get the configured profiles", description="Gets every configured profile, grouped by type (llm, api, mcp, db), each with its name and documentation. A profile that reads a secret this agent server cannot find is left out. Useful when writing agents that reference profiles.")
async def getProfiles(item: EmptyRequestModel, request: Request) -> ProfilesResponseModel:
    ret = await RestCall.passthrough(request, item.model_dump())
    secrets = Runtime.current().secrets
    await secrets.refresh()
    for part, profiles in (ret.get("profiles") or {}).items():
        ret["profiles"][part] = [profile for profile in profiles
                                 if all(secrets.has(name) for name in profile.get("secretsUsed") or [])]
    return ProfilesResponseModel.model_validate(ret)


class ValidateDraftModel(RequestModel):
    draftid: str
    inputs: dict[str, JsonValue] = Field(default_factory=dict)
    stream: bool = False
    followup: bool = False


class DraftValidation(BaseModel):
    userEmail: str | None = Field(default=None)
    validationResults: ValidationResults = Field(default_factory=ValidationResults)
    configUpdatedAt: int = Field(default=0)
    draftAgentCode: AgentType | None = Field(default=None)
    agentPrompts: dict[str, dict] = Field(default_factory=dict)
    maxTime: int | None = Field(default=None)
    maxCost: float | None = Field(default=None)
    convid: str


async def _environment_problems(results: list[ValidationResult], runtime: RuntimeState) -> list[ValidationResult]:
    return [ValidationResult(vtype=r.vtype, path=r.path, detail=f"{r.detail!r} is not in the Allowlist.")
            for r in results
            if r.vtype == ValidationResultType.allowlistItem and r.detail not in runtime.allowlist.eval_allowlist]

async def _validate_draft_internal(item: ValidateDraftModel, request: Request, stream_iter: StreamIter | None,
                                run_ref: RunRef | None = None)-> ValidateDraftResponseModel:
    vr = ValidateDraftResponseModel(draftid=item.draftid, validationSuccess=False) # This enforces access
    started: RuntimeState | None = None
    try:
        if Hooks.errors:
            vr.runtimeError = Config.user_message.hooksNotLoaded
            return vr
        stream_iter.trace(lambda: "Looking for compile errors and security checks on python expressions", TraceType.flow)
        validate_response = DraftValidation.model_validate(await RestCall.call_method(request, "validateDraft", {"draftid": item.draftid}))
        results = validate_response.validationResults.results
        vr.validationErrors = [r for r in results if r.vtype == ValidationResultType.error]
        if vr.validationErrors:
            runtime = Runtime.current()
        else:
            runtime = started = await Runtime.start_agent_exec(request, validate_response.configUpdatedAt, validate_response.convid)
        vr.validationErrors += await _environment_problems(results, runtime)
        if not vr.validationErrors:
            stream_iter.trace(lambda: "No compile errors and security concerns. Running the agent against the validation request", TraceType.flow)
            draft = DraftResponseModel.model_validate(await RestCall.passthrough_method(request, "getDraft", {"draftid": item.draftid})) # Same object includes both
            const = {}
            try:
                const = await AgentExec.decrypt_const(request, runtime, draft.draftName, draft.const)
            except ShowMessage as e:
                vr.validationErrors.append(ValidationResult(vtype=ValidationResultType.error, path="const", detail=e.message()))
            vr.validationErrors += [ValidationResult(vtype=r.vtype, path=r.path, detail=f"{r.detail!r} is not in the agent's const.")
                                    for r in results if r.vtype == ValidationResultType.constItem and r.detail not in const]
            if not vr.validationErrors and draft.validationRequest:
                agent_exec = AgentExec.create_for_draft(draft.draftName, draft.agentTitle,
                                                        validate_response.draftAgentCode,
                                                        validate_response.maxTime, validate_response.maxCost,
                                                        validate_response.agentPrompts, const)
                if item.followup:
                    convid = validate_response.convid
                    state, generation = await RestCall.get_state(request, convid)
                    if not state:
                        stream_iter.trace(lambda: "Could not find the state.", TraceType.error)
                        vr.runtimeError = "Validation cannot be run on the follow-up request as the stored state could not be found."
                        return vr
                else:
                    convid = validate_response.convid
                    state = None
                    _, generation = await RestCall.get_state(request, convid)
                    item.inputs["request"] = draft.validationRequest

                sr = ExecStartResponseModel(convid=convid,
                                            userEmail=validate_response.userEmail,
                                            configUpdatedAt=validate_response.configUpdatedAt,
                                            isValidationRun=True)
                run = await ConversationRun.create(request, sr, item.inputs, agent_exec, stream_iter, state, run_ref,
                                                   state_generation=generation)
                if run.no_open_question:
                    vr.runtimeError = Config.user_message.noOpenQuestion
                    return vr
                earm = await run.execute()
                vr.resultCode = earm.resultCode
                vr.convid = earm.convid
                vr.agentName = earm.agentName
                vr.agentTitle = earm.agentTitle
                vr.askInput = earm.askInput
                if not stream_iter.is_real:
                    vr.output = earm.output
                if earm.resultCode == AgentExecResult.success.value:
                    stream_iter.trace(lambda: "Validation successful", TraceType.flow)
                    await RestCall.call_method(request, "setExecutionValidated", {"draftid": item.draftid})
                    vr.validationSuccess = True
                elif earm.resultCode != AgentExecResult.ask.value:
                    stream_iter.trace(lambda: f"Agent responded with error message: {earm.error.message if earm.error else ''}", TraceType.error)
                    vr.error = earm.error
                    vr.runtimeError = earm.error.message if earm.error else None
            elif not vr.validationErrors:
                vr.runtimeError = "Must specify a request to validate a draft."
    except ErrorFromCloudException as e:
        vr.success = False
        vr.resultCode = AgentExecResult.mustLogin.name if e.status_code == 401 else AgentExecResult.callFailed
        vr.error = ErrorResponseModel(message=e.detail)
    except Exception as exc:
        detail = SensitiveString.safe_text(str(exc))
        name = type(exc).__name__
        vr.validationErrors.append(ValidationResult(vtype=ValidationResultType.error,
                                                    detail=f"Unexpected error: {name}: {detail}" if detail else f"Unexpected error: {name}"))
    finally:
        if started:
            started.done(validate_response.convid)
        stream_iter.done_draft(vr)
    return vr


@dev_router.post("/validateDraftStream", summary="Validate a draft",
                  description="Compiles and checks the draft, then runs it against its validation request. Progress and traces are streamed with stream=true. A draft must validate before it can be published.",
                  response_model=ValidateDraftResponseModel,
                  responses={ 200: { "model": StreamDraftReturn } })
async def validateDraftStream(item: ValidateDraftModel, request: Request) -> StreamingResponse | ValidateDraftResponseModel:
    if item.stream:
        iter1 = StreamIter(should_trace=True)
        run_ref = RunRef()
        run = Runtime.track_task(asyncio.create_task(_validate_draft_internal(item, request, iter1, run_ref)))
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
        return await _validate_draft_internal(item, request, iter1)
