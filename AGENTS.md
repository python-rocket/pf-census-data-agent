# Agent instructions: US Census chat agent

Read this first. It applies to every task in this folder, in Cursor and in Claude Code (`CLAUDE.md` imports this file).

## How the knowledge is layered

Read from the top down. Stop as soon as you have what you need.

1. **This file.** Hard safety rules, how we work, the stack, the main commands. Always applies.
2. **Topic rules in `.cursor/rules/`.** One file per area. Cursor attaches them by file pattern. In Claude Code, read the matching file before you edit anything in its area.
3. **Project docs.** What is built and why. See "Where to find more".
4. **Code and tests.** The ground truth. When a doc disagrees with the code, trust the code and fix the doc.
5. **External docs.** Current best practice for the libraries and services. Prefer them over memory: LangChain and LangGraph changed a lot in v1.

| Topic rule | Read before you touch |
| --- | --- |
| `.cursor/rules/agent-graph.mdc` | `census/`: graph, scope check, agent, middleware, tools, prompts, knowledge, models |
| `.cursor/rules/snowflake-data.mdc` | Any Snowflake query, `census/snowflake_db.py`, `census/sql_guard.py`, `setup/*.sql`, the census data model |
| `.cursor/rules/testing-evals.mdc` | `tests/`, `evals/`, and any behaviour change that needs a test or an eval run |
| `.cursor/rules/deploy-ops.mdc` | `deploy/`, `Dockerfile`, `docker-compose.yml`, `.env.example`, GCP, ngrok |
| `.cursor/rules/streamlit-ui.mdc` | `apps/chat.py`, the login, what the person sees |

## The project in one paragraph

A chat agent that answers questions about the US Open Census data (SafeGraph, from the Snowflake Marketplace). One Python process: Streamlit (`apps/chat.py`) runs a LangGraph graph (`census/graphs/workflow.py`) in the same process. The graph is a scope check, then one tool-using agent. The agent reads Snowflake through a read-only user and lets Snowflake do the math. Two hard limits shape every decision. An answer comes back within 60 seconds (the turn clock is 50). Every number comes from the data, never from the model's memory. It runs as one Docker Compose stack on a GCP VM, published by ngrok. It is a public portfolio project, so `README.md` and `REFLECTION.md` are written for outside readers.

## Stack

| Area | What we use |
| --- | --- |
| Language | Python 3.11, `.venv` in this folder, pinned versions in `requirements.txt` |
| Agent | LangChain 1.x `create_agent` with middleware, LangGraph 1.x graph, `MemorySaver` checkpointer |
| Models | OpenAI through `init_chat_model`. `gpt-6-luna` for agent and validator, reasoning off. `gpt-6-sol` for the eval judges |
| Data | Snowflake with `snowflake-connector-python`. Role `CENSUS_READER`, user `CENSUS_APP`, semantic views in `CENSUS_APP.PUBLIC` |
| UI | Streamlit, one shared login |
| Config | `pydantic-settings` in `census/settings.py`, values from `.env` |
| Traces and evals | LangSmith (traces, datasets, experiments, online rules), `openevals` LLM judge |
| Tests | pytest, marker `live` for real model and Snowflake calls |
| Deploy | Docker, Docker Compose, a GCP Compute Engine VM through `gcloud`, ngrok tunnel |

## Safety rules (hard, no exceptions)

External services belong to the user. You work locally and prepare commands. The user runs anything that deletes or changes something outside this folder.

### External services

- **Never run a delete.** No drop, delete, destroy, replace, prune, or overwrite on Snowflake, GCP, ngrok, LangSmith, or OpenAI. Not even when the user asks for the outcome ("clean up the VM", "reset the dataset"). Write the exact command in the chat, say what it removes, and let the user run it.
- **Other changes only on explicit request.** Create, update, grant, upload, or deploy only when the user asks you to run that exact step in the current message. Otherwise hand over the command.
- **Reads are fine.** Read-only queries, `describe`, `list`, logs, traces.

