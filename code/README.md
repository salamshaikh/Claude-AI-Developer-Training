# Claude Day 1 code

Windows PowerShell, from this folder:

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env      # then add your key
    python 00_check_setup.py

Run any script from this folder, for example `python demos/d8_first_request.py`.
`demos/` live demonstrations, `labs/` Lab 1-4 solutions, `challenges/` assessment,
`tools/mock_api.py` a free local server for practising errors.

Tested with anthropic 2.20.0 against local mock servers, not against the live API.
Before class, run every script once with a real key.
