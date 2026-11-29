# AI Analytics Assistant

Ask questions about e-commerce data in plain English — an LLM agent writes SQL, runs it on a Postgres DWH and answers with tables and charts.

> Work in progress. Built stage by stage: data warehouse → BI → MCP server → LangGraph agent → web UI → cloud.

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
              (gpt-4o-mini, CLI)                                      MCP Inspector
                         │
                         ▼
              Postgres: agent (conversation memory)
```

Next: FastAPI + React chat UI.

## Tech stack

- Postgres 16 + pgvector (Docker)
- Python, uv, psycopg 3, ruff, pytest
- dbt-core 1.11 (dbt-postgres)
- Power BI Desktop — PBIP / TMDL format, semantic model stored as code
- MCP server: official `mcp` Python SDK 2.x, sqlglot, psycopg_pool, pydantic-settings
- RAG: OpenAI `text-embedding-3-small` + pgvector (HNSW, cosine)
- Agent: LangGraph, langchain-openai (`gpt-4o-mini`), langchain-mcp-adapters, Postgres checkpointer
- GitLab CI: lint and unit tests for every package, `dbt build` on a sample dataset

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

## Development workflow

Trunk-based development on GitLab: short-lived branches, merge requests gated by a green pipeline, squash + fast-forward merges, one tag per stage. Mirrored to GitHub.