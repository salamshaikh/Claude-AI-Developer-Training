"""Lesson 2: count tokens before sending, then compare with actual usage."""
import _path  # noqa: F401
from common import MODEL, get_client, text_of
from pricing import estimate_cost

client = get_client()
samples = {
    "English": "Please summarise the quarterly sales report for the leadership team.",
    "Hindi": "कृपया नेतृत्व टीम के लिए तिमाही बिक्री रिपोर्ट का सारांश दें।",
    "Swahili": "Tafadhali fanya muhtasari wa ripoti ya mauzo ya robo mwaka kwa timu ya uongozi.",
    "Amharic" : "እባክዎ የሩብ ዓመት የሽያጭ ሪፖርቱን ለአመራር ቡድኑ ያጠቃልሉ።",
    "Code": "for i, row in enumerate(rows):\n    totals[row['region']] += row['amount']",
}
for label, text in samples.items():
    count = client.messages.count_tokens(  # free, but rate limited
        model=MODEL, messages=[{"role": "user", "content": text}])
    print(f"{label:8} characters={len(text):3}  input_tokens={count.input_tokens}")

message = client.messages.create(
    model=MODEL, max_tokens=4096,
    messages=[{"role": "user", "content": samples["English"]}])
print("\n" + text_of(message)[:300])
print("\nactual input :", message.usage.input_tokens)
print("actual output:", message.usage.output_tokens)
details = message.usage.output_tokens_details
print("of which thinking:", details.thinking_tokens if details else 0)
print(f"estimated cost: ${estimate_cost(MODEL, message.usage):.6f}")
