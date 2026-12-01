"""REST API. Run with: uvicorn docextract.api:app --reload"""
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Query, UploadFile

from .extractor import ClaudeExtractor
from .pipeline import MEDIA_TYPES, process_image
from .schema import ExtractionResult

app = FastAPI(title="Fintech Document Extractor", version="1.0")
_extractor: ClaudeExtractor | None = None

MAX_BYTES = 10 * 1024 * 1024


def get_extractor() -> ClaudeExtractor:
    global _extractor
    if _extractor is None:
        _extractor = ClaudeExtractor()
    return _extractor


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/extract", response_model=ExtractionResult)
async def extract(file: UploadFile = File(...),
                  mode: Literal["ocr", "vision"] = Query("ocr")):
    name = file.filename or "upload.png"
    if not any(name.lower().endswith(ext) for ext in MEDIA_TYPES):
        raise HTTPException(415, "Supported formats: png, jpg, jpeg, webp")
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File larger than 10 MB")
    return process_image(data, name, get_extractor(), mode)
