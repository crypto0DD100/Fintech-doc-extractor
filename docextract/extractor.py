"""LLM step: turn OCR text (and optionally the image) into a validated FinancialDocument.

Uses Claude structured outputs: the API constrains the response to the FinancialDocument
JSON schema, and the SDK parses it back into the Pydantic model.
"""
import base64
import os
from dataclasses import dataclass

from dotenv import load_dotenv

from .schema import FinancialDocument

load_dotenv()  # reads ANTHROPIC_API_KEY and ANTHROPIC_MODEL from .env

DEFAULT_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")

SYSTEM_PROMPT = """You extract data from Moroccan receipts and invoices.
Rules:
- Only report values that are printed on the document. Use null when a value is missing or unreadable.
- Never compute or guess a missing total; the validation step checks the arithmetic.
- Amounts are numbers without currency symbols (e.g. 1250.50, not "1 250,50 DH").
- Dates must be ISO format YYYY-MM-DD. Moroccan documents usually print DD/MM/YYYY.
- The OCR text can contain errors; when an image is provided, trust the image over the text."""


@dataclass
class LlmOutput:
    document: FinancialDocument
    input_tokens: int
    output_tokens: int


class ClaudeExtractor:
    def __init__(self, client=None, model: str = DEFAULT_MODEL, max_retries: int = 1):
        if client is None:
            import anthropic

            client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        self.client = client
        self.model = model
        self.max_retries = max_retries

    def extract(self, ocr_text: str, image_bytes: bytes | None = None,
                media_type: str = "image/png") -> LlmOutput:
        content = []
        if image_bytes is not None:
            content.append({
                "type": "image",
                "source": {"type": "base64", "media_type": media_type,
                           "data": base64.b64encode(image_bytes).decode()},
            })
        content.append({"type": "text", "text": f"OCR text:\n<ocr>\n{ocr_text}\n</ocr>"})

        in_tok = out_tok = 0
        last_error: Exception | None = None
        for _ in range(self.max_retries + 1):
            try:
                resp = self.client.messages.parse(
                    model=self.model,
                    max_tokens=2048,
                    system=SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": content}],
                    output_format=FinancialDocument,
                )
            except ValueError as err:  # response could not be parsed into the model
                last_error = err
                continue
            in_tok += resp.usage.input_tokens
            out_tok += resp.usage.output_tokens
            if resp.parsed_output is not None:
                return LlmOutput(resp.parsed_output, in_tok, out_tok)
            last_error = RuntimeError(f"no structured output (stop_reason={resp.stop_reason})")
        raise last_error
