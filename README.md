# AI Analytics Assistant

Ask questions about e-commerce data in plain English — an LLM agent writes SQL, runs it on a Postgres DWH and answers with tables and charts.

![Web chat: revenue by month in 2017 as a line chart with the streamed answer](docs/img/web-chat.png)

> Work in progress. Built stage by stage: data warehouse → BI → MCP server → LangGraph agent → web UI → evaluation → cloud.

## Architecture (current)

```
Olist CSV ──► ingestion (Python, COPY) ──► Postgres: raw
                                              │ dbt
                                              ▼
                                   staging (views) ──► marts (star schema) ──► Power BI report
                                                            │
docs/knowledge/*.md ──► indexer (OpenAI embeddings) ──► knowledge.chunks (pgvector)
                                                            │
                                                            ▼
                                              MCP server `olist-mcp` (read-only role)
                                                            │ stdio
                         ┌──────────────────────────────────┴──────────────────┐
                         ▼                                                     ▼
              LangGraph agent `olist-agent`                           Claude Desktop,
              (gpt-4o-mini; CLI or library)                           MCP Inspector
                         │                 │
                         ▼                 ▼
   Postgres: agent (memory)     FastAPI `olist-api` ── POST /api/chat/stream (SSE)
                                           │
                                           ▼
                                React web chat (Vite, TypeScript)
```

Next: evaluation of the agent (golden set, execution accuracy) and observability.

## Tech stack

- Postgres 16 + pgvector (Docker)
- Python, uv, psycopg 3, ruff, pytest
- dbt-core 1.11 (dbt-postgres)
- Power BI Desktop — PBIP / TMDL format, semantic model stored as code
- MCP server: official `mcp` Python SDK 2.x, sqlglot, psycopg_pool, pydantic-settings
- RAG: OpenAI `text-embedding-3-small` + pgvector (HNSW, cosine)
- Agent: LangGraph, langchain-openai (`gpt-4o-mini`), langchain-mcp-adapters, Postgres checkpointer
- API: FastAPI (built-in Server-Sent Events), uvicorn
- Web: React 19, TypeScript 7, Vite 8, zustand, Tailwind CSS 4, Recharts, react-markdown; vitest + Testing Library, oxlint
- GitLab CI: lint and unit tests for every package (11 jobs), `dbt build` on a sample dataset

## Data model

Star schema in the `marts` schema:

| Table | Grain |
|---|---|
| `fct_order_items` | one row per item in an order |
| `fct_orders` | one row per order |
| `dim_customers` | one row per real customer (`customer_unique_id`) |
| `dim_products` | one row per product |
| `dim_sellers` | one row per seller |
| `dim_date` | one row per day, 2016–2018 |

55 dbt checks: primary keys, accepted values, referential integrity between facts and dimensions, and a cross-fact reconciliation test.

## Power BI report

![Sales overview](docs/img/powerbi-sales.png)

![Delivery and reviews](docs/img/powerbi-delivery.png)

## MCP server

`mcp_server/` exposes the warehouse to any MCP client (Claude Desktop, IDEs, the LangGraph agent below).

| Tool | What it does |
|---|---|
| `list_tables` | tables of the `marts` schema with descriptions (dbt docs persisted as Postgres comments) |
| `describe_table` | columns, types and descriptions of one table |
| `run_readonly_sql` | runs one validated `SELECT`, max 200 rows, 5 s timeout |
| `search_docs` | semantic search over metric definitions and dataset caveats (`docs/knowledge`) |

**Safety in layers** — LLM-written SQL is untrusted input:

1. sqlglot AST validation: a single `SELECT`, no DML/DDL/`SELECT INTO` anywhere in the tree, no `pg_*` functions, allowlist of `marts` tables
2. read-only transactions, `statement_timeout`, row cap
3. dedicated Postgres role `mcp_reader`: `SELECT` on `marts` and `knowledge` only, no superuser, no temp tables

**Design** — Hexagonal (ports & adapters): `domain` and `services` depend only on ports; Postgres, OpenAI and MCP live in adapters and entrypoints. Services get their dependencies through constructors, so tests run on in-memory fakes. An architecture test fails the build if the core imports `psycopg`, `openai` or `mcp`.

![Claude Desktop answering a revenue question through the MCP server](docs/img/claude-desktop-revenue.png)

