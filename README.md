# Claude-AI-Developer-Training

Code and materials for the Claude AI Developer training, using the Anthropic Python SDK. Day 1 covers first API requests, system prompts, model parameters, structured output, error handling and cost tracking.

## Layout

| Path | Contents |
|------|----------|
| `Claude AI Certified Developer Course Curriculum.pdf` | Full course curriculum |
| `Day 1/` | Day 1 materials |
| `Day 1/Claude AI Developer Training - Day 1.pptx` | Day 1 slides |
| `Day 1/Day 1.txt` | Day 1 notes |
| `Day 1/code/demos/` | Live demonstrations (`d1_conversation.py` to `d9_controls.py`) |
| `Day 1/code/labs/` | Solutions for Labs 1-4 (`my_lab1.py` is a personal attempt at Lab 1) |
| `Day 1/code/challenges/` | Assessment challenges, starters and solutions |
| `Day 1/code/tools/mock_api.py` | Free local server for practising error handling |
| `Day 1/code/data/` | Sample files used by the demos (text, PDF, Word) |
| `Day 1/code/common.py`, `Day 1/code/pricing.py` | Shared helpers |
| `Day 2/` | Reserved for Day 2 (empty for now) |

## Setup (Windows PowerShell)

From the `Day 1/code/` folder:

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env      # then add your own ANTHROPIC_API_KEY
    python 00_check_setup.py

Run any script from `Day 1/code/`, for example `python demos/d8_first_request.py`.

## Notes

- `.env` holds your API key and is git-ignored. Never commit it, and never paste a key into notes or scripts: GitHub push protection will reject the push.
- `ANTHROPIC_API_KEY` is sent in the `x-api-key` header (see `demos/d6_raw_http.py`). The `Authorization: Bearer` header is only for OAuth tokens and returns 401 for an API key.
- Tested with anthropic 2.20.0 against local mock servers, not the live API. Run every script once with a real key before class.

See [Day 1/code/README.md](<Day 1/code/README.md>) for more detail.
