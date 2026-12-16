"""Demo 3: structured output. Turn a free-text email into a validated object."""
import _path  # noqa: F401
from pydantic import BaseModel

from common import MODEL, get_client


class Lead(BaseModel):
    name: str
    company: str
    email: str
    product_interest: str
    seats: int
    wants_demo: bool


EMAIL = """Hi, I'm Priya Sharma from Bluepeak Logistics (priya@bluepeak.example).
We'd like about 40 seats of your analytics product. Could we see a demo next week?"""

response = get_client().messages.parse(
    model=MODEL,
    max_tokens=4096,
    messages=[{"role": "user", "content": f"Extract the sales lead.\n<email>{EMAIL}</email>"}],
    output_format=Lead,  # the SDK builds the JSON schema from this class
)

if response.stop_reason != "end_turn" or response.parsed_output is None:
    print("No usable result, stop_reason =", response.stop_reason)
else:
    print(response.parsed_output.model_dump_json(indent=2))
