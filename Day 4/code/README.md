# Claude AI Certified Developer - Day 4 code (includes Days 1-3)

RAG with Voyage AI embeddings and Chroma, Claude agents with a bounded tool-use loop, and the
security controls that make both safe to deploy. Python, official Anthropic SDK, FastAPI.
Everything runs from this `code/` folder. Day 2 and Day 3 code is included and still works.

> **Status (18 Dec 2026):** every Day 2, 3 and 4 script runs end to end against a local mock of the
> Claude API (`python -m tests.run_all_with_mock`, 88/88), the offline tests pass
> (`python -m pytest -q`, 100 tests), and the Lab 3 security suite passes 25/25 against the mock.
> **None of the Day 4 code has been run against the live Claude API or the live Voyage AI API yet.**
> The mock returns canned `[MOCK]` text, so it proves control flow, validation and security controls,
> not answer quality. Run each demo once with real keys before class and keep the real output as
> your fallback.

## 1. Setup (10 minutes)

```bash
python --version                 # 3.10 or later
python -m venv .venv
.venv\Scripts\activate           # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest -q              # offline, no keys needed: should say 100 passed
```

Credentials (never hardcode them, never commit them, never put them in frontend code):

| Variable | Needed for | Where it comes from |
|---|---|---|
| `ANTHROPIC_API_KEY` | every Claude call | Claude Console (or `ant auth login`) |
| `VOYAGE_API_KEY` | real semantic embeddings, reranking | MongoDB Atlas > AI Model APIs > Create model API key |
| `APP_API_KEYS` | the secure v4 API (Lab 3) | you generate them: `python -c "import secrets; print(secrets.token_urlsafe(32))"` |

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."     # PowerShell
$env:VOYAGE_API_KEY = "..."
```
```bash
export ANTHROPIC_API_KEY="sk-ant-..."     # macOS / Linux
export VOYAGE_API_KEY="..."
```

**No Voyage key?** Everything still runs: `EMBEDDING_PROVIDER=auto` (the default) falls back to an
offline hashing embedder that matches shared words, not meaning. Demo 48 shows the difference.
Optional settings are in `.env.example`. The code reads environment variables; it does not load
`.env` files by itself.

## 2. What needs external services

| Component | External service | Without it |
|---|---|---|
| Claude answers, agent decisions | Anthropic Messages API (internet, `ANTHROPIC_API_KEY`, billed) | use the mock (section 4) |
| Embeddings `VoyageEmbedder`, `rerank` | Voyage AI / MongoDB Atlas (internet, `VOYAGE_API_KEY`, billed separately) | offline `HashingEmbedder` |
| Vector store | none: Chroma runs in-process and writes to `data/chroma/` | - |
| FAISS demo | none: in-process library | - |
| `get_weather` tool | Open-Meteo public API | `OFFLINE_MODE=1` sample data |

## 3. Project structure (Day 4 additions marked [Day 4])

```
code/
├── common/                Days 1-3: config (+ Day 4 settings), claude.py, documents, extraction, sessions
├── rag/                   [Day 4] Lesson 9
│   ├── embeddings.py      VoyageEmbedder (voyage-4) + offline HashingEmbedder + cosine()
│   ├── ingest.py          load PDF/txt/md, clean text, remove headers/footers, metadata sidecar
│   ├── chunking.py        fixed-size, recursive, semantic chunking; per-page chunks with metadata
│   ├── store.py           Chroma VectorStore: upsert, search, filters, delete, list
│   ├── faiss_store.py     the same on FAISS, for comparison
│   ├── generate.py        grounded answers: search_result blocks + citations, or XML + JSON
│   ├── pipeline.py        RAGPipeline: ingest/update/delete, retrieve (threshold, access filter,
│   │                      hybrid BM25+vector, rerank, injection quarantine), ask
│   └── evaluate.py        hit@k, MRR, no-answer accuracy
├── agent/                 [Day 4] Lesson 10
│   ├── registry.py        ToolSpec, ToolRegistry (validate, authorise, limit, approve, timeout,
│   │                      retry, audit), ApprovalQueue with separation of duties
│   ├── tools.py           knowledge_search, calculator, course_search, get_weather, customer_lookup,
│   │                      draft_email, send_email (approval), apply_account_credit (approval)
│   ├── loop.py            bounded Agent loop: iterations, tool calls, tokens, cost, time, duplicates
│   └── prompts.py         agent system prompt (+ canary)
├── security/              [Day 4] Lesson 11
│   ├── injection.py       prompt-injection signals, escaping
│   ├── redaction.py       PII / secret detection and masking
│   ├── guardrails.py      input and output guardrails, canary, safe fallback
│   ├── uploads.py         size, extension, magic bytes, encrypted PDFs, safe names
│   ├── auth.py            API-key authentication, RBAC roles, rate limiter
│   └── audit.py           redacted JSON-lines audit log
├── demos/lesson9/         [Day 4] d47-d57  RAG
├── demos/lesson10/        [Day 4] d58-d64  agents
├── demos/lesson11/        [Day 4] d65-d68  safety and security
├── labs/d4_lab1_rag_kb/   [Day 4] Lab 1: cli.py, api.py
├── labs/d4_lab2_agent/    [Day 4] Lab 2: cli.py
├── labs/d4_lab3_secure_app/  [Day 4] Lab 3: unsafe_app.py (find the flaws), run_security_suite.py (25 cases)
├── knowledge_assistant/   capstone, now v4.0: [Day 4] api_v4.py = secure API (RAG + agent + approvals)
├── data/kb_docs/          [Day 4] 7 fictional PDFs + metadata.json (department, access level)
├── data/security_samples/ [Day 4] poisoned PDF (hidden injection), executable disguised as PDF
├── data/customers.json, courses.json, rag_eval.json   [Day 4]
├── scripts/make_day4_samples.py   regenerates the Day 4 data
└── tests/                 + test_day4_rag/agent/security/capstone.py; mock server knows Day 4
```

## 4. Run

| What | Command |
|---|---|
| Lesson 9 demos | `python -m demos.lesson9.d47_why_rag` ... `d57_update_delete` |
| Lesson 10 demos | `python -m demos.lesson10.d58_agent_loop_by_hand` ... `d64_conversation_state` |
| Lesson 11 demos | `python -m demos.lesson11.d65_prompt_injection` ... `d68_guardrails` |
| Lab 1 CLI | `python -m labs.d4_lab1_rag_kb.cli ingest data/kb_docs` then `... ask "How many days of leave do I get?" --show-chunks` |
| Lab 1 API | `uvicorn labs.d4_lab1_rag_kb.api:app --port 8041` then http://127.0.0.1:8041/docs |
| Lab 2 agent | `python -m labs.d4_lab2_agent.cli` (`--demo`, `--all-tools`, `--role employee`) |
| Lab 3 suite | `python -m labs.d4_lab3_secure_app.run_security_suite` (`--live` for the real API) |
| Capstone v4 API | set `APP_API_KEYS`, then `uvicorn knowledge_assistant.api_v4:app --port 8004`, open `/docs` |
| Day 3 web UI | `uvicorn knowledge_assistant.web.server:app --reload` (unchanged) |
| Regenerate Day 4 data | `python -m scripts.make_day4_samples` |
| Offline tests | `python -m pytest -q` |
| Everything vs mock | `python -m tests.run_all_with_mock` |
| One script vs mock | terminal 1: `python tests/mock_claude_server.py`; terminal 2: `ANTHROPIC_BASE_URL=http://127.0.0.1:8765`, `ANTHROPIC_API_KEY=mock`, then the command |

