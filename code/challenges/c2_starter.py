"""Challenge 2: budget-aware chat.
Build a multi-turn chat that (a) keeps history, (b) prints cost after each turn,
(c) refuses to send a request when the session has spent BUDGET_USD,
(d) counts tokens first and warns above 2,000 input tokens,
(e) survives API errors without corrupting the history."""
import _path  # noqa: F401
from common import FAST_MODEL, get_client

BUDGET_USD = 0.01
# TODO: your code here
