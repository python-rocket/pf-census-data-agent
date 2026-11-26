# Agentic system

Graph id `census`: a scope check, then one tool-using agent. The agent finds the census rows and lets Snowflake do the math. There is no second agent and no embedding search.

```
START → validate ── out of scope → END
                 └─ in scope → agent ⇄ tools → END
```

State is the message list plus `in_scope`. Each turn also carries a context: `user_id`, an optional model name, and the start time. The checkpointer keeps earlier turns on the same `thread_id`. The caller sends only the new user message.

## Validate

`validate_question` reads the latest user message.

1. Obvious US rankings and comparisons pass without a model call (`obvious_in_scope`).
2. Anything else goes to `gpt-6-luna` with a structured yes/no (`ScopeCheck`) and `census/prompts/validator.md`. Reasoning is off. Default is in scope. The agent, not this check, decides whether a figure exists.
3. Out of scope: the check's reason is the reply, and the agent does not run.

## Agent

`create_agent` with `gpt-6-luna`. Reasoning is off: on Chat Completions this model accepts tool calls only then, and the default reasoning pass does not fit the 50-second turn. The system prompt is `census/prompts/agent.md` plus `data_meaning.md` and `data_structure.md`. Every model call also gets the cached state FIPS list and the census table catalog.

It must not invent a number, a variable id, or a geography code. Before it says a figure is missing, it has to search and find nothing. A missing place or measure gets one clarifying question. A missing year means the 2020 ACS.

Tools, in the order the prompt prefers:

| Tool | Use |
| --- | --- |
| `census_metric` | Total population or share 65+ from the semantic views, or median household income estimated from the `B19001` brackets plus the mean, for one state or county. Stop after this. |
| `census_median` | Any other median above one block group: rent, home value, earnings by sex, commute time, age, or the US. Sums a bracket table over the place and interpolates. A median table such as `B01002` is swapped for its bracket table. |
| `variables_in_table` | Every estimate in one census table with its full label. Exact match on the table number from the catalog. Marks subtotals and the rows they include, and the race versions that share the layout. |
| `search_variables` | Keyword search when no catalog title fits. Matches each word separately. Whole terms in the title rank first, then whole terms anywhere, then single words. Returns table numbers and titles only, then call `variables_in_table`. |
| `get_table_for_variable` | Physical Snowflake table for one variable id. |
| `search_playbooks` | Up to two local markdown examples, matched on the title and the "Use for" line. Poverty, unemployment, race, education, housing, state ranking, medians and averages, income by race and sex, language, commuting. Says when nothing fits. |
| `run_sql` | One read-only query for everything else. Sum counts. Percentages are a ratio of sums. Never average medians. An aggregate and its count are summed only where the aggregate is not NULL, with the coverage reported. |

Rankings, comparisons, and the United States as a whole skip `census_metric` and use `run_sql`, or `census_median` for a median.

A place is a state, a county, or a county with its state after a comma, such as `Montgomery County, Maryland`. Table metadata and resolved places are cached in memory. Snowflake connections are reused across tool calls.

## Limits on one turn

Middleware runs around the agent:

- **`require_user`** — no `user_id` on the context, no run.
- **`input_block`** — a phrase list for injection and harmful text, before any tool.
- **Turn clock** — 50 seconds, including the scope check. In the last 8 seconds the model gets one call with tools removed and must answer from rows already fetched. After that, a fixed timeout sentence.
- **Caps** — 20 model calls. The 20th has no tools, so it answers from the rows it has, like the last call before the timer. 20 `run_sql` calls; further SQL is blocked and the loop continues. A fixed sentence comes only from the timer, or from the model call cap if it is reached anyway. Neither shows raw tool output.
- **Tool errors** — a SQL mistake or a rejected argument comes back as text so the model can correct it. The page still catches anything that escapes and shows a fixed failure sentence.

The read-only Snowflake role is the real write protection. The SQL allowlist is a second check on the same path.