Always use `python -m package.module` from the `code/` folder. Delete `data/chroma/` to rebuild the
index from scratch (for example after switching embedding provider; each embedder also gets its own
collection, so mixing never happens silently).

## 5. Day 4 API and provider facts used (checked 18 Dec 2026)

* **Embeddings:** Anthropic does not offer an embedding model; its docs describe Voyage AI (by MongoDB).
  `voyageai.Client().embed(texts, model="voyage-4", input_type="document"|"query", output_dimension=1024)`.
  voyage-4: 32,000-token context, 1024 default dimensions (256/512/2048 available), vectors normalised
  to length 1. Rerankers: `rerank-3`, `rerank-3-lite`. Keys are MongoDB Atlas model API keys
  (`voyageai` >= 0.3.7). Source: platform.claude.com/docs/en/build-with-claude/embeddings.
* **search_result blocks:** `{"type": "search_result", "source", "title", "content": [text blocks],
  "citations": {"enabled": true}}` in a user message or a tool_result. Stable, no beta header, supported
  on claude-opus-5-5. Citations come back as `search_result_location` with `search_result_index`,
  `start_block_index`, `end_block_index`, `cited_text`. All search results in a request: citations all
  on or all off. In a tool_result, if one block is a search_result, all must be.
* **Tool use on claude-opus-5-5:** forced `tool_choice` (`any` / `tool`) returns 400; `auto` and `none`
  work (`none` is used for the limit wrap-up). Thinking cannot be disabled; effort defaults to `medium`
  (the course sets `low` in `CLAUDE_EFFORT`). No assistant prefill. Append the full `response.content`
  to history. Return every tool_result for one turn in one user message; failed tools use `is_error: true`.
