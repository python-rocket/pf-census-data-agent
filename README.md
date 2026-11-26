# Census data agent

Ask questions about US census data in Snowflake and get answers that come from the data, or a clear "I can't answer that". One Streamlit process runs a LangGraph graph: a scope check, then one agent with read-only Snowflake tools.

## About this repository

I built this agent as a self-contained piece of work to show how I design and evaluate a data agent end to end. It uses a public dataset (US Open Census Data from the Snowflake Marketplace), so the whole thing can be shared and run by anyone. In my client projects the agentic logic sits inside larger systems whose code belongs to the clients. This repository shows the same approach in a form I can publish.

Two hard constraints shaped every decision:

- An answer comes back within 60 seconds.
- Every number comes from the data, never from the model's memory. If the data cannot answer, the agent says so or asks for more detail.

Read more:

- [System architecture](docs/system-architecture.md): page, graph, Snowflake, deploy.
- [Agentic system](docs/agentic-system.md): scope check, tools, limits.
- [Design notes](REFLECTION.md): the decisions, trade-offs, and what production would need.

## Does it run on its own?

Yes. It is fully standalone: it does not connect to any production system or private data. What you need depends on how far you go:

| Level | What runs | What you need |
| --- | --- | --- |
| Tests | `pytest`: unit and integration tests with a fake model and no database | Python 3.11+. No keys, no network. |
| Chat | The Streamlit page and the agent against real census data | An OpenAI API key, and a Snowflake account (the free trial works) with the free Marketplace listing **US Open Census Data & Neighborhood Insights**. The two SQL scripts in `setup/` create a read-only user and the views. |
| Evals | The 45-case experiment with an LLM judge | The above, plus a LangSmith API key. |
| Deploy | The same app on a GCP VM behind ngrok | A GCP project with `gcloud` set up, and an ngrok token. Optional. |

Costs: Snowflake bills warehouse time while queries run, so use an X-Small warehouse with auto-suspend. The agent and validator calls for one full 45-case eval run cost under $0.10 (see `evals/results/experiments.csv`).

## Results

A 45-case eval set runs in LangSmith with Python checks and an LLM judge. Each experiment is one row in [`evals/results/experiments.csv`](evals/results/experiments.csv).

| Experiment | Cases passing every check | Correctness (judge) | Latency p50 / p95 |
| --- | --- | --- | --- |
| Baseline (`gpt-4o-mini`) | 33 / 45 | 0.80 | 8.8 s / 17.6 s |
| Model swap only (`gpt-6-luna`, reasoning off) | 39 / 45 | 1.00 | 12.2 s / 18.2 s |

## Setup

You need Python 3.11 or newer, an OpenAI API key, and a Snowflake account. LangSmith is optional.

### 1. Install

From this folder:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

`pytest` needs no keys and no network. If it passes, the install is fine.

### 2. Snowflake, once per account

1. In Snowflake Marketplace, get the free listing **US Open Census Data & Neighborhood Insights (Free Dataset)** by SafeGraph. Note the database name it creates.
2. As `ACCOUNTADMIN`, run `setup/snowflake_read_user.sql`. It creates the role `CENSUS_READER` and the user `CENSUS_APP`. Set a password where it says `<app-password>`.
3. As `ACCOUNTADMIN`, run `setup/semantic_views.sql`. It creates the `CENSUS_APP` database with the views behind the prepared measures, and grants them to `CENSUS_READER`.

Both scripts assume the warehouse `COMPUTE_WH` and the database `US_OPEN_CENSUS_DATA_NEIGHBORHOOD_INSIGHTS_FREE_DATASET`. If yours are named differently, replace the names in both scripts and in `.env`.

### 3. Environment

```bash
cp .env.example .env
```