## LangGraph agent

`agent/` is an MCP client: it starts `olist-mcp` as a child process over stdio, loads its tools and answers questions with `gpt-4o-mini`. The agent never touches the database directly — every query goes through the MCP server and its safety layers.

### Explicit workflow (default)

The code decides the order of steps; the LLM is used only where language understanding is needed.

```mermaid
flowchart LR
    START([start]) --> contextualize --> route --> search_docs
    search_docs -- docs --> answer
    search_docs -- data --> load_schema --> write_sql --> run_sql
    run_sql -- "SQL error, max 3 tries" --> write_sql
    run_sql --> answer --> END([end])
```

| Node | Who does the work | What it does |
|---|---|---|
| `contextualize` | LLM (only with history) | rewrites a follow-up ("and in 2018?") into a standalone question, resets per-turn fields |
| `route` | LLM, structured output | `data` (needs SQL) or `docs` (definition question) |
| `search_docs` | code → MCP tool | metric definitions from the knowledge base |
| `load_schema` | code → MCP tools | descriptions of all `marts` tables |
| `write_sql` | LLM, structured output | one `SELECT`; on retry it sees its previous SQL and the database error |
| `run_sql` | code → MCP tool | runs the query; an error sends the graph back to `write_sql` (max 3 attempts) |
| `answer` | LLM | answer in the language of the question, from the context only |

The free tool-calling loop (ReAct: the LLM picks the next tool itself) is kept as `--mode react` to compare both approaches in the evaluation stage.

### Conversation memory

With `--thread <id>` the graph state is saved to Postgres (schema `agent`) after every node. The next run with the same id — a new process — continues the conversation:

```
$ olist-agent --thread demo "What was the total revenue in 2017?"   # output shortened
[route] route: data
[write_sql] sql: SELECT SUM(items_amount) AS total_revenue FROM fct_orders WHERE EXTRACT(YEAR FROM order_date) = 2017;
[answer] answer: The total revenue in 2017 was R$ 6,155,806.98.

$ olist-agent --thread demo "А за 2018?"
[contextualize] question: Каков был общий доход в 2018 году?
[route] route: data
[answer] answer: Общий доход в 2018 году составил R$ 7,386,050.80.
```

### Design

- **Dependency injection** — `build_workflow(model, tools, checkpointer=...)` gets the LLM, the tools and the checkpointer from outside; the nodes live in a `WorkflowNodes` class with constructor injection. The CLI is the composition root.
- **One MCP session per run** — without it the adapter starts a new server process for every tool call.
- **Prompts per node** — the router, the SQL writer and the answer get short prompts with only the rules they need; metric definitions live in the knowledge base, not in prompts.
- **Tests without OpenAI** — scripted fake LLMs replay `Route`, `SqlQuery` and text replies, fake tools mimic MCP results and errors, `InMemorySaver` replaces Postgres. Tests check how many times the LLM is called, what context it gets, the SQL retry and the reset between turns.

## HTTP API

`backend/` (`olist-api`) puts the agent behind HTTP. It imports `olist-agent` as a library; endpoints only translate HTTP ⇄ workflow.

| Endpoint | Response |
|---|---|
| `GET /health` | `{"status": "ok"}` |
| `POST /api/chat` | JSON `{thread_id, answer, sql, table}` — the whole turn at once (curl, evaluation) |
| `POST /api/chat/stream` | Server-Sent Events while the graph runs |

Request body: `{"question": "...", "thread_id": "..."}`; without `thread_id` the server starts a new conversation and returns its id. Every turn is saved by the Postgres checkpointer, so a thread survives server restarts.

Stream events, in order:

| Event | Data | When |
|---|---|---|
| `thread` | `{thread_id}` | first, so the client can continue the conversation |
| `step` | `{node}` | after every graph node |
| `sql` | `{sql}` | after `write_sql` (again on every retry) |
| `result` | `{columns, rows, truncated}` | after a successful `run_sql` — data for the table and chart |
| `token` | `{text}` | pieces of the answer as the LLM writes them |
| `done` | `{answer, sql}` | end of the turn |
| `error` | `{message}` | instead of `done`; details stay in the server log |

