"""Demo 40 - A basic AI assistant built the enterprise way: a SERVICE class, not a script.

The same AssistantService is reused by the FastAPI chatbot (Lab 3) and the Knowledge
Assistant web app. Separation of concerns:
  UI (CLI here, HTML later) -> AssistantService (history, rules, errors) -> Claude API

Run:  python -m demos.lesson8.d40_assistant_service          (interactive: /reset, /history, /quit)
      python -m demos.lesson8.d40_assistant_service --demo
"""
from __future__ import annotations

import logging
import sys

import anthropic

from common import config
from common.claude import create_message, text_of

log = logging.getLogger("assistant")


class AssistantError(RuntimeError):
    """Safe-to-show message + whether the user can simply try again."""

    def __init__(self, message: str, retryable: bool):
        super().__init__(message)
        self.retryable = retryable


class AssistantService:
    def __init__(self, system: str, max_turns: int = config.MAX_HISTORY_TURNS):
        self.system = system
        self.max_turns = max_turns
        self.history: list[dict] = []

    def reply(self, user_text: str) -> str:
        user_text = (user_text or "").strip()
        if not user_text:
            raise AssistantError("Please type a message.", retryable=False)
        if len(user_text) > 4000:
            raise AssistantError("Messages are limited to 4,000 characters.", retryable=False)
        messages = self.history + [{"role": "user", "content": user_text}]
        try:
            response = create_message(system=self.system, messages=messages, max_tokens=1500)
        except anthropic.RateLimitError:
            raise AssistantError("The assistant is busy. Please try again in a minute.", True) from None
        except anthropic.APIConnectionError:
            raise AssistantError("Cannot reach the AI service. Check the network.", True) from None
        except anthropic.APIStatusError as e:
            log.error("Claude API error %s request_id=%s", e.status_code, getattr(e, "request_id", None))
            raise AssistantError("The AI service returned an error. Please try again.", e.status_code >= 500) from None
        answer = text_of(response) or "(no text returned)"
        if response.stop_reason == "refusal":
            answer = "I can't help with that request."
        # Commit to history only AFTER success, so a failed call never leaves a dangling user turn.
        self.history = messages + [{"role": "assistant", "content": answer}]
        self._trim()
        log.info("turn ok in=%s out=%s", response.usage.input_tokens, response.usage.output_tokens)
        return answer

    def _trim(self) -> None:
        """Keep the last N exchanges. Always cut at a user message so roles still alternate."""
        max_msgs = self.max_turns * 2
        if len(self.history) > max_msgs:
            self.history = self.history[-max_msgs:]

    def reset(self) -> None:
        self.history = []


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    bot = AssistantService("You are a concise assistant for Aster Freight employees. British English.")
    script = iter(["Hi, I'm Amira from Operations Analytics.", "What's my name and team?", "/history",
                   "/reset", "What's my name?", ""]) if "--demo" in sys.argv else None
    while True:
        line = next(script, "/quit") if script else input("\nYou: ")
        if script:
            print(f"\nYou: {line}")
        if line.strip() == "/quit":
            break
        if line.strip() == "/reset":
            bot.reset(); print("(conversation cleared)"); continue
        if line.strip() == "/history":
            print(*[f"{m['role']}: {m['content'][:80]}" for m in bot.history], sep="\n"); continue
        try:
            print("Assistant:", bot.reply(line))
        except AssistantError as err:
            print(f"Assistant: [{'try again' if err.retryable else 'fix input'}] {err}")