| Variable | Required | What it is |
| --- | --- | --- |
| `OPENAI_API_KEY` | yes | OpenAI key for the agent, the scope check, and the eval judge. |
| `SNOWFLAKE_ACCOUNT` | yes | Account identifier, the part before `.snowflakecomputing.com`, for example `myorg-myaccount`. |
| `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD` | yes | The read-only user from step 2, `CENSUS_APP`, and the password you set. |
| `SNOWFLAKE_ROLE` | yes | `CENSUS_READER`. |
| `SNOWFLAKE_WAREHOUSE` | yes | The warehouse the role can use, `COMPUTE_WH` by default. |
| `SNOWFLAKE_DATABASE`, `SNOWFLAKE_SCHEMA` | yes | The Marketplace database name and `PUBLIC`. |
| `APP_USERNAME`, `APP_PASSWORD` | yes | The shared chat login. Pick any values. If either is empty, nobody can log in. |
| `LANGSMITH_API_KEY`, `LANGSMITH_TRACING`, `LANGSMITH_PROJECT` | for evals | Traces and experiments. Leave `LANGSMITH_TRACING=false` to chat without LangSmith. |
| `NGROK_AUTHTOKEN`, `NGROK_DOMAIN` | for deploy | Only for the GCP VM deploy. |

Every other field in `census/settings.py` can also be overridden in `.env`: models, time limits, row limits.

### 4. Check the connection

```bash
pytest -m live tests/live/test_snowflake_connection.py
python -m scripts.ask "How many people live in California?"
```

The first command checks the Snowflake user, the census share, and the views from step 2. The second runs one full question through the model and Snowflake.

## Run

```bash
source .venv/bin/activate
streamlit run apps/chat.py
```

Open http://localhost:8501 and log in. A thread keeps the conversation until the process stops. New chat starts another thread.

One question from the terminal, without the page:

```bash
python -m scripts.ask "How many people live in California?"
```

`langgraph dev --port 2026` serves the same graph for Studio. The page does not need that server.

## Deploy

The VM builds one Streamlit image and runs it with ngrok. Port 8501 is not open on the VM. ngrok connects outbound and publishes an HTTPS address. Add `NGROK_AUTHTOKEN` to `.env`. Set `NGROK_DOMAIN` only when you have a reserved ngrok hostname.

```bash
bash deploy/gcp_vm_setup.sh
bash deploy/gcp_vm_deploy.sh
```

The scripts use the active gcloud project, or `GCP_PROJECT_ID`. The default zone is `europe-west3-a` and the machine type is `e2-medium`. Deploy copies `.env` onto the VM and passes those variables into the container. The file is not built into the image. The public page uses the `APP_USERNAME` / `APP_PASSWORD` login from `.env`. When the containers are up, the script prints the public URL.

## Tests and evaluations

```bash
pytest
pytest -m live
python -m evals.sync_datasets census_cases
langgraph dev --port 2026
python -m evals.experiments.census_cases
python -m evals.export_experiment census-default-afa577b7
```

`evals.export_experiment` saves one experiment to `evals/results/<date>_<name>.json`: the average of each score, the latency, and every case with its tools, answer, and scores. Commit that file to compare runs later.

`evals/results/experiments.csv` has one row per experiment: date, experiment name, agent and judge model, number of cases, cases that pass every check, the average of each score, latency, the cost of the agent and validator calls (from the LangSmith project `census-data-agent`, judge not included), the results file, and a short note on what changed since the previous row. Both are maintained by hand. After a bigger change (model, prompt, tools, retrieval, dataset), run a full experiment, export its JSON, and add one row to the CSV. That way the impact of each change can be traced. Skip broken or partial runs.

`pytest` does not call the model or Snowflake. `pytest -m live` does: those cases use the real model and Snowflake and are marked for LangSmith. The LangSmith experiment does too, and it needs the server running. It scores every case with the Python checks and with an LLM judge (`gpt-6-sol` against each case's `expected` text). `python -m evals.experiments.census_cases --no-judge` keeps the Python checks only. Online rules and judges live in `evals/online/` and are deployed with `python -m evals.online.deploy_rules` and `python -m evals.online.deploy_judges` once `LANGSMITH_PROJECT` is set. The agent and the scope check use `gpt-6-luna`.

## License

MIT
