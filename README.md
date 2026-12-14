# TDS Project 2 agent kit: build guide + test suite

A spec and a ~200-check test suite for building a **safe, always-on Telegram agent** that solves
IIT Madras *Tools in Data Science* Project 2 tasks from `@tdsiitmbot` on your own account,
using **any** AI: Claude, Gemini (free), OpenRouter free models, Groq or a local Ollama model.

This repo contains **no agent code and no keys**. You build `agent.py` with any LLM, free or paid (DeepSeek,
Nemotron, Gemini, Qwen, Llama, Claude, ChatGPT ...): paste the ready prompts in [`prompts/`](prompts) one at a time, save
each answer, and run `python scripts/check.py N`. It says PASS, or prints the exact fix prompt to paste next.
You only check. The agent itself can run on 2–3 **free** LLMs (Gemini, OpenRouter, Groq: no paid plan needed), with the same
work tools as a Claude build (shell, files, web fetch, web search), and switches to the next LLM by itself when one fails.

## How it works (simple)

The agent runs on a small always-on server (for example an AWS free-tier machine), so it keeps working when your laptop or phone is off.

1. **Waiting.** When there is no question, the agent just stays logged in to Telegram as you, on one open connection.
   It does not check every minute and it does not refresh. Waiting uses almost no CPU and no LLM usage.
2. **A question arrives.** When `@tdsiitmbot` sends a message, Telegram pushes it down that open connection
   within about a second, the same way a new WhatsApp message pops up on your phone.
3. **Who sent it?** If it is from the bot, the message goes into a queue (the "inbox").
   Messages from anyone else are ignored.
4. **A worker picks it up.** A loop is always waiting on the inbox. It waits 3 seconds in case the bot
   sends the question in several parts, groups them, and starts a fresh LLM session for this one task.
5. **The LLM does the task.** It reads the question, runs code, fetches pages or uses GitHub if needed, replies to the bot
   (`/answer <slug> VALUE`, a reply, or a button tap), reads the verdict, and fixes and retries if it was wrong.
6. **It tells you.** A short summary goes to your private status group. Then it goes back to waiting.

**What if…**

| Situation | What happens |
|---|---|
| Laptop or phone is off | Nothing changes. The agent is on the server |
| The bot is quiet or down for hours | The agent just keeps waiting. When the bot comes back, its messages are pushed as usual |
| The agent crashes | `systemd` (`Restart=always`) starts it again in seconds |
| The server reboots | The service is `enabled`, so it starts again on boot |
| The network drops for a moment | Telethon reconnects by itself |
| A question comes **while the agent is restarting** | Not lost. On startup it reads the bot chat and handles any bot message newer than the last one it finished (saved in `logs/last_bot_msg.json`), and it re-checks the bot chat every 2 minutes as a safety net. It tells you "🔁 Caught up N message(s)" and first checks whether the question is already answered, so it never wastes one of the 3 daily changes |
| A message would arrive twice (live + catch-up) | Each message is handled once. Messages older than 6 hours and old `!commands` from before the restart are ignored |

You can check it at any time: send `!status` in the status group.
Run only **one** copy at a time (one Telegram login), so don't start it on your laptop while the server copy is running.

## Why the tests matter
The agent runs as **your Telegram account** while you sleep. A careless build can:
reply to strangers, post in your groups, leak your login session or API keys, trust a poisoned web page,
or invent a GitHub URL. Every one of those has a test here.

## Quick start
```bash
git clone https://github.com/<you>/<this-repo> my-agent && cd my-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                     # TG_API_ID/HASH, LLM_CHAIN=gemini,openrouter,groq + keys; never commit .env
python scripts/check.py setup            # fix what it marks FAIL
python scripts/check.py prompt 1         # paste into your LLM, save the answer as parts/01_config.py
python scripts/check.py 1                # PASS -> prompt 2 ... ; FAIL -> paste the fix prompt it gives you
```
Full walkthrough: [`BUILD.md` §0](BUILD.md#0-quick-path-paste-save-check). Then put it online for free: [`deploy/`](deploy/README.md).

## What's inside
| Path | |
|---|---|
| [`BUILD.md`](BUILD.md) | Architecture, free/paid stack options, the exact interface the tests need, behaviour + security rules, owner commands, a ready prompt for your AI coding agent, 24/7 server setup |
| [`TESTS.md`](TESTS.md) | Every test file, every scenario (T01–T12, H01–H13 in the real P2 formats, L01–L12), the security audit sections, running them from Telegram (`!hardtest`, `!alltests`), how to add your own |
| `tests/` | The test suite (fake Telegram + fake bot; live suite for real web/GitHub) |
| [`deploy/`](deploy/README.md) | Run it 24/7 for free: Azure for Students (no card), Oracle Always Free, Google Cloud e2-micro, AWS Free plan. Plain steps for the account, the server and clean-up |
| `scripts/deploy.sh`, `scripts/server_setup.sh` | One-command deploy from the laptop, safe to repeat: checks, copies over SSH, installs, starts an always-restarting service, verifies |
| [`prompts/`](prompts) | `00_rules.txt` + one detailed prompt per part (`01_config` … `10_test_commands`, `11_setup`) and `12_deploy` (for an AI coding agent that deploys it): every name, message text and rule spelled out, so free models get it right |
| `scripts/check.py` | The doctor: `setup`, `prompt N`, `N` (check a stage), `all`, `ping` (test each LLM), `7 --llm`; writes a fix prompt on failure |
| `scripts/assemble.py` | Joins `parts/*.py` into one `agent.py` (check.py runs it for you) |
| `kit/llm.py` | Runtime LLM layer: `LLM_CHAIN` fallback across Gemini, OpenRouter, Groq, NVIDIA, DeepSeek, Ollama, Anthropic, OpenAI or any OpenAI-compatible server; tool loop; sandboxed basic tools |
| `kit/compat.py` | For non-Claude builds: SDK-compatible `tool()` decorator, `ok()`, OpenAI-style tool schemas, bubblewrap sandbox runner |
| `.env.example` | All settings with comments |

## Golden rules
1. Never paste your Telegram login code, session file, `.env` or tokens into any chat (AI or human).
2. Keep **your agent's** repo **private**. `.env`, `secrets/` and `*.session` stay out of git (the audit checks every commit).
3. Only one running copy per Telegram login.
4. After the project, terminate the server and revoke the tokens you used.
5. Follow the course's rules on what you may share and reuse for Project 2.

## License
MIT. Use it, change it, share it.
