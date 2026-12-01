"""Tests run without an API key: Claude is replaced by a fake client."""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from docextract import ClaudeExtractor, FinancialDocument, process_file
from docextract.validate import check_document

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def samples(tmp_path_factory):
    out = tmp_path_factory.mktemp("samples")
    subprocess.run([sys.executable, "-m", "scripts.generate_samples", "--n", "4", "--out", str(out)],
                   cwd=ROOT, check=True)
    return out


class FakeClient:
    """Mimics anthropic.Anthropic().messages.parse, returning queued outputs.
    A queued Exception is raised instead, to simulate a parsing failure."""

    def __init__(self, *outputs):
        self.queue = list(outputs)
        self.calls = []
        self.messages = self

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        item = self.queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(
            parsed_output=kwargs["output_format"].model_validate(item),
            stop_reason="end_turn",
            usage=SimpleNamespace(input_tokens=100, output_tokens=50),
        )


def good_doc(**over):
    d = dict(document_type="receipt", merchant_name="Cafe Atlas", date="2026-03-01",
             line_items=[{"description": "Cafe", "quantity": 2, "unit_price": 15, "total": 30}],
             subtotal_ht=30, vat_rate=20, vat_amount=6, total_ttc=36)
    d.update(over)
    return d


def test_valid_document_has_no_issues():
    assert check_document(FinancialDocument(**good_doc()), today=date(2026, 12, 1)) == []


@pytest.mark.parametrize("over, issue", [
    ({"total_ttc": 40}, "ht_plus_vat_not_equal_ttc"),
    ({"vat_rate": 18}, "unusual_vat_rate"),
    ({"vat_amount": 5, "total_ttc": 35}, "vat_amount_mismatch"),
    ({"merchant_ice": "12AB"}, "invalid_ice_format"),
    ({"date": "2027-01-01"}, "date_in_future"),
    ({"merchant_name": None}, "missing_merchant_name"),
])
def test_rules_catch_errors(over, issue):
    issues = check_document(FinancialDocument(**good_doc(**over)), today=date(2026, 12, 1))
    assert any(i.startswith(issue) for i in issues)


def test_retry_after_parse_error():
    client = FakeClient(ValueError("bad json"), good_doc())
    out = ClaudeExtractor(client=client).extract("some text")
    assert out.document.total_ttc == 36
    assert len(client.calls) == 2
    assert client.calls[0]["output_format"] is FinancialDocument


def test_ocr_reads_sample_total(samples):
    from PIL import Image
    from docextract.ocr import run_ocr
    ocr = run_ocr(Image.open(samples / "doc_00.png"))
    assert "TOTAL TTC" in ocr.text.upper()
    assert ocr.confidence > 60


def test_pipeline_routing(samples):
    for label_path in sorted(samples.glob("*.json")):
        label = json.loads(label_path.read_text())
        client = FakeClient(label["document"])  # fake LLM returns the perfect answer
        res = process_file(label_path.with_suffix(".png"), ClaudeExtractor(client=client), "vision")
        assert res.status == label["expected_status"], (res.file, res.issues)
        assert client.calls[0]["messages"][0]["content"][0]["type"] == "image"
