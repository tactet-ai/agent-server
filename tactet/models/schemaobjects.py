# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from __future__ import annotations

import re
from enum import StrEnum, auto
from typing import Literal, Annotated

from pydantic import BaseModel, Field, field_validator, StringConstraints

AgentType = str

safeStrMaxLength = 100
askLabelMaxLength = 30
askNameMaxLength = 50
askDescriptionMaxLength = 80

_NOT_AN_EXPRESSION = StringConstraints(pattern=r"^(?:\s*(?:[^{\s][\s\S]*)?|[\s\S]*[^\s}]\s*)$")

SafeStr = Annotated[
    str,
    _NOT_AN_EXPRESSION,
    Field(max_length=safeStrMaxLength),
]

maxMemoryLabelsPerAgent = 10

IDENTIFIER_BODY = r"[A-Za-z](?:[A-Za-z0-9_]*[A-Za-z0-9])?"
identifierPattern = rf"^{IDENTIFIER_BODY}$"

AskInputName = Annotated[str, Field(max_length=askNameMaxLength, pattern=identifierPattern)]
AskLabel = Annotated[str, _NOT_AN_EXPRESSION, Field(min_length=1, max_length=askLabelMaxLength)]
AskDescription = Annotated[str, _NOT_AN_EXPRESSION, Field(max_length=askDescriptionMaxLength)]


class CommandName(StrEnum):
    api = auto()
    db = auto()

    llm = auto()
    memory = auto()

    ask = auto()
    parallel = auto()

    func = auto()
    ifv = "if"
    whilev = "while"
    forv = "for"
    breakv = "break"
    continuev = "continue"
    returnv = "return"

    progress = auto()
    trace = auto()
    log = auto()
    output = auto()

    end = auto()
    fail = auto()

    var = auto()


commandLabelDelimiter = "_"
COMMAND_LABEL_PATTERN = r"[A-Za-z0-9](?:[A-Za-z0-9_]*[A-Za-z0-9])?"

RESULT_PRODUCING_COMMANDS = frozenset({
    CommandName.api, CommandName.db, CommandName.llm,
    CommandName.func, CommandName.ask, CommandName.memory,
    CommandName.parallel,
})

resultErrorKey = "exc"

RESULT_KEY_RE = re.compile(
    rf"^(?:{'|'.join(sorted(c.value for c in RESULT_PRODUCING_COMMANDS))})"
    rf"(?:{commandLabelDelimiter}{COMMAND_LABEL_PATTERN})?$")


class ReadOnlyVariable(StrEnum):
    command = auto()
    result = auto()
    sys = auto()
    agent = auto()
    conv = auto()
    const = auto()


class VarNamespace(StrEnum):
    local = auto()
    agent = auto()
    conv = auto()

class ThemeType(StrEnum):
    light = auto()
    dark = auto()
    system = auto()

class UiPrefModel(BaseModel):
    theme: ThemeType = Field(default=ThemeType.system, title="Theme", description="The color scheme of the UI.")
    lang: str = Field(default="en", title="Language", description="The language of the UI. Only English is supported today.")

class ServiceLevel(StrEnum):
    free = "free"
    paid = "paid"


class UserRole(StrEnum):
    user = auto()
    developer = auto()
    devlead = auto()
    admin = auto()
    owner = auto()

class UserRoleFacet(StrEnum):
    user = auto()
    developer = auto()
    devlead = auto()
    admin = auto()
    owner = auto()
    all = auto()

minDescriptionLength = 100
maxDescriptionLength = 5000

class DescriptorModel(BaseModel):
    description: str = Field(
        default="", title="Agent description",
        description="What this agent does. This determines how well an agent matches a request made by the user. An agent cannot be published with an empty description.")

class UpdateDescriptorModel(DescriptorModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=minDescriptionLength,
                                                  max_length=maxDescriptionLength)] = Field(
        default="", title="Agent description",
        description="What this agent does. This determines how well an agent matches a request made by the user. An agent cannot be published with an empty description.")

class SearchHistoryModel(BaseModel):
    convid: str = Field(..., title="Conversation id", description="Identifier of this conversation.")
    title: str = Field(..., title="Title", description="The conversation's title. By default this is the first request in it, cut to 200 characters at a word boundary.")
    lastExecuted: int | None = Field(..., title="Last executed", description="When the conversation was last run, in epoch milliseconds.", json_schema_extra={"format": "int64"})
    pinned: bool = Field(default=False, title="Pinned", description="Whether the user has pinned this conversation.")

class AgentTitleModel(BaseModel):
    agentName: str = Field(..., title="Agent name", description="The name that identifies the agent.")
    agentTitle: str = Field(..., title="Agent title", description="The agent's title, shown to users.")

class ValidationResultType(StrEnum):
    error = "error"
    allowlistItem = "allowlistItem"
    constItem = "constItem"


class ValidationResult(BaseModel):
    vtype: ValidationResultType
    path: str = ""
    detail: str


class ValidationResults(BaseModel):
    results: list[ValidationResult] = Field(default_factory=list)


class DraftTemplateModel(BaseModel):
    name: str = Field(..., title="Template name", description="The name of the draft template.")
    description: str = Field(..., title="Description", description="What the template is for.")


class TextPartApi(BaseModel):
    contentType: Literal["text"] = Field(default="text", title="Content type", description="Identifies this part as text.")
    text: str = Field(..., title="Text", description="The text of this part, treated as markdown.")


class ImagePartApi(BaseModel):
    contentType: Literal["image"] = Field(default="image", title="Content type", description="Identifies this part as an image.")
    data: str = Field(..., title="Image data", description="The image, base64 encoded.")
    mimeType: str = Field(..., min_length=1, title="MIME type", description="The image's MIME type, such as image/png.")

