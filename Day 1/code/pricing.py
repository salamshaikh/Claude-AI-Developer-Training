"""Cost estimate from the 'usage' object.

List prices in USD per million tokens, checked on 14 December 2026 at
https://platform.claude.com/docs/en/about-claude/pricing
Check that page again before you teach or budget. Your invoice is the authority.
"""
# model: (input, output, 5-minute cache write, cache read)
PRICES = {
    "claude-fable-5-2": (8.00, 40.00, 10.00, 0.20),
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
}
HAIKU_LONG = (0.50, 2.50, 0.625, 0.05)  # Haiku 5.5, prompts over 100,000 tokens


def estimate_cost(model: str, usage) -> float:
    """Return the estimated USD cost of one request (standard, not batch)."""
    if model not in PRICES:
        raise KeyError(f"No price listed for {model!r}. Add it to PRICES.")
    write = usage.cache_creation_input_tokens or 0  # assumes 5-minute TTL
    read = usage.cache_read_input_tokens or 0
    price = PRICES[model]
    if model == "claude-haiku-5-5" and usage.input_tokens + write + read > 100_000:
        price = HAIKU_LONG
    p_in, p_out, p_write, p_read = price
    total = (usage.input_tokens * p_in + usage.output_tokens * p_out
             + write * p_write + read * p_read)
    return total / 1_000_000
