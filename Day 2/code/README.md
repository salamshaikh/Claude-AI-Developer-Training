# Claude AI Certified Developer - Day 2 code

Prompt engineering, advanced prompting, structured outputs and tool use, in Python with the
official Anthropic SDK. Everything runs from this `code/` folder.

> **Status (16 Dec 2026):** every script below runs end to end against a local mock of the
> API (`python -m tests.run_all_with_mock`, 25/25 pass) and the offline unit tests pass
> (`python -m pytest -q`, 23 tests). **None of it has been run against the live Claude API yet.**
> Sample outputs in the slides and guides are illustrative. Run each script once with a real key
> before class and save the real output as your fallback.

## 1. Setup (10 minutes)

```bash
python --version                 # 3.10 or later
python -m venv .venv
.venv\Scripts\activate           # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

Credentials (never hardcode them, never commit them):

```powershell
# Windows PowerShell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
```
```bash
# macOS / Linux
export ANTHROPIC_API_KEY="sk-ant-..."
```

Optional settings (see `.env.example`): `CLAUDE_MODEL` (default `claude-opus-5-5`),
`CLAUDE_EFFORT` (default `low` for class speed), `CLAUDE_MAX_TOKENS`, `CLAUDE_USE_FALLBACKS`,
`OFFLINE_MODE`. To cut classroom cost, a trainer may set `CLAUDE_MODEL=claude-haiku-5-5`;
that is a cost/quality choice for you to make, and results will differ from the slides.

## 2. Project structure

```
code/
├── common/                  shared by everything
│   ├── config.py            settings from environment variables
│   ├── claude.py            create_message(), text_of(), safe_call() error chain
│   ├── prompts.py           reusable system prompts + versioned PromptTemplate
│   └── tool_loop.py         the tool-use loop (stop_reason control flow)
├── tools/                   code YOUR app runs when Claude asks
│   ├── safe_calculator.py   AST-based calculator (never eval)
│   ├── info_lookup.py       lookup over data/company_kb.json
│   ├── weather_api.py       external REST API (Open-Meteo) with allow-list + offline fallback
│   └── registry.py          tool definitions (JSON Schema) + dispatcher + permissions
├── demos/lesson4/           d01-d06 prompt engineering demos
├── demos/lesson5/           d07-d12 advanced prompting demos
├── demos/lesson6/           d13-d18 structured output and tool-use demos
├── solutions/               reference solutions for the coding and tool-use challenges (trainer only)
├── labs/                    lab1 playground, lab2 multi-stage workflow, lab3 tool assistant
├── knowledge_assistant/     continuous project, v2.0 (Day 2 enhancements)
├── data/                    FICTIONAL sample data (Aster Freight Ltd)
└── tests/                   unit tests, mock API server, run-everything smoke test
```

## 3. Run

| What | Command |
|---|---|
| Lesson 4 demos | `python -m demos.lesson4.d01_basic_vs_structured` ... `d06_iteration_compare` |
| Lesson 5 demos | `python -m demos.lesson5.d07_decomposition` ... `d12_eval_framework` |
| Lesson 6 demos | `python -m demos.lesson6.d13_json_output` ... `d18_rest_api_tool` |
| Lab 1 | `python -m labs.lab1_prompt_playground` (or `--demo`) |
| Lab 2 | `python -m labs.lab2_multistage_workflow [file.txt]` |
| Lab 3 | `python -m labs.lab3_tool_assistant` (`--demo`, `--weather`) |
| Knowledge Assistant | `python -m knowledge_assistant.app` (or `--demo`) |
| Unit tests (offline) | `python -m pytest -q` |
| Everything vs mock (offline) | `python -m tests.run_all_with_mock` |

Use `python -m package.module` from the `code/` folder, not `python demos/lesson4/d01...py`,
so the `common` and `tools` imports resolve.

## 4. API conventions used (checked 16 Dec 2026 against platform.claude.com docs and SDK 2.21.0)

* `client.messages.create(model=..., max_tokens=..., system=..., messages=[...])`.
* `temperature`, `top_p`, `top_k` are **not** sent: API version 2026-10-21 rejects them (Day 1).
* Depth is controlled with `output_config={"effort": "low"|"medium"|"high"|...}`.
* JSON output: `output_config={"format": {"type": "json_schema", "schema": {...}}}`; SDK helper
  `client.messages.parse(..., output_format=PydanticModel)` -> `response.parsed_output`.
* Tools: `{"name", "description", "input_schema", "strict": True}`; loop on
  `stop_reason == "tool_use"`; return `tool_result` blocks with the matching `tool_use_id`,
  all in ONE user message; failures use `"is_error": True`.
* Claude Opus 5.5 rejects forced `tool_choice` (`any` / `tool`) with a 400. Use `auto`
  (the default) and steer with the tool description and system prompt.
* No assistant prefill on current models (400). Use structured outputs instead.
* `common/claude.py` sends the beta server-side refusal fallback
  (`betas=["server-side-fallback-2026-07-01"], fallbacks="default"`) through
  `client.beta.messages.create`. Set `CLAUDE_USE_FALLBACKS=0` to use plain `client.messages.create`.

These change; re-check the docs the week you teach.