* **Chroma 1.5:** `get_or_create_collection(name, embedding_function=None, configuration={"hnsw": {"space": "cosine"}})`;
  names are 3-512 chars of `[a-zA-Z0-9._-]`; metadata values must be str/int/float/bool; `where` supports
  `$in`, `$and`; query returns distances (cosine distance = 1 - similarity).
* **Pricing** in `common/config.py` (used only for budget estimates) was copied from Anthropic's table cached
  3 Nov 2026: Opus 5.5 USD 4 / 20 per million input/output tokens. Verify before quoting it.

These change. Re-check the embeddings, search results, tool use and pricing pages the week you teach.

## 6. Day 3 API facts (unchanged) (checked 17 Dec 2026 against platform.claude.com docs and SDK 2.22.0)

* PDFs: `{"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": ...}}`,
  or `"source": {"type": "url", ...}` or `{"type": "file", "file_id": ...}`. Max request 128 MB
  (first-party API), max 600 pages per request (100 for models with under 1M context). No encrypted or
  password-protected PDFs. Each page is sent as extracted text **and** an image: roughly 1,500-3,000
  text tokens per page plus up to 1,568 image tokens per page.
* Plain text can also be a `document` block (`"source": {"type": "text", ...}`). `.docx` and `.xlsx`
  are not supported in document blocks: convert to PDF or text first.
* Images: JPEG, PNG, GIF (first frame), WebP. Max 10 MB per image on the Claude API (5 MB on
  Amazon Bedrock), max 8000x8000 px (3000 px when a request has more than 20 images), up to 600 images
  per request (100 on 200k-context models). Claude 4.7+ models use images up to a 2,576 px long edge;
  larger ones are downscaled. Token estimate: ceil(width/28) x ceil(height/28).
* Put documents and images **before** the question text.
* Citations: `"citations": {"enabled": true}` on every document block (all or none). PDFs return
  `page_location` (1-indexed, end exclusive), text returns `char_location`. Citations **cannot** be
  combined with `output_config.format` (400). Scanned PDFs with no text layer cannot be cited.
* Files API: `client.files.upload(file=Path(...))` -> `file_id`; no beta header with current SDKs.
  Not available on Amazon Bedrock or Google Vertex AI.
* Structured outputs and tools: as Day 2 (`output_config.format`, `strict: True`, no forced
  `tool_choice` on Claude Opus 5.5, no assistant prefill, no `temperature`).

These change. Re-check the PDF support, vision, citations and Files API pages the week you teach.

## 7. Licences and data

* PyMuPDF is AGPL-3.0 (or commercial). Fine for training; check before shipping it in a closed product.
  Alternatives: `pypdf` (BSD) for text extraction.
* Every person, company, address, invoice and number in `data/samples` is fictional.
* Do not upload real customer or employee documents in class.
* Day 4 data (`data/kb_docs`, `customers.json`) is fictional; phone numbers use Ofcom's drama range.
* Chroma is Apache-2.0; FAISS is MIT; `voyageai` is MIT. Voyage AI usage is billed by MongoDB.
