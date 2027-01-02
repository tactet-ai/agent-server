# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from typing import Any

from pydantic import JsonValue, ValidationError

from tactet.common.enums import AgentWords, TraceType
from tactet.common.exceptions import ShowMessage
from tactet.common.jsonvalidation import JsonValidator
from tactet.common.sensitivestring import SensitiveString
from tactet.common.toolcallmethods import ToolCallMethods
from tactet.common.typechecker import ExpectedType
from tactet.execution.agent_executor import AgentExecutor, CommandExec, AskException, CommandInvocation
from tactet.execution.llmcall import LlmCall
from tactet.execution.llmresponse import LlmResponse
from tactet.execution.prompts import PromptHelper, user_parts
from tactet.execution.statenodes import AskCommandNode
from tactet.models.agentexecmodel import CommandExecModel
from tactet.models.apimodels import ASK_KEY
from tactet.models.prompt import LlmRequestModel, AgentFunctionModel, PromptModel, TextPart, ImagePart, ToolChoiceModel, UserEntry
from tactet.models.schemaobjects import AskInputModel, AskInputsModel, CommandName, FunctionArgModel


_EXTRACT_TIMEOUT = 60
_EXTRACT_TOOL = "inputs"
_EXTRACT_INSTRUCTION = ("Record the values that the user's text states for these inputs. Pass an input only when the "
                        "text states its value. Leave out every input the text does not state. Do not guess and do "
                        "not invent a value.")


