# Claude AI Certified Developer - Day 3 code (includes Days 1-2)

Documents, PDFs, images, information extraction, document Q&A, and Claude-powered web
applications with FastAPI, in Python with the official Anthropic SDK. Everything runs from this
`code/` folder. The Day 2 code is included unchanged (one exception, see "What changed" below),
because the Day 3 capstone builds on it.

> **Status (17 Dec 2026):** every Day 2 and Day 3 script runs end to end against a local mock of
> the API (`python -m tests.run_all_with_mock`, 58/58 pass), the offline tests pass
> (`python -m pytest -q`, 53 tests), and both web apps were driven in a headless browser against
> the mock (screenshots in `docs/screenshots/`). **None of it has been run against the live Claude
> API yet.** The mock returns canned `[MOCK]` text and fake token counts, so it proves control flow
> only. Sample outputs in the slides and guides are illustrative. Run each demo once with a real key
> before class and save the real output as your fallback.

## 1. Setup (10 minutes)

```bash
python --version                 # 3.10 or later
python -m venv .venv
.venv\Scripts\activate           # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest -q              # offline, no key needed: should say 53 passed
```

Credentials (never hardcode them, never commit them, never put them in frontend code):

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."        # Windows PowerShell
```
```bash
export ANTHROPIC_API_KEY="sk-ant-..."        # macOS / Linux
```

Optional settings are listed in `.env.example` (model, effort, upload limits, CORS origins, session
lifetime). The code reads environment variables; it does not load `.env` files by itself.

## 2. Project structure

```
code/
├── common/
│   ├── config.py          settings from environment variables (+ Day 3 upload/web limits)
│   ├── claude.py          create_message, safe_call (now RAISES ClaudeServiceError), count_tokens,
│   │                      text_with_citations
│   ├── documents.py       DAY 3: validate PDFs/images, build document/image blocks, extract/split PDFs
│   ├── extraction.py      DAY 3: extract() = schema + Claude + Pydantic; Invoice, Contract, ... models;
│   │                      check_invoice business rules
│   ├── sessions.py        DAY 3: server-side chat sessions for web apps
│   ├── prompts.py         reusable system prompts + PromptTemplate (Day 2)
│   └── tool_loop.py       the tool-use loop (Day 2)
├── tools/                 Day 2 tools (calculator, lookup, weather)
├── demos/lesson4-6/       Day 2 demos d01-d18
├── demos/lesson7/         DAY 3 d19-d39 documents, PDFs, images, extraction, document Q&A
├── demos/lesson8/         DAY 3 d40-d46 assistant service, content, summaries, classification, FastAPI
├── labs/                  Day 2 labs 1-3, plus:
│   ├── d3_lab1_pdf_analyzer/    DAY 3 Lab 1: analyzer.py, schemas.py, cli.py, api.py
│   ├── d3_lab2_image_analyzer/  DAY 3 Lab 2: analyzer.py, schemas.py, cli.py, api.py
│   └── d3_lab3_chatbot/         DAY 3 Lab 3: app.py, service.py, models.py, static/ (HTML/CSS/JS)
├── knowledge_assistant/   capstone, now v3.0
│   ├── documents.py       DAY 3: DocumentLibrary (upload, summarise, extract, image, doc Q&A)
│   ├── web/server.py      DAY 3: FastAPI backend (policies / documents / tools modes)
│   ├── web/static/        DAY 3: web chatbot interface
│   └── app.py             CLI (Day 2) + /upload, /docs, /extract, /mode docs
├── data/samples/          DAY 3 FICTIONAL PDFs, images, email, transcript, enquiries
├── scripts/make_samples.py  regenerates data/samples
├── docs/screenshots/      the two web UIs running against the mock
└── tests/                 unit tests, web tests, mock API server, run-everything smoke test
```

## 3. Run

| What | Command |
|---|---|
| Lesson 7 demos | `python -m demos.lesson7.d19_documents_as_text` ... `d39_doc_conversation` |
| Lesson 8 demos | `python -m demos.lesson8.d40_assistant_service --demo` ... `d46_integrate_existing_app` |
| FastAPI minimal | `uvicorn demos.lesson8.d45_fastapi_minimal:app --reload` then `/docs` |
| Lab 1 (CLI) | `python -m labs.d3_lab1_pdf_analyzer.cli data/samples/contract_msa_brightwave.pdf --ask "When does it start?"` |
| Lab 1 (API) | `uvicorn labs.d3_lab1_pdf_analyzer.api:app --reload --port 8001` then `/docs` |
| Lab 2 (CLI) | `python -m labs.d3_lab2_image_analyzer.cli data/samples/receipt_hotel.png --profile receipt` |
| Lab 2 (API) | `uvicorn labs.d3_lab2_image_analyzer.api:app --reload --port 8002` |
| Lab 3 chatbot | `uvicorn labs.d3_lab3_chatbot.app:app --reload` then http://127.0.0.1:8000 |
| Knowledge Assistant web | `uvicorn knowledge_assistant.web.server:app --reload` then http://127.0.0.1:8000 |
| Knowledge Assistant CLI | `python -m knowledge_assistant.app --demo` |
| Regenerate samples | `python -m scripts.make_samples` |
| Offline tests | `python -m pytest -q` |
| Everything vs mock | `python -m tests.run_all_with_mock` |
| A web app vs mock | terminal 1: `python tests/mock_claude_server.py`; terminal 2: set `ANTHROPIC_BASE_URL=http://127.0.0.1:8765` and `ANTHROPIC_API_KEY=mock`, then the uvicorn command |

Always use `python -m package.module` from the `code/` folder so the `common` imports resolve.
Only one app can use port 8000 at a time: add `--port 8001` etc. to run two.

## 4. What changed from Day 2

* `common.claude.safe_call()` now **raises** `ClaudeServiceError` instead of calling `sys.exit()`.
  A web server must never exit on one bad request. Command-line scripts still print one clear line
  and exit, through a `sys.excepthook` in `common/claude.py`, so Day 2 demos behave the same.
* `knowledge_assistant` is v3.0. The Day 2 CLI still works; the web app is new.
* The mock server understands document and image blocks, citations, the Files API, and rejects
  empty text blocks and citations combined with structured outputs, like the real API.

## 5. API facts used (checked 17 Dec 2026 against platform.claude.com docs and SDK 2.22.0)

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

## 6. Licences and data

* PyMuPDF is AGPL-3.0 (or commercial). Fine for training; check before shipping it in a closed product.
  Alternatives: `pypdf` (BSD) for text extraction.
* Every person, company, address, invoice and number in `data/samples` is fictional.
* Do not upload real customer or employee documents in class.
