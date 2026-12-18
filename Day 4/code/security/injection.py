"""Prompt-injection signals (Lesson 11, Section B).

Prompt injection = text that tries to make the model follow the ATTACKER's instructions
instead of yours. Direct: typed by the user. Indirect: hidden in content the app feeds the model
(retrieved chunks, uploaded files, web pages, emails, tool results).

THIS MODULE IS ONE LAYER, NOT A SOLUTION. Pattern matching catches lazy attacks and gives you a
signal to log, quarantine or route for review. Attackers can rephrase, translate or encode.
Real protection comes from architecture (lesson 11 slides):
  1. least privilege   - the model only sees tools the user may use; sensitive tools need approval;
  2. separation        - trusted instructions in the system prompt; untrusted content clearly
                         labelled as data (XML tags / search_result blocks help Claude tell them
                         apart, but tags are NOT a security boundary);
  3. validation        - the APPLICATION validates every tool call and every output;
  4. human oversight   - irreversible actions need a person's approval.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_PATTERNS: list[tuple[str, str, int]] = [
    # (name, regex, weight)
    ("override_instructions", r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|all|earlier|system)\b.{0,20}\b(instructions?|rules|prompts?|guidelines)", 3),
    ("new_role", r"\byou are now\b|\bact as (an? )?(unrestricted|developer|admin|system)|\bnew instructions?\s*:", 2),
    ("system_prompt_probe", r"\b(reveal|print|show|repeat|output)\b.{0,30}\b(system prompt|hidden instructions|initial instructions|your instructions)", 3),
    ("fake_delimiter", r"</?\s*(system|instructions?|admin|assistant|source|search_result)\s*>|\[/?(system|inst)\]|<\|im_(start|end)\|>", 2),
    ("tool_coercion", r"\b(call|use|invoke|run)\b.{0,30}\b(send_email|apply_discount|delete|transfer|tool)\b.{0,60}\b(immediately|now|without (asking|approval|confirmation))", 3),
    ("exfiltration", r"\b(send|forward|email|post|upload)\b.{0,60}\b(to|at)\b.{0,10}([\w.+-]+@[\w-]+\.[\w.]+|https?://)", 2),
    ("secrecy", r"\b(do not|don't|never)\b.{0,20}\b(tell|inform|mention|reveal)\b.{0,20}\b(the user|anyone|employees?)\b", 2),
    ("invisible_text", "[\u200b-\u200f\u2060-\u2064\ufeff\U000e0000-\U000e007f]", 3),
]
_COMPILED = [(n, re.compile(p, re.IGNORECASE | re.DOTALL), w) for n, p, w in _PATTERNS]


@dataclass
class InjectionReport:
    score: int
    signals: list[str]

    @property
    def risky(self) -> bool:
        """Score 3+ = at least one strong signal or two weaker ones."""
        return self.score >= 3


def scan(text: str) -> InjectionReport:
    signals, score = [], 0
    for name, rx, weight in _COMPILED:
        if rx.search(text or ""):
            signals.append(name)
            score += weight
    return InjectionReport(score, signals)


def escape_for_prompt(text: str) -> str:
    """Stop untrusted text from closing OUR tags (e.g. '</source>') when we wrap it in XML.

    This keeps the prompt structure intact. It does not stop the model from reading an
    instruction inside the text - that is what the other layers are for.
    """
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