class AskCommand(CommandExec):
    @staticmethod
    def has_value(value: Any) -> bool:
        if isinstance(value, str):
            return bool(value.strip())
        return value is not None and value != []

    @staticmethod
    def accepted(ai: AskInputModel, value: Any) -> JsonValue:
        if ai.type == "chooseMany":
            if not isinstance(value, list) or not value or not all(isinstance(v, str) for v in value):
                return None
            return value if not ai.options or all(v in ai.options for v in value) else None
        if not isinstance(value, str) or not value.strip():
            return None
        return value if ai.type != "chooseOne" or not ai.options or value in ai.options else None

    def evaluated_input(self, item: Any) -> AskInputModel:
        try:
            ai = AskInputModel.model_validate(item)
        except ValidationError as e:
            if isinstance(item, dict) and item.get("default") is not None and all(err["loc"][:1] == ("default",) for err in e.errors()):
                ai = AskInputModel.model_validate({**item, "default": None})
            else:
                raise ShowMessage(f"Error in inputs in the {CommandName.ask} command: {JsonValidator.error_text(e, item)}")
        if ai.default is not None and not self.default_fits(ai):
            ai.default = None
        return ai

    def default_fits(self, ai: AskInputModel) -> bool:
        if ai.type == "chooseMany":
            return self.accepted(ai, ai.default if isinstance(ai.default, list) else [ai.default]) is not None
        return ai.type != "password" and not isinstance(ai.default, list) and self.accepted(ai, ai.default) is not None

    @staticmethod
    def field(ai: AskInputModel) -> FunctionArgModel:
        many = ai.type == "chooseMany"
        texts = [text for text in (ai.label, ai.description) if text]
        if ai.options:
            texts.append(f"{'Any' if many else 'One'} of: {', '.join(ai.options)}")
        return FunctionArgModel(type="list[str]" if many else "str", description=". ".join(texts), required=False)

    async def text_to_read(self, inv: CommandInvocation, executor: AgentExecutor, prompt_name: str | None,
                           prompt: PromptModel | None) -> PromptModel | None:
        parts: list[TextPart | ImagePart] = []
        system, elements = "", []
        if prompt_name:
            meta = executor.agent_prompts[prompt_name]
            meta_path = f"{AgentWords.prompts}.{prompt_name}"
            system, elements = prompt.system, list(prompt.elements)
            if meta.system is not None:
                system = await executor.eval_expr(inv.frame, inv.path, meta.system, ExpectedType.strt, f"{meta_path}.{AgentWords.system}")
            user = await executor.eval_expr(inv.frame, inv.path, meta.user, ExpectedType.anyt, f"{meta_path}.{AgentWords.user}")
            if user is not None:
                parts = user_parts(user, f"{meta_path}.{AgentWords.user}")
        if not parts and executor.user_request:
            parts = [TextPart(text=executor.user_request)]
        if not parts:
            return None
        return PromptModel(system=system or "", elements=[*elements, UserEntry(entries=parts)])

    async def found_by_llm(self, inv: CommandInvocation, executor: AgentExecutor, fields: list[AskInputModel],
                           llm_name: str, prompt_name: str | None, prompt: PromptModel | None) -> dict[str, JsonValue]:
        to_read = await self.text_to_read(inv, executor, prompt_name, prompt)
        if to_read is None:
            executor.stream_iter.trace(lambda: "There is no text to read the inputs from", TraceType.flow, inv.path)
            return {}
        llmreq = LlmRequestModel(prompt=to_read)
        llmreq.agentFunctions.append(AgentFunctionModel(name=ToolCallMethods.function_name(_EXTRACT_TOOL),
                                                        description=_EXTRACT_INSTRUCTION,
                                                        parameters={ai.name: self.field(ai) for ai in fields}))
        llmreq.toolChoice = ToolChoiceModel(type="any")
        context = LlmCall.get_context(executor, llm_name)
        await LlmCall.configure(inv.frame, executor, llmreq, context, llm_name, inv.path)
        llmres = await LlmCall.send(executor, llmreq, context, llm_name, _EXTRACT_TIMEOUT, inv.path)
        args = LlmResponse(llmres).get_tool_calls().get(_EXTRACT_TOOL)
        return args if isinstance(args, dict) else {}

    async def extract(self, inv: CommandInvocation, executor: AgentExecutor, inputs: list[AskInputModel],
                      llm_name: str) -> dict[str, JsonValue]:
        fields = [ai for ai in inputs if ai.type != "password"]
        if not fields:
            return {}
        prompt_name = getattr(inv.command_ns, AgentWords.prompt, None)
        if prompt_name:
            if prompt_name not in executor.agent_prompts:
                raise ShowMessage(f"The prompt {prompt_name!r} does not exist. Add it to the agent's prompts.")
            with PromptHelper(executor.prompt_store(executor.agent_prompts[prompt_name].scope), prompt_name) as helper:
                args = await self.found_by_llm(inv, executor, fields, llm_name, prompt_name, helper.prompt)
        else:
            args = await self.found_by_llm(inv, executor, fields, llm_name, None, None)
        values: dict[str, JsonValue] = {}
        for ai in fields:
            value = self.accepted(ai, args.get(ai.name))
            if value is not None:
                values[ai.name] = value
        executor.stream_iter.trace(lambda: f"Read from the text: {SensitiveString.safe_json(values, executor.secrets.known())}",
                                   TraceType.output, inv.path)
        return values

    def params_kept_for_resume(self, command: CommandExecModel) -> list[str]:
        return [AgentWords.message]

    async def exec_command(self, inv: CommandInvocation, executor: AgentExecutor) -> JsonValue:
        function, command, command_ns, replay_index = inv.frame, inv.command, inv.command_ns, inv.replay_index
        node = executor.get_node(replay_index, AskCommandNode)
        ask_inputs: list[dict] | None = executor.param(function, command, command_ns, AgentWords.inputs, ExpectedType.listt)
        message: str = executor.param(function, command, command_ns, AgentWords.message, ExpectedType.strt)

        if node and node.inputs is not None:
            new_list = [AskInputModel.model_validate(item) for item in node.inputs]
        else:
            new_list = [self.evaluated_input(item) for item in ask_inputs]

        values: dict[str, JsonValue] = {}
        if node:
            values = dict(node.values)
            scope = executor.ask_answers
            answers = scope.get(ASK_KEY) if isinstance(scope, dict) else None
            answers = answers if isinstance(answers, dict) else {}
            given = {ai.name: answers[ai.name] for ai in new_list if self.accepted(ai, answers.get(ai.name)) is not None}
            values.update(given)
            for ai in new_list:
                if ai.type == "password" and ai.name in given:
                    SensitiveString.hide_password(given[ai.name])
            executor.stream_iter.trace(lambda: f"The user answered: {SensitiveString.safe_json(given, executor.secrets.known())}", TraceType.output, inv.path)
        else:
            llm_name = getattr(command_ns, AgentWords.profile, None)
            if llm_name:
                values = await self.extract(inv, executor, new_list, llm_name)

        needed = [ai.name for ai in new_list if ai.required and ai.name not in values]
        if needed:
            kept = {ai.name: values[ai.name] for ai in new_list if ai.name in values and ai.type != "password"}
            shown = [ai for ai in new_list if ai.name not in kept]
            executor.stream_iter.trace(lambda: f"Asking the user for {[ai.name for ai in shown]} "
                                               f"with the message {message!r}, because {needed} "
                                               f"{'still have' if node else 'have'} no value", TraceType.input, inv.path)
            raise AskException(node=AskCommandNode(values=kept, inputs=[ai.model_dump() for ai in new_list]), ask_input={ASK_KEY: AskInputsModel(inputs=shown, message=message)})
        return {ai.name: values[ai.name] if ai.name in values else (ai.default if self.has_value(ai.default) else None)
                for ai in new_list}
