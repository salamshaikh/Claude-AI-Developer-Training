"""Demo 5.4 - Responses with and without supporting context (+ history management).

Run:  python -m demos.lesson5.d10_context_vs_none

Part A: the same question with no context, then with the relevant KB records.
Part B: the API is stateless; your app keeps the history and must trim it.
"""
import json

from common.claude import ask, banner, create_message, text_of
from common.config import DATA_DIR

QUESTION = "What is our hotel limit for a trip to Manchester, and who owns that policy?"
kb = json.load(open(f"{DATA_DIR}/company_kb.json", encoding="utf-8"))
expenses = [p for p in kb["policies"] if p["id"] == "POL-001"]

banner("PART A1 - no context")
print(ask(QUESTION))

banner("PART A2 - with retrieved context")
print(ask(f"""<context>
{json.dumps(expenses, indent=2)}
</context>
<question>{QUESTION}</question>
Answer only from the context. Quote the policy ID."""))

banner("PART B - managing conversation history")
MAX_TURNS = 4  # keep the last 4 messages (2 exchanges); tune by tokens in production
history: list[dict] = []
system = "You are a concise assistant. Answer in one sentence."
for user_text in ["My name is Priya and I work in the Northern hub.",
                  "Which hub do I work in?",
                  "Give me one tip for shift planning.",
                  "What is my name?"]:
    history.append({"role": "user", "content": user_text})
    window = history[-MAX_TURNS:]
    if window[0]["role"] != "user":   # the first message sent must be a user turn
        window = window[1:]
    r = create_message(system=system, messages=window, max_tokens=200)
    reply = text_of(r)
    history.append({"role": "assistant", "content": reply})
    print(f"user: {user_text}\nclaude: {reply}\n  (sent {len(window)} messages, {r.usage.input_tokens} input tokens)")
print("\nNotice: the last answer may no longer know the name. That is the cost of trimming;\n"
      "a production app would keep a running summary or store key facts separately.")