type ContentPartApi = Annotated[TextPartApi | ImagePartApi, Field(discriminator="contentType")]

TYPE_EXPR_PATTERN = (
    r"^(?:"
    r"(?:str|int|float|bool|null|any)"
    r"|list\[(?:[^\[\]]+)\]"
    r"|dict\[(?:str|int)\s*,\s*(?:[^\[\]]+)\]"
    r")"
    r"(?:\s*\|\s*(?:str|int|float|bool|null|any|list\[(?:[^\[\]]+)\]|dict\[(?:str|int)\s*,\s*(?:[^\[\]]+)\]))*$"
)


class FunctionArgModel(BaseModel):
    type: str = Field(
        default="str",
        title="Argument type",
        description=(
            "Type expression for JSON Schema generation. Supported: "
            "primitives (str, int, float, bool, null, any), "
            "containers (list[T], dict[str,V], dict[int,V]), and unions (T1 | T2). "
            "A container cannot hold another container. "
            "Examples: str, int|null, list[str], dict[str, any], list[int|str]."
        ),
        pattern=TYPE_EXPR_PATTERN,
    )
    description: str = Field(default="", title="Description", description="Description of this argument, which is needed only when used in tool calling. Include all the constraints of this argument here for the LLM.")
    required: bool = Field(default=True, title="Required", description="Whether the argument is required. An argument that is not passed in is set to None. With structured output, a call that leaves out a required argument is retried and then fails.")

class AgentFunctionModel(BaseModel):
    name: str = Field(..., title="Function name", description="The name the LLM uses to call this function.")
    description: str = Field(..., title="Description", description="What the function does, written for the LLM.")
    parameters: dict[str, FunctionArgModel] = Field(default_factory=dict, title="Parameters", description="The function's arguments, keyed by name.")

reservedInputNames = {"request"}

class AskInputType(StrEnum):
    str = auto()
    password = auto()
    text = auto()
    chooseOne = "chooseOne"
    chooseMany = "chooseMany"


class AskInputModel(BaseModel):
    name: AskInputName = Field(..., title="Input name", description="The name of the input. The user's answer is returned under this name.")
    type: AskInputType = Field(default=AskInputType.str, title="Input type", description="The kind of input control to show.")
    label: AskLabel = Field(..., title="Label", description="The label shown next to the input.")
    description: AskDescription = Field(default="", title="Input description", description="Help text shown to the user under the input.")
    options: list[SafeStr] = Field(default_factory=list, title="Options", description="The values the user chooses from, for chooseOne and chooseMany.")
    default: SafeStr | list[SafeStr] | None = Field(default=None, title="Default value", description="The value the input starts with in the form. For chooseMany it may be a list of options.")
    required: bool = Field(default=True, title="Required", description="Whether the agent needs a value for this input. The agent asks again until every required input has one. An input that is not required may be left empty, and then holds its default, or None when it has no default.")

    @field_validator("name")
    @classmethod
    def name_not_reserved(cls, value: str) -> str:
        if value in reservedInputNames:
            raise ValueError(f"Ask command's inputs' name cannot be '{value}'")
        return value

class AskInputsModel(BaseModel):
    message: str = Field(..., title="Ask message", description="Message shown above the input fields.")
    inputs: list[AskInputModel] = Field(default_factory=list, title="Inputs", description="The inputs the user is asked for.")

class AgentExecResult(StrEnum):
    success = "success"
    ask = "ask"
    callFailed = "callFailed"
    failCommand = "failCommand"
    errorInAgent = "errorInAgent"
    unknownConversation = "unknownConversation"
    conversationChanged = "conversationChanged"
    timedOut = "timedOut"
    stopped = "stopped"
    mustLogin = "mustLogin"
    unexpected = "unexpected"


class ConnectStatus(StrEnum):
    pending = "pending"
    approved = "approved"
    denied = "denied"
    expired = "expired"


class AuditEntryType(StrEnum):
    agentIndexed = "agentIndexed"
    indexingFailed = "indexingFailed"
    descriptorDeleted = "descriptorDeleted"
    tagUpdated = "tagUpdated"
    groupsUpdated = "groupsUpdated"
    failedSignIns = "failedSignIns"
    titleUpdated = "titleUpdated"
    budgetUpdated = "budgetUpdated"
    agentPublished = "agentPublished"
    agentDeleted = "agentDeleted"
    promptsUpdated = "promptsUpdated"
    unknownPasswordReset = "unknownPasswordReset"
    agentServer = "agentServer"
    usersAdded = "usersAdded"
    usersDeleted = "usersDeleted"
    userRolesUpdated = "userRolesUpdated"
    userGroupsUpdated = "userGroupsUpdated"
    serviceAccountCreated = "serviceAccountCreated"
    serviceAccountRoleUpdated = "serviceAccountRoleUpdated"
    serviceAccountKeyRotated = "serviceAccountKeyRotated"
    serviceAccountDeleted = "serviceAccountDeleted"
    groupsCreated = "groupsCreated"
    groupRenamed = "groupRenamed"
    groupDeleted = "groupDeleted"
    tagsCreated = "tagsCreated"
    tagRenamed = "tagRenamed"
    tagDeleted = "tagDeleted"
    tagEdited = "tagEdited"
    profileGroupsUpdated = "profileGroupsUpdated"
    servers = auto()
    encryption = auto()
    secrets = auto()
    auth = auto()
    compile = auto()
    validation = auto()
    allowlist = auto()
    sysvar = auto()
    search = auto()
    apiConnectionPools = "apiConnectionPools"
    hooks = auto()
    llm = auto()
    api = auto()
    mcp = auto()
    db = auto()
