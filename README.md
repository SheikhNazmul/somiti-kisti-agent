# Kisti Apa

A management system for a Bangladeshi savings-and-loan cooperative (somiti).
It keeps the records of weekly loan installments and of a rotating group
savings circle (Islamic ঘূর্ণায়মান সঞ্চয়), and adds a Bangla AI assistant that
answers staff questions from the live records and from the somiti's own rule
book. The assistant is read-only: it can look up information, but it can
never create a loan, record a payment, or change any record.

## Links

- **GitHub repository:** https://github.com/SheikhNazmul/somiti-kisti-agent
- **Live API (Swagger):** https://somiti-kisti-agent.onrender.com/docs
- **Live frontend:** https://somiti-kisti-agent-frontend.vercel.app
- **Video:** https://drive.google.com/drive/folders/1CgAseSXaZ-yiKHK8Oes_dDUlKD1N24OU?usp=sharing
- **Test logins:** all demo login information is in [TEST.md](TEST.md) —
  log in with those accounts to explore the live app

## Who it is for

Small somitis and micro-lending groups — typically 30–100 members — that are
run by one manager with a few field collectors. Today most of them keep their
records in a paper ledger (khata) or in Excel files.

That way of working has real costs. Finding who has not paid this week means
turning pages or filtering spreadsheets by hand. The month's total collection
has to be added up manually, and one arithmetic mistake quietly changes a
member's balance. If the ledger is lost, the whole history is lost with it.

This system keeps every record in one database, works out every total
itself, and lets staff ask questions in Bangla — "কার কত বাকি আছে?", "এই
মাসে মোট কত আদায় হলো?" — and get the answer from the real records in
seconds.

## What it does

- **Loans (kisti)** — a loan is split into weekly installments. The system
  computes the total payable (principal + service charge) and the equal
  weekly amount, tracks due and paid installments, supports partial
  payments, and reports each member's balance.
- **Islamic ঘূর্ণায়মান সঞ্চয়** — a group of members each save the same fixed
  amount every round. When every member has paid for a round, one member
  who has not won yet receives the whole pot, chosen by lottery. The system
  enforces the rules: members join only while a group is forming, payments
  are accepted only for the current round of a running group, nobody can
  pay twice for one round, and a payout is blocked until everyone has paid.
  A payment never carries an amount from the client — the system records
  the group's fixed amount itself, so a wrong amount can never be entered.
- **AI chat** — staff ask questions in Bangla (`POST /api/v1/chat`). Google
  Gemini answers using read-only tools against the database, and answers
  rule questions from the somiti's rule book through vector search (RAG).
  If the rule book has no answer, the assistant says so instead of
  inventing one.
- **MCP server** — the same tools, one resource and one prompt are also
  published over the Model Context Protocol, over HTTP at `/mcp` and over
  stdio, for other AI applications.

## Project structure

```
backend/
  Dockerfile
  pyproject.toml            dependencies (uv)
  alembic/                  database migrations
  scripts/                  bootstrap, seed and knowledge-ingest scripts
  app/
    main.py                 FastAPI app, error handlers, MCP mount
    api/v1/router.py        all /api/v1 routes and health checks
    core/                   settings, security (JWT), error handling
    db/                     async engine and session
    integrations/
      llm/                  the only place that calls the chat model
      embeddings/           the only place that calls the embedding model
    mcp/                    MCP server: tools, resource, prompt
    modules/
      users/                accounts, roles, authentication
      areas/                areas with a weekly collection day
      members/              members and their balances
      loans/                loans and the installment calculation
      installments/         due lists and installment payments
      gata/                 saving-circle groups, payments, payouts
      knowledge/            the rule book: ingest and vector search
      chat/                 the AI assistant endpoint and its tools
frontend/                   plain HTML/CSS/JS, deployed on Vercel
docker-compose.yml          backend + PostgreSQL/pgvector + embedding service
```

Every module follows the same layering: `controllers/` handle HTTP only,
`services/` hold the business logic, `repositories/` hold the database
queries, `schemas/` hold the request/response shapes, `models/` hold the
tables, and `dependencies.py` gathers the module's FastAPI dependencies.

## Setup (local, with Docker)

```bash
git clone https://github.com/SheikhNazmul/somiti-kisti-agent.git
cd somiti-kisti-agent
cp backend/.env.example .env
```

Fill in `.env`: a database password, a `JWT_SECRET` of at least 32
characters, and `LLM_API_KEY` (a Google Gemini API key, used for the chat;
embeddings run locally, see below). Then:

> **Gemini from a blocked location:** Google rejects Gemini calls from
> some host locations ("User location is not supported"). If that
> happens, deploy the small proxy in `proxy/` (a Vercel function in a
> supported region) and set `GEMINI_BASE_URL` to its address, for
> example `https://<your-proxy>.vercel.app/api/gemini`. Set
> `GEMINI_PROXY_TOKEN` to the same value as the proxy's `PROXY_TOKEN`
> environment variable — the app sends it in an `x-proxy-token`
> header and the proxy rejects requests without it. Leave both empty
> to call Google directly.