```
$ curl -sN localhost:8000/api/chat/stream -H 'content-type: application/json' \
    -d '{"question": "What was the total revenue in 2017?"}'
event: thread
data: {"thread_id": "795fb99a26cd4142adb858b3aeb1b082"}

event: step
data: {"node": "route"}
...
event: result
data: {"columns": ["total_revenue"], "rows": [[6155806.98]], "truncated": false}

event: token
data: {"text": " total"}
...
event: done
data: {"answer": "The total revenue in 2017 was R$ 6,155,806.98.", "sql": "SELECT SUM(items_amount) ..."}
```

### Design

- **Lifespan as the composition root** — one MCP server process and one checkpointer are opened at startup and shared by all requests; `create_app(lifespan=...)` lets tests pass a fake workflow.
- **One graph run, two streams** — `astream(stream_mode=["updates", "messages"])`: node updates become `step`/`sql`/`result` events, LLM tokens become `token` events. Only tokens of the `answer` node reach the client (the router and the SQL writer produce JSON).
- **Per-turn state** — the agent resets per-turn fields at the start of every turn, so a definition question after a data question carries no stale SQL or table.
- **Errors after the stream started** — the HTTP status is already sent, so the error becomes an `error` event. If the client disconnects (Stop button), the graph stops before the next node.

## Web chat

`web/` is a React app. The Vite dev server proxies `/api` to FastAPI, so the browser talks to one origin.

- **Streaming client** — `fetch` + a reader over the response body (the browser's `EventSource` supports only GET); an SSE parser keeps blocks and multi-byte characters that the network splits between chunks.
- **State** — a zustand store (`turns`, `threadId`, an `AbortController` for Stop); every event goes through a pure reducer `applyEvent(turn, event)`.
- **Results** — `chartSpec(table)` decides how to draw a SQL result: a line over a time column, bars over a category (at most 30), or only a table. Recharts is lazy-loaded in its own chunk, and the chart is memoized so it does not re-render on every streamed token.
- **UI** — graph steps with readable labels, SQL with a copy button, Chart/Table tabs, markdown answers (raw HTML is not rendered), Stop, dark mode.
- **Tests** — `web/tests/` mirrors `src/`: SSE parser, streaming client on a fake `fetch`, reducer, store, chart rules, components and an App integration test (58 tests).

## Run locally

1. Download the [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) into `data/raw/`.
2. Start Postgres and load raw data:

       cp .env.example .env
       docker compose up -d
       cd ingestion && uv run python load_raw.py

3. Build the warehouse:

       cd ../dbt && uv run --env-file ../.env dbt build

4. Open `powerbi/olist.pbip` in Power BI Desktop (server `localhost:5433`, database `dwh`) and refresh.

5. Index the knowledge base and create the read-only role for the MCP server (needs `OPENAI_API_KEY` in `.env`):

       cd ../mcp_server && uv sync
       uv run --env-file ../.env olist-index-docs
       docker compose exec postgres bash /docker-entrypoint-initdb.d/02_mcp_reader.sh

6. Try the tools in MCP Inspector:

       npx @modelcontextprotocol/inspector uv run --env-file ../.env olist-mcp

7. Or connect Claude Desktop (Settings → Developer → Edit config):

   ```json
   {
     "mcpServers": {
       "olist-dwh": {
         "command": "uv",
         "args": ["run", "--directory", "/path/to/repo/mcp_server",
                  "--env-file", "/path/to/repo/.env", "olist-mcp"]
       }
     }
   }
   ```

8. Ask the agent (it starts the MCP server itself):

       cd ../agent && uv sync
       uv run --env-file ../.env olist-agent "What was the total revenue in 2017?"
       uv run --env-file ../.env olist-agent "What is AOV?"
       uv run --env-file ../.env olist-agent --thread demo "Revenue by year?"
       uv run --env-file ../.env olist-agent --mode react "Top 5 categories by revenue"

9. Start the API (the agent and the MCP server run inside it):

       cd ../backend && uv sync
       uv run --env-file ../.env olist-api      # http://127.0.0.1:8000, Swagger UI at /docs

10. Start the web chat in another terminal (from the repo root) and open http://localhost:5173:

        cd web && npm ci
        npm run dev

## Development workflow

Trunk-based development on GitLab: short-lived branches, merge requests gated by a green pipeline, squash + fast-forward merges, one tag per stage. Mirrored to GitHub.
