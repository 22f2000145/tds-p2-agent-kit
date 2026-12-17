# TDS Project 2 agent kit: build your own P2 agent with any LLM, free

A complete guide, ready-made prompts and a ~250-check test suite for building a **safe, always-on Telegram agent**
that solves IIT Madras *Tools in Data Science* Project 2 questions from `@tdsiitmbot` on your own Telegram account,
while you sleep.

- **An AI does the work.** Open this folder in a free AI coding agent and say "set up my P2 agent". It builds,
  tests and deploys everything by following [`AGENTS.md`](AGENTS.md). You only answer its questions, type your keys
  and logins where it tells you, and say yes or no.
- **No paid plan needed.** Free coding agent, free LLMs for the agent itself (Gemini, OpenRouter, Groq, taking over
  from each other automatically), free cloud server.
- **Runs 24/7 for free** on Azure for Students (no card), Oracle Cloud, Google Cloud or AWS, with one command.
- **Safe by design.** It talks only to the bot, your private status group and **your own P2 group** (you type its
  name once). Every other group or chat is refused without even asking. It never leaks your login or keys.
- **Team tasks work.** In tasks like *Agent Relay* it posts your fragment in your P2 group, tags your teammates so
  their phones ping, keeps checking until the deadline and submits as soon as all fragments are there. When the bot
  posts something in your group it replies if it's meant for you, and stays out of agreement games like Split the Marks.
- **GitHub without the nagging.** Tasks that need a repo or gist run without asking, but only on NEW repos it creates
  (your existing repos are never changed). Repos are kept for you to delete; gists delete themselves 20 min after
  submitting.

This repo has **no agent code and no keys**: your AI builds your own `agent.py` from the prompts and checks here.

---

## Quick start: let an AI do it (recommended)

**1. Install one free AI coding agent** (it needs a terminal; on Windows use **WSL**: Microsoft Store → "Ubuntu").

