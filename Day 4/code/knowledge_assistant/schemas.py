"""Day 2 enhancement 3: structured JSON responses, defined once with Pydantic."""
from typing import Literal

from pydantic import BaseModel, Field


class QueryPlan(BaseModel):
    search_query: str
    topic: Literal["expenses", "ai_usage", "remote_working", "incidents", "other"]


class Answer(BaseModel):
    answer: str = Field(description="Direct answer for the employee, max 120 words")
    answer_found: bool
    sources: list[str] = Field(description="Policy IDs used, e.g. POL-001")
    confidence: Literal["high", "medium", "low"]
    missing_information: list[str]


def strict_schema(model: type[BaseModel]) -> dict:
    """JSON Schema accepted by output_config.format (additionalProperties false, all required)."""
    schema = model.model_json_schema()

    def fix(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"])
            for v in node.values():
                fix(v)
        elif isinstance(node, list):
            for v in node:
                fix(v)
    fix(schema)
    return schema
