# Copyright (c) 2025-present Tactet, Inc.
# All rights reserved. Proprietary software.
# Running or operating this software requires valid, ongoing authorization from Tactet.
# See the LICENSE.md file and https://tactet.com/legal/license.html.

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import Any
from urllib.parse import quote

JsonValue = (
        str
        | int
        | float
        | bool
        | None
        | list["JsonValue"]
        | dict[str, "JsonValue"]
)


class SensitiveString:

    _declared_only: ContextVar[bool] = ContextVar("declared_only", default=False)
    _typed_passwords: ContextVar[set[str] | None] = ContextVar("typed_passwords", default=None)

    @classmethod
    def begin_run(cls) -> Token:
        return cls._typed_passwords.set(set())

    @classmethod
    def end_run(cls, token: Token) -> None:
        cls._typed_passwords.reset(token)

    @classmethod
    def hide_password(cls, value: Any) -> None:
        typed = cls._typed_passwords.get()
        if typed is not None and isinstance(value, str) and value:
            typed.add(value)

    @classmethod
    @contextmanager
    def declared_secrets_only(cls) -> Iterator[None]:
        token = cls._declared_only.set(True)
        try:
            yield
        finally:
            cls._declared_only.reset(token)

    @classmethod
    def _mask_declared(cls, value: Any, forms: list[tuple[str, str]]) -> Any:
        if isinstance(value, dict):
            return {k: cls._mask_declared(v, forms) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [cls._mask_declared(item, forms) for item in value]
        if isinstance(value, str):
            return cls._replace_forms(value, forms)
        return value

    _NAME_WORDS = frozenset({
        "pass", "pwd", "passcode", "token", "auth", "authorization", "bearer", "jwt", "cookie", "session",
        "signature", "sig", "sas", "otp", "totp", "hotp", "pin", "secret", "secrets", "csrf", "xsrf", "apikey",
        "apitoken", "accesstoken", "refreshtoken", "idtoken", "authtoken", "sessionid", "sessiontoken",
        "sessionkey", "accesskey", "accountkey", "privatekey", "secretkey", "clientsecret", "subscriptionkey",
        "hmackey", "signingkey",
    })
    _NAME_CONTAINS = ("password", "passwd", "passphrase", "credential", "apikey")
    _NOT_SECRET_KEYS = frozenset({
        "primary", "foreign", "sort", "sorting", "partition", "range", "hash", "composite", "unique", "natural",
        "surrogate", "cluster", "clustering", "shard", "routing", "dedup", "deduplication", "idempotency",
        "cache", "row", "object", "map", "dict", "lookup", "group", "translation", "message", "column", "field",
        "json", "item", "entry", "short", "hot", "public", "publishable", "file", "image", "asset", "label",
        "tag", "music", "door", "answer", "redis", "kms", "attr", "attribute", "strategy", "wildcard", "tracker",
        "fn", "function", "react", "list", "registry", "config", "setting", "settings", "env", "metadata",
    })
    _NOT_SECRET_TOKENS = frozenset({
        "page", "next", "prev", "previous", "continuation", "pagination", "progress", "resumption", "sync",
        "cursor", "idempotency", "request", "correlation", "cancellation", "cancel", "stop", "end", "start", "eos",
        "bos", "pad", "unk", "sep", "mask", "special", "native", "logging", "max", "min", "design", "color",
        "lexer", "parser", "syntax", "continue",
    })
    _NOT_SECRET_SESSIONS = frozenset({
        "sync", "async", "synchronize", "db", "database", "http", "conference", "chat", "training", "class",
        "game", "practice", "study", "workout", "tool", "sql", "orm", "requests", "aiohttp",
    })
    _NOT_SECRET_SIGNATURES = frozenset({"thought", "thinking", "function", "method"})
    _SECRET_CODES = frozenset({
        "recovery", "backup", "mfa", "otp", "totp", "verification", "auth", "authorization", "security", "access",
    })
    _TRAILING = frozenset({
        "confirm", "confirmation", "new", "old", "current", "value", "plain", "raw", "b64", "base64", "enc",
        "encrypted", "hash", "hashed", "str", "string", "header",
    })
    _NOT_A_VALUE = frozenset({
        "count", "max", "min", "limit", "type", "url", "uri", "endpoint", "expires", "expiry", "expiration",
        "ttl", "length", "size", "method", "mode", "scheme", "provider", "name", "required", "enabled", "version",
        "format", "location", "path", "file", "hint", "rules", "policy", "status", "state",
    })

    _PRIVATE_KEY_BLOCK = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
    _TOKEN_KINDS: tuple[tuple[str, str], ...] = (
        ("API key", r"sk-[A-Za-z0-9_-]{20,}"),
        ("Stripe key", r"(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{10,}|whsec_[A-Za-z0-9]{24,}"),
        ("GitHub token", r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"),
        ("GitLab token", r"glpat-[A-Za-z0-9_-]{20,}"),
        ("Slack token", r"xox[abprs]-[A-Za-z0-9-]{10,}"),
        ("AWS access key", r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
        ("AWS session token", r"(?:IQoJb3JpZ2lu|FwoGZXIvYXdz)[A-Za-z0-9+/=]{40,}"),
        ("Google API key", r"AIza[0-9A-Za-z_-]{35}"),
        ("Google OAuth token", r"ya29\.[A-Za-z0-9_-]{20,}|GOCSPX-[A-Za-z0-9_-]{20,}"),
        ("SendGrid key", r"SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"),
        ("Twilio key", r"SK[0-9a-f]{32}"),
        ("Mailgun key", r"key-[0-9a-f]{32}"),
        ("Shopify token", r"shp(?:at|ss|ca|pa)_[0-9a-fA-F]{32}"),
        ("Atlassian token", r"ATATT[A-Za-z0-9_=-]{40,}"),
        ("DigitalOcean token", r"do[por]_v1_[0-9a-f]{64}"),
        ("Vault token", r"hv[sb]\.[A-Za-z0-9_-]{20,}"),
        ("Notion token", r"secret_[A-Za-z0-9]{43}|ntn_[A-Za-z0-9]{40,}"),
        ("Linear key", r"lin_api_[A-Za-z0-9]{40}"),
        ("Postman key", r"PMAK-[0-9a-f]{24}-[0-9a-f]{34}"),
        ("PyPI token", r"pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{50,}"),
        ("Hugging Face token", r"hf_[A-Za-z0-9]{30,}"),
        ("npm token", r"npm_[A-Za-z0-9]{30,}"),
        ("Groq key", r"gsk_[A-Za-z0-9]{40,}"),
        ("Replicate token", r"r8_[A-Za-z0-9]{30,}"),
        ("Perplexity key", r"pplx-[A-Za-z0-9]{40,}"),
        ("Telegram bot token", r"\d{8,10}:AA[A-Za-z0-9_-]{33}"),
        ("Discord bot token", r"[MNO][A-Za-z0-9_-]{23,27}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,40}"),
        ("JWT", r"eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"),
    )
    _TOKEN_FORMATS = re.compile(
        r"(?<![A-Za-z0-9_-])(?:" + "|".join(f"(?P<t{i}>{p})" for i, (_, p) in enumerate(_TOKEN_KINDS))
        + r")(?![A-Za-z0-9_-])"
    )
    _URL_SECRETS = re.compile(
        r"(?P<telegram>(?<=/bot)\d{6,12}:[A-Za-z0-9_-]{30,})"
        r"|(?<=hooks\.slack\.com/services/)(?P<slack>T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]+)"
        r"|(?<=/api/webhooks/)(?P<discord>\d+/[A-Za-z0-9_-]{30,})"
    )
    _AUTH_SCHEME_VALUE = re.compile(r"(?i)\b(Bearer|Basic)[ \t]+(?=[^\s]*[A-Za-z0-9])([A-Za-z0-9._~+/-]{16,}=*)")
    _SPLIT_NAME = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")

    @staticmethod
    def _marker(reason: str) -> str:
        return f"[masked: {reason}]"

    @staticmethod
    def _is_marker(value: str) -> bool:
        return value.startswith("[masked")

    @classmethod
    def _name_parts(cls, name: str) -> list[str]:
        parts: list[str] = []
        for chunk in re.split(r"[^A-Za-z0-9]+", name):
            parts.extend(p.lower() for p in cls._SPLIT_NAME.findall(chunk))
        return parts

    @classmethod
    def _name_reason(cls, name: str | None) -> str | None:
        if not name:
            return None
        parts = cls._name_parts(name)
        while parts and (parts[-1] in cls._TRAILING or parts[-1].isdigit()):
            parts.pop()
        if not parts or any(p in cls._NOT_A_VALUE for p in parts):
            return None
        last = parts[-1]
        prev = parts[-2] if len(parts) > 1 else ""
        if last == "key":
            if not prev:
                return "key"
            return None if prev in cls._NOT_SECRET_KEYS else f"{prev} key"
        if last == "code":
            return f"{prev} code" if prev in cls._SECRET_CODES else None
        if last == "id":
            return "session id" if prev == "session" else None
        if ((last == "token" and prev in cls._NOT_SECRET_TOKENS) or (last == "session" and prev in cls._NOT_SECRET_SESSIONS)
                or (last in ("signature", "sig") and prev in cls._NOT_SECRET_SIGNATURES)):
            return None
        for word in (last, prev + last):
            for w in cls._NAME_CONTAINS:
                if w in word:
                    return w
            if word in cls._NAME_WORDS:
                return word
        return None

    @classmethod
    def is_sensitive_name(cls, name: str | None) -> bool:
        return cls._name_reason(name) is not None

    @classmethod
    def _secret_forms(cls, secrets: Mapping[str, str] | None) -> list[tuple[str, str]]:
        forms: dict[str, str] = {}
        for name, value in (secrets or {}).items():
            if value and len(value) >= 6:
                for form in cls._forms_of(value):
                    forms.setdefault(form, f"secret {name}")
        for value in cls._typed_passwords.get() or ():
            for form in cls._forms_of(value):
                forms.setdefault(form, "password")
        return sorted(forms.items(), key=lambda f: len(f[0]), reverse=True)

    @staticmethod
    def _forms_of(value: str) -> tuple[str, str, str]:
        return value, quote(value, safe=""), json.dumps(value)[1:-1]

    @classmethod
    def _replace_forms(cls, s: str, forms: list[tuple[str, str]]) -> str:
        present = {form: name for form, name in forms if form in s}
        if not present:
            return s
        pattern = "|".join(re.escape(form) for form in sorted(present, key=len, reverse=True))
        return re.sub(pattern, lambda m: cls._marker(present[m.group(0)]), s)

    @classmethod
    def _token_marker(cls, m: re.Match[str]) -> str:
        return cls._marker(next(cls._TOKEN_KINDS[int(k[1:])][0] for k, v in m.groupdict().items() if v))

    @classmethod
    def _mask_in_text(cls, s: str, forms: list[tuple[str, str]]) -> str:
        s = cls._replace_forms(s, forms)
        s = cls._TOKEN_FORMATS.sub(cls._token_marker, s)
        s = cls._URL_SECRETS.sub(lambda m: cls._marker(f"{m.lastgroup.capitalize()} token"), s)
        return cls._AUTH_SCHEME_VALUE.sub(
            lambda m: f"{m.group(1)} " + cls._marker("bearer token" if m.group(1).lower() == "bearer" else "basic credentials"), s)

    @staticmethod
    def _looks_like_credential(value: Any) -> bool:
        v = str(value)
        return len(v) >= 16 and not re.search(r"\s", v) and bool(re.search(r"[A-Za-z]", v)) and bool(re.search(r"\d", v))

    _NAMED_SECRET = re.compile(r"(?i)(?:(?:bearer|basic|token|apikey)\s+)?\[masked: (?:secret [^\]]+|password)\]")

    @classmethod
    def _named_secret(cls, value: Any, forms: list[tuple[str, str]]) -> str | None:
        if not isinstance(value, str) or not forms:
            return None
        masked = cls._mask_in_text(value, forms)
        return masked if cls._NAMED_SECRET.fullmatch(masked) else None

    @classmethod
    def _mask_string(cls, s: str, forms: list[tuple[str, str]]) -> str:
        if cls._PRIVATE_KEY_BLOCK.search(s):
            return cls._marker("private key")
        if re.match(r"https?://\S+$", s):
            return cls._safe_url(s, forms)
        return cls._mask_in_text(s, forms)

    @classmethod
    def _mask_query(cls, query: str) -> str:
        out: list[str] = []
        for part in query.split("&"):
            name, eq, _value = part.partition("=")
            reason = cls._name_reason(name) if eq else None
            if reason == "key" and not cls._looks_like_credential(_value):
                reason = None
            out.append(f"{name}={cls._marker(reason)}" if reason else part)
        return "&".join(out)

    @classmethod
    def safe_connection_string(cls, connection_string: str, secrets: Mapping[str, str] | None = None) -> str:
        s = str(connection_string).strip()
        if not s:
            return s
        forms = cls._secret_forms(secrets)
        if cls._declared_only.get():
            return cls._mask_declared(s, forms)

        if cls._URL_PARTS.match(s):
            return cls._mask_in_text(cls._mask_url_parts(s), forms)

        parts: list[str] = []
        buf: list[str] = []
        quote_ch: str | None = None
        i = 0
        while i < len(s):
            ch = s[i]
            i += 1
            if quote_ch == "}" and ch == "}" and s[i:i + 1] == "}":
                buf.append("}}")
                i += 1
            elif quote_ch:
                buf.append(ch)
                if ch == quote_ch:
                    quote_ch = None
            elif ch in ("'", '"'):
                quote_ch = ch
                buf.append(ch)
            elif ch == "{":
                quote_ch = "}"
                buf.append(ch)
            elif ch == ";":
                parts.append("".join(buf))
                buf = []
            else:
                buf.append(ch)
        parts.append("".join(buf))

        masked_parts: list[str] = []
        for raw in parts:
            stripped = raw.strip()
            if not stripped or "=" not in stripped:
                masked_parts.append(raw)
                continue
            leading = raw[:len(raw) - len(raw.lstrip(" "))]
            key, _value = raw[len(leading):].split("=", 1)
            reason = cls._name_reason(key.strip())
            masked_parts.append(f"{leading}{key}={cls._marker(reason)}" if reason else raw)

        return cls._mask_in_text(";".join(masked_parts), forms)

    @classmethod
    def safe_url(cls, url: str, secrets: Mapping[str, str] | None = None) -> str:
        return cls._safe_url(url, cls._secret_forms(secrets))

    _URL_PARTS = re.compile(r"^([A-Za-z][A-Za-z0-9+.\-]*://)([^/?#]*)(.*)$", re.DOTALL)

    @classmethod
    def _mask_url_parts(cls, s: str) -> str:
        m = cls._URL_PARTS.match(s)
        if not m:
            return s
        scheme, netloc, rest = m.groups()
        if "@" in netloc:
            userinfo, host = netloc.rsplit("@", 1)
            if ":" in userinfo:
                user = userinfo.split(":", 1)[0]
                netloc = f"{user}:{cls._marker('password')}@{host}"
            elif cls._looks_like_credential(userinfo):
                netloc = f"{cls._marker('URL credentials')}@{host}"
        before_hash, hash_sign, fragment = rest.partition("#")
        path, question, query = before_hash.partition("?")
        if question:
            before_hash = f"{path}?{cls._mask_query(query)}"
        return f"{scheme}{netloc}{before_hash}{hash_sign}{fragment}"

    @classmethod
    def _safe_url(cls, url: str, forms: list[tuple[str, str]]) -> str:
        s = str(url).strip()
        if cls._declared_only.get():
            return cls._mask_declared(s, forms)
        return cls._mask_in_text(cls._mask_url_parts(s), forms) if s else s

    @classmethod
    def safe_json(cls, data: Any, secrets: Mapping[str, str] | None = None) -> Any:
        forms = cls._secret_forms(secrets)
        if cls._declared_only.get():
            return cls._mask_declared(data, forms)

        def _scrub(value: Any, reason: str | None) -> Any:
            if isinstance(value, dict):
                return {k: _scrub(v, cls._name_reason(str(k))) for k, v in value.items()}
            if isinstance(value, (list, tuple)):
                return [_scrub(item, reason) for item in value]
            if value is None or isinstance(value, bool):
                return value
            if reason and (reason != "key" or cls._looks_like_credential(value)):
                return cls._named_secret(value, forms) or cls._marker(reason)
            if isinstance(value, str):
                return cls._mask_string(value, forms)
            return value

        return _scrub(data, None)

    @classmethod
    def safe_dict(cls, data: dict[str, JsonValue] | None, secrets: Mapping[str, str] | None = None) -> dict[str, JsonValue]:
        return cls.safe_json(data, secrets) if data else {}

    _TEXT_NAME = (
        r"(?:proxy-authorization|authorization|x-api-key|api[_-]?key|access[_-]?token|refresh[_-]?token|"
        r"id[_-]?token|auth[_-]?token|token|client[_-]?secret|secret|password|passwd|pwd|session[_-]?id|"
        r"cookie|signature|sig|credentials?|csrf[_-]?token|xsrf[_-]?token)"
    )
    _TEXT_PAIR = re.compile(
        rf"""
        (?P<prefix>
            (?<![A-Za-z0-9_-])["']?(?P<key>[A-Za-z0-9_-]*?(?P<name>{_TEXT_NAME}))["']?
            [ \t]*(?:=>|:|=)[ \t]*
            (?:(?:bearer|basic|token|apikey)[ \t]+)?
        )
        (?:
            (?P<quote>["'])(?P<quoted>[^"'\r\n]+)(?P=quote)
          | (?P<value>[^"',;\s}}\])(]++)(?!\()
        )
        """,
        re.VERBOSE | re.IGNORECASE,
    )

    @classmethod
    def safe_text(cls, text: Any, secrets: Mapping[str, str] | None = None) -> str:
        s = str(text).strip()
        if not s:
            return s
        if cls._declared_only.get():
            return cls._mask_declared(s, cls._secret_forms(secrets))
        if cls._PRIVATE_KEY_BLOCK.search(s):
            return cls._marker("private key")
        forms = cls._secret_forms(secrets)
        s = re.sub(r"\b[A-Za-z][A-Za-z0-9+.\-]{0,30}://[^\s\"'<>]+", lambda m: cls._mask_url_parts(m.group(0)), s)

        def _pair(m: re.Match[str]) -> str:
            if cls._name_reason(m.group("key")) is None:
                return m.group(0)
            reason = re.sub(r"[-_]", " ", m.group("name").lower())
            if m.group("quoted") is not None:
                quoted = m.group("quoted")
                if len(quoted) < 4 or cls._is_marker(quoted):
                    return m.group(0)
                q = m.group("quote")
                return f"{m.group('prefix')}{q}{cls._marker(reason)}{q}"
            value = m.group("value")
            scheme_word = re.search(r"(?i)(?:bearer|basic|token|apikey)[ \t]+$", m.group("prefix"))
            if len(value) < 6 or not value[0].isalnum() or not (scheme_word or re.search(r"\d", value)):
                return m.group(0)
            return f"{m.group('prefix')}{cls._marker(reason)}"

        s = cls._TEXT_PAIR.sub(_pair, s)
        return cls._mask_in_text(s, forms)
