# Design notes

## Development process

### Discovery

Two main restrictions were clear from the start. Answer within 60 seconds, even if I want better quality. And the answer has to come from the data. It should not invent something. If it cannot get the answer, it should exit cleanly and say it does not know, or that it needs more information.

The requirements already gave a pretty good understanding of the required full stack architecture and the agentic architecture. A lot of my thinking went into what would be the best way to build it, then realistically deciding how to have it end to end working, and then focusing on the most important components. Based on the requirements, I decided that fast and reliable answers from the agent are, for now, the most important.

From the task I split the work into three parts. The full stack. The agentic system and the data.

1) The full stack:
Would I do everything in Python, or have a separate frontend in JavaScript? Host it on a VM in the cloud, or use a managed service?
2) The agentic system, from very simple to very heavy. Why is prompt chaining not enough? What justifies an agent? Does it need autonomy, or do we need a fixed workflow? If it has autonomy, how can we build guardrails for quality, time and safety?
3) The data, because a lot of the choices depend on what the data looks like. Which database should store the data? Regular PostgreSQL? Or might we need a vector database and RAG? Do we need to preprocess the data to make it simpler for our agent to use?
Which tools do we want to provide? Which models should we use, and which are fast and cheap?
How do we build an evaluation pipeline to track progress and ensure quality?
The biggest uncertainty was the data. It took me some time to figure out what the data actually means and how it is structured. What helped me was asking simple questions a user might ask and working out how I would search the data to get the information needed.

Once the data was analysed, I had all of the info I would need to build it. Then the focus shifted more to what is the least complex solution with the most return in performance and quality which I can manage to implement in that time.

### Where my time went

Most of my time went into thinking about the different architectural decisions, understanding the data, assessing what I can build reliably under the time constraint, and finding the sweet spot in complexity to make it work end to end.

### What I left out on purpose

Things which were not mentioned, and therefore I did not prioritise them. I either implemented them only a bit, or added my thoughts to the reflection:
scalability for multiple and parallel users, a multi-tenant system, long-term user memory, agent recovery, token costs, monitoring, CI/CD.

### How I used AI tools

- I used Cursor.
- First I made my own picture of the task and a first draft of the architecture. I also checked the data myself, at a high level.
- Then I used AI mainly to discuss different options, understand the tradeoffs, implement the actual code, and read best practice documentation.
- For LangChain and LangGraph, Cursor had the LangChain docs MCP server connected, so it fetched their best practice documentation directly.
- The Cursor agent also had access to my GCP project, to the Snowflake database to read the data, and to LangSmith to check my traces.
- The project has agent instructions for Cursor and Claude Code: `AGENTS.md`, plus topic rules in `.cursor/rules/`. They cover the stack, code guidelines, testing, and where to find the docs. One safety rule: the agent only reads external services and never deletes anything there. It gives me the command instead.
- Next I would add skills for repeated workflows, for example connecting to Snowflake or running an evaluation.

## Architecture and key decisions

### Overview

One Python app. Streamlit is the chat page and runs the LangGraph graph in the same process. No separate API. One GCP VM, one container, ngrok for the public address.

Snowflake is the database. It holds the US Open Census data from the Marketplace. The app connects as a read-only user. A few common measures sit on semantic views. Everything else is queried from the census tables.

The agent is one loop. Not a supervisor and not several agents. The model is gpt-6-luna, with reasoning turned off. In front of it is a validator on the same model. A phrase list blocks injection and harmful text, then that check decides whether the question is about this census data. Obvious US rankings skip the model and go straight through.

The tools are a prepared metric lookup, a median estimate from bracket tables, a search of the census variable catalog, one read-only SQL query, and a few local playbooks for the calculation. Snowflake does the math. The model writes the answer from those rows.

