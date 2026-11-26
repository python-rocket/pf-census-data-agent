# System architecture

One process answers a question. Streamlit runs the LangGraph graph in-process. The graph calls OpenAI and a read-only Snowflake user. On the VM, ngrok publishes HTTPS. Port 8501 stays closed.

```
Browser
  → ngrok (HTTPS, outbound from the VM)
    → Streamlit  apps/chat.py
      → LangGraph graph  census  (in-process, MemorySaver)
        → OpenAI          gpt-6-luna (agent, validator)
        → Snowflake       US Open Census, read-only role
```

Locally there is no ngrok: `streamlit run apps/chat.py` on port 8501.

## What each part does

**Page.** `apps/chat.py`. Shared login (`APP_USERNAME` / `APP_PASSWORD`). The first message creates a `thread_id`. The page stores the text the person sees; the graph stores the full thread, including tool calls.

**Graph.** `census/graphs/workflow.py`, compiled once in `census/run.py` with an in-memory checkpointer. Threads last until the process stops. `python -m scripts.ask` and `langgraph dev` (Studio, port 2026) use the same graph. The page does not need the Studio server.

**Models.** OpenAI through LangChain. Validator and agent both default to `gpt-6-luna`, with reasoning off so tool calls stay on Chat Completions and inside the turn clock. The offline eval judge and the online judge use `gpt-6-sol`, which is not on that clock. A turn can override the agent model on the run context.

**Data.** Snowflake Marketplace US Open Census (ACS 2019, ACS 2020, 2020 redistricting), at block-group grain. `setup/snowflake_read_user.sql` creates a read-only user. `setup/semantic_views.sql` adds `CENSUS_APP` views for a few prepared measures. Other questions hit the physical tables.

**Cache.** `.cache/` holds state FIPS codes and census table titles for 24 hours. Both are appended to the agent prompt so it does not look them up again. On the VM this directory is a Docker volume.

**Traces.** LangSmith records model and tool calls. `evals/` holds offline cases plus online rules and judges.

## Deploy

`deploy/gcp_vm_setup.sh` and `deploy/gcp_vm_deploy.sh` put one Compose stack on an `e2-medium` VM (`europe-west3-a`):

- `chat` — the Streamlit image, bound to `127.0.0.1:8501`.
- `ngrok` — the public HTTPS address. Set `NGROK_AUTHTOKEN` in `.env`.

Config for every machine is `.env`, read by `census/settings.py`.

## Boundaries

Login on the page. A scope check before any tool. `run_sql` accepts one `SELECT`, `WITH`, `SHOW`, or `DESCRIBE`. The Snowflake role cannot write. A failed turn becomes a fixed sentence, not a stack trace.
