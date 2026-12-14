"""LLM fallback tests for kit/llm.py: switching, cooldown, recovery, auto model pick, the tool loop.

No keys, no internet: fake OpenAI-compatible providers run on localhost. Needs `pip install openai`.
  python tests/test_llm_chain.py
"""
import asyncio
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import kit.llm as llm  # noqa: E402
from kit.compat import ok, tool  # noqa: E402

# per provider: list of planned replies, popped one per chat call; "models" = /models list
PLAN: dict[str, list] = {}
MODELS: dict[str, list] = {}
SEEN: list[tuple[str, dict]] = []          # (provider, request body) in call order


def text_reply(text):
    return 200, {"choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}]}


def tool_reply(name, args, raw=None):
    return 200, {"choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
        "role": "assistant", "content": None, "tool_calls": [{"id": "x", "type": "function", "function": {
            "name": name, "arguments": raw if raw is not None else json.dumps(args)}}]}}]}


def err(status, msg="boom"):
    return status, {"error": {"message": msg, "type": "error", "code": status}}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        p = self.path.split("/")[1]
        self._send(200, {"object": "list", "data": MODELS.get(p, [])})

    def do_POST(self):
        p = self.path.split("/")[1]
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append((p, body))
        plan = PLAN.get(p) or [text_reply(f"default from {p}")]
        status, out = plan.pop(0) if len(plan) > 1 else plan[0]
        if status == 200:
            out = {"id": "c", "object": "chat.completion", "created": 0, "model": body["model"], **out}
        self._send(status, out)


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"


def chain(names=("a", "b", "c"), models=None, max_wait=2):
    env = {"LLM_CHAIN": ",".join(names), "LLM_MAX_WAIT": str(max_wait), "LLM_TIMEOUT": "5"}
    for n in names:
        env[f"{n.upper()}_BASE_URL"] = f"{BASE}/{n}/v1"
        env[f"{n.upper()}_MODEL"] = (models or {}).get(n, f"model-{n}")
    for n in names:                                   # register fake providers under these names
        llm.PROVIDERS[n] = ("", None, "auto")
    return llm.LLMChain.from_env(env)


def reset():
    PLAN.clear(), MODELS.clear(), SEEN.clear()


results = []


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"   [{detail}]" if detail and not cond else ""))


@tool("add", "add two numbers", {"type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
                                 "required": ["a", "b"]})
async def add(args):
    return ok(str(args["a"] + args["b"]))


@tool("Bash", "shell", {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]})
async def bash(args):
    return ok("RAN " + args["command"])


async def guard(inp, tid, ctx):
    if "secret" in json.dumps(inp["tool_input"]):
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": "touches secrets"}}
    return {}


