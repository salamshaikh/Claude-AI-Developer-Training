"""Lab 2 - HTTP API for image analysis.

Run:  uvicorn labs.d3_lab2_image_analyzer.api:app --reload --port 8002   then open /docs
curl: curl -F "file=@data/samples/receipt_hotel.png" -F "profile=receipt" \
           -F "questions=Was alcohol purchased?" http://127.0.0.1:8002/api/images/analyze
"""
from __future__ import annotations

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from common import config
from common.documents import DocumentError
from common.extraction import ExtractionFailed
from labs.d3_lab2_image_analyzer.analyzer import PROFILES, ImageAnalyzer
from labs.d3_lab2_image_analyzer.schemas import ImageReport

app = FastAPI(title="Multimodal Image Analyzer", version="1.0.0")
MAX_BYTES = int(config.MAX_UPLOAD_MB * 1024 * 1024)


@app.post("/api/images/analyze", response_model=ImageReport)
def analyze(file: UploadFile = File(...), profile: str = Form("auto"), questions: list[str] = Form(default=[])):
    if profile not in PROFILES:
        raise HTTPException(422, f"profile must be one of {sorted(PROFILES)}")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"File larger than {config.MAX_UPLOAD_MB} MB")
    try:
        return ImageAnalyzer(data, file.filename or "image").report(profile, [q for q in questions if q.strip()][:5])
    except DocumentError as err:
        raise HTTPException(422, str(err)) from None
    except ExtractionFailed:
        raise HTTPException(502, "The AI response did not validate. Try again.") from None
