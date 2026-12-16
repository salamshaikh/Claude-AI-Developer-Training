"""Enterprise AI Knowledge Assistant - Day 2 (v2.0).

Run from the code/ folder:   python -m knowledge_assistant.app
Scripted check:              python -m knowledge_assistant.app --demo

Modes
  ask    (default) grounded answers from the knowledge base, returned as validated JSON
  tools  Claude decides when to call tools (company_lookup, calculator, get_weather)

Commands: /mode ask|tools  /summarise <file.txt>  /json on|off  /history  /reset  /help  /quit
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from common.tool_loop import run_tool_loop
from knowledge_assistant import VERSION, chains, prompts
from knowledge_assistant.validation import InputRejected, validate_path, validate_question
from tools.registry import CALCULATOR_TOOL, LOOKUP_TOOL, WEATHER_TOOL, run_tool

TOOLS = [LOOKUP_TOOL, CALCULATOR_TOOL, WEATHER_TOOL]
ALLOWED = {t["name"] for t in TOOLS}


class Assistant:
    def __init__(self):
        self.mode = "ask"
        self.show_json = False
        self.history: list[dict] = []        # tool-mode message history
        self.transcript: list[str] = []      # short text history for query rewriting

    def handle(self, line: str) -> str:
        if line.startswith("/"):
            return self.command(line)
        question = validate_question(line)
        if self.mode == "tools":
            self.history.append({"role": "user", "content": question})
            answer, self.history = run_tool_loop(
                self.history, TOOLS, lambda n, i: run_tool(n, i, ALLOWED),
                system=prompts.TOOL_SYSTEM, verbose=False)
            self.transcript.append(f"Q: {question}\nA: {answer}")
            return answer
        answer, trace = chains.ask_grounded(question, "\n".join(self.transcript[-4:]) or "(none)")
        self.transcript.append(f"Q: {question}\nA: {answer.answer}")
        out = answer.answer
        if answer.sources:
            out += f"\nSources: {', '.join(answer.sources)} | confidence: {answer.confidence}"
        if answer.missing_information:
            out += "\nMissing: " + "; ".join(answer.missing_information)
        if self.show_json:
            out += "\n" + json.dumps({"answer": answer.model_dump(), "trace": trace}, indent=2)
        return out

    def command(self, line: str) -> str:
        cmd, _, arg = line.partition(" ")
        if cmd == "/mode" and arg in ("ask", "tools"):
            self.mode = arg
            return f"Mode set to {arg}."
        if cmd == "/json":
            self.show_json = arg == "on"
            return f"JSON view {'on' if self.show_json else 'off'}."
        if cmd == "/summarise" and arg:
            path = validate_path(arg)
            return chains.summarise(Path(path).read_text(encoding="utf-8"))
        if cmd == "/history":
            return "\n\n".join(self.transcript) or "(empty)"
        if cmd == "/reset":
            self.history, self.transcript = [], []
            return "Conversation cleared."
        return __doc__


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    bot = Assistant()
    print(f"Enterprise AI Knowledge Assistant v{VERSION} (prompt {prompts.SYSTEM_PROMPT_VERSION}). /help for commands.")
    script = iter(["/json on", "What is the hotel limit in Manchester?", "/json off",
                   "Can I paste customer data into a public chatbot?",
                   "What's the parental leave policy?", "/mode tools",
                   "Look up the London hotel cap, then calculate 3 nights.",
                   "My key is sk-ant-abc123def456ghi789"]) if args.demo else None
    while True:
        try:
            line = next(script) if script else input("\nYou: ")
        except (StopIteration, EOFError, KeyboardInterrupt):
            break
        if script:
            print(f"\nYou: {line}")
        if line.strip() in ("/quit", "/exit"):
            break
        try:
            print("Assistant:", bot.handle(line.strip()))
        except InputRejected as err:
            print("Assistant: [input rejected]", err)
        except FileNotFoundError as err:
            print("Assistant: file not found:", err.filename)


if __name__ == "__main__":
    main()