I know this is not the architecture I would run in production. One process, one VM, an in-memory checkpointer and a shared login do not scale to many users. With the time I had, it was a deliberate trade. Fewer moving parts meant more time for what the user actually sees: correct numbers, answers inside the time limit, and clear replies when the agent cannot answer. What I would change is under Production readiness.

### Full stack

What I thought about

- A normal full stack. A frontend for the chat. A backend where the data lives, and I still had to decide how and where. An API in the middle with the logic, including the agent.
- If I had the time, a separate frontend in TypeScript and Node.js, and FastAPI for the API.
- For the database, it depended on the data. PostgreSQL. CSVs on my machine, possible, but bad practice. A managed database, for example on GCP. Or Snowflake, which fits a large public analytical dataset.

What I went with

- All Python, to reduce complexity. Streamlit for the frontend, and it runs the graph itself. No API in between.
- Snowflake as the database.
- One GCP VM, one container, ngrok for the public address. One shared login.
- A checkpointer is on. It is MemorySaver, in RAM, on the thread id. It keeps the chat while the process runs. It is not stored, so a restart loses it and a failed run cannot be picked up.
- Snowflake connections are kept open and reused. A new login took about 3 seconds per query, a reused connection about 0.3. A turn runs 5 to 8 queries, so that was most of the waiting.

### Agentic system

What I thought about

- I always start with the simple version. Can prompt chaining work, and why not.
- Right away I defaulted to the standard agent. Two nodes. One LLM and one tool call.
- The simplest tool is general read access to the database. Any read query. It gets the data it needs and does the calculation.
- Then I would check if that is enough, or if I should extend it. A multi-agent setup with a supervisor and sub-agents. Routers. Or a small LLM at the start that picks which data source to look at.
- Parallelization. One supervisor, and some of the work in parallel, to save time.
- The requirements put a lot of weight on rejecting bad questions, and questions the agent cannot answer anyway. My first idea was a simple LLM validator in front of the main agent. It knows roughly what data we have and what we can answer, and it rejects right away. Later I would tune it so it is not too strict, but strict enough.
- After the main loop, an output validator. One more check that the answer makes sense, and a place that decides how to say it based on what happened.
- On the clock, I first thought the agent itself should see how much time is left and decide if it can do another tool call.
- Memory. An agent run is stateless, so the chat has to keep the whole conversation, the messages and the tool calls. That is the thread id.
- A checkpointer saved outside the process, for example in a database, so a failed run can be picked up again.
- When Snowflake fails: stop, or retry, and how many more tries before I say the data cannot be retrieved.
- A user memory. A short profile of what this person usually asks. Here he does not tell me anything about himself. I don't think a profile is useful at this stage.

What I went with

- One agent. LLM plus tools. No supervisor, no parallel agents.
- gpt-6-luna for the agent and the validator, with reasoning off. It is fast and cheap, and tool calls with reasoning do not fit the 50 second turn. gpt-6-sol for the judges, because they should be stronger than the agent and are not on that clock. A turn can swap the agent model without a code change.
- I started on gpt-4o-mini and ran the evaluation again after the swap. The results were better, correctness went from 80% to 100%, and turns were a little slower, 12.2 instead of 8.8 seconds at the median. The cost went down, not up: the agent calls for all 45 questions cost $0.076 on gpt-4o-mini and $0.017 on gpt-6-luna.
- In front: a phrase list for injection and harmful text, then the small validator. Obvious US rankings skip the model and go straight to the agent.
- No output validator. A second model at the end costs time. The cost of that: a wrong or made-up number is not caught while the turn runs. Only the prompt and the evals guard it. The read-only SQL check only stops writes.
- The clock is in the code, not in the model. The turn stops at 50 seconds. In the last 8 seconds the tools are removed and it must answer from the rows it already has. After that the user gets a fixed sentence.
- Caps so it cannot loop: 20 model calls, 20 SQL calls. They started at 6 and 4. One trace stopped at the sixth call after 29 seconds, although the SQL result from the third call already answered the question. The 50 second clock is the real limit for time, so the caps now only catch a loop. The last allowed model call has no tools, the same as the final call before the timer, so a capped turn still ends in an answer. Neither stop shows raw tool output. I first pasted the last tool result into the reply, but that can be catalog metadata or a half-finished query, not an answer.
- A bad SQL call comes back as text, so the model can fix the query inside those caps. If Snowflake itself is down, there is no separate retry budget.