```bash
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose exec backend python -m scripts.seed
docker compose exec backend python -m scripts.ingest_knowledge
```

- API and Swagger: http://localhost:8002/docs
- The seed creates the demo accounts below plus demo areas, members, loans
  and a saving circle. Set `SEED_DEMO_DATA=false` in `.env` to seed only
  the accounts.
- Optional: `backend/scripts/data/demo_data.sql` holds a fuller demo state
  (users with areas, collected installments, a finished circle round with
  its winner, a second circle that is still forming). Load it instead of
  the seed, right after `alembic upgrade head` (bash / Git Bash):
  `docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < backend/scripts/data/demo_data.sql`,
  then run the knowledge ingest. Extra accounts in it: managers
  `tania@example.com`, `nusrat@example.com` (`manager123`) and collectors
  `sabbir@example.com`, `mitu@example.com`, `jahid@example.com` (`collector123`).
- The compose stack starts a local embedding service (Hugging Face Text
  Embeddings Inference with `intfloat/multilingual-e5-base`, 768
  dimensions; it listens on host port 8081), so the knowledge ingest works without any embedding API
  key. The first start downloads the model. The live deployment instead
  uses the Gemini embedding API (`EMBEDDING_PROVIDER=gemini`); both
  produce 768-dimension vectors, so the database schema is the same.
- To try the frontend locally, run `python3 frontend/dev_server.py` and
  open http://localhost:8080 — or simply use the live site above.

## Roles and demo accounts

| Role | Can do |
|---|---|
| `admin` | Everything: all reads and all writes (members, areas, loans, circles, payouts, rule-book ingest) |
| `manager` | Read everything in his areas, propose new members (an admin approves), collect installment and gata payments, use the AI chat |
| `collector` | Read, collect payments, use the AI chat |

Demo accounts are created by the seed (`SEED_DEMO_DATA=true`) and work on
the live site above as well as in a local run. Their emails and passwords
are in `backend/scripts/data/users.json` — for example the demo admin
`manager@somiti.local` / `manager123`.

Authentication: passwords are hashed with argon2. Login returns a JWT that
expires after 60 minutes. On every request the server reads the user's
role from the database, so a role change takes effect immediately. A wrong
email and a wrong password return the same error message.

## Example requests

Login is an OAuth2 form post (not JSON):

```bash
curl -X POST https://somiti-kisti-agent.onrender.com/api/v1/auth/login \
  -d "username=admin@somiti.local&password=<password>"
```

Create a member (admin token required):

```bash
curl -X POST https://somiti-kisti-agent.onrender.com/api/v1/members \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"full_name":"Md Rahim Uddin","phone":"01712345678","nid_last4":"1234",
       "area_id":1,"account_type":"both","joined_on":"2026-11-01"}'
```

Ask the assistant (any signed-in account):

```bash
curl -X POST https://somiti-kisti-agent.onrender.com/api/v1/chat \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"Md Rahim Uddin-এর কত টাকা বাকি আছে?"}]}'
```

## The seven read-only tools

The chat assistant and the MCP server share these tools:

| Tool | What it returns |
|---|---|
| `find_member` | Members matching part of a name or a phone number |
| `get_member_balance` | One member's total payable, total paid and remaining balance |
| `list_due_installments` | Due and not fully paid installments, optionally per area |
| `list_gata_groups` | All saving-circle groups with amount, frequency, slots and status |
| `get_gata_status` | A group's current round, winners so far and unpaid members |
| `get_collection_summary` | Money collected in a period (today, last 7 days, this month, or custom dates), split by installments and circle payments |
| `search_knowledge` | Passages from the rule book that match a question (RAG) |

MCP extras: resource `somiti://areas/list` (all areas with their collection
days, read from the database) and prompt `weekly_collection_report` (a
guided weekly collection report for one area). Over HTTP the MCP endpoint
is `/mcp` and needs the same JWT; over stdio run, from the `backend/`
folder: `uv run python -m app.mcp.server`.

## Business model

The customer is a somiti or a small NGO that runs one. The offer is a
monthly subscription per somiti — for example ৳1,000 per month — covering
hosting, the AI assistant and support, with a one-time setup and training
fee. Compared with a paper ledger or Excel, the somiti gets records that
cannot be lost, totals that are always correct, a due list in one click,
and Bangla answers from its own data without hiring an office assistant.
For a manager who today spends hours every week just reconciling a ledger,
that fee is cheaper than the time it saves.

## Deployment

The backend and database run on Render (Docker, PostgreSQL + pgvector);
the frontend is a static site on Vercel that proxies `/api` to the
backend and redeploys automatically on every push to GitHub. The Render
service is deployed manually from its dashboard.
