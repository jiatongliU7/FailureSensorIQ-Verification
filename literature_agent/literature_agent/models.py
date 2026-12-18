"""Replaceable model interface. Authentication is supplied via environment variables."""
from dataclasses import dataclass, field
from contextlib import nullcontext
import os
from typing import Protocol
from .core import SCHEMA, digest
from .transport import Transport


@dataclass
class Completion:
    text: str
    usage: dict = field(default_factory=dict)
    cached: bool = False


class ModelClient(Protocol):
    model: str
    identity: str

    def generate(self, messages: list[dict], schema: dict) -> Completion: ...


class HTTPModel:
    def __init__(self, settings, transport=None):
        self.settings = settings
        self.model = settings.model
        if not self.model:
            raise ValueError("Set model in config or LIT_MODEL")
        self.url = settings.model_base_url.rstrip("/")
        if not self.url:
            self.url = "http://localhost:11434" if settings.model_backend == "ollama" else "https://api.openai.com/v1"
        self.transport = transport or Transport(settings.timeout)
        self.identity = digest({"backend": settings.model_backend, "url": self.url, "model": self.model,
                                "format": settings.response_format, "extra": settings.model_extra, "ollama_think": settings.ollama_think})

    def generate(self, messages, schema):
        if self.settings.model_backend == "ollama":
            options = {"temperature": 0, **self.settings.model_extra}
            payload = {"model": self.model, "messages": messages, "format": schema, "stream": False, "options": options}
            if self.settings.ollama_think is not None:
                payload["think"] = self.settings.ollama_think
            reply = self.transport.json(self.url + "/api/chat", payload=payload)
            if not isinstance(reply, dict) or reply.get("done") is not True or reply.get("done_reason") == "length":
                raise RuntimeError("Incomplete Ollama generation")
            text = (reply.get("message") or {}).get("content")
            usage = {"input_tokens": reply.get("prompt_eval_count"), "output_tokens": reply.get("eval_count")}
        else:
            headers = {}
            key = os.environ.get(self.settings.model_key_env)
            if key:
                headers["Authorization"] = "Bearer " + key
            payload = {"model": self.model, "messages": messages, "stream": False, **self.settings.model_extra}
            if self.settings.response_format == "json_schema":
                payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "literature_result", "strict": True, "schema": schema}}
            elif self.settings.response_format == "json_object":
                payload["response_format"] = {"type": "json_object"}
            reply = self.transport.json(self.url + "/chat/completions", payload=payload, headers=headers)
            choices = reply.get("choices") if isinstance(reply, dict) else None
            if not isinstance(choices, list) or not choices:
                raise RuntimeError("Model response contains no choices")
            choice = choices[0]
            if choice.get("finish_reason") != "stop" or (choice.get("message") or {}).get("refusal"):
                raise RuntimeError("Model refused, truncated, or did not finish normally")
            text = (choice.get("message") or {}).get("content")
            raw_usage = reply.get("usage") or {}
            usage = {"input_tokens": raw_usage.get("prompt_tokens"), "output_tokens": raw_usage.get("completion_tokens")}
            details = raw_usage.get("prompt_tokens_details")
            if isinstance(details, dict) and "cached_tokens" in details:
                usage["cached_tokens"] = details["cached_tokens"]
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("Model returned empty/non-text content")
        for k, value in list(usage.items()):
            if type(value) is not int or value < 0:
                usage[k] = None
        usage["response_model"] = reply.get("model")
        usage["cost_usd"] = None
        rates = [self.settings.input_usd_per_million, self.settings.output_usd_per_million]
        if all(rate is not None for rate in rates) and all(usage[k] is not None for k in ["input_tokens", "output_tokens"]):
            usage["cost_usd"] = (usage["input_tokens"] * rates[0] + usage["output_tokens"] * rates[1]) / 1_000_000
        return Completion(text, usage)

    def complete(self, messages):
        """Compatibility with v0.1 core.verify and existing custom clients."""
        result = self.generate(messages, SCHEMA)
        return result.text, result.usage


class CachedModel:
    def __init__(self, client, store, enabled=True, *, call_gate=None):
        self.client, self.store, self.enabled = client, store, enabled
        self.model, self.identity = client.model, client.identity
        self.call_gate = call_gate

    def _generate(self, messages, schema):
        # The cache owner takes a slot; coalesced waiters do not consume slots.
        with self.call_gate if self.call_gate is not None else nullcontext():
            return self.client.generate(messages, schema)

    def generate(self, messages, schema):
        key = {"identity": self.identity, "messages": messages, "schema": schema}
        if not self.enabled:
            return self._generate(messages, schema)

        def generate():
            result = self._generate(messages, schema)
            return {"text": result.text, "usage": result.usage}

        saved, hit = self.store.get_or_compute("model-v2", key, 604800, generate)
        if hit:
            # Only the caller that performed inference incurs tokens and cost.
            return Completion(saved["text"], {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0,
                                              "original_usage": saved["usage"]}, True)
        return Completion(saved["text"], saved["usage"])
