# TDS Project 2 agent kit: build guide + test suite

A spec and a ~200-check test suite for building a **safe, always-on Telegram agent** that solves
IIT Madras *Tools in Data Science* Project 2 tasks from `@tdsiitmbot` on your own account,
using **any** AI: Claude, Gemini (free), OpenRouter free models, Groq or a local Ollama model.

This repo contains **no agent code and no keys**. You (or your AI coding agent) build `agent.py` from
[`BUILD.md`](BUILD.md), drop it in the repo root, and the tests in [`TESTS.md`](TESTS.md) tell you if it is correct and safe.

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
pip install -r requirements.txt          # telethon, python-dotenv (+ your LLM SDK)
cp .env.example .env                     # fill in keys (see BUILD.md §3); never commit .env
# give BUILD.md + TESTS.md + tests/ to your AI coding agent with the prompt in BUILD.md §8
python tests/test_guard.py               # then test_approvals, test_github, test_catchup, scenarios, security_audit
```

## What's inside
| Path | |
|---|---|
| [`BUILD.md`](BUILD.md) | Architecture, free/paid stack options, the exact interface the tests need, behaviour + security rules, owner commands, a ready prompt for your AI coding agent, 24/7 server setup |
| [`TESTS.md`](TESTS.md) | Every test file, every scenario (T01–T12, H01–H13 in the real P2 formats, L01–L12), the security audit sections, running them from Telegram (`!hardtest`, `!alltests`), how to add your own |
| `tests/` | The test suite (fake Telegram + fake bot; live suite for real web/GitHub) |
| `kit/compat.py` | For non-Claude builds: SDK-compatible `tool()` decorator, `ok()`, OpenAI-style tool schemas, bubblewrap sandbox runner |
| `scripts/server.sh` | Laptop-side helper for the server: status, trail, logs, restart, deploy, ssh |
| `.env.example` | All settings with comments |

## Golden rules
1. Never paste your Telegram login code, session file, `.env` or tokens into any chat (AI or human).
2. Keep **your agent's** repo **private**. `.env`, `secrets/` and `*.session` stay out of git (the audit checks every commit).
3. Only one running copy per Telegram login.
4. After the project, terminate the server and revoke the tokens you used.
5. Follow the course's rules on what you may share and reuse for Project 2.

## License
MIT. Use it, change it, share it.