| Service | Run yourself | Ask first | Never run, give the command |
| --- | --- | --- | --- |
| Snowflake | `SELECT`, `WITH`, `SHOW`, `DESCRIBE` as `CENSUS_APP` through `census.snowflake_db` or `python -m scripts.ask` | | Any DDL, DML, or grant. Everything in `setup/*.sql`. Anything as `ACCOUNTADMIN` or another role |
| GCP | `gcloud ... describe`, `list`, `config get-value`. Container logs over `gcloud compute ssh` | `deploy/gcp_vm_setup.sh`, `deploy/gcp_vm_deploy.sh`, VM `start` or `stop` | Any `gcloud ... delete`, firewall or network removal, `docker compose down -v`, `docker system prune`, `rm` on the VM |
| ngrok | Read the public URL from the VM's local API (`127.0.0.1:4040/api/tunnels`) | | Create, delete, or rotate tokens, domains, or endpoints |
| LangSmith | Read traces, projects, datasets, experiments. `python -m evals.export_experiment` | `evals.sync_datasets`, `evals.online.deploy_rules`, `evals.online.deploy_judges` (default `--on-exists ignore`), experiment runs | `--on-exists replace` (deletes the dataset or rules first). Deleting any dataset, project, experiment, rule, or prompt |
| OpenAI | One `python -m scripts.ask "..."` to check a change | `pytest -m live`, `python -m evals.experiments.census_cases`. They cost money and minutes | Anything on the account: keys, projects, billing |

If a rule blocks something you think is needed, say so explicitly. The user can run it or change the rule.

### Secrets

- `.env` holds real keys and passwords. Never print, `cat`, echo, log, or paste its values into the chat, code, tests, docs, or commits. To check that a key is set, test for presence only: `grep -c '^OPENAI_API_KEY=.' .env`.
- A new setting goes into `census/settings.py` and as an empty or commented line into `.env.example`. Never a real value.
- The demo login in `README.md` is public on purpose. It is the evaluator access. Do not add any other credential to a tracked file.

### Git and local files

- Git is read-only by default: `status`, `diff`, `log`, `show`, `blame`. Commit or push only when the user asks.
- Never run `git stash` (any form), `git reset --hard`, `git checkout -- .`, `git restore .`, `git clean`, `git push --force`, or a branch delete. They can destroy uncommitted work from the user or another agent. If you think you need one, stop and say why.
- Do not delete project files you did not create in this task without asking. Scratch scripts and debug output go into `tmp/` (git-ignored, never deployed).

### Safety-critical code

These files are the guardrails. Before you loosen one, ask. After any change, add or update its tests and name the file in your summary.

- `census/sql_guard.py`: the read-only SQL allowlist.
- `census/guard.py`: blocked phrases and the obvious-in-scope shortcut.
- `census/middleware.py`: `require_user`, `input_block`, the turn clock.
- `census/auth.py`: the login check.
- Limits and timeouts in `census/settings.py`.
- `setup/snowflake_read_user.sql`: what the app role can do.

## How we work

### When to write code

- The prompt ends with a question: answer it. Do not change code.
- The prompt describes a bug or an error: investigate, find the cause, propose the fix. Change code only with an action word such as "fix", "go", "do it".
- "review", "check", "analyse", "discuss", "thoughts?": report and propose, then ask "Should I go ahead?"
- "feature request" in the prompt: ask clarifying questions before any code.
- "go" or "execute" at the end: do it without questions.
- A clear action word ("add", "implement", "refactor", "remove") and no open question: start right away.
- Do not switch to plan mode unless asked. Put open questions as a numbered list in the chat.

### Decisions

- Recommend the clean, best-practice approach. Do not offer quick fixes as alternatives. If several best-practice options are equally good, list them with the tradeoff.
- Weigh every change against the two hard limits: 60 seconds per answer, and numbers only from the data. State what an extra model call or Snowflake query costs in latency.
- If the best approach needs a refactor of other modules, start with a **Complexity warning**: which modules, and what could break.
- No workarounds. If a request forces one, stop and propose the restructure instead.

### Code guidelines

- Small functions with clear inputs and outputs. Read like the code around them.
- A one-line, plain-language docstring on public functions and tools. None on small helpers.
- Comments only for a constraint the code cannot show (see `census/lib/models.py`). No comments that narrate the next line or explain the change.
- Few `try/except`. Commit to one path. Tool failures go through `census/tool_errors.py`. The page shows a fixed sentence from `census/replies.py`, never a stack trace.
- Change only what the task needs. Suggest other improvements separately.
- Pin a new package in `requirements.txt` with `==`. Ask before adding one.
- Use the central entry points. Do not bypass them:
  - Config: `census.settings.settings`. No `os.environ` reads elsewhere.
  - Models: `census.lib.models.get_model(role)` or `load_model(name)`. Never `ChatOpenAI(...)` directly.
  - Snowflake: `census.snowflake_db.fetch_rows` or `run_query`, values as `%s` params. SQL written by the model passes `census.sql_guard.read_only_sql` first.
  - Prompts: markdown files in `census/prompts/`, loaded with `load_prompt`. No long prompt strings in Python.

