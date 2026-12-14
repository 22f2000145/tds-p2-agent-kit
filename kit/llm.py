"""Runtime LLM layer with automatic fallback: use any free or paid LLM, switch when one fails.

Pick your LLMs in .env, best first (2-3 recommended so one failing is never fatal):

    LLM_CHAIN=gemini,openrouter,groq           # names from PROVIDERS below (also nvidia, deepseek, ollama, ...)
    GEMINI_API_KEY=...   OPENROUTER_API_KEY=...   GROQ_API_KEY=...
    GEMINI_MODEL=auto                          # auto = pick a good tool-calling model from the provider's list

If a provider fails (rate limit, outage, bad key, model removed, timeout, empty reply) the SAME request goes to the
next one at once; the failed one rests for a while (cooldown) and is tried again after that. All providers speak the
OpenAI chat format, so a task can switch provider halfway through and keep its whole history.

`claude-sdk` may be the first entry: it means "my agent uses the Claude Agent SDK first". LLMChain skips it; your
agent runs the SDK, and when `is_provider_error(exc)` is true it falls back to `run_tool_loop` with this chain.

    from kit.llm import LLMChain, run_tool_loop, basic_tools
    chain = LLMChain.from_env()
    text = await run_tool_loop(chain, system=SYSTEM, user=prompt, tools=TG_TOOLS + basic_tools(task_dir),
                               guard=guard, max_turns=80)
"""
import asyncio
import json
import logging
import os
import re
import time
import uuid

log = logging.getLogger("llm")

# name -> (base_url, key env var, default model). Base URLs are the providers' OpenAI-compatible endpoints.
PROVIDERS = {
    "gemini":     ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY", "auto"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "auto"),
    "groq":       ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "auto"),
    "nvidia":     ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY", "auto"),   # build.nvidia.com (Nemotron etc.)
    "deepseek":   ("https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", "deepseek-chat"),
    "ollama":     ("http://localhost:11434/v1", None, "auto"),
    "anthropic":  ("https://api.anthropic.com/v1/", "ANTHROPIC_API_KEY", "claude-sonnet-5-5"),
    "openai":     ("https://api.openai.com/v1", "OPENAI_API_KEY", ""),
    "custom":     ("", "CUSTOM_API_KEY", ""),      # any OpenAI-compatible server: CUSTOM_BASE_URL + CUSTOM_MODEL
}
SDK_NAMES = {"claude-sdk", "claude"}               # handled by the agent itself, not by LLMChain

COOLDOWN = {"rate_limit": 60, "server": 30, "network": 20, "empty": 30, "bad_request": 300,
            "auth": 3600, "model": 3600}


class AllProvidersFailed(RuntimeError):
    pass


def _err_kind(exc: Exception) -> str:
    """Classify an API error: which cooldown applies."""
    status = getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)
    name = type(exc).__name__
    text = str(exc).lower()
    if status == 429 or "ratelimit" in name.lower() or "quota" in text or "rate limit" in text:
        return "rate_limit"
    if status in (401, 403) or "authentication" in name.lower() or "permission" in name.lower():
        return "auth"
    if status == 404 or "model" in text and ("not found" in text or "does not exist" in text or "decommission" in text):
        return "model"
    if status and status >= 500:
        return "server"
    if status in (400, 413, 422):
        return "bad_request"
    if "timeout" in name.lower() or "connection" in name.lower() or isinstance(exc, (OSError, asyncio.TimeoutError)):
        return "network"
    return "server"


def is_provider_error(exc: Exception) -> bool:
    """For Claude-SDK-first agents: should this exception make the task fall back to the next LLM?"""
    text = f"{type(exc).__name__} {exc}".lower()
    return any(k in text for k in ("rate", "limit", "overload", "429", "529", "500", "502", "503", "auth", "401",
                                   "credit", "quota", "timeout", "connection", "unavailable", "usage"))


class Provider:
    def __init__(self, name: str, base_url: str, api_key: str, model: str, timeout: float = 120):
        from openai import AsyncOpenAI           # pip install openai
        self.name, self.base_url, self.model = name, base_url, model
        self.auto = model == "auto"              # re-pick if the picked model disappears
        self.client = AsyncOpenAI(base_url=base_url, api_key=api_key or "none", timeout=timeout, max_retries=0)
        self.rest_until = 0.0
        self.last_error = ""

    def resting(self) -> float:
        return max(0.0, self.rest_until - time.monotonic())

    async def resolve_model(self) -> str:
        if self.model and self.model != "auto":
            return self.model
        self.model = await pick_model(self)
        log.info("llm: %s auto-picked model %s", self.name, self.model)
        return self.model


