# Claude-AI-Developer-Training

Code for Day 1 of the Claude AI Developer training: first API requests, system prompts, model parameters, structured output, error handling and cost tracking, using the Anthropic Python SDK.

## Layout

| Path | Contents |
|------|----------|
| `code/demos/` | Live demonstrations (`d1_conversation.py` to `d9_controls.py`) |
| `code/labs/` | Solutions for Labs 1-4 |
| `code/challenges/` | Assessment challenges, starters and solutions |
| `code/tools/mock_api.py` | Free local server for practising error handling |
| `code/data/` | Sample text used by the demos |
| `code/common.py`, `code/pricing.py` | Shared helpers |

## Setup (Windows PowerShell)

From the `code/` folder:

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env      # then add your own ANTHROPIC_API_KEY
    python 00_check_setup.py

Run any script from `code/`, for example `python demos/d8_first_request.py`.

## Notes

- `.env` holds your API key and is git-ignored. Never commit it.
- Tested with anthropic 2.20.0 against local mock servers, not the live API. Run every script once with a real key before class.

See [code/README.md](code/README.md) for more detail.
