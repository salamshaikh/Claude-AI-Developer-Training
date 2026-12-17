"""Enterprise AI Knowledge Assistant - command-line version (v3.0).

Day 3 adds a WEB interface (uvicorn knowledge_assistant.web.server:app) and document features.
This CLI stays for quick testing and shares all the same modules.

Run from the code/ folder:   python -m knowledge_assistant.app
Scripted check:              python -m knowledge_assistant.app --demo

Modes
  ask    (default) grounded answers from the knowledge base, returned as validated JSON   (Day 2)
  tools  Claude decides when to call tools (company_lookup, calculator, get_weather)      (Day 2)
  docs   answers from documents you /upload, with citations                              (Day 3)

Commands: /mode ask|tools|docs  /upload <file.pdf|.png|.txt>  /docs  /extract <doc_id>
          /summarise <file.txt>  /json on|off  /history  /reset  /help  /quit
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from common.documents import DocumentError
from common.tool_loop import run_tool_loop
from knowledge_assistant import VERSION, chains, prompts
from knowledge_assistant.documents import DocumentLibrary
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
        self.library = DocumentLibrary()     # Day 3: uploaded documents and images

    def handle(self, line: str) -> str:
        if line.startswith("/"):
            return self.command(line)
        question = validate_question(line)
        if self.mode == "docs":
            result = self.library.ask(question, None, "\n".join(self.transcript[-4:]))
            self.transcript.append(f"Q: {question}\nA: {result['answer']}")
            return result["answer"] + ("\nSources:\n  " + "\n  ".join(result["sources"]) if result["sources"] else "")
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
        if cmd == "/upload" and arg:
            path = validate_path(arg, (".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".md"))
            rec = self.library.add(Path(path).read_bytes(), Path(path).name)
            return (f"Uploaded {rec.name} as {rec.id} ({rec.kind}"
                    + (f", {rec.pages} page(s){', scanned' if rec.scanned else ''}" if rec.pages else "")
                    + "). Use /mode docs to ask about it.")
        if cmd == "/docs":
            return "\n".join(f"{d.id}  {d.name}  ({d.kind})" for d in self.library.docs.values()) or "(no documents)"
        if cmd == "/extract" and arg:
            return json.dumps(self.library.extract(arg.strip()), indent=2)
        if cmd == "/mode" and arg in ("ask", "tools", "docs"):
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
            self.history, self.transcript, self.library = [], [], DocumentLibrary()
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
                   "My key is sk-ant-abc123def456ghi789",
                   "/upload data/samples/contract_msa_brightwave.pdf", "/upload data/samples/receipt_hotel.png",
                   "/docs", "/mode docs", "When must we give notice to stop the contract renewing?",
                   "/upload data/samples/not_there.pdf"]) if args.demo else None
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
        except DocumentError as err:
            print("Assistant: [document rejected]", err)
        except KeyError as err:
            print("Assistant: no document with id", err)


if __name__ == "__main__":
    main()