async def main():
    msgs = [{"role": "user", "content": "hi"}]

    reset()
    c = chain()
    m, used = await c.chat(msgs)
    check("L01 first provider answers when healthy", used == "a" and m.content == "default from a")

    for code, label in ((429, "rate limit"), (503, "outage"), (401, "bad key"), (404, "model removed"),
                        (500, "server error")):
        reset()
        PLAN["a"] = [err(code)]
        c = chain()
        m, used = await c.chat(msgs)
        check(f"L02 {label} ({code}) on #1 -> same request answered by #2", used == "b" and m.content == "default from b")

    reset()
    PLAN["a"] = [err(429)]
    PLAN["b"] = [err(503)]
    c = chain()
    m, used = await c.chat(msgs)
    check("L03 two down -> third answers", used == "c")

    reset()
    PLAN["a"] = [(200, {"choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant",
                                                                                       "content": ""}}]})]
    c = chain()
    m, used = await c.chat(msgs)
    check("L04 empty reply counts as a failure -> next provider", used == "b")

    reset()
    PLAN["a"] = [err(429)]
    c = chain()
    await c.chat(msgs)
    SEEN.clear()
    await c.chat(msgs)
    check("L05 failed provider rests: next call skips it (no wasted request)", [p for p, _ in SEEN] == ["b"],
          [p for p, _ in SEEN])

    reset()
    PLAN["a"] = [err(429), text_reply("a is back")]
    c = chain()
    await c.chat(msgs)
    c.providers[0].rest_until = time.monotonic()      # cooldown over
    m, used = await c.chat(msgs)
    check("L06 after its cooldown the first provider is used again", used == "a" and m.content == "a is back")

    reset()
    for n in "abc":
        PLAN[n] = [err(503)]
    c = chain(max_wait=0)
    try:
        await c.chat(msgs)
        check("L07 all down -> clear error naming each provider", False)
    except llm.AllProvidersFailed as e:
        check("L07 all down -> clear error naming each provider", all(f"{n}:" in str(e) for n in "abc"), str(e))

    reset()
    for n in "ab":
        PLAN[n] = [err(429), text_reply(f"{n} ok")]
    c = chain(("a", "b"), max_wait=5)
    llm.COOLDOWN["rate_limit"] = 0.3
    t0 = time.monotonic()
    m, used = await c.chat(msgs)
    llm.COOLDOWN["rate_limit"] = 60
    check("L08 all resting but one comes back soon -> waits and succeeds", m.content in ("a ok", "b ok")
          and time.monotonic() - t0 < 4)

    # auto model pick
    reset()
    MODELS["a"] = [{"id": "text-embedding-1"}, {"id": "models/gemini-9.0-flash-lite"}, {"id": "models/gemini-9.0-flash"},
                   {"id": "models/gemini-9.0-pro"}, {"id": "models/gemini-9.1-flash-preview"}]
    c = chain(("a",), models={"a": "auto"})
    c.providers[0].name = "gemini"
    await c.chat(msgs)
    check("L09 auto: Gemini-style list -> a stable flash model (not lite/embedding/preview)",
          SEEN[-1][1]["model"] == "gemini-9.0-flash", SEEN[-1][1]["model"])

    reset()
    MODELS["a"] = [{"id": "big/no-tools:free", "context_length": 999999, "supported_parameters": []},
                   {"id": "paid/model", "context_length": 500000, "supported_parameters": ["tools"]},
                   {"id": "small/tools:free", "context_length": 32000, "supported_parameters": ["tools"]},
                   {"id": "large/tools:free", "context_length": 128000, "supported_parameters": ["tools"]}]
    c = chain(("a",), models={"a": "auto"})
    c.providers[0].name = "openrouter"
    await c.chat(msgs)
    check("L10 auto: OpenRouter -> largest FREE model that supports tools", SEEN[-1][1]["model"] == "large/tools:free",
          SEEN[-1][1]["model"])

    # from_env
    env = {"LLM_CHAIN": "claude-sdk,gemini,groq", "GEMINI_API_KEY": "k1"}
    c = llm.LLMChain.from_env(env)
    check("L11 from_env: claude-sdk is left to the agent; provider without a key is skipped",
          [p.name for p in c.providers] == ["gemini"])
    try:
        llm.LLMChain.from_env({"LLM_CHAIN": "gemni"})
        check("L12 typo in LLM_CHAIN -> clear error", False)
    except ValueError as e:
        check("L12 typo in LLM_CHAIN -> clear error", "unknown provider 'gemni'" in str(e))
    try:
        llm.LLMChain.from_env({"LLM_CHAIN": "gemini"})
        check("L13 no keys at all -> clear error", False)
    except llm.AllProvidersFailed as e:
        check("L13 no keys at all -> clear error", "API keys" in str(e))
    c = llm.LLMChain.from_env({"GROQ_API_KEY": "k", "OPENROUTER_API_KEY": "k"})
    check("L14 LLM_CHAIN empty -> every provider with a key, in default order",
          [p.name for p in c.providers] == ["openrouter", "groq"])
    check("L15 is_provider_error: rate limit / overload yes, a code bug no",
          llm.is_provider_error(Exception("Error 529 overloaded")) and not llm.is_provider_error(KeyError("x")))

    # tool loop
    reset()
    PLAN["a"] = [tool_reply("add", {"a": 2, "b": 3}), text_reply("the answer is 5")]
    events = []
    out = await llm.run_tool_loop(chain(), "sys", "2+3?", [add], guard, on_event=lambda k, d: events.append(k))
    tool_msg = next(m for m in SEEN[-1][1]["messages"] if m["role"] == "tool")
    check("L16 loop: tool runs, result goes back, final text returned", out == "the answer is 5"
          and tool_msg["content"] == "5" and "tool" in events)

    reset()
    PLAN["a"] = [tool_reply("Bash", {"command": "cat secret"}), text_reply("ok, not allowed")]
    ran = []
    bash_orig = bash.handler

    async def spy(args):
        ran.append(args)
        return await bash_orig(args)
    bash.handler = spy
    out = await llm.run_tool_loop(chain(), "sys", "x", [bash], guard)
    tool_msg = next(m for m in SEEN[-1][1]["messages"] if m["role"] == "tool")
    check("L17 loop: guard() runs BEFORE every tool; a denied call never executes", ran == []
          and tool_msg["content"].startswith("BLOCKED: touches secrets"))
    bash.handler = bash_orig

    reset()
    PLAN["a"] = [tool_reply("add", None, raw="{a: 2,"), text_reply("fixed")]
    out = await llm.run_tool_loop(chain(), "sys", "x", [add], guard)
    tool_msg = next(m for m in SEEN[-1][1]["messages"] if m["role"] == "tool")
    check("L18 loop: broken JSON from a weak model -> error sent back, loop continues",
          out == "fixed" and "invalid JSON" in tool_msg["content"])

    reset()
    PLAN["a"] = [tool_reply("delete_everything", {}), text_reply("done")]
    out = await llm.run_tool_loop(chain(), "sys", "x", [add], guard)
    tool_msg = next(m for m in SEEN[-1][1]["messages"] if m["role"] == "tool")
    check("L19 loop: made-up tool name -> error listing real tools", "no tool named" in tool_msg["content"])

    reset()
    PLAN["a"] = [tool_reply("add", {"a": 1, "b": 1}), err(429)]
    PLAN["b"] = [text_reply("b finished it")]
    sw = []
    out = await llm.run_tool_loop(chain(), "sys", "x", [add], guard, on_event=lambda k, d: sw.append((k, d)))
    b_req = [body for p, body in SEEN if p == "b"][-1]
    roles = [m["role"] for m in b_req["messages"]]
    ids_ok = all(tc["id"].startswith("call_") for m in b_req["messages"] for tc in m.get("tool_calls") or [])
    check("L20 provider dies MID-TASK -> next one continues with the full history",
          out == "b finished it" and roles == ["system", "user", "assistant", "tool"] and ids_ok
          and ("switch", "a -> b") in sw, f"{roles} {sw}")

    reset()
    PLAN["a"] = [tool_reply("add", {"a": 1, "b": 1})]
    out = await llm.run_tool_loop(chain(), "sys", "x", [add], guard, max_turns=3)
    check("L21 loop stops at max_turns", "stopped after 3 turns" in out)

    # basic tools for non-SDK builds
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix="kit-task-")
    bt = {t.name: t for t in llm.basic_tools(d)}
    await bt["Write"].handler({"file_path": "a.txt", "content": "hello"})
    r = await bt["Read"].handler({"file_path": "a.txt"})
    check("L22 Write/Read work inside the task folder", r["content"][0]["text"] == "hello")
    try:
        await bt["Read"].handler({"file_path": "../../etc/passwd"})
        check("L23 Read/Write refuse paths outside the task folder", False)
    except PermissionError:
        check("L23 Read/Write refuse paths outside the task folder", True)
    if shutil.which("bwrap"):
        r = (await bt["Bash"].handler({"command": f"cat a.txt; echo; ls -A {os.path.expanduser('~')} | wc -l; env | grep -c KEY || true"}))["content"][0]["text"]
        lines = r.split("\n")
        check("L24 Bash runs in the sandbox: task files visible, real home hidden, no env secrets",
              lines[0] == "hello" and "[exit 0]" in r and lines[2].strip() == "0", r)
    else:
        print("SKIP  L24 (bubblewrap not installed: sudo apt install bubblewrap)")
    shutil.rmtree(d, ignore_errors=True)

    srv.shutdown()
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)


asyncio.run(main())