async def pick_model(p: Provider) -> str:
    """Choose a tool-calling chat model from the provider's /models list."""
    page = await p.client.models.list()
    items = [m.model_dump() if hasattr(m, "model_dump") else dict(m) for m in page.data]
    ids = [str(m.get("id", "")).removeprefix("models/") for m in items]
    bad = re.compile(r"embed|tts|whisper|audio|image|vision-only|guard|moderation|transcri|realtime|live|aqa|imagen|veo|"
                     r"learnlm|gemma-3n|lite|nano|search|computer|robotics", re.I)
    if p.name == "openrouter":
        free = [m for m in items if str(m.get("id", "")).endswith(":free")
                and "tools" in (m.get("supported_parameters") or []) and not bad.search(str(m.get("id")))]
        free.sort(key=lambda m: m.get("context_length") or 0, reverse=True)
        if free:
            return free[0]["id"]
    good = [i for i in ids if i and not bad.search(i)]
    prefs = {"gemini": [r"gemini-[\d.]+-flash$", r"gemini-[\d.]+-pro$", r"gemini-.*flash", r"gemini-.*pro"],
             "groq": [r"gpt-oss-120b", r"llama-3\.3-70b", r"kimi", r"qwen", r"llama"],
             "nvidia": [r"nemotron.*ultra", r"nemotron.*super", r"nemotron", r"deepseek", r"llama-3\.3-70b"]}.get(p.name, [r"."])
    for pat in prefs:
        hits = sorted([i for i in good if re.search(pat, i) and "preview" not in i and "exp" not in i], reverse=True) \
            or sorted([i for i in good if re.search(pat, i)], reverse=True)
        if hits:
            return hits[0]
    if good:
        return good[0]
    raise RuntimeError(f"{p.name}: no usable model in /models; set {p.name.upper()}_MODEL in .env")


class LLMChain:
    def __init__(self, providers: list[Provider], max_wait: float = 180):
        if not providers:
            raise AllProvidersFailed("LLM_CHAIN has no usable provider: check LLM_CHAIN and the API keys in .env")
        self.providers, self.max_wait = providers, max_wait
        self.current = providers[0].name

    @classmethod
    def from_env(cls, env=None) -> "LLMChain":
        env = env if env is not None else os.environ
        names = [n.strip().lower() for n in (env.get("LLM_CHAIN") or "").split(",") if n.strip()]
        if not names:
            names = [n for n in ("gemini", "openrouter", "groq", "nvidia", "deepseek", "anthropic", "openai")
                     if env.get(PROVIDERS[n][1] or "")]
        out = []
        for n in names:
            if n in SDK_NAMES:
                continue
            if n not in PROVIDERS:
                raise ValueError(f"LLM_CHAIN: unknown provider {n!r}; use {', '.join(PROVIDERS)} or claude-sdk")
            base, key_var, model = PROVIDERS[n]
            base = env.get(f"{n.upper()}_BASE_URL") or base
            key = env.get(key_var, "") if key_var else ""
            model = env.get(f"{n.upper()}_MODEL") or model
            if key_var and not key:
                log.warning("llm: %s skipped: %s is empty", n, key_var)
                continue
            if not base or not model:
                log.warning("llm: %s skipped: set %s_BASE_URL and %s_MODEL", n, n.upper(), n.upper())
                continue
            out.append(Provider(n, base, key, model, float(env.get("LLM_TIMEOUT", "120"))))
        return cls(out, float(env.get("LLM_MAX_WAIT", "180")))

    async def chat(self, messages: list[dict], tools: list[dict] | None = None, **kw):
        """One chat completion. Tries providers in order, skipping resting ones; waits for the first to come back
        (up to max_wait) if all rest. Returns (message, provider_name)."""
        deadline = time.monotonic() + self.max_wait
        while True:
            errors = []
            for p in self.providers:
                if p.resting():
                    errors.append(f"{p.name}: resting {p.resting():.0f}s ({p.last_error})")
                    continue
                try:
                    model = await p.resolve_model()
                    args = dict(model=model, messages=messages, **kw)
                    if tools:
                        args["tools"] = tools
                    r = await p.client.chat.completions.create(**args)
                    msg = r.choices[0].message if r.choices else None
                    if msg is None or not (msg.content or msg.tool_calls):
                        raise _Empty("empty reply")
                    if p.name != self.current:
                        log.warning("llm: switched %s -> %s", self.current, p.name)
                        self.current = p.name
                    return msg, p.name
                except Exception as e:
                    kind = "empty" if isinstance(e, _Empty) else _err_kind(e)
                    p.rest_until = time.monotonic() + COOLDOWN[kind]
                    p.last_error = f"{kind}: {str(e)[:160]}"
                    if kind == "model" and p.auto:
                        p.model = "auto"                  # pick again next time
                    log.warning("llm: %s failed (%s), trying the next one", p.name, p.last_error)
                    errors.append(f"{p.name}: {p.last_error}")
            wait = min(p.resting() for p in self.providers)
            if time.monotonic() + wait > deadline:
                raise AllProvidersFailed("every LLM failed:\n  " + "\n  ".join(errors))
            log.warning("llm: all providers resting, waiting %.0fs", wait)
            await asyncio.sleep(wait + 0.05)


