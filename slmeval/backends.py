"""Model backends: local Ollama, Anthropic API, and a 'gold' oracle for testing the harness."""
from __future__ import annotations

import json
import time
import urllib.request
from dataclasses import dataclass, field


@dataclass
class Completion:
    text: str
    latency_s: float
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None
    extra: dict = field(default_factory=dict)


class OllamaBackend:
    """Calls a local Ollama server (default http://localhost:11434).

    Qwen3 thinking is turned off (think=False) so we measure the fast, direct-answer
    mode that a production extraction service would use. With constrained=True the
    JSON Schema is passed as Ollama's `format`, which forces schema-shaped output.
    """
    kind = "local"

    def __init__(self, model: str, host: str = "http://localhost:11434", constrained: bool = False,
                 num_ctx: int = 8192, think: bool = False, timeout: float = 600, max_tokens: int = 1024):
        self.model, self.host, self.constrained = model, host.rstrip("/"), constrained
        # max_tokens caps runaway repetition: the longest correct answer in the test sets is ~400 tokens.
        self.num_ctx, self.think, self.timeout, self.max_tokens = num_ctx, think, timeout, max_tokens

    def complete(self, system: str, user: str, schema: dict | None = None) -> Completion:
        body = {
            "model": self.model, "stream": False, "think": self.think,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": {"temperature": 0, "num_ctx": self.num_ctx, "num_predict": self.max_tokens},
            "format": schema if (self.constrained and schema) else "json",
        }
        req = urllib.request.Request(f"{self.host}/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.loads(r.read())
        except Exception as e:  # noqa: BLE001 - recorded as a failed example
            return Completion("", time.perf_counter() - t0, error=repr(e))
        err = "max_tokens" if data.get("done_reason") == "length" else None
        return Completion(
            data.get("message", {}).get("content", ""), time.perf_counter() - t0,
            data.get("prompt_eval_count", 0), data.get("eval_count", 0), error=err,
            extra={"eval_duration_s": data.get("eval_duration", 0) / 1e9,
                   "load_duration_s": data.get("load_duration", 0) / 1e9},
        )


class AnthropicBackend:
    """Calls the Claude API. Credentials: `ant auth login` or ANTHROPIC_API_KEY."""
    kind = "api"

    def __init__(self, model: str = "claude-sonnet-5-5", effort: str = "medium", max_tokens: int = 8000):
        import anthropic
        self.client = anthropic.Anthropic()
        self.model, self.effort, self.max_tokens = model, effort, max_tokens

    def complete(self, system: str, user: str, schema: dict | None = None) -> Completion:
        import anthropic
        t0 = time.perf_counter()
        try:
            resp = self.client.messages.create(
                model=self.model, max_tokens=self.max_tokens,
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                output_config={"effort": self.effort},
                messages=[{"role": "user", "content": user}],
            )
        except anthropic.APIStatusError as e:
            return Completion("", time.perf_counter() - t0, error=f"{e.status_code}: {e.message}")
        except anthropic.APIConnectionError as e:
            return Completion("", time.perf_counter() - t0, error=f"connection: {e}")
        lat = time.perf_counter() - t0
        text = "".join(b.text for b in resp.content if b.type == "text")
        u = resp.usage
        err = "refusal" if resp.stop_reason == "refusal" else (
            "max_tokens" if resp.stop_reason == "max_tokens" else None)
        return Completion(text, lat, u.input_tokens + (u.cache_read_input_tokens or 0)
                          + (u.cache_creation_input_tokens or 0), u.output_tokens, error=err,
                          extra={"cache_read": u.cache_read_input_tokens or 0,
                                 "cache_write": u.cache_creation_input_tokens or 0,
                                 "uncached_in": u.input_tokens})


class GoldBackend:
    """Returns the gold label (optionally corrupted). Used to test the harness end to end."""
    kind = "oracle"

    def __init__(self, corrupt: float = 0.0, seed: int = 0):
        import random
        self.corrupt, self.rng, self.gold = corrupt, random.Random(seed), None

    def complete(self, system: str, user: str, schema: dict | None = None) -> Completion:
        if self.rng.random() < self.corrupt:
            return Completion("not json", 0.0)
        return Completion(json.dumps(self.gold), 0.0)
