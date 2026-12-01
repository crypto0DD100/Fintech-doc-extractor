"""OCR step: image preprocessing + Tesseract text extraction with a confidence score."""
import os
import shutil
from dataclasses import dataclass

import pytesseract
from PIL import Image, ImageOps

# Find Tesseract even when it is not on PATH (default Windows install folder)
_WINDOWS_DEFAULT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
_cmd = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
if not _cmd and os.path.exists(_WINDOWS_DEFAULT):
    _cmd = _WINDOWS_DEFAULT
if _cmd:
    pytesseract.pytesseract.tesseract_cmd = _cmd


@dataclass
class OcrOutput:
    text: str
    confidence: float  # mean word confidence, 0 to 100


def preprocess(image: Image.Image) -> Image.Image:
    """Grayscale, fix contrast and upscale small scans, which helps Tesseract a lot."""
    img = ImageOps.exif_transpose(image).convert("L")
    img = ImageOps.autocontrast(img)
    if img.width < 1000:
        scale = 1000 / img.width
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    return img


def run_ocr(image: Image.Image, lang: str = "fra+eng") -> OcrOutput:
    img = preprocess(image)
    text = pytesseract.image_to_string(img, lang=lang)
    data = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
    confs = [float(c) for c, w in zip(data["conf"], data["text"]) if w.strip() and float(c) >= 0]
    confidence = sum(confs) / len(confs) if confs else 0.0
    return OcrOutput(text=text.strip(), confidence=round(confidence, 1))