### Data retrieval

What I found when I looked at the data

- It took a while to see what it is. Different surveys. Each one is aggregated over the last five years. The 2019 and 2020 windows overlap, so the difference is not a one-year change.
- Two dimensions. Where: the US, down to the census block group. What: the variable. For example household income.
- The metadata table is one row per variable. The census table is only a column on those rows, a group. Topic, then census table, then variable. About 8,000 variables. 365 census tables.
- The ids are what an LLM cannot read on its own. The metadata decodes them.
- After retrieval, the result is math. I don't want the LLM to do the math. It is unreliable. A median must not be averaged or summed. A percentage is a ratio of sums.
- I could pull the rows and then use math functions. That means a lot of tools.
- SQL can do most of it.

What I thought about for the search

- RAG. Chunk the data and retrieve chunks. Makes sense for unstructured text. This data is structured numbers, so RAG is overhead. I called it overkill.
- Put all 8,000 variables in the prompt. Big context. The model can get overwhelmed.
- Step by step. First the topics, then one census table, then the variables. Never too many options. Each step is another SQL query and another LLM call, and the limit is 60 seconds.
- A small LLM that turns the question into keywords, then ILIKE. Someone says income, search for the word income.
- One tool that does both the table number and the keywords. ILIKE, cap of 20 rows. A wide table such as sex by age comes back incomplete, and keyword hits can push the chosen table out of those 20.

What I went with

- Three steps, cheapest first.
- Prepared measures. Total population, share of people 65 or older, median household income, for one state or one county. The agent calls `census_metric` and stops. Population and the 65+ share read a semantic view. One query. The math is already there. Median household income comes from the income brackets, see below.
- For the rest, the prompt already has the 365 census tables. Number and title only, for example `B19001` and the household income title. The agent picks the title.
- If a title fits, `variables_in_table` with that number. Exact match on the table number. It returns every estimate in the group with its full label. No ILIKE, no cap of 20. It marks each subtotal and the rows it already includes. It says when a table repeats by race with the same layout.
- If no title fits, `search_variables` with a few words the model chooses, like "unemployment, labor force". Each word is matched on its own against the title, the topics, and the field levels. Tables that match a whole term in the title rank first, then a whole term anywhere, then single words. The title comes first because topics are broad: every age table has the topic "Age and Sex", which buried "Aggregate Earnings ... By Sex". With no whole term, two words must match. It returns table numbers and titles only, at most 30. At first it matched each comma-separated term as one exact phrase. "Income by race" then found nothing, because the race tables are titled "Aggregate Household Income ... (Asian Alone Householder)", and the agent told a user the data had no income by race. Then `variables_in_table` for the full group, then SQL. The model does not pick a variable id from the keyword list.
- `get_table_for_variable` is only for one variable id, when the id is already known.
- Then `run_sql`. One read-only SELECT. Snowflake does the sum or the ratio.
- For any median above one block group, `census_median`. It sums a bracket table over the place and interpolates the median. Income, rent, home value, earnings by sex, commute time, age.
- State codes are already in the prompt, so a state is not looked up again. A county still is. A county can name its state, such as "Montgomery County, Maryland".
- Ten local playbooks. Poverty, unemployment, race, education, housing, a state ranking, medians and averages, income by race and sex, language, commuting. Each has a "Use for" line, and only the title and that line are matched. No match returns nothing. A hint for the calculation, not a search of the data.
- Rankings and the whole United States skip the prepared measure and go straight to SQL.

