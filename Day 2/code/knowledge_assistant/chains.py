"""Day 2 enhancement 4: prompt chaining.

ask_grounded():  question -> [1 rewrite+classify, JSON] -> [2 retrieve, Python]
                 -> [3 grounded answer, JSON] -> validated Answer object
"""
from __future__ import annotations

from pydantic import ValidationError

from common.claude import safe_call, text_of
from knowledge_assistant import prompts, retrieval
from knowledge_assistant.schemas import Answer, QueryPlan, strict_schema


def _json(model_cls, system: str, prompt: str):
    r = safe_call(system=system, messages=[{"role": "user", "content": prompt}],
                  output_config={"format": {"type": "json_schema", "schema": strict_schema(model_cls)}})
    return model_cls.model_validate_json(text_of(r)), r.usage


def ask_grounded(question: str, history_text: str = "(none)") -> tuple[Answer, dict]:
    trace: dict = {}
    # Stage 1: rewrite the question into a search query (cheap, narrow task)
    plan, u1 = _json(QueryPlan, "You turn questions into search queries.",
                     prompts.REWRITE.render(history=history_text, question=question))
    trace["plan"] = plan.model_dump()
    # Stage 2: retrieval is plain Python; no model call needed
    docs = retrieval.search(plan.search_query + " " + question)
    trace["retrieved"] = [d["file"] for d in docs]
    # Stage 3: grounded, structured answer
    try:
        answer, u3 = _json(Answer, prompts.SYSTEM,
                           prompts.ANSWER.render(context=retrieval.as_context(docs), question=question))
    except ValidationError:
        answer = Answer(answer="Sorry, I could not produce a reliable answer. Please rephrase.",
                        answer_found=False, sources=[], confidence="low", missing_information=[])
        u3 = None
    trace["tokens"] = (u1.input_tokens + u1.output_tokens +
                       ((u3.input_tokens + u3.output_tokens) if u3 else 0))
    return answer, trace


def summarise(document: str, audience: str = "a busy manager", max_words: int = 120) -> str:
    r = safe_call(system=prompts.SYSTEM,
                  messages=[{"role": "user", "content": prompts.SUMMARY.render(
                      document=document, audience=audience, max_words=max_words)}])
    return text_of(r)
