"""Evaluate extraction accuracy against ground truth labels.

Usage:
  python -m scripts.evaluate --mode ocr
  python -m scripts.evaluate --mode vision
Writes a per-document CSV to results/ and prints a summary.
"""
import argparse
import csv
import json
from pathlib import Path

from docextract import ClaudeExtractor, process_file

FIELDS = ["document_type", "merchant_name", "merchant_ice", "document_number", "date",
          "subtotal_ht", "vat_rate", "vat_amount", "total_ttc", "payment_method"]


def same(pred, truth) -> bool:
    if isinstance(truth, (int, float)) and pred is not None:
        return abs(float(pred) - float(truth)) <= 0.01
    if isinstance(truth, str) and pred is not None:
        return str(pred).strip().lower() == truth.strip().lower()
    return pred == truth


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["ocr", "vision"], default="ocr")
    ap.add_argument("--data", default="data/samples")
    args = ap.parse_args()

    extractor = ClaudeExtractor()
    rows, field_hits, status_hits, n = [], {f: 0 for f in FIELDS}, 0, 0
    tokens_in = tokens_out = latency = 0

    for label_path in sorted(Path(args.data).glob("*.json")):
        label = json.loads(label_path.read_text())
        truth = label["document"]
        res = process_file(label_path.with_suffix(".png"), extractor, args.mode)
        pred = res.document.model_dump(mode="json") if res.document else {}
        n += 1
        row = {"file": res.file, "status": res.status, "expected_status": label["expected_status"],
               "ocr_conf": res.ocr_confidence, "issues": "; ".join(res.issues)}
        for f in FIELDS:
            ok = same(pred.get(f), truth.get(f))
            field_hits[f] += ok
            row[f] = int(ok)
        status_hits += res.status == label["expected_status"]
        tokens_in += res.input_tokens
        tokens_out += res.output_tokens
        latency += res.latency_ms
        rows.append(row)
        print(f"{res.file}: {res.status} ({res.latency_ms} ms) {row['issues']}")

    Path("results").mkdir(exist_ok=True)
    out = Path("results") / f"eval_{args.mode}.csv"
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    print(f"\n=== {args.mode} mode, {n} documents ===")
    for f in FIELDS:
        print(f"{f:<16} {field_hits[f] / n:6.1%}")
    print(f"{'OVERALL fields':<16} {sum(field_hits.values()) / (n * len(FIELDS)):6.1%}")
    print(f"{'routing correct':<16} {status_hits / n:6.1%}")
    print(f"avg latency {latency / n:.0f} ms, tokens in/out {tokens_in}/{tokens_out}")
    print(f"details: {out}")


if __name__ == "__main__":
    main()
