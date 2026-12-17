"""Demo 25 - Large documents: measure first, then choose whole-document or map-reduce.

1. inspect + count tokens   2. if over our budget: split into page chunks
3. MAP: summarise each chunk (could run in parallel or via the Batches API)
4. REDUCE: combine the chunk summaries into one summary

Run:  python -m demos.lesson7.d25_large_documents [--budget 20000]
"""
import argparse
from pathlib import Path

from common import config
from common.claude import ask, banner, count_tokens, safe_call, text_of
from common.documents import inspect_pdf, load_file, pdf_block, split_pdf

ap = argparse.ArgumentParser()
ap.add_argument("--file", default=str(Path(config.SAMPLES_DIR, "policy_handbook.pdf")))
ap.add_argument("--budget", type=int, default=20_000, help="max input tokens we allow per request")
ap.add_argument("--pages-per-chunk", type=int, default=4)
args = ap.parse_args()

data = load_file(args.file)
info = inspect_pdf(data)
whole = count_tokens([{"role": "user", "content": [pdf_block(data), {"type": "text", "text": "Summarise."}]}])
banner(f"{Path(args.file).name}: {info.pages} pages, {whole:,} input tokens as one PDF (budget {args.budget:,})")

if whole <= args.budget:
    print(text_of(safe_call(messages=[{"role": "user", "content": [
        pdf_block(data), {"type": "text", "text": "Summarise each section in one line."}]}])))
else:
    chunks = split_pdf(data, args.pages_per_chunk)
    print(f"Over budget -> map-reduce over {len(chunks)} chunks of {args.pages_per_chunk} pages")
    partials = []
    for i, chunk in enumerate(chunks, 1):
        first = (i - 1) * args.pages_per_chunk + 1
        r = safe_call(messages=[{"role": "user", "content": [
            pdf_block(chunk, title=f"pages {first}-{first + args.pages_per_chunk - 1}"),
            {"type": "text", "text": "List the section headings and every 'Key rules' sentence on these "
                                     "pages, with page numbers (this chunk starts at page "
                                     f"{first}). Bullets only, no commentary."}]}])
        partials.append(f'<chunk index="{i}">\n{text_of(r)}\n</chunk>')
        print(f"  map {i}/{len(chunks)} done ({r.usage.input_tokens:,} in / {r.usage.output_tokens} out)")
    banner("REDUCE: one summary from the chunk notes")
    print(ask("\n".join(partials) + "\n\nWrite a one-page summary of the whole handbook for a new "
              "employee: one line per section with its key rule and page number."))
print("\nAlternatives: a model with a larger context window, prompt caching for repeated questions,\n"
      "the Message Batches API (50% cheaper, asynchronous) for the map step, or retrieval (Day 4).")