class _Empty(Exception):
    pass


# ---------------------------------------------------------------- tool loop

def _tool_text(result) -> str:
    if isinstance(result, dict) and isinstance(result.get("content"), list):
        return "\n".join(str(c.get("text", "")) for c in result["content"] if isinstance(c, dict)) or "(no output)"
    return str(result)


def _denied(g) -> str | None:
    h = (g or {}).get("hookSpecificOutput") or {}
    if h.get("permissionDecision") == "deny":
        return h.get("permissionDecisionReason") or "blocked"
    return None


def _schema(t) -> dict:
    return {"type": "function", "function": {"name": t.name, "description": getattr(t, "description", "") or t.name,
                                             "parameters": t.input_schema or {"type": "object", "properties": {}}}}


async def run_tool_loop(chain: LLMChain, system: str, user: str, tools: list, guard=None, max_turns: int = 80,
                        on_event=None, messages: list | None = None) -> str:
    """Call the LLM, run the tools it asks for (each through guard() first), repeat until it answers in text.
    on_event(kind, data) is called for "tool", "blocked", "switch" and "text" (use it for the trail log).
    Returns the final text. Provider switches keep the full history."""
    by_name = {t.name: t for t in tools}
    schemas = [_schema(t) for t in tools]
    msgs = messages if messages is not None else [{"role": "system", "content": system}, {"role": "user", "content": user}]
    last = chain.current
    n_calls = 0
    for _ in range(max_turns):
        msg, used = await chain.chat(msgs, schemas)
        if used != last and on_event:
            on_event("switch", f"{last} -> {used}")
        last = used
        calls = list(msg.tool_calls or [])
        if msg.content and on_event:
            on_event("text", msg.content)
        if not calls:
            return msg.content or ""
        ids = []
        for c in calls:                                   # our own ids: valid for every provider after a switch
            n_calls += 1
            ids.append(f"call_{n_calls}_{uuid.uuid4().hex[:6]}")
        msgs.append({"role": "assistant", "content": msg.content or None, "tool_calls": [
            {"id": i, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments or "{}"}}
            for i, c in zip(ids, calls)]})
        for i, c in zip(ids, calls):
            name = c.function.name
            try:
                args = json.loads(c.function.arguments or "{}")
                if not isinstance(args, dict):
                    raise ValueError("arguments must be a JSON object")
            except Exception as e:
                out = f"ERROR: invalid JSON arguments ({e}). Call {name} again with a valid JSON object."
            else:
                t = by_name.get(name)
                why = _denied(await guard({"tool_name": name, "tool_input": args}, i, None)) if guard else None
                if t is None:
                    out = f"ERROR: no tool named {name!r}. Available: {', '.join(by_name)}"
                elif why:
                    out = f"BLOCKED: {why}"
                    if on_event:
                        on_event("blocked", f"{name}: {why}")
                else:
                    if on_event:
                        on_event("tool", {"name": name, "input": args})
                    try:
                        out = _tool_text(await t.handler(args))
                    except Exception as e:
                        out = f"ERROR: {type(e).__name__}: {e}"
            msgs.append({"role": "tool", "tool_call_id": i, "content": out[:20000]})
    return f"(stopped after {max_turns} turns)"


# ---------------------------------------------------------------- basic tools for non-SDK builds

def basic_tools(task_dir: str, hide: list[str] = ()) -> list:
    """Bash / Read / Write tools confined to the task folder. Names and inputs match the Claude tools, so the same
    guard() covers them. Bash runs in bubblewrap (network on: curl/python can fetch web pages)."""
    from kit.compat import tool, ok, run_sandboxed

    def inside(p: str) -> str:
        real = os.path.realpath(os.path.join(task_dir, os.path.expanduser(p)))
        base = os.path.realpath(task_dir)
        if real != base and not real.startswith(base + os.sep):
            raise PermissionError(f"{p} is outside the task folder {task_dir}")
        return real

    @tool("Bash", "Run a shell command in the task folder (sandboxed; network on). Returns output and exit code.",
          {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]})
    async def bash(args):
        return ok(await run_sandboxed(args["command"], task_dir, hide=list(hide)))

    @tool("Read", "Read a text file in the task folder.",
          {"type": "object", "properties": {"file_path": {"type": "string"}}, "required": ["file_path"]})
    async def read(args):
        with open(inside(args["file_path"]), errors="replace") as f:
            return ok(f.read()[:50000])

    @tool("Write", "Write a text file in the task folder.",
          {"type": "object", "properties": {"file_path": {"type": "string"}, "content": {"type": "string"}},
           "required": ["file_path", "content"]})
    async def write(args):
        path = inside(args["file_path"])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(args["content"])
        return ok(f"wrote {len(args['content'])} chars to {path}")

    return [bash, read, write]
