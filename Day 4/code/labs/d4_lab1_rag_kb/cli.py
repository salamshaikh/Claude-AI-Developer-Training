"""Lab 1 - Enterprise Knowledge Base RAG: command-line interface.

Run from code/:
    python -m labs.d4_lab1_rag_kb.cli ingest data/kb_docs            # index every PDF in a folder
    python -m labs.d4_lab1_rag_kb.cli ingest path/to/one.pdf --department HR --access internal
    python -m labs.d4_lab1_rag_kb.cli list
    python -m labs.d4_lab1_rag_kb.cli ask "How many days of annual leave do I get?"
    python -m labs.d4_lab1_rag_kb.cli ask "..." --show-chunks --top-k 3 --department HR
    python -m labs.d4_lab1_rag_kb.cli eval --k 3                       # retrieval quality, no Claude calls
    python -m labs.d4_lab1_rag_kb.cli eval --rebuild                   # re-chunk with CHUNK_SIZE / CHUNK_OVERLAP first
    python -m labs.d4_lab1_rag_kb.cli delete <doc_id>
    python -m labs.d4_lab1_rag_kb.cli demo                             # ingest + 4 questions

Needs ANTHROPIC_API_KEY for `ask`/`demo`. VOYAGE_API_KEY is optional (offline embedder otherwise).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import config
from rag.evaluate import evaluate_retrieval
from rag.ingest import IngestError
from rag.pipeline import RAGPipeline


def print_answer(kb: RAGPipeline, question: str, top_k: int, department: str | None, show: bool, mode: str):
    where = kb.access_filter("internal", department)        # Lab 1: everyone reads public + internal
    if show:
        print("\nRetrieved chunks:")
        for h in kb.retrieve(question, top_k=top_k, where=where, min_score=-1):
            flag = "" if h.score >= kb.min_score else "  (below threshold, not used)"
            print(f"  {h.score:6.3f}  {h.citation:<34}{flag}")
    a = kb.ask(question, top_k=top_k, where=where, mode=mode)
    print(f"\nQ: {question}\nA: {a.answer}")
    if a.found:
        print("Sources:")
        for c in a.citations:
            print(f"  [{c.n}] {c.source}, page {c.page}: \"{c.cited_text[:100]}\"")
    if a.notes:
        print("Notes:", "; ".join(a.notes))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ingest"); p.add_argument("path"); p.add_argument("--department"); p.add_argument("--access")
    p.add_argument("--rebuild", action="store_true", help="empty the collection first (needed after changing CHUNK_SIZE)")
    sub.add_parser("list")
    p = sub.add_parser("ask"); p.add_argument("question"); p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--department"); p.add_argument("--show-chunks", action="store_true")
    p.add_argument("--mode", choices=["citations", "json"], default="citations")
    p = sub.add_parser("eval"); p.add_argument("--k", type=int, default=3)
    p.add_argument("--rebuild", action="store_true", help="empty the collection and re-ingest data/kb_docs first")
    p = sub.add_parser("delete"); p.add_argument("doc_id")
    sub.add_parser("demo")
    args = ap.parse_args(argv)

    kb = RAGPipeline()
    if getattr(args, "rebuild", False):
        # Unchanged files are skipped by content hash, so new chunk settings only apply after a reset.
        kb.store.reset()
        print("[collection emptied: documents will be re-chunked with the current CHUNK_SIZE/CHUNK_OVERLAP]")
        if args.cmd == "eval":
            kb.ingest_folder()
    print(f"[embedder={kb.embedder.name}  chunks in store={kb.store.count()}  threshold={kb.min_score}"
          f"  chunk_size={config.CHUNK_SIZE}/{config.CHUNK_OVERLAP}]")
    if args.cmd == "ingest":
        path = Path(args.path)
        meta = {k: v for k, v in {"department": args.department, "access_level": args.access}.items() if v}
        try:
            reports = kb.ingest_folder(path) if path.is_dir() else [kb.ingest_path(path, meta)]
        except IngestError as exc:
            raise SystemExit(f"Cannot ingest: {exc}")
        for r in reports:
            print(f"  {r.status:<9} {r.source:<34} chunks={r.chunks:<3} quarantined={r.quarantined} {'; '.join(r.warnings)}")
    elif args.cmd == "list":
        for d in kb.store.list_documents():
            print(f"  {d['doc_id']:<36} {d['chunks']:>3} chunks  {d['access_level']:<12} {d['department']:<16} {d['source']}")
    elif args.cmd == "ask":
        print_answer(kb, args.question, args.top_k, args.department, args.show_chunks, args.mode)
    elif args.cmd == "eval":
        r = evaluate_retrieval(kb, k=args.k)
        print(f"hit@{r['k']}={r['hit_at_k']}  MRR={r['mrr']}  no-answer accuracy={r['no_answer_accuracy']}")
        for row in r["rows"]:
            print(f"  {row['id']}  rank={row['rank']}  top={row['top']}")
    elif args.cmd == "delete":
        print(f"removed {kb.delete(args.doc_id)} chunks")
    elif args.cmd == "demo":
        for r in kb.ingest_folder():
            print(f"  {r.status:<9} {r.source}")
        for q in ["How many days of annual leave do I get after 6 years of service?",
                  "What does WMS error code E429 mean and what should a client do?",
                  "Which course is a prerequisite for Secure AI Agents?",
                  "What is the parking policy at the Glasgow hub?"]:
            print_answer(kb, q, 5, None, True, "citations")


if __name__ == "__main__":
    main()