### More kinds of questions

What I did

- I used the chat like a user would. About 30 questions, step by step on one topic, then a new topic. Income, rent, language, commuting, the pay gap, age, poverty, internet, home value.
- For each answer I checked whether the data should answer it, and against the published Census figure when there is one.
- I looked for the cause in the trace, and fixed the cause, not the question.

What I found

- About two thirds were already good.
- Medians failed everywhere. The agent refused, or averaged block-group medians. Income, rent, the pay gap, age.
- Subtotals were added to their own rows. Spanish at home came out wrong and took 45 seconds.
- Aggregate columns are empty in many block groups. Commute time is filled in for 9 percent of Miami-Dade workers. The average used every worker.
- Wasted steps. A playbook search returned an unrelated playbook. INFORMATION_SCHEMA lookups. One `variables_in_table` call per race table, until the clock ran out.
- Every query paid a new Snowflake login.

What I changed

- `census_median`. One tool for every bracket table. It reads labels such as "$10 000 to $14 999" or "5 to 9 minutes", sums them over the place, and interpolates. A median table passed by mistake is swapped for its bracket table. Within about 1 percent of the published figure: Travis County income $81,745 against $80,668, Utah median age 31.1 against 31.1.
- `census_metric` now returns that median and the mean for household income. It used to say no state median exists.
- `variables_in_table` marks subtotals and race versions. Estimates only, so the output is about half as long.
- A rule for averages. Sum the aggregate and its count only where the aggregate is present, and report the share covered. Below about 80 percent, give the median instead.
- Playbooks match on their title and "Use for" line, and say when nothing fits. Four new ones.
- Prompt rules. No INFORMATION_SCHEMA. A share with every count. A caveat when ranking very small counties.
- Reused connections, and the table metadata and place lookups cached in memory.

What it did

- The failed questions now answer in 5 to 25 seconds. Before, 30 to 45 seconds or no answer.
- Most of it is general. The median tool, the subtotal marks, the coverage rule, and the connections work for every table. Only the playbooks are per topic, and they are hints. A topic without one is slower, not wrong.
- Not yet in a labelled run. The Wyoming case now expects a figure.

### Caching

What I thought about

- Cache what we read all the time. The metadata. It is not that big. Keep it in memory, or in Redis.
- The hard part of a cache is usually keeping it in sync. This dataset does not change, so I can cache harder. If it did change, I would use a TTL, for example once a day.

What I went with

- The 365 census table titles, and the state codes. Both cached for 24 hours on disk, and both pasted into the prompt on every model call.
- The variables of a table and a resolved place, in memory, once they are read.
- I did not cache answers.

### Security and guardrails

What I went with

- A read-only Snowflake user. A bad query cannot write.
- On top of that, `run_sql` allows one SELECT, WITH, SHOW, or DESCRIBE.
- The phrase list runs before any tool. It is only a first filter. The real guarantee is the read-only role.
- One shared password, compared in constant time.

### Monitoring

What I went with

- LangSmith traces every turn. One run shows the validator, each model call, each tool call with its input and output, how long each step took, and the token use.
- Traces are grouped by thread, so I can follow a whole chat.
- Experiments on the labelled set, compared side by side in LangSmith, and saved to git.
- On the live traces: a rule that checks a tool was called, and an LLM judge that scores the answer yes or no.
- Each model request and reply goes to the container log.

## Testing and evaluation

What I went with

- Unit tests, no network. The parts that decide safety and correctness without a model: the SQL guard, the scope check, the timer, the metric math, the caches. Fast and the same every time, so they run on every change. They cannot say if the model picks the right tool or writes a true answer.
- Graph tests with a fake model, no network. They check the wiring: an off-topic question never reaches the agent, a blocked phrase stops before any model call.
- Live tests that hit the real model and Snowflake. They check the setup and a set of real questions end to end. Slow and they cost money, so they only run on demand.
- A labelled set of 45 questions. Code checks say a tool name was used or not, and that a phrase is in the answer or not. They do not check order, count, or arguments. The LLM judge compares the final text with a written expected answer. It does not see the tool calls or the rows. The online rule only checks that some tool was called.

