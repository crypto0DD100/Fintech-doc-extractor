"""End-to-end pipeline: image -> OCR -> LLM extraction -> business rules -> routing decision."""
import io
import logging
import time
from pathlib import Path
from typing import Literal

from PIL import Image

from .extractor import ClaudeExtractor
from .ocr import run_ocr
from .schema import ExtractionResult
from .validate import check_document

log = logging.getLogger("docextract")

MIN_OCR_CONFIDENCE = 60.0  # below this, always send to human review

MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def process_image(image_bytes: bytes, filename: str, extractor: ClaudeExtractor,
                  mode: Literal["ocr", "vision"] = "ocr") -> ExtractionResult:
    start = time.perf_counter()
    ocr = run_ocr(Image.open(io.BytesIO(image_bytes)))
    media_type = MEDIA_TYPES.get(Path(filename).suffix.lower(), "image/png")

    try:
        out = extractor.extract(
            ocr.text,
            image_bytes=image_bytes if mode == "vision" else None,
            media_type=media_type,
        )
    except Exception as err:  # API error or repeated schema failure
        log.exception("extraction failed for %s", filename)
        return ExtractionResult(
            file=filename, mode=mode, document=None, issues=[f"extraction_error: {err}"],
            status="failed", ocr_confidence=ocr.confidence,
            latency_ms=int((time.perf_counter() - start) * 1000),
        )

    issues = check_document(out.document)
    if mode == "ocr" and ocr.confidence < MIN_OCR_CONFIDENCE:
        issues.append(f"low_ocr_confidence ({ocr.confidence})")

    return ExtractionResult(
        file=filename, mode=mode, document=out.document, issues=issues,
        status="needs_review" if issues else "auto_approved",
        ocr_confidence=ocr.confidence,
        latency_ms=int((time.perf_counter() - start) * 1000),
        input_tokens=out.input_tokens, output_tokens=out.output_tokens,
    )


def process_file(path: str | Path, extractor: ClaudeExtractor,
                 mode: Literal["ocr", "vision"] = "ocr") -> ExtractionResult:
    path = Path(path)
    return process_image(path.read_bytes(), path.name, extractor, mode)
