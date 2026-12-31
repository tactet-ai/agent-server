# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from types import SimpleNamespace
from typing import Annotated, Any, ClassVar

from pydantic import JsonValue, PlainSerializer, PlainValidator, TypeAdapter

from tactet.models.schemaobjects import ReadOnlyVariable, resultErrorKey


class MyNamespace(SimpleNamespace):
    _namespace_name: ClassVar[ReadOnlyVariable]

    def __init__(
            self,
            values: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(**(values or {}))

    def __getattr__(self, attribute: str) -> Any:
        ns = type(self).__dict__.get("_namespace_name")
        ns_name = ns.value if ns is not None else type(self).__name__
        raise AttributeError(
            f"{ns_name} has no attribute {attribute!r}",
            name=attribute,
            obj=self,
        )

class AgentNamespace(MyNamespace):
    _namespace_name = ReadOnlyVariable.agent

class ConvNamespace(MyNamespace):
    _namespace_name = ReadOnlyVariable.conv

class ReadOnlyNamespace(MyNamespace):
    def _name(self) -> str:
        ns = type(self).__dict__.get("_namespace_name")
        return ns.value if ns is not None else type(self).__name__

    def _set(self, attribute: str, value: Any) -> None:
        object.__setattr__(self, attribute, value)

    def __setattr__(self, attribute: str, value: Any) -> None:
        raise AttributeError(f"{self._name()} is read-only: {attribute!r} cannot be set")

    def __delattr__(self, attribute: str) -> None:
        raise AttributeError(f"{self._name()} is read-only: {attribute!r} cannot be removed")


class CommandNamespace(ReadOnlyNamespace):
    _namespace_name = ReadOnlyVariable.command

class ResultNamespace(ReadOnlyNamespace):
    _namespace_name = ReadOnlyVariable.result

    def __getattr__(self, attribute: str) -> Any:
        if attribute == resultErrorKey:
            raise AttributeError(f"result.{attribute} is not set: it holds the error message only while an onError block runs",
                                 name=attribute, obj=self)
        raise AttributeError(f"result.{attribute} is not set: the command {attribute!r} has not run in this function, or it failed",
                             name=attribute, obj=self)

    def _unset(self, attribute: str) -> None:
        self.__dict__.pop(attribute, None)


class SysNamespace(ReadOnlyNamespace):
    _namespace_name = ReadOnlyVariable.sys

class ConstNamespace(ReadOnlyNamespace):
    _namespace_name = ReadOnlyVariable.const


_json_object_adapter = TypeAdapter(dict[str, JsonValue])


def _validate_agent_namespace(value: Any) -> AgentNamespace:
    if isinstance(value, AgentNamespace):
        return value

    values = _json_object_adapter.validate_python(value)
    return AgentNamespace(values)


def _validate_conv_namespace(value: Any) -> ConvNamespace:
    if isinstance(value, ConvNamespace):
        return value

    values = _json_object_adapter.validate_python(value)
    return ConvNamespace(values)


def _serialize_namespace(
        value: MyNamespace,
) -> dict[str, Any]:
    return dict(vars(value))


AgentNamespaceField = Annotated[
    AgentNamespace,
    PlainValidator(
        _validate_agent_namespace,
        json_schema_input_type=dict[str, JsonValue],
    ),
    PlainSerializer(
        _serialize_namespace,
        return_type=dict[str, Any],
    ),
]


ConvNamespaceField = Annotated[
    ConvNamespace,
    PlainValidator(
        _validate_conv_namespace,
        json_schema_input_type=dict[str, JsonValue],
    ),
    PlainSerializer(
        _serialize_namespace,
        return_type=dict[str, Any],
    ),
]

