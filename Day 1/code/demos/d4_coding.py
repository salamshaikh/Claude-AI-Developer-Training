"""Demo 4: coding assistance. Claude reviews a function that has real bugs."""
import _path  # noqa: F401
from common import MODEL, get_client, show

BUGGY = '''
def average_order_value(orders=[]):
    total = 0
    for o in orders:
        total += o["amount"]
    return total / len(orders)
'''

message = get_client().messages.create(
    model=MODEL,
    max_tokens=4096,
    system="You are a careful Python reviewer. Be concise.",
    messages=[{"role": "user", "content":
               f"Find the problems, give a corrected version and 3 pytest tests.\n```python{BUGGY}```"}],
)
show(message)