### Environment

- macOS, zsh. Run everything from this folder with the venv: `source .venv/bin/activate`, or call `.venv/bin/python` directly.
- On an import error, do not install into the global Python and do not work around it. Say which module is missing and which interpreter you used.

### Writing style for docs, prompts, and fixed replies

- Short, plain sentences. One idea each. Match the tone of `README.md` and `REFLECTION.md`.
- No em-dash in the middle of a sentence. Write two sentences instead.
- State what something does and its tradeoff. No marketing words.

### End-of-task summary

Keep it high level: new or changed modules, tools, settings, behaviour, docs. Always state which tests you ran and the result, which commands you left for the user to run, and any safety-critical file you touched.

## Commands

```bash
source .venv/bin/activate

pytest                                                   # unit + integration. No keys, no network
pytest tests/unit/test_sql_guard.py                      # one file
pytest -m live tests/live/test_snowflake_connection.py   # real Snowflake: user, share, views
python -m scripts.ask "How many people live in California?"   # one real turn, prints tools and answer
streamlit run apps/chat.py                               # http://localhost:8501
langgraph dev --port 2026                                # Studio. Needed for experiments
```

Eval commands are in `.cursor/rules/testing-evals.mdc`. Deploy commands are in `.cursor/rules/deploy-ops.mdc`.

## Where to find more

| File | What it answers |
| --- | --- |
| `README.md` | Setup, env vars, run, deploy, test commands. Written for a new engineer and the evaluator |
| `docs/system-architecture.md` | Page, graph, models, Snowflake, cache, deploy, boundaries |
| `docs/agentic-system.md` | Scope check, agent, tools and their order, the limits on one turn |
| `docs/safegraph_census_data_reference.md` | What the census data means: surveys, ACS windows, geography, variable naming |
| `census/knowledge/data_meaning.md`, `data_structure.md` | The data knowledge the agent itself gets in its prompt |
| `census/knowledge/playbooks/*.md` | Worked calculations the agent can look up |
| `census/prompts/agent.md`, `validator.md` | The agent and scope-check prompts |
| `setup/*.sql` | Snowflake role, user, and semantic views |
| `REFLECTION.md` | Why each decision was made, known gaps, what comes next |
| `evals/results/experiments.csv` and the JSON files next to it | Score history, one row per experiment |

External documentation:

- LangChain, LangGraph, LangSmith: the LangChain docs MCP server (`docs-langchain`) when it is connected, otherwise https://docs.langchain.com. Check it before you change agents, middleware, graphs, checkpointers, or LangSmith code.
- Snowflake Python connector: https://docs.snowflake.com/en/developer-guide/python-connector/python-connector
- Snowflake SQL: https://docs.snowflake.com/en/sql-reference
- Streamlit: https://docs.streamlit.io, and the `developing-with-streamlit` skill in the parent workspace when it is available.
- ngrok agent config v3: https://ngrok.com/docs/agent/config/
- gcloud compute: https://cloud.google.com/sdk/gcloud/reference/compute
- OpenAI models and API: https://platform.openai.com/docs

### Keep the docs in sync

After a change to how something works or connects, update the matching doc in the same task. Skip it for renames, cosmetic edits, and bug fixes that restore documented behaviour.

| You changed | Update |
| --- | --- |
| Graph, nodes, agent, middleware, tools, turn limits | `docs/agentic-system.md` |
| Page, deploy, models, Snowflake access, cache | `docs/system-architecture.md` |
| A setting, env var, command, or setup step | `README.md` and `.env.example` |
| A design decision or a known gap | Propose a `REFLECTION.md` edit. It is the author's own text: do not rewrite it unasked |
| A prompt, knowledge file, playbook, tool description, or model | Propose a full eval run and a new row in `evals/results/experiments.csv` |
| An agent instruction (this file or a topic rule) | Keep this file and `.cursor/rules/` consistent. `CLAUDE.md` only imports this file |

## Skills

There are no project skills yet. Candidates are listed in `REFLECTION.md` (How I used AI tools). When you notice the same multi-step workflow for the second time (Snowflake check, eval run, deploy hand-off), suggest turning it into a skill.
