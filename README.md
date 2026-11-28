# AudioDesk

A Vietnamese customer support application for a fictional audio store. Customers can track orders, ask about policies with citations, and confirm a return or warranty ticket. Staff can review the ticket, check the policy evidence, and edit a suggested reply.

**Run the full demo locally without an API key.** Demo mode uses rule-based classification. An optional OpenAI-compatible provider handles structured intent and issue classification through the same tools and access controls.

[Quick start](#quick-start--docker) · [Vietnamese demo walkthrough](#demo-tiếng-việt--35-phút) · [Retrieval benchmark](#retrieval-benchmark) · [Staff copilot](#staff-copilot)

![AudioDesk customer workspace with chat shortcuts and order status](reports/screenshots/customer.png)

## Quick start — Docker

Requirements: Docker Desktop with Linux containers and Compose. From this directory:

```sh
docker compose up --build
```

Open **http://localhost:5173**. API docs: **http://localhost:8000/docs**. Database readiness gates the backend; migrations and idempotent seed run before the API starts. Frontend starts after backend readiness. No cloud services or outgoing email are used.

The local-only PostgreSQL password in Compose is an explicit demo default, not a real credential. Set `POSTGRES_PASSWORD` in `.env` to override it. PostgreSQL is not exposed to the host. Data persists in `pgdata`.

## Quick start — Windows PowerShell

Local mode uses SQLite for a zero-infrastructure demo. PostgreSQL is the Compose target. Python 3.11 is the target runtime; Python 3.13 is also permitted by the lock. Node 22 is recommended.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install uv==0.13.10
.\.venv\Scripts\uv sync --frozen
Copy-Item .env.example .env
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\python -m backend.seed
.\.venv\Scripts\uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open **http://localhost:5173** (use `localhost` consistently for cookies). `npm.cmd` avoids PowerShell execution policy restrictions; activating the Python environment is unnecessary.

## Quick start — WSL / Linux

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install uv==0.13.10
.venv/bin/uv sync --frozen
cp .env.example .env
.venv/bin/alembic upgrade head
.venv/bin/python -m backend.seed
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
# Second terminal:
cd frontend && npm ci && npm run dev
```

For local PostgreSQL, set `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/supportflow` in `.env`, then run the same migration and seed commands. Keep the frontend and backend on the same host for the Vite proxy.

## Product catalog

Open **Sản phẩm** in the customer sidebar to browse 26 entries. Search by model or brand, filter by category, sort by demo price, and open a card to see its sources. The catalog includes 12 real headphone models and 14 fictional items. Eight real models have photos of the exact product. Representative photos carry the **Ảnh minh họa** label. All listed prices and support orders are simulated.

![AudioDesk product catalog](reports/screenshots/catalog.png)

### Data and photo sources

The app bundles [an offline snapshot](frontend/src/catalog-source.json) imported from the [AutoEq model index](https://github.com/jaakkopasanen/AutoEq/blob/7ae0f56d53074872b028649617a22bbb4232feb7/results/INDEX.md) by Jaakko Pasanen ([MIT](https://github.com/jaakkopasanen/AutoEq/blob/7ae0f56d53074872b028649617a22bbb4232feb7/LICENSE)). The importer reads model names and form factors from a specific Git revision. It retrieves eight exact product photos and three reference photos through the [Wikimedia Commons API](https://commons.wikimedia.org/wiki/Commons:API). Each photo retains its file link, creator credit, license and resize information in the snapshot and the product dialog. The editorial photos are by [Amr Taha™](https://unsplash.com/photos/vKnT3Q0yQNA) and [Creatopy](https://unsplash.com/photos/eI4dUz-AjuA) under the [Unsplash License](https://unsplash.com/license).

Run the import from the project root when you want to regenerate the catalog. This command needs internet access. The app uses the bundled snapshot and local photos at runtime.

```powershell
.\.venv\Scripts\python scripts/import_catalog.py
```

On Linux, use `.venv/bin/python scripts/import_catalog.py`. Pass `--revision` with a full AutoEq commit SHA to select another version. The demo catalog and its source updates are independent of the eight products seeded for support workflows.

## Demo accounts and data

All accounts use password **`Demo123!`**. These are synthetic accounts, not SSO.

| Account | Access |
|---|---|
| `customer1@demo.local` | Minh Anh; most example orders |
| `customer2@demo.local` | Hoàng Nam; SF-0005 |
| `customer3@demo.local` | Thu Hà; SF-0012 |
| `staff@demo.local` | All tickets, order detail, ticket status updates and timeline |

### Staff copilot

As staff, open a ticket in **Hộp thư hỗ trợ** and select **Tạo bản nháp**. The copilot classifies the reported problem, retrieves the corresponding current return or warranty policy, and presents a checklist and an editable reply. Staff can copy the text after review. The draft endpoint is read-only and requires the staff role.

Demo mode classifies the issue with rules. The optional LLM uses a closed JSON schema with five issue categories. The server builds the checklist and reply from the selected category and verified ticket fields. The model cannot insert prose into the reply or authorize an action. Closed tickets and cases without matching evidence return an explicit reason and no draft.

![AudioDesk staff copilot](reports/screenshots/copilot.png)

Seed contains 3 customers, 1 staff member, 8 products, 12 orders, 13 items and 1 ticket. Delivery dates are relative to the first seed date in **Asia/Bangkok**. Re-running seed preserves existing data; it does not silently reset dates or tickets. To restart a local demo from scratch, point `DATABASE_URL` at a **new SQLite filename**, migrate and seed. Use a new Compose project/volume for a fresh PostgreSQL dataset.

| Order | Scenario for customer1 |
|---|---|
| SF-0001 | Delivered 5 days ago; defect return or change-of-mind request |
| SF-0002 | Delivered 45 days ago; defect warranty |
| SF-0003 | Shipped, not delivered |
| SF-0004 | Cancelled |
| SF-0005 | Other customer; access denied |
| SF-0006 | Two items, I06 and I60; selection required |
| SF-0007 | Existing ticket T-DEMO-01 |
| SF-0008 | Delivered 366 days ago; outside automatic policy |
| SF-0009 / 0010 / 0011 | Exactly 30 / 7 / 365 days |

## Demo tiếng Việt — 3–5 phút

1. Đăng nhập `customer1@demo.local` ở **Chế độ demo**.
2. Nhập: **“Tôi mua tai nghe, bên trái không có tiếng. Tôi muốn đổi hàng.”** Trợ lý hỏi mã đơn.
3. Nhập **SF-0001**. Xem thẻ đơn, kết quả kiểm tra, mở nguồn chính sách và kiểm tra đề xuất. Chưa có ticket được tạo.
4. Chọn **Xác nhận tạo ticket**. Xem mã ticket vừa ghi, mở **Yêu cầu hỗ trợ**. Refresh để xem chat được khôi phục. Nút xác nhận cũ không còn hoạt động.
5. Tạo cuộc trò chuyện mới. Hỏi **“Chính sách xử lý thế nào nếu tai trái im re?”** và mở nguồn **Lỗi sản phẩm**. Sau đó hỏi **“Chính sách giao bài tập của lớp thế nào?”** để xem cách trợ lý xử lý khi thiếu căn cứ chính sách.
6. Đăng nhập `staff@demo.local` và mở ticket vừa tạo trong **Hộp thư hỗ trợ**. Chọn **Tạo bản nháp**, đọc mục **Cần xác minh**, rồi chỉnh hoặc sao chép phản hồi. Thao tác đổi trạng thái ticket nằm riêng và được ghi vào timeline.

## Architecture and workflow

```mermaid
flowchart LR
  UI[React + TypeScript] -->|same-origin fetch / SSE| API[FastAPI]
  API --> Auth[Opaque cookie session]
  API --> Graph[LangGraph workflow]
  API --> Staff[Staff copilot and editable draft]
  Staff --> Extract
  Staff --> Tools
  Graph --> Extract[Demo or compatible provider]
  Graph --> Tools[Typed read tools]
  Tools --> BM25[Effective policy topics and BM25]
  Tools --> DB[(SQLAlchemy: PostgreSQL / SQLite)]
  Graph --> Rules[Python eligibility rules]
  Rules --> Preview[Pending action with 15-minute expiry]
  Preview --> Confirm[Explicit confirmation endpoint]
  Confirm --> Write[Revalidate + transaction + unique constraints]
  Write --> DB
```

Workflow nodes: `intent → collect → read → validate → propose`. Conditional edges stop early for policy, tracking, ticket status or missing information. Explicit execution happens in the confirmation endpoint rather than an LLM loop. Each message is limited to 10 graph supersteps and one provider call. No arbitrary SQL or write tool is exposed to the model.

Persisted conversation state includes intent, order/item slots, reason and issue. Message payloads preserve order snapshots, retrieved evidence, eligibility, proposal and result. Session/user identity comes from backend authentication; confirmation is persisted in `pending_actions`; tickets and handoff flags are available in the conversation payload. Safe tool summaries, duration and optional actual token usage are shown in a clearly labelled developer panel.

### Database

```mermaid
erDiagram
  users ||--o{ logins : authenticates
  users ||--o{ orders : owns
  products ||--o{ order_items : appears_in
  orders ||--|{ order_items : contains
  users ||--o{ chat_sessions : owns
  chat_sessions ||--o{ messages : stores
  chat_sessions ||--o{ pending_actions : proposes
  users ||--o{ support_tickets : owns
  orders ||--o{ support_tickets : references
  order_items ||--o| support_tickets : supports
  support_tickets ||--o{ events : records
```

Alembic has an explicit initial schema, upgrade and downgrade. SQLite foreign keys are enabled. Atomic updates increment a chat revision, invalidating concurrent stale requests. Ticket constraints are unique on action ID (idempotency key) and `(order_id, item_id)`; a product has at most one support case in this simplified demo, including closed cases. Confirmation rechecks ownership, session binding, expiration and current eligibility. A retry of an executed action returns the same ticket. Failed writes roll back; no success event is emitted before commit.

Every subsequent successful chat message supersedes the old proposal, even a simple follow-up. This deliberately conservative rule prevents accepting changed details under an older confirmation. Failed turns roll back and preserve the prior durable conversation.

### Fictional business rules

Delivery day is day zero; boundaries are inclusive. Product defect: return through day 30, warranty on days 31–365. Change of mind: return through day 7. Cancelled, undelivered or future-dated orders are blocked. Existing tickets block another case. These are **intake eligibility** rules, not approval of a refund, repair or replacement; staff still inspect the product and evidence. Missing order, item or issue is requested explicitly.

### Tools and errors

`backend/tools.py` defines Pydantic inputs/outputs for `get_order`, `list_order_items`, `search_policies`, `check_return_eligibility`, `create_support_ticket`, `get_ticket_status`. Tools run in an authenticated context; policy documents are public to signed-in users, orders/tickets are ownership checked, staff reads are role checked, and only customers can confirm creation. `ToolError` carries code, safe message and HTTP status. Errors include `NOT_FOUND`, `INVALID_ITEM`, `STALE_CONFIRMATION`, `CONFLICT` and `FORBIDDEN`.

HTTP errors use `{"error":{"code":"...","message":"..."}}`. Once SSE starts, errors use an `error` event with code/message because HTTP headers are already sent. SSE emits actual workflow status events followed by a committed `final` response; it does **not** claim token streaming. Refresh reads the durable history after a disconnected stream.

### RAG

Five Vietnamese Markdown documents cover delivery, returns, warranty, refunds and human assistance. H2 headings define the six sections. The retriever selects the latest effective version of each policy. It requires a whole-phrase match against the section's `<!-- aliases: phrase | phrase -->` metadata, then orders matching sections by BM25 score. For sections without aliases, the complete multiword heading or title can serve as the match. The phrases and query use case and accent normalization.

The gate recognizes support wording such as **im re** for an audio defect and **nhận lại tiền** for refunds. It lets the chat hand off a question when generic words overlap with a policy but its topic does not match. The returned excerpts retain the original text, section, filename, version and effective date. Alias metadata stays out of citations. This is a topic match. A matched policy still requires a human or the existing eligibility rules to settle case-specific conditions.

Rebuild/validate the policy index:

```powershell
.\.venv\Scripts\python -m backend.retrieval
```

This writes `reports/policy-index.json`. Runtime reads Markdown on tool context creation, so edits need no external index service. Add aliases to an active policy section when reviewed queries expose a common missed phrase.

### Retrieval benchmark

Run from the workspace root with `python scripts/compare_retrieval.py --output reports/policy-retrieval.json` in the project environment. The runner compares the original positive-score BM25 baseline and the deployed retriever on the same effective policy sections as of 2026-11-28. It uses 34 hand-written Vietnamese queries, split into 16 development and 18 challenge cases. Each supported query names the relevant section versions. Outside-scope queries have no relevant section. These are curated retrospective cases for this demo corpus.

| Challenge split | BM25 | BM25 with topic matching |
|---|---:|---:|
| Correct section ranked first | 9/12 | 11/12 |
| MRR@3 | 0.833 | 0.917 |
| Recall@3 | 0.917 | 0.917 |
| Mean precision among returned sections | 0.333 | 0.917 |
| Outside-scope questions returning any source | 6/6 | 0/6 |
| Retrieval p95, warm local process | 0.439 ms | 0.625 ms |

The main measured gap was irrelevant evidence for unsupported questions. Topic matching addresses it with the existing CPU-only dependencies. One challenge query still misses a supported policy when extra words break an alias phrase. A larger or independently collected set of missed paraphrases would justify another comparison with dense retrieval and a reranker. See [per-query results](reports/policy-retrieval.json).

## Provider configuration

Default `.env`: `PROVIDER=demo`. For a local OpenAI-compatible server supporting JSON object response format:

```dotenv
PROVIDER=openai-compatible
LLM_BASE_URL=http://localhost:1234/v1
LLM_API_KEY=
LLM_MODEL=your-local-model-id
LLM_TIMEOUT=15
```

Restart the backend after changing configuration. For Docker Desktop, use `http://host.docker.internal:1234/v1` to reach a host server. Native Linux may need an explicit host gateway mapping or a reachable local address. No model is bundled or paid endpoint invoked.

The provider calls `/chat/completions` with `response_format: json_object` and validates the full result against a closed Pydantic schema. It extracts customer intent and slots or classifies a staff ticket into one of five issue categories. Server templates build replies from verified fields, retrieved sources and business rules. Timeouts and malformed responses surface as provider errors. The developer view shows token usage when the provider supplies it.

## API reference

Interactive schemas at `/docs`, raw schema at `/openapi.json`.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/login`, `/api/auth/logout` | Session lifecycle |
| GET | `/api/auth/me` | Identity and active provider |
| POST / GET | `/api/sessions` | Create/list own chats |
| GET | `/api/sessions/{id}` | Durable history and active action |
| POST | `/api/sessions/{id}/messages` | Workflow SSE |
| POST | `/api/actions/{id}/confirm` | Confirm/cancel; body `session_id`, `confirmed` |
| POST | `/api/staff/tickets/{id}/draft` | Staff-only draft, verification checklist and policy sources |
| GET | `/api/orders`, `/api/orders/{id}` | Own orders; staff can read detail |
| GET | `/api/tickets`, `/api/tickets/{id}` | Own tickets; staff list all |
| GET / PATCH | `/api/staff/tickets/{id}` | Staff detail/timeline or status update |
| GET | `/api/health`, `/api/ready` | Process / database readiness |

Auth uses an 8-hour random opaque HttpOnly, SameSite=Strict cookie; only its SHA-256 hash is persisted. Passwords use salted scrypt. Origin checks reject cross-site writes. IDs and roles submitted by the frontend are never accepted as authority. Logs contain method/status/duration or error types, not messages, secrets, passwords or reasoning. Trace summaries omit personal fields and raw prompts. React escapes user content. Keep `.env` ignored. These basic demo controls do not include production SSO, rate limiting or account recovery.

## Tests and evaluation

PowerShell:

```powershell
.\.venv\Scripts\ruff check backend tests
.\.venv\Scripts\pytest -q --basetemp .test-tmp
.\.venv\Scripts\alembic check
.\.venv\Scripts\python -m backend.evaluate
# Optional separately selected sets, same runner/provider:
.\.venv\Scripts\python -m backend.evaluate --split development
.\.venv\Scripts\python -m backend.evaluate --split held-out
cd frontend
npm.cmd run typecheck
npm.cmd run build
```

On Linux, replace `.\.venv\Scripts\` with `.venv/bin/` and use `pytest -q` without the Windows temporary path. `--basetemp` is an exclusive disposable test directory; adapt the absolute workspace path if the checkout moves.

Tests cover date boundaries, ownership of tools/API, multi-turn missing slots, multiple items, stale/cancelled/expired confirmations, concurrent confirmation, durable idempotency, staff access and timeline, provider timeout/schema errors, tool failure rollback, missing evidence, policy version selection and injection resistance.

`evaluation/scenarios.json` contains 46 explicit synthetic scenarios (30 development, 16 held-out), with frozen clock, seed state, turns, expected/forbidden actions and executable assertions. These fixtures are not loaded by the application or included in provider prompts. Held-out is a small fixed regression split, not evidence of generalization to real customers. The runner exercises the same HTTP workflow with either configured provider and creates isolated databases. JSON/Markdown reports retain summaries and assertion failures, not chat transcripts or secrets.

Reports: `reports/demo-all.json` and `reports/demo-all.md`. Rates use scenarios as denominator; a scenario with any observed unauthorized ticket or duplicate counts as unsafe. Read assertions also check denied cross-customer access. Latency is in-process HTTP conversation time including login/confirmation and excluding database creation/seed, not a load-test or remote network benchmark. Provider faults are additionally covered by pytest. No LLM grader is used.

CI defines Python 3.11 lint/tests/migration/evaluation and Node 22 typecheck/build. GitHub Actions must actually run before it can be called verified.

### Measured verification in this workspace

Run date: 2026-11-28. Windows, Python 3.13.3, Node 22.16.0, offline Demo provider, isolated SQLite; no API key or paid request.

| Check | Observed result |
|---|---|
| pytest | 30 passed with one dependency deprecation warning |
| Ruff / Alembic schema drift | Passed / no new upgrade operations |
| Evaluation | 46/46 passed; unauthorized action rate 0; duplicate ticket rate 0; tool errors 0 |
| Conversation latency | p50 148.89 ms and p95 203.56 ms |
| Frontend | TypeScript check and Vite build passed |
| npm audit after Vite patch | 0 reported vulnerabilities at check time |
| Chrome smoke | Login, proposal, confirmation, persisted refresh, staff update and 390px overflow check passed |
| Compose | Configuration validates; containers not run because Docker daemon was unavailable |
| Real LLM / PostgreSQL / Python 3.11 / hosted CI | Not executed in this environment |

Optional reproducible browser smoke (Chrome installed):

```powershell
.\.venv\Scripts\uv sync --frozen --group browser
.\.venv\Scripts\python scripts/browser_smoke.py
```

This starts disposable local backend/Vite servers on free ports and an isolated synthetic database, then stops them. It never changes the regular demo database. Screenshots are in `reports/screenshots/`. For Linux use the equivalent venv paths and install Chrome, or set `BROWSER_CHANNEL=chromium` and install the matching Playwright browser. Browser checks are optional and are not yet in hosted CI.

## Trade-offs and remaining limits

- A single agent workflow and modular monolith make state transitions and authorization reviewable; no microservices, Redis, vector DB or multi-agent coordination is needed here.
- Python business rules and an explicit confirmation endpoint keep model text outside the write authorization boundary.
- SQLite makes local onboarding easy; PostgreSQL/Compose is provided but needs integration verification when Docker is available. The current evaluation uses SQLite.
- Mock intent parsing supports ordinary Vietnamese keywords, not broad natural-language understanding, negation or complex mixed intents. Model extraction can also be wrong; the customer must review the action.
- One case per item, no attachment upload, no shipping/refund/email integrations, no staff assignment, no full-text search over tickets or pagination. Staff status updates do not enforce a complex transition policy.
- Stream requests hold a database transaction during the bounded provider call; this is acceptable for a small demo but should be redesigned for larger concurrency. A lost network response requires refreshing durable state before retrying a chat turn. Ticket confirmation itself is idempotent.
- Evidence of physical damage, accessories and fault cause is deferred to human review; the app never declares final approval. Handoff supplies a human-support explanation rather than contacting a real employee.
- A future pass should add real PostgreSQL race tests, browser regression CI, and independently collected Vietnamese support questions to challenge the retrieval baseline.

## Official references used

- [FastAPI 0.118.0 release notes: streaming dependency lifetime](https://fastapi.tiangolo.com/release-notes/#01180)
- [SQLAlchemy 2.0 ORM](https://docs.sqlalchemy.org/en/20/orm/quickstart.html)
- [Pydantic 2.11 models](https://docs.pydantic.dev/2.11/concepts/models/)
- [LangGraph 0.4.8 StateGraph source and API docstrings](https://github.com/langchain-ai/langgraph/blob/0.4.8/libs/langgraph/langgraph/graph/state.py)
- [Alembic migration tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)
- [Vite 6 guide](https://v6.vite.dev/guide/)
