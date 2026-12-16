"""Run this first. It checks Python, the SDK and your key without spending tokens."""
import sys
import os
from dotenv import load_dotenv
import anthropic

from common import MODEL, FAST_MODEL, get_client

load_dotenv()

print("Key found:", bool(os.getenv("ANTHROPIC_API_KEY")))

print("Python :", sys.version.split()[0], "(3.10 or later is required)")
print("SDK    :", anthropic.__version__)

client = get_client()
try:
    available = [m.id for m in client.models.list(limit=100)]  # free call
except anthropic.AuthenticationError:
    sys.exit("The key was rejected (401). Check .env for typos, spaces or a revoked key.")
except anthropic.APIConnectionError as exc:
    sys.exit(f"Cannot reach the API. Check internet, proxy or firewall. ({exc.__cause__})")
except anthropic.APIStatusError as exc:
    sys.exit(f"API returned {exc.status_code}: {exc.message}")

for name in (MODEL, FAST_MODEL):
    print(f"{name:25}", "available" if name in available else "NOT in your model list")
print("Setup looks good.")