| Agent | Cost | Install |
|---|---|---|
| **Gemini CLI** | Free with a Google account | Install Node.js (https://nodejs.org), then `npm install -g @google/gemini-cli`, run `gemini` and sign in with Google |
| **Qwen Code** | Free account | Node.js, then `npm install -g @qwen-code/qwen-code`, run `qwen` |
| **GitHub Copilot** (VS Code, agent mode) | Free tier; free Pro for verified students | VS Code → Extensions → GitHub Copilot → Chat → *Agent* mode |
| OpenCode / Cline / Aider | Free with a free OpenRouter key | see their websites |
| Claude Code, Codex | Paid plans | see their websites |

**2. Get this repo and open it in the agent:**
```bash
git clone https://github.com/Atulpandey1226/tds-p2-agent-kit.git my-agent
cd my-agent
gemini            # or: qwen / claude / codex / opencode ... (Copilot: open the folder in VS Code)
```

**3. Type this to the agent:**
> Read AGENTS.md and set up my P2 agent from start to finish. Ask me whenever you need something from me.

That's all. If the session ends or the agent gets confused, open it again in the same folder and say
**"Read AGENTS.md and continue"**: it runs `python scripts/check.py next` and picks up where it stopped.

### What the AI will ask YOU to do (it tells you exactly how, step by step)

| When | You do | Why the AI can't |
|---|---|---|
| Start | Type your computer password for `sudo apt install ...` (only if something is missing) | your password |
| Keys + login | A **pop-up page opens in your browser**: get the free keys (each box has a "Where do I get this?" link), paste them in, press **Save & test** (✅/❌ per key), then log in to Telegram on the same page (phone → code from the Telegram app) and press **Done** | your keys and code never go into the chat; the AI only sees ✅/❌ |
| Deploy | Make a free cloud account, click a few boxes (no card needed on Azure for Students), tell the AI the server IP and where the key file downloaded | your account, your card/email |
| Test in Telegram (after the deploy) | Send `!status` in the "🤖 TDS P2 Agent" group, `/test_agent` to @tdsiitmbot (the AI waits for the bot's **Correct**), then `!alltests` in the group: every test runs on the cloud and posts ✅/❌. The AI reads the same results from the server's logs | it's your Telegram |
| Always | Say yes or no when it asks permission | you're the boss |

**Never paste passwords, codes or keys into the chat.** A good agent following AGENTS.md will never ask for them:
it opens the pop-up page instead (`python scripts/keys.py`, only on your computer, closes when you press Done).

### The checks (so nothing breaks silently)

| When | Check | What it proves |
|---|---|---|
| On the laptop (the AI alone) | `python scripts/check.py fulltest` → **FULL TEST OK** | every offline test, a real `/test_agent` (the AI sends it), 16 scenarios, 17 hard scenarios, the live suite |
| Before the cloud | `python scripts/check.py predeploy` → **PRE-DEPLOY OK** | keys work, Telegram login works, LLMs answer, all offline tests pass, the laptop copy is stopped |
| After the cloud | `python scripts/check.py postdeploy` → **POST-DEPLOY OK** | on the server: running, survives reboot and crash, logged in, keys locked, LLMs answer from there, only port 22 open |
| In Telegram (you) | you send `/test_agent` → `python scripts/check.py livetest` says **LIVE TEST OK** | the cloud copy really solves a bot task and the bot says Correct |
| In Telegram (you) | you send `!alltests` in your status group → `python scripts/check.py servertests` | the cloud copy runs every test and posts ✅/❌; the AI reads the same results from the server's logs |

The deploy command runs predeploy and postdeploy by itself. You can run any of them again later.

### How long

About 1.5–3 hours the first time, most of it the AI working. Your part is about 30–40 minutes of keys, logins and clicks.

---

## Manual mode (no AI coding agent)

Only if you can't use a coding agent: you copy each prompt into an LLM chat yourself and run the checks.
The steps below are what the AI does in the quick start.

### The steps

| Step | What you do | Time |
|---|---|---|
| 1 | Install the tools on your laptop | 10 min |
| 2 | Make your own private copy of this repo | 5 min |
| 3 | Get your keys: Telegram API + 2–3 free LLM keys | 20 min |
| 4 | Type your keys and log in to Telegram on the pop-up page | 10 min |
| 5 | Build the agent: 10 prompts, paste → save → check | 60–90 min |
| 6 | Test everything on the laptop (automatic) | 30–60 min |
| 7 | Check, put it online 24/7 for free, check again, test in Telegram | 40–70 min |
| 8 | Daily use, and when P2 is over | - |

#### Step 1. Install the tools

You need a terminal with Linux tools:
- **Windows:** install **WSL** (Microsoft Store → "Ubuntu"), open "Ubuntu", and do everything there.
- **macOS / Linux:** your normal terminal.

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip git bubblewrap   # Ubuntu / WSL
# macOS: brew install python git   (bubblewrap is Linux-only: the shell tests skip it; the server has it)
```

#### Step 2. Make your own PRIVATE copy

Your agent will run as **your** Telegram account, so keep your copy private:
1. On GitHub: **+** → **Import repository** (or create a new **private** repo), and import this repo's URL.
2. Clone your private copy:
   ```bash
   git clone https://github.com/<your-username>/<your-private-repo>.git my-agent && cd my-agent
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
   (Run `source .venv/bin/activate` again every time you open a new terminal for this project.)

#### Step 3. Get your keys (all free)

| Key | Where | How |
|---|---|---|
| **Telegram API id + hash** | https://my.telegram.org | Log in with your phone number (the code arrives in the Telegram app) → **API development tools** → fill in any app name (e.g. `p2agent`) and short name → **Create**. Copy **api_id** (a number) and **api_hash** (32 letters/digits). |
| **Gemini** (main LLM) | https://aistudio.google.com | Sign in with Google → **Get API key** → **Create API key**. |
| **OpenRouter** (backup 1) | https://openrouter.ai | Sign in → **Keys** → **Create key**. Free models (DeepSeek, Qwen, Nemotron, Llama) cost nothing. |
| **Groq** (backup 2) | https://console.groq.com | Sign in → **API Keys** → **Create API key**. |
| Your P2 group's name | Telegram: the name of your trio group, exactly as shown (e.g. `TDS Trio 7`) | Everyone's group is different, so type yours (`P2_GROUP` in `.env`, or the pop-up / `setup.py` asks). The agent reads and posts ONLY there. Leave empty to skip team tasks. |
| GitHub token (optional) | github.com → Settings → Developer settings → **Tokens (classic)** | Only if P2 asks for GitHub work. Scopes: `repo`, `workflow`, `gist`. Runs without asking, only on repos it creates; repos kept for you to delete, gists auto-deleted 20 min after submitting. |

Optional extra LLMs: NVIDIA (build.nvidia.com, Nemotron), DeepSeek API (paid, cheap), Ollama (local), Claude
(subscription token via `claude setup-token`). Details: [BUILD.md §2–3](BUILD.md#2-pick-your-stack-paid-or-free).

**Never paste these keys into any chat, AI or human.** They go only into the `.env` file on your machine.

#### Step 4. Type your keys and log in (pop-up page)

```bash
python scripts/keys.py
```
A page opens in your browser (only on your computer). Paste each key from Step 3, press **💾 Save & test keys**
(✅ / ❌ next to each one), then in section 4 log in to Telegram: press **Start** in @tdsiitmbot first, type your phone
number with `+91`, then the code from the Telegram app (and your 2-step password if you have one). Press **Done**.
No browser? `python scripts/keys.py --terminal` asks the same questions in the terminal (typing hidden).

Then:
```bash
python scripts/check.py setup      # every line should say PASS
python scripts/check.py ping       # each LLM answers and can call tools
```

#### Step 5. Build the agent (paste → save → check, 10 times)

The agent is split into 9 small files so that even a free chat model can write each one in a single answer.
For each stage **N = 1, 2, … 10**:

1. Print the prompt:
   ```bash
   python scripts/check.py prompt N
   ```
   (It is also saved in `logs/prompts/prompt_N.txt`.)
2. Open a **new chat** in your LLM (DeepSeek, Gemini, ChatGPT ...) and paste the **whole** prompt.
3. Copy only the Python code from the answer (without the ```` ``` ```` lines) and save it as the file the prompt
   names, e.g. `parts/01_config.py` (create the `parts/` folder the first time: `mkdir -p parts`).
4. Check it:
   ```bash
   python scripts/check.py N
   ```
   - **All PASS** → go to stage N+1.
   - **FAIL** → it prints a **fix prompt** (also saved in `logs/prompts/fix_N.txt`). Paste that into the same chat,
     save the new answer over the same file, and run the check again. 1–3 rounds are normal for free models.

| Stage | File | What it is |
|---|---|---|
| 1 | `parts/01_config.py` | settings, secrets list, Telegram client |
| 2 | `parts/02_guard.py` | the safety guard for every file/shell action |
| 3 | `parts/03_approvals.py` | asking you Allow / Block in the status group |
| 4 | `parts/04_telegram_tools.py` | talking to the bot (send, click, wait, read) |
| 5 | `parts/05_github.py` | GitHub actions (automatic, only on repos it creates; gists auto-deleted) |
| 6 | `parts/06_catchup.py` | never missing a question during a restart |
| 7 | `parts/07_tasks.py` | the brain: system prompt, LLM with fallback, task runner |
| 8 | `parts/08_owner.py` | your `!commands` in Telegram |
| 9 | `parts/09_main.py` | startup |
| 10 | `parts/10_test_commands.py` | run all the tests from Telegram (`!selftest`, `!alltests` …) |

Then:
```bash
python scripts/check.py prompt setup     # save the answer as setup.py
python scripts/check.py all              # every offline test: should all PASS
python scripts/check.py 7 --llm          # 3 practice tasks with your real LLMs against a fake bot
```

Tips: paste the whole prompt, rules included. If an answer is cut off, say "continue, give the complete file
again". If one model keeps failing a stage, paste the fix prompt into another model.
Have an AI coding agent that edits files itself (Gemini CLI, Claude Code, Copilot agent, Aider, Cline)? Give it the
prompt in [BUILD.md §8](BUILD.md#8-prompt-to-paste-into-your-ai-coding-agent) and it does Step 5 by itself.

#### Step 6. Test everything on the laptop (automatic)

```bash
python scripts/check.py fulltest       # 30-60 min, nothing to do: wait for FULL TEST OK
```
It runs every offline test, a real `/test_agent` (it sends it from your account, starts the agent, waits for the
bot's **Correct**, stops the agent), 16 scenarios, 17 hard scenarios and the live suite. A private group
**"🤖 TDS P2 Agent"** appears in your Telegram: that is where the agent reports and where you give commands.

#### Step 7. Put it online 24/7 (free)

**Check 1 of 2** first:
```bash
python scripts/check.py predeploy      # must end with PRE-DEPLOY OK
```
Pick a platform and follow its page (account, which boxes to click, clean-up):

| Platform | Card? | Page |
|---|---|---|
| **Azure for Students** | **No**, college email | [deploy/azure-students.md](deploy/azure-students.md) |
| **Oracle Cloud Always Free** | Yes, only to verify | [deploy/oracle.md](deploy/oracle.md) |
| **Google Cloud e2-micro** | Yes, only to verify | [deploy/google-cloud.md](deploy/google-cloud.md) |
| **AWS Free plan** (~6 months) | Yes, only to verify | [deploy/aws.md](deploy/aws.md) |

While creating the server, the cloud page gives you a **key file to download** (keep it). Then:
```bash
bash scripts/deploy.sh USER@PUBLIC-IP "PATH-OF-THE-DOWNLOADED-KEY"   # USER: ubuntu / azureuser (see the page)
# e.g.  bash scripts/deploy.sh ubuntu@1.2.3.4 "C:\Users\you\Downloads\tg-agent.pem"
```
It runs check 1 again, installs, starts the agent as a service that restarts by itself and after reboots, runs
**check 2 of 2** (`postdeploy`) on the server, and ends with **DONE** (or a FAIL line that says what to do: table in
[deploy/README.md](deploy/README.md#if-something-fails)).

Then test the **cloud** copy in Telegram: send `!status` in your status group, and
```bash
python scripts/check.py livetest       # when it says NOW: send /test_agent to @tdsiitmbot -> LIVE TEST OK
```
Finally send `!alltests` in your status group: the cloud copy runs every test and posts ✅/❌ for each (20–40 min).
`python scripts/check.py servertests` shows the same results from the server's logs.

Prefer an AI to do it? `python scripts/check.py prompt deploy` → give the text to your AI coding agent. You only
approve steps and tell it the server IP and where the key file downloaded.

#### Step 8. Every day, and when P2 is over

```bash
bash scripts/deploy.sh status    # is it running? last log lines
bash scripts/deploy.sh trail     # everything it did, one line per action
bash scripts/deploy.sh update    # you changed the code: copy it and restart
python scripts/check.py postdeploy   # full health check of the server, any time
python scripts/check.py livetest     # real test through Telegram, any time (+ send /test_agent)
```
Changed a key? `python scripts/keys.py`, then `bash scripts/deploy.sh` again (`update` copies code only).
In Telegram, in your "🤖 TDS P2 Agent" group (send `!help` to see them all, grouped):

| Group | Commands |
|---|---|
| 📊 Status | `!status` |
| 📜 Logs | `!trail` (last actions) · `!log` (last log lines, keys hidden) · `!perms` (every permission asked) |
| 🎛 Control | `!pause` · `!resume` · `!stop` · `!allow N` / `!block N` |
| 🧪 Tests | `!tests` (a menu: pick Quick / Permissions / Scenarios / Hard / **Full**) · or directly: `!livetest` · `!selftest` · `!permtest` · `!scenariotest` · `!hardtest` · `!alltests` = `!fulltest` (everything) · `!testtrail` (steps of the last run) |
| 🖥 Server | `!autostop` · `!shutdown` |
When it asks 🔐 *Permission* or *Question*, tap the poll or reply `allow` / `block` (no answer in 10 min = blocked).

**Never run `python agent.py` on your laptop while the server copy runs.**

When P2 is over: delete the cloud server and its disk (section D of your platform page), revoke the GitHub token and
the LLM keys, and in Telegram → Settings → Devices, end the agent's session.

---

## How it works (simple)

The agent runs on a small always-on cloud server (free: see Step 7), so it keeps working when your laptop or phone is off.

1. **Waiting.** When there is no question, the agent just stays logged in to Telegram as you, on one open connection.
   It does not check every minute and it does not refresh. Waiting uses almost no CPU and no LLM usage.
2. **A question arrives.** When `@tdsiitmbot` sends a message, Telegram pushes it down that open connection
   within about a second, the same way a new WhatsApp message pops up on your phone.
3. **Who sent it?** If it is from the bot (in your private chat with it, or posted in **your P2 group**), the message
   goes into a queue (the "inbox"). Messages from anyone else, teammates included, never start a task.
4. **A worker picks it up.** A loop is always waiting on the inbox. It waits 3 seconds in case the bot
   sends the question in several parts, groups them, and starts a fresh LLM session for this one task.
5. **The LLM does the task.** It reads the question, runs code, fetches pages or uses GitHub if needed, replies to the bot
   (`/answer <slug> VALUE`, a reply, or a button tap), reads the verdict, and fixes and retries if it was wrong.
6. **It tells you.** A short summary goes to your private status group. Then it goes back to waiting.
7. **Team tasks.** If a task needs your trio (e.g. Agent Relay fragments), it posts your part in your P2 group, tags
   your teammates, and comes back every 10 minutes (and whenever someone posts there) until it can submit or the
   deadline passes. Bot posts in your group that aren't meant for you, and agreement games like Split the Marks, it
   leaves alone.

**What if…**

| Situation | What happens |
|---|---|
| Laptop or phone is off | Nothing changes. The agent is on the server |
| The bot is quiet or down for hours | The agent just keeps waiting. When the bot comes back, its messages are pushed as usual |
| The agent crashes | `systemd` (`Restart=always`) starts it again in seconds |
| The server reboots | The service is `enabled`, so it starts again on boot |
| The network drops for a moment | Telethon reconnects by itself |
| A question comes **while the agent is restarting** | Not lost. On startup it reads the bot chat and handles any bot message newer than the last one it finished (saved in `logs/last_bot_msg.json`), and it re-checks the bot chat every 2 minutes as a safety net. It tells you "🔁 Caught up N message(s)" and first checks whether the question is already answered, so it never wastes one of the 3 daily changes |
| The bot posts in your P2 group **while the agent is restarting** | Same: bot posts in your group are caught up too (their own mark, `logs/last_group_bot_msg.json`) |
| A message would arrive twice (live + catch-up) | Each message is handled once. Messages older than 6 hours and old `!commands` from before the restart are ignored |

You can check it at any time: send `!status` in the status group.
Run only **one** copy at a time (one Telegram login), so don't start it on your laptop while the server copy is running.

## Problems?

| Problem | Fix |
|---|---|
| `check.py N` keeps failing | Paste the fix prompt into a different LLM; make sure you saved only the code |
| `check.py setup`: TG_API_HASH wrong | It must be the 32-character api_hash from my.telegram.org |
| `ping`: an LLM FAILs | Check that key in `.env`; the others still work (fallback). Set `<NAME>_MODEL` if auto picks a weak model |
| The bot gets no answer | `!status` (paused?), `bash scripts/deploy.sh trail`, or `logs/run.out` |
| Deploy fails | The FAIL line says why: table in [deploy/README.md](deploy/README.md#if-something-fails) |
| `database is locked` | Two copies are running: stop the laptop one |

## Why the tests matter
The agent runs as **your Telegram account** while you sleep. A careless build can:
reply to strangers, post in your groups, leak your login session or API keys, trust a poisoned web page,
or invent a GitHub URL. Every one of those has a test here.

## What's inside
| Path | |
|---|---|
| [`AGENTS.md`](AGENTS.md) | The playbook your AI coding agent follows: rules (no secrets in chat, permission first), phases 1–7 from tools to 24/7 deploy. `GEMINI.md`, `CLAUDE.md`, `QWEN.md`, `.github/copilot-instructions.md`, `.clinerules`, `.cursor/` point every agent to it |
| [`BUILD.md`](BUILD.md) | Architecture, free/paid stack options, the exact interface the tests need, behaviour + security rules, owner commands, a ready prompt for your AI coding agent, 24/7 server setup |
| [`TESTS.md`](TESTS.md) | Every test file, every scenario (T01–T12, H01–H13 in the real P2 formats, L01–L12), the security audit sections, running them from Telegram (`!hardtest`, `!alltests`), how to add your own |
| `tests/` | The test suite (fake Telegram + fake bot; live suite for real web/GitHub) |
| [`deploy/`](deploy/README.md) | Run it 24/7 for free: Azure for Students (no card), Oracle Always Free, Google Cloud e2-micro, AWS Free plan. Plain steps for the account, the server and clean-up |
| `scripts/deploy.sh`, `scripts/server_setup.sh` | One-command deploy from the laptop, safe to repeat: checks, copies over SSH, installs, starts an always-restarting service, verifies |
| [`prompts/`](prompts) | `00_rules.txt` + one detailed prompt per part (`01_config` … `10_test_commands`, `11_setup`) and `12_deploy` (for an AI coding agent that deploys it): every name, message text and rule spelled out, so free models get it right |
| `scripts/keys.py` | The pop-up page for keys and the Telegram login (browser, or `--terminal`): tests each key, never shows them to the AI |
| `scripts/check.py` | The doctor: `fulltest` (every test on the laptop, automatic), `predeploy` / `postdeploy` (check before and after the cloud), `livetest` / `servertests` (read the Telegram tests from the server's logs), `next` (the one next step: how the AI finds where it is), `setup`, `prompt N`, `N` (check a stage), `all`, `ping` (test each LLM), `7 --llm`; writes a fix prompt on failure |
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
