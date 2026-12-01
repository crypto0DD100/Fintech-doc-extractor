"""Extract one document from the command line.

Usage: python -m docextract.cli data/samples/doc_01.png --mode vision
"""
import argparse

from .extractor import ClaudeExtractor
from .pipeline import process_file


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--mode", choices=["ocr", "vision"], default="ocr")
    args = ap.parse_args()
    print(process_file(args.path, ClaudeExtractor(), args.mode).model_dump_json(indent=2))


if __name__ == "__main__":
    main()
