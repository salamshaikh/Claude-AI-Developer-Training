"""Lab 1 - HTTP API: upload a PDF, get the analysis as JSON.

Run:   uvicorn labs.d3_lab1_pdf_analyzer.api:app --reload --port 8001
Try:   open http://127.0.0.1:8001/docs  -> POST /api/analyze -> "Try it out" -> choose a PDF
curl:  curl -F "file=@data/samples/invoice_INV-2026-0412.pdf" -F "questions=What is the total?" \
            http://127.0.0.1:8001/api/analyze
Needs: python-multipart (for file uploads), in requirements.txt
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from common import config
from common.documents import DocumentError
from common.extraction import ExtractionFailed
from labs.d3_lab1_pdf_analyzer.analyzer import PdfAnalyzer
from labs.d3_lab1_pdf_analyzer.schemas import AnalysisReport

log = logging.getLogger("pdf_analyzer")
app = FastAPI(title="Intelligent PDF Analyzer", version="1.0.0")
MAX_BYTES = int(config.MAX_UPLOAD_MB * 1024 * 1024)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalysisReport)
def analyze(file: UploadFile = File(...), questions: list[str] = Form(default=[])):
    data = file.file.read(MAX_BYTES + 1)                       # read at most limit+1 bytes
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"File larger than {config.MAX_UPLOAD_MB} MB")
    try:
        analyzer = PdfAnalyzer(data, file.filename or "upload.pdf")
        report = analyzer.analyse([q for q in questions if q.strip()][:5])
    except DocumentError as err:
        raise HTTPException(422, str(err)) from None             # the user's file is the problem
    except ExtractionFailed:
        raise HTTPException(502, "The AI response did not validate. Try again.") from None
    log.info("analyzed name=%s pages=%s tokens=%s", file.filename, report.pages, report.tokens)
    return report
