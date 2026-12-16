"""The tool-use loop (agentic loop) used by Lesson 6, Lab 3 and the Knowledge Assistant.

Claude NEVER executes your functions. Each turn it can only ASK for a tool by
returning tool_use blocks with stop_reason == "tool_use". This loop:

    1. sends the conversation + tool definitions
    2. if stop_reason == "tool_use": runs each requested tool IN PYTHON,
       appends ALL results in ONE user message (matched by tool_use_id), repeats
    3. otherwise stops and returns Claude's final text
"""
from __future__ import annotations

import json
from typing import Callable

from common.claude import check_stop, create_message, text_of

ToolRunner = Callable[[str, dict], "tuple[str, bool]"]


def run_tool_loop(messages: list[dict], tools: list[dict], run_tool: ToolRunner,
                  system: str | None = None, max_iterations: int = 6,
                  verbose: bool = True) -> tuple[str, list[dict]]:
    """Return (final_text, full_message_history)."""
    for iteration in range(1, max_iterations + 1):
        params = {"messages": messages, "tools": tools}
        if system:
            params["system"] = system
        response = create_message(**params)
        if verbose:
            print(f"\n--- iteration {iteration}: stop_reason={response.stop_reason} "
                  f"(in={response.usage.input_tokens}, out={response.usage.output_tokens})")

        # Always append the FULL assistant content (text, thinking and tool_use
        # blocks), never just the text: the next request must contain the
        # tool_use blocks that our tool_result blocks refer to.
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "tool_use":
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                if verbose:
                    print(f"Claude requests {block.name}({json.dumps(block.input)})  id={block.id}")
                content, is_error = run_tool(block.name, block.input)
                if verbose:
                    print(f"  app ran it -> {'ERROR ' if is_error else ''}{content[:200]}")
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": content, "is_error": is_error})
            # All results for this turn go back together in ONE user message.
            messages.append({"role": "user", "content": results})
            continue

        if response.stop_reason == "pause_turn":   # only with server tools; resend to continue
            continue

        check_stop(response)                        # warns on max_tokens / refusal
        return text_of(response), messages

    return ("I could not finish within the allowed number of steps. "
            "Please narrow the question.", messages)