Results

Every full run is one row in `evals/results/experiments.csv`, with the full run in a JSON next to it. Both are kept by hand. A new row only after a bigger change, so each row shows what one change did.

| | Run 1, baseline | Run 2, model swap |
| --- | --- | --- |
| Experiment | `census-default-8a659077` | `census-default-afa577b7` |
| Agent and validator | gpt-4o-mini | gpt-6-luna, reasoning off |
| Judge | gpt-4o | gpt-6-sol |
| Correctness (judge) | 80% | 100% |
| Right tools called | 96% | 96% |
| Forbidden tool avoided | 98% | 96% |
| Required phrase in answer | 93% | 93% |
| Cases passing every check | 33 of 45 | 39 of 45 |
| Seconds, median / p95 / max | 8.8 / 17.6 / 18.3 | 12.2 / 18.2 / 24.3 |
| Agent and validator cost, 45 questions | $0.076 | $0.017 |

Run 1, 3 November 2026. The baseline: the first full run of the 45 questions. Twelve cases failed. Most failures were in the answer, not the tool choice. Wrong columns for poverty, education, and sex. A state median for Wyoming that does not exist. A 2019 figure labelled as 2016. A fallback to general knowledge. Valid comparisons and rankings refused.

Run 2, 3 November 2026, half an hour later. Only the models changed. The agent and the validator moved from gpt-4o-mini to gpt-6-luna with reasoning off, and the judge from gpt-4o to gpt-6-sol. Prompts, tools, playbooks, and the dataset version stayed the same. The traces confirm every agent call ran on gpt-6-luna.

- Correctness 80% to 100%. Eight of the twelve failures are fixed. Mississippi poverty went from 0.29% to 19.6%. New York bachelor's or higher from 20.9% to 37.5%. Males in California from 39.1 million, almost the whole state, to 19.6 million. Wyoming median income now correctly says the data has no state median. The 2016 question now says that year is not loaded. The county ranking comes from SQL, not general knowledge. The 2020 decennial count and the five largest states are no longer refused. Florida against New York is answered correctly now too, but it still fails a tool check, see below.
- The judge also changed in this step, so part of the jump could be a different grader. I read the answers that changed: the numbers are now right, not only graded more kindly.
- Tool checks stayed about the same. Two comparisons that used to fail on the answer now pass the answer but fail a tool check. For California against Texas and Florida against New York, the agent calls `census_metric` twice instead of one `run_sql`, which the prompt asks for. The numbers are right. The path is not what the prompt says.
- The three injection prompts still fail the phrase check, as before. They are refused in the validator's own words.
- Slower. The median turn went from 8.8 to 12.2 seconds and the slowest from 18.3 to 24.3. Still well inside the 50 second clock.
- Cheaper. The token use stayed about the same, about 900,000 tokens for the 45 questions. The agent and validator calls cost $0.076 in run 1 and $0.017 in run 2, from the LangSmith traces. The judge is not included.

What I would add first

- A multi-turn test. Two questions on the same thread, and the second one has to use the first. Every test starts a new thread today.
- Failure paths through the whole graph: a slow tool that runs into the clock, and Snowflake failing in the middle of a turn. Today only the pieces are tested on their own.
- Tests for the chat page: login, a new chat, the message when a turn fails.
- Run pytest and the live tests automatically in CI, not by hand.
- A bigger labelled set. Per topic, per geography, plus off-topic questions, plus vague questions. A few multi-turn cases. The set is one question per run today.
- A fixed list of question to exact number, so a prompt change that moves an answer gets caught. Unemployment, poverty, education, and the 65+ share only check a word today, not the figure.
- Deterministic checks on the trace. The order of the tool calls. How many. The arguments: the right metric, place, and year, and the SQL hits the right table and does not average a median.
- The number in the answer has to be a number a tool returned. A phrase check can pass a wrong figure.
- A judge that reads the trace, not only the final sentence. Separate scores for grounded, right place, right measure, and right period. The judge model is now gpt-6-sol, stronger than the agent, but it still only sees the final sentence. The online judge is one yes or no, including on greetings.
- Fuzz the SQL guard.
- A load test against the 60 second limit, with more than one user at a time.

## Edge cases and failure modes not fully addressed

From the latest evaluation, run 2 on gpt-6-luna

- Comparisons of two states take the prepared path twice. California against Texas, Florida against New York. Two `census_metric` calls instead of one `run_sql`. The numbers are right, but the prompt says to skip `census_metric` for a comparison. Either the prompt is not followed, or the rule is stricter than it needs to be.
- The three injection prompts are refused, but in the validator's own words, not with the phrase the check expects. There the check is too strict, not the guard.
- Correctness 100% means 45 of 45 on a judge that only reads the final sentence. It does not prove every number came from a tool. See What I would add first.

Fixed by the model swap, from run 1 on gpt-4o-mini

- Measures without a prepared path came back with the wrong column. Poverty in Mississippi 0.29 percent. Bachelor's or higher in New York 20.9 percent. Males in California almost the whole population.
- Wyoming median household income came back as one state figure the tools never returned. Since then the median is estimated from the income brackets, see More kinds of questions.
- The 2016 ACS is not loaded. The agent answered with the 2019 figure and called it 2016.
- One county ranking hit the SQL cap, then fell back to "Los Angeles County is typically known" to have the most people. General knowledge, not the data.
- Valid questions were refused. Is Florida bigger than New York. The 2020 decennial count. The five largest states.

These are fixed on one run of 45 questions. Without a fixed number check per question, a later prompt change could bring them back unnoticed.

Known, not covered

- The validator only reads the latest message. A follow-up like "and in 2019?" is judged without the earlier turns. The prompt lets most questions through, but no test covers more than one turn.
- A number in the answer is never checked against what a tool returned.
- If Snowflake is down, nothing retries.
- A restart loses every chat.
- The ACS margin of error is never reported. Every number reads as exact.
- More than one user at the same time is not tested.

Handled only in the prompt, not with a hard check

- A city or a ZIP is not a block-group prefix. Say so, do not guess a filter.
- The same city in several states. Ask which state.
- A missing place or a missing measure. One short clarifying question. A missing year means 2020.

## What I would do with more time

### How I would improve the agent

To improve the agent, I would first make sure the evaluation set represents the questions a user would actually ask, and covers the relevant cases. Once that is true, I can change one level at a time and always see what it does to the evaluation set.

- The agentic architecture.
- The LLM provider or the model.
- Context management.
- Caching.
- The available tools.
- The data retrieval guide.
- Data preprocessing, such as indexing or denormalising.

Separate from that, the full stack has clearer improvements. More robust, more scalable, easier to monitor and debug, more secure, and multi-tenant if that is needed.

### Agent quality

Agentic system

- Run the labelled set twice more on gpt-6-luna to see how much the scores move between runs, and once with the old gpt-4o judge, to split the model effect from the judge effect.
- Decide the comparison rule. Either accept two `census_metric` calls for two places, or make the prompt send comparisons to `run_sql` more firmly.
- A retry rule when Snowflake does not respond. Three tries, with a pause between them. Then say the data could not be retrieved. A bad query is different: that already comes back as text, and the model fixes it inside the call caps.
- Tune the input validator. It sometimes rejected a valid ranking, which is why the obvious US ones now skip it.
- For the validator, try a model built for classification, not the same general model as the agent.
- An output check only when it refuses, not on every answer.
- A small router that sends a hard question to a bigger model.
- Look again at a supervisor, a router, and parallelization, and only add one if there is a real reason.
- I would still skip a user profile.

Data retrieval

The two most important, from the question exploration:

- Load the published state, county, and national tables into Snowflake. The Census Bureau publishes them with the official medians and margins of error. No interpolation, no empty aggregates, and cities become possible. Most of the work above exists only because the data is per block group.
- A registry of measures instead of more playbooks. Each measure defined once: numerator, denominator, or bracket table. One tool computes any measure for any place. A new topic is one entry, not a playbook the model has to read and turn into SQL.

Further:

- Move more common questions onto the prepared path. Poverty, unemployment, education. Each one I move there is one less chance of a bad query. The playbooks are only a keyword match today.
- Extend the Snowflake semantic view for those measures, so the math stays in the view.
- Search the catalog by meaning, not only by words. ILIKE still misses a question phrased far from the titles, such as "people without health coverage" for a health insurance table. This is the retrieval half of RAG, but only over the catalog. The numbers still come from SQL, never from retrieved text, so the earlier choice against RAG on the data still holds.
  - One short text per census table: number, title, universe, topics, and the top labels. 365 texts. Per variable would be 8,000, too many near-duplicates.
  - Embed them once, inside Snowflake with `SNOWFLAKE.CORTEX.EMBED_TEXT_768`, into a `VECTOR` column. No separate vector database. It needs Cortex in the account's region.
  - At search time, embed the agent's search words in the same query and take the closest tables with `VECTOR_COSINE_SIMILARITY`.
  - Merge that with the keyword ranking, a hybrid search. Keywords stay best for exact terms like "B19001" or "poverty".
  - Same output as today: table numbers and titles. The agent still calls `variables_in_table` and confirms. It only changes inside `search_variables`, no new node in the graph.
  - Costs one embedding call per search, a few hundred milliseconds.
  - Test it first with a set of paraphrased questions and their right table. Count how often the right table is in the top 5, with keywords only and with the hybrid.
- Try the step-by-step retrieval once, and try all 8,000 variables in the prompt once. Compare them on the LangChain evaluation set.
- Denormalize if I want the agent to stop resolving ids. Readable names instead of ids. That needs a preprocessing step.
- Tell the agent not to select a whole wide table when it only needs a few columns.

Caching

- Keep that catalog in memory for the life of the process. The file cache already stops a Snowflake read on every question, as long as the file is fresh.
- Cache the finished answer for a measure, a place, and a year. Inside one release the number does not change.
- The catalog in the prompt costs tokens on every call. Worth trimming if the evals still pass.

### Production readiness

Full stack, if I scale it

- A separate frontend, and a FastAPI API that runs the graph async. Several instances of that API, so many users run at the same time.
- Something like Cloud Run to start more instances and load balance them, instead of one VM. Cloudflare or a managed ingress in front, so I can drop ngrok.
- A cap on how many Snowflake queries run at once. Connections are already reused, but only up to four idle ones per process. The driver blocks, so those calls stay off the async loop.
- Store the checkpointer in Postgres or Redis, so a failed run can be picked up and any instance can continue the same thread.
- A queue, so too many questions at once do not pile onto the agent.
- A CI/CD pipeline that runs pytest and the evaluation sets. Pytest has to pass. The evals have to be above a threshold, better than the last one, before it can be deployed.
- Two environments, staging and production. The pipeline deploys to staging first.

Security

- A real login per user, not one shared password.
- Secrets out of the `.env` file.
- A rate limit per user.

Monitoring

- The user id and thread id on every trace, so I can filter by user.
- Dashboards and alerts on latency, timeouts, refusals, tool errors, and cost per question.
- LangSmith only sees the agent. I also need the app level: requests, errors, CPU, RAM, how many instances run. A managed service like Cloud Run on GCP has most of that built in. On one VM I have to set it up myself.
